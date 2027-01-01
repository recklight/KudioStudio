# -*- coding: utf-8 -*-
"""The common shape of the recording checks, and the loop that runs them.

The checks here are small ones of each sort: one that measures the samples,
one that looks across a cut, one that reads the header alone, one that
compares files. If they come out right, so does the reading they share.
"""
import contextlib
import ctypes
import json
import os
import re
import shutil
import string
import struct
import subprocess
import sys
import tracemalloc
import types
import warnings
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("kudio")
import soundfile as sf  # noqa: E402

import kudio  # noqa: E402
from kudiostudio import i18n  # noqa: E402
from kudiostudio.locales import zh_TW  # noqa: E402
from kudiostudio.tools import checks  # noqa: E402
from kudiostudio.tools.checks import (  # noqa: E402
    HEADER, LATER, LENGTH, LOOK, NOT_CHECKED, NOTE, PASS, SAMPLES, TWO_FILES, UNSURE, UNUSABLE,
    Check, Kind, Outcome, Take, read_parts, run_checks, stamp)
from kudiostudio.tools.params import Param  # noqa: E402

SR = 8000
no_warning = contextlib.nullcontext


def noise(seconds, channels=1, seed=0):
    y = 0.1 * np.random.default_rng(seed).standard_normal((int(seconds * SR), channels))
    return np.round(y * 32768) / 32768


def write(path, y):
    sf.write(str(path), y, SR, subtype="PCM_16")
    return str(path)


def in_parts(monkeypatch, seconds=1.0):
    """Every file longer than *seconds* comes in parts of up to that."""
    monkeypatch.setattr(checks, "WHOLE_FRAMES", int(seconds * SR))
    monkeypatch.setattr(checks, "PART_SECONDS", seconds)


def soon():
    """For *stop*: true once it has been asked 200 times, which no short file comes
    to. A loop that has lost its end then fails the test instead of never ending."""
    asked = []
    return lambda: asked.append(1) or len(asked) >= 200


def answered(done):
    """The checks that were done of a file. The others say that they were not."""
    return [code for code, o in done.outcomes.items()
            if "skipped" not in [f.kind for f in o.findings]]


class Peak(Check):
    code = "peak"
    title = "Peak"
    kinds = {"high": Kind("Too high", LOOK, "Peaks at {}.")}
    params = (Param("limit", "limit", "float", 0.5, 0.0, 1.0),)

    def measure(self, part):
        return [float(np.abs(y).max()) for _, y, _ in part.channels()]

    def conclude(self, take, measured):
        tops = np.max(measured, axis=0)
        return Outcome(tuple(self.found("high", f"{top:.2f}", channel=i, value=float(top),
                                        threshold=self.settings["limit"])
                             for i, top in enumerate(tops) if top > self.settings["limit"]),
                       {"peaks": tops.tolist()})


class Zeros(Check):
    """Runs of zeros, which have a length and so can lie across a cut."""

    code = "zeros"
    title = "Zeros"
    kinds = {"run": Kind("Zeros", LOOK, "{} s of zeros.")}
    least = 0.1

    def margin(self):
        return self.least

    def measure(self, part):
        y, start = part.mean(self.margin())
        flat = np.concatenate(([0], (y == 0).astype(np.int8), [0]))
        edges = np.flatnonzero(np.diff(flat)).reshape(-1, 2)
        return [(start + a / part.sr, start + b / part.sr) for a, b in edges
                if b - a >= round(self.least * part.sr)]

    def conclude(self, take, measured):
        joined = []
        for a, b in sorted(span for spans in measured for span in spans):
            if joined and a <= joined[-1][1]:
                joined[-1][1] = max(b, joined[-1][1])
            else:
                joined.append([a, b])
        return Outcome(tuple(self.found("run", f"{b - a:.2f}", start=a, end=b)
                             for a, b in joined))


class Rate(Check):
    code = "rate"
    title = "Rate"
    needs = (HEADER,)
    kinds = {"other": Kind("Another rate", UNUSABLE, "{} Hz.")}

    def conclude(self, take, measured):
        assert measured == []
        return Outcome(() if take.info.sr == SR else (self.found("other", take.info.sr),))


class Louder(Check):
    """Each file against the one before; answers when all have been read."""

    code = "louder"
    title = "Louder"
    needs = (SAMPLES, TWO_FILES)
    kinds = {"louder": Kind("Louder", LOOK, "Louder than the file before.")}

    def __init__(self, settings=None):
        super().__init__(settings)
        self.levels = {}

    def measure(self, part):
        return float(np.sum(part.together()[0] ** 2))

    def conclude(self, take, measured):
        self.levels[take.index] = sum(measured) / take.info.frames
        return LATER

    def finish(self, tick):
        out = {}
        for n, (i, level) in enumerate(self.levels.items()):
            tick(n, len(self.levels), str(i))
            if level > 1.5 * self.levels.get(i - 1, np.inf):
                out[i] = Outcome((self.found("louder"),))
        return out


class Longest(Check):
    """What the header alone says is not enough for it."""

    code = "longest"
    title = "Longest"
    needs = (HEADER, LENGTH)
    kinds = {"longer": Kind("Longer", LOOK, "{} s.")}

    def conclude(self, take, measured):
        assert measured == []
        return Outcome(values={"seconds": take.info.duration})


class Named(Check):
    """Asks nothing of the file, not even that it opens, and knows of files
    that are not there."""

    code = "named"
    title = "Named"
    needs = ()
    kinds = {"gone": Kind("Gone", LOOK, "{} is not here.")}

    def conclude(self, take, measured):
        return Outcome(values={"name": take.path})

    def finish(self, tick):
        return {None: Outcome((self.found("gone", "b.wav"),))}


class Breaks(Check):
    code = "breaks"
    title = "Breaks"

    def measure(self, part):
        raise RuntimeError("no good")


@pytest.mark.parametrize("name", ["take.wav", "take.flac", "take.ogg", "take.mp3"])
def test_the_parts_of_a_file_are_the_file(tmp_path, monkeypatch, name):
    path = str(tmp_path / name)
    sf.write(path, noise(3.7, 2), SR)
    whole, _ = kudio.file_load(path, sr=None, mono=False)
    take = Take(0, path, kudio.audio_info(path, peak=False))
    (only,) = read_parts(take)
    assert np.array_equal(only.together()[0], whole)
    # the mean, as kudio has it
    assert np.array_equal(only.mean()[0], kudio.file_load(path, sr=None, mono=True)[0])

    # libsndfile seeks after every read, and an MP3 under 32 kHz comes back a
    # step of float32 off for it
    off = 2 ** -23 if name.endswith("mp3") else 0
    in_parts(monkeypatch)
    parts = list(read_parts(take, margin=0.25))
    assert len(parts) == 4
    assert max(p.seconds for p in parts) - min(p.seconds for p in parts) < 2 / SR
    assert np.allclose(np.concatenate([p.together()[0] for p in parts]), whole, 0, off)
    for p in parts:
        for i, y, start in p.channels(0.25):
            at = round(start * SR)
            assert at == max(p.first - SR // 4, 0)
            assert len(y) == min(p.last + SR // 4, len(whole)) - at
            assert np.allclose(y, whole[at:at + len(y), i], 0, off)
    with pytest.raises(ValueError, match="more than was read"):
        parts[1].mean(0.5)
    with pytest.raises(ValueError, match="read-only"):
        parts[1].together()[0][0] = 1               # the next check gets the same samples


@pytest.mark.parametrize("name", ["take.wav", "take.mp3"])
@pytest.mark.parametrize("margin", [0.0, 0.3])
def test_a_file_cut_short_is_read_to_where_it_ends(tmp_path, monkeypatch, name, margin):
    path = tmp_path / name
    sf.write(str(path), noise(8.0), SR)
    whole = path.read_bytes()

    class Counts(Check):
        code = "counts"

        def margin(self):
            return margin

        def measure(self, part):
            return part.first, part.last, len(part.mean(margin)[0])

        def conclude(self, take, measured):
            return Outcome(values={"parts": measured})
    # one is cut where a part ends, or close to it
    for share in (0.4, 0.5, 0.505, 0.625, 0.9):
        path.write_bytes(whole[:int(len(whole) * share)])
        with pytest.warns(UserWarning, match="cut short") if name == "take.wav" else no_warning():
            there = len(kudio.file_load(str(path), sr=None)[0])
            for seconds in (60.0, 1.0):
                in_parts(monkeypatch, seconds)
                (done,) = run_checks([str(path)], [Counts()]).files
                assert [p.kind for p in done.problems] == ["short"]
                assert done.take.info.frames == there
                assert done.problems[0].value == there / SR
                # an MP3 encoder adds up to three frames of 576 at the two ends
                more = 3 * 576 / SR if name == "take.mp3" else 0.001
                assert done.problems[0].threshold == pytest.approx(8.0, abs=more)
                at = 0
                for first, last, _ in done.outcomes["counts"].values["parts"]:
                    assert first == at < last
                    at = last
                assert at == there
    assert done.verdict() == LOOK


@pytest.mark.parametrize("seconds", [0.5, 3.7, 8.0])
def test_a_good_mp3_is_not_cut_short(tmp_path, monkeypatch, seconds):
    """At 8 kHz its frames hold 0.2 s more than was recorded, and `CUT_SHORT` is 0.25."""
    path = str(tmp_path / "take.mp3")
    sf.write(path, noise(seconds), SR)
    for part in (60.0, 1.0):
        in_parts(monkeypatch, part)
        for ticked in ([Peak()], [Longest()]):
            (done,) = run_checks([path], ticked).files
            assert done.verdict() == PASS and done.take.info.duration == seconds


def test_a_flac_with_no_length_in_its_header_is_read_to_its_end(tmp_path, monkeypatch):
    """The format allows it, and a player plays it. libsndfile gives the largest
    integer for the length, and cannot wind the file."""
    y = noise(3.7, 2)
    path = tmp_path / "piped.flac"
    sf.write(str(path), y, SR)
    whole, was = run_checks([str(path)], [Peak(), Zeros(), Rate()]).files[0], os.stat(path)
    # what is left there when the writer cannot go back: 36 bits of zeros
    piped = bytearray(path.read_bytes())
    piped[21] &= 0xF0
    piped[22:26] = bytes(4)
    path.write_bytes(piped)
    os.utime(path, ns=(was.st_atime_ns, was.st_mtime_ns))
    assert sf.info(str(path)).frames > 2 ** 62
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        (done,) = run_checks([str(path)], [Peak(), Zeros(), Rate()], stop=soon()).files
        assert done == whole and done.verdict() == PASS
        assert done.take.info.duration == 3.7
    # and with nothing that reads the samples
    (done,) = run_checks([str(path)], [Rate()], stop=soon()).files
    assert done.verdict() == PASS and done.take.info.duration == 3.7


def test_the_last_part_of_a_file_with_no_length_is_no_scrap(tmp_path, monkeypatch):
    """A few samples have no noise floor and no bit depth to speak of."""
    path = tmp_path / "piped.flac"
    flac_that_says(path, 0, 3 + 1 / 16)
    in_parts(monkeypatch)
    take = Take(0, str(path), kudio.audio_info(str(path), peak=False))
    lengths = [p.seconds for p in read_parts(take)]
    assert sum(lengths) == 3 + 1 / 16 and min(lengths) > max(lengths) / 2


def test_an_mp3_that_says_less_than_there_is_is_read_to_its_end(tmp_path, monkeypatch):
    """Two put one after the other, with the length of the first: libsndfile stops there."""
    path = tmp_path / "take.mp3"
    sf.write(str(path), noise(4.0), SR)
    path.write_bytes(path.read_bytes() * 2)
    assert sf.info(str(path)).frames == 4 * SR
    there = len(kudio.file_load(str(path), sr=None)[0])
    assert there > 8 * SR
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        for ticked in ([Peak()], [Longest()], [Longest(), Peak()]):
            (done,) = run_checks([str(path)], ticked).files
            assert done.verdict() == PASS and done.take.info.frames == there


def test_an_mp3_with_no_length_in_its_header_is_read_to_its_end(tmp_path, monkeypatch):
    """Not every encoder puts it there. libsndfile then goes by the size of the first
    frame, and stops too soon where that is a large one."""
    path = tmp_path / "take.mp3"
    y = noise(8.0)
    y[SR:] /= 1000
    sf.write(str(path), y, SR)
    whole = path.read_bytes()
    path.write_bytes(whole[whole.index(b"\xff\xe3", 4):])          # the first frame says it
    there = len(kudio.file_load(str(path), sr=None)[0])
    assert sf.info(str(path)).frames < 7 * SR and there > 8 * SR
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        for ticked in ([Peak()], [Longest()]):
            (done,) = run_checks([str(path)], ticked).files
            assert done.verdict() == PASS and done.take.info.frames == there


def flac_that_says(path, frames, seconds):
    """*seconds* of noise at *path*, with *frames* for its length in the header."""
    sf.write(str(path), noise(seconds), SR)
    lying = bytearray(path.read_bytes())
    lying[21] = lying[21] & 0xF0 | frames >> 32
    lying[22:26] = (frames & 0xFFFFFFFF).to_bytes(4, "big")
    path.write_bytes(lying)


@pytest.mark.parametrize("name", ["take.mp3", "take.flac", "take.wav", "take.ogg", "long.flac"])
def test_the_length_is_the_same_whatever_else_is_ticked(tmp_path, name):
    """The header of an MP3 that was cut in half says all of it."""
    path = tmp_path / name
    sf.write(str(path), noise(8.0), SR)
    if name == "long.flac":
        flac_that_says(path, 16 * SR, 8.0)
    elif name != "take.flac":
        path.write_bytes(path.read_bytes()[:path.stat().st_size // 2])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        (alone,) = run_checks([str(path)], [Longest()], stop=soon()).files
        (beside,) = run_checks([str(path)], [Longest(), Peak()], stop=soon()).files
    assert alone.outcomes["longest"] == beside.outcomes["longest"]
    assert alone.verdict() == beside.verdict() and alone.problems == beside.problems
    seconds = alone.outcomes["longest"].values["seconds"]
    assert seconds == 8.0 if name.endswith("flac") else seconds < 5


@pytest.mark.parametrize("ticked", [Rate, Longest, Peak])
def test_a_file_is_read_once_whatever_is_ticked(tmp_path, monkeypatch, ticked):
    files = [write(tmp_path / "take.wav", noise(0.5)), str(tmp_path / "take.mp3")]
    sf.write(files[1], noise(0.5), SR)
    read, reads = checks.read_parts, []
    monkeypatch.setattr(checks, "read_parts", lambda take, *a: (
        reads.append(take.path), read(take, *a))[1])
    monkeypatch.setattr(checks, "_count", lambda *a: pytest.fail("the samples were read again"))
    assert [c.verdict() for c in run_checks(files, [ticked()]).files] == [PASS, PASS]
    assert reads == files


def test_a_file_that_breaks_off_is_told_where(tmp_path, monkeypatch):
    path = tmp_path / "hurt.flac"
    sf.write(str(path), noise(20), SR)
    whole = bytearray(path.read_bytes())
    middle = len(whole) // 2
    whole[middle:middle + 64] = bytes(64)
    path.write_bytes(whole)
    for made, seconds in (([Peak()], 60.0), ([Peak()], 1.0), ([Longest()], 60.0)):
        in_parts(monkeypatch, seconds)
        (done,) = run_checks([str(path)], made, stop=soon()).files
        (found,) = done.problems
        assert (found.kind, done.verdict()) == ("breaks-off", UNUSABLE)
        assert len(done.outcomes) == 1 and not answered(done)
        # to half a second, and never past it
        assert 9.4 <= found.start <= 10
        assert found.text == f"Reads as far as {stamp(found.start)}, and is damaged there."


def test_stop_takes_hold_while_the_damage_is_looked_for(tmp_path, monkeypatch):
    """Stopped there, nothing is known of the file, and nothing is said of it."""
    path = tmp_path / "hurt.flac"
    sf.write(str(path), noise(20), SR)
    whole = bytearray(path.read_bytes())
    whole[len(whole) // 2:len(whole) // 2 + 64] = bytes(64)
    path.write_bytes(whole)
    refusal, looked = checks._refusal, []
    monkeypatch.setattr(checks, "_refusal", lambda p: looked.append(p) or refusal(p))
    done = run_checks([str(path)], [Peak()], stop=lambda: bool(looked))
    assert looked and done.stopped and not done.files


def test_stop_takes_hold_while_the_samples_are_counted(tmp_path):
    """Up to the place where a file is damaged, which is read a little at a time."""
    path, asked = tmp_path / "hurt.flac", []
    for seconds in (2, 40):
        sf.write(str(path), noise(seconds), SR)
        whole = bytearray(path.read_bytes())
        whole[len(whole) // 2:len(whole) // 2 + 64] = bytes(64)
        path.write_bytes(whole)
        asked.append(0)

        def stop():
            asked[-1] += 1
        (done,) = run_checks([str(path)], [Longest()], stop=stop).files
        assert [p.kind for p in done.problems] == ["breaks-off"]
    assert asked[1] >= asked[0] + 18 * SR // checks.COUNTED


def patched(path, *at):
    """The file at *path* with 32-bit numbers put in: ``(where, what)``."""
    whole = bytearray(path.read_bytes())
    for where, what in at:
        struct.pack_into("<I", whole, where, what)
    path.write_bytes(whole)
    return str(path)


def test_a_long_wav_with_a_length_of_zero_is_read_to_its_end(tmp_path, monkeypatch):
    """What a recorder leaves that lost power: libsndfile finds nothing in it."""
    y = noise(3.7)
    y[2 * SR, 0] = 0.75
    path = tmp_path / "take.wav"
    write(path, y)
    whole = run_checks([str(path)], [Peak(), Zeros()]).files
    in_parts(monkeypatch)
    patched(path, (40, 0))
    assert sf.info(str(path)).frames == 0
    with pytest.warns(UserWarning, match="length of its samples as 0"):
        take = Take(0, str(path), kudio.audio_info(str(path), peak=False))
        assert len(list(read_parts(take, 0.25))) == 4
        assert run_checks([str(path)], [Peak(), Zeros()]).files[0].outcomes == whole[0].outcomes
    assert not whole[0].problems


def test_a_header_that_was_never_finished_is_worth_a_look(tmp_path):
    """Every other program finds nothing in that file, and it is all there."""
    path = tmp_path / "take.wav"
    write(path, noise(3.7))
    patched(path, (40, 0))
    for check in (Peak(), Rate()):
        with pytest.warns(UserWarning, match="length of its samples as 0"):
            (done,) = run_checks([str(path)], [check]).files
        assert [p.kind for p in done.problems] == ["no-length"] and done.verdict() == LOOK
        assert done.problems[0].value == 3.7
        assert done.problems[0].text == (
            "It does not say how long it is, as after a power cut. 0:03.7 was read here; another "
            "program may find nothing in it.")
    # nothing in it is nothing in it
    write(path, noise(0))
    (done,) = run_checks([str(path)], [Peak()]).files
    assert [p.kind for p in done.problems] == ["empty"]


def test_a_long_file_that_cannot_be_wound_is_read_through(tmp_path, monkeypatch):
    path = str(tmp_path / "call.wav")
    sf.write(path, noise(3.7), SR, subtype="GSM610")
    assert not sf.SoundFile(path).seekable()
    whole = run_checks([path], [Peak(), Zeros()]).files
    in_parts(monkeypatch)
    assert run_checks([path], [Peak(), Zeros()]).files == whole and not whole[0].problems


def test_a_file_that_gives_no_samples_has_not_passed(tmp_path, monkeypatch):
    path = write(tmp_path / "take.wav", noise(0.5))
    monkeypatch.setattr(checks, "read_parts", lambda *a: iter(()))
    (done,) = run_checks([path], [Peak()]).files
    assert [p.text for p in done.problems] == ["Would not open: no samples came out of it."]
    assert not answered(done)


@pytest.mark.parametrize("size, kinds", [
    (3_000_000_000, ["short"]), (0xF0000000, ["short"]),
    # sox, and ffmpeg, with and without the header
    (0x7FFFF000, []), (0x7FFFF000 - 36, []), (0x80000000 + 36, []), (0xFFFFFFFF, []),
    (0xFFFFFFFF - 44, []),
    # over 4 GB the number starts from 0 again
    (2 * SR, ["beyond"]), (10 * SR - 2, []), (0, ["no-length"])])
def test_the_length_in_a_header(tmp_path, size, kinds):
    path = tmp_path / "take.wav"
    write(path, noise(5.0))
    patched(path, (40, size), (4, min(size + 36, 0xFFFFFFFF)))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")             # kudio says some of it too
        (done,) = run_checks([str(path)], [Peak()]).files
    assert [p.kind for p in done.problems] == kinds
    if kinds == ["short"]:
        assert done.problems[0].threshold == pytest.approx(size / 2 / SR, rel=0.01)
    if kinds == ["beyond"]:
        assert done.problems[0].text == (
            "It is marked as 0:01 long. About 0:04 more follows, and was not looked at.")


@pytest.mark.parametrize("says", [2 ** 36 - 1, 40 * SR])
def test_what_a_header_says_is_not_what_is_set_aside_for_it(tmp_path, says):
    """A FLAC has 36 bits for its length, which is 99 days at 8 kHz. One wrong byte
    there must not cost more memory or more rounds than the 20 s that follow."""
    path = tmp_path / "take.flac"
    flac_that_says(path, says, 20.0)
    tracemalloc.start()
    try:
        (done,) = run_checks([str(path)], [Peak(), Zeros()], stop=soon()).files
        needed = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert [p.kind for p in done.problems] == ["short"] and done.verdict() == LOOK
    assert done.problems[0].value == 20.0 and done.problems[0].threshold == says / SR
    assert needed < 10e6
    # all of what is there has been looked at
    assert answered(done) == ["peak", "zeros"]


def test_a_long_look_past_a_cut_is_no_longer_than_a_part(tmp_path, monkeypatch):
    """Ten seconds on either side of 1024 channels at 48 kHz would be 4 GB."""
    path = write(tmp_path / "wide.wav", noise(3.0, 8))
    monkeypatch.setattr(checks, "PART_SAMPLES", 8 * SR // 4)
    parts = list(read_parts(Take(0, path, kudio.audio_info(path, peak=False)), 10.0))
    assert len(parts) == 12
    assert max(len(p.together(10.0)[0]) for p in parts) == 3 * SR // 4


@pytest.mark.parametrize("rate", [1, 999, 2_000_001, 2 ** 31 - 1])
def test_a_rate_that_no_recording_has_is_not_worked_with(tmp_path, rate):
    """At 1 Hz every sample is a second, and at 2 GHz a frame of 30 ms is 64 million."""
    path = tmp_path / "take.wav"
    write(path, noise(2.0))
    patched(path, (24, rate))
    (done,) = run_checks([str(path)], [Peak(), Rate(), Longest()]).files
    assert [(p.kind, p.verdict) for p in done.problems] == [("odd-rate", UNSURE)]
    assert done.problems[0].text == (
        f"Its sample rate is {rate} Hz. Only files from 1,000 to 2,000,000 Hz can be checked "
        "here, so the sound was not checked.")
    assert answered(done) == ["rate"]               # how long it is follows from the rate
    assert done.outcomes["rate"].findings[0].text == f"{rate} Hz."
    assert done.outcomes["peak"].findings[0].text == (
        "Not run, because no sound could be read from the file.")
    (done,) = run_checks([str(path)], [Peak()]).files
    assert done.verdict({"file.odd-rate": NOTE}) == UNSURE
    for fine in (1000, 384_000):
        patched(path, (24, fine))
        assert not run_checks([str(path)], [Peak()]).files[0].problems


def test_a_w64_that_was_piped_has_no_length_to_fall_short_of(tmp_path):
    path = tmp_path / "take.w64"
    sf.write(str(path), noise(2.0), SR)
    piped = bytearray(path.read_bytes())
    at = piped.index(b"data") + 16
    piped[at:at + 8] = (2 ** 63 - 1).to_bytes(8, "little")          # as ffmpeg leaves it
    path.write_bytes(piped)
    (done,) = run_checks([str(path)], [Peak()]).files
    assert done.verdict() == PASS and done.take.info.duration == 2.0


@pytest.mark.parametrize("says", [2 ** 63, 2 ** 64 - 1])
def test_a_w64_with_a_chunk_longer_than_any_file(tmp_path, says):
    """libsndfile reads on past it, so there is nothing wrong with the recording."""
    path = tmp_path / "take.w64"
    sf.write(str(path), noise(2.0), SR)
    whole = path.read_bytes()
    at = whole.index(b"data")
    junk = b"junk" + whole[at + 4:at + 16] + says.to_bytes(8, "little")
    path.write_bytes(whole[:at] + junk + whole[at:])
    (done,) = run_checks([str(path)], [Peak()]).files
    assert done.problems == [] and done.verdict() == PASS and done.take.info.duration == 2.0


def lying(path, says):
    """Two seconds of noise at *path*, an RF64 or an AU, with *says* for the bytes of
    samples in its header."""
    sf.write(str(path), noise(2.0), SR)
    whole = bytearray(path.read_bytes())
    if path.suffix == ".rf64":
        whole[28:44] = says.to_bytes(8, "little") + bytes(8)        # and how many samples
    else:
        whole[8:12] = says.to_bytes(4, "big")
    path.write_bytes(whole)
    return str(path)


@pytest.mark.parametrize("name, says", [("take.rf64", 0), ("take.au", 0x7FFFFFF0)])
def test_a_length_that_hides_the_samples(tmp_path, name, says):
    """libsndfile gives no samples for either, and all of them are there."""
    (done,) = run_checks([lying(tmp_path / name, says)], [Peak()]).files
    assert done.take.info.duration == 2.0


def test_an_au_that_says_more_than_there_is_is_worth_a_look(tmp_path):
    path = lying(tmp_path / "take.au", 0x10000000)
    (done,) = run_checks([path], [Peak()]).files
    assert [p.kind for p in done.problems] == ["short"] and done.verdict() == LOOK
    assert done.problems[0].threshold == 0x10000000 / 2 / SR
    # one that was piped has no length to fall short of
    (done,) = run_checks([lying(tmp_path / "piped.au", 0xFFFFFFFF)], [Peak()]).files
    assert done.verdict() == PASS and done.take.info.duration == 2.0


def test_an_rf64_with_a_length_of_zero_is_worth_a_look(tmp_path):
    """As one from a recorder that lost power."""
    (done,) = run_checks([lying(tmp_path / "take.rf64", 0)], [Peak()]).files
    assert [p.kind for p in done.problems] == ["no-length"] and done.verdict() == LOOK
    # 4 GB and more have their length in the same place, and it is no 0
    (done,) = run_checks([lying(tmp_path / "take.rf64", 4 * SR)], [Peak()]).files
    assert done.verdict() == PASS


@pytest.mark.parametrize("lost, said", [(0.2, []), (0.3, ["short"])])
def test_a_quarter_of_a_second_can_be_missing(tmp_path, lost, said):
    path = tmp_path / "take.wav"
    write(path, noise(5.0))
    path.write_bytes(path.read_bytes()[:-2 * int(lost * SR)])
    (done,) = run_checks([str(path)], [Peak()]).files
    assert [p.kind for p in done.problems] == said


def test_zeros_after_the_samples_are_no_recording(tmp_path):
    """A recorder that takes its space beforehand, or fills up its last block."""
    path = tmp_path / "take.wav"
    write(path, noise(5.0))
    whole = path.read_bytes()
    for more, kinds in ((bytes(200_000), []), (bytes(200_000) + b"\1" + bytes(99), ["beyond"])):
        path.write_bytes(whole + more)
        (done,) = run_checks([str(path)], [Peak()]).files
        assert [p.kind for p in done.problems] == kinds
        assert done.verdict() == (LOOK if kinds else PASS)
    # Stop takes hold in there: it can be gigabytes
    asked = []
    for more in (b"", bytes(5 << 20)):
        path.write_bytes(whole + more)
        asked.append(0)

        def stop():
            asked[-1] += 1
        run_checks([str(path)], [Rate()], stop=stop)
    assert asked[1] >= asked[0] + 5


def test_only_missing_samples_make_a_file_short(tmp_path):
    """A tag after them that lost its end is none, whatever the size in front
    of the whole says."""
    path = tmp_path / "take.wav"
    write(path, noise(5.0))
    whole = path.read_bytes()
    for size, there in ((6000, 6000), (6000, 100)):
        path.write_bytes(whole + b"LIST" + struct.pack("<I", size) + b"INFO" + bytes(there - 4))
        patched(path, (4, len(whole) + size))
        (done,) = run_checks([str(path)], [Peak()]).files
        assert not done.problems


@pytest.mark.parametrize("sort", ["RF64", "W64", "AIFF", "WAVEX", "AU"])
def test_every_file_with_a_length_is_held_to_it(tmp_path, sort):
    path = tmp_path / "take"
    sf.write(str(path), noise(6.0, 2), SR, format=sort, subtype="PCM_24")
    assert not run_checks([str(path)], [Peak()]).files[0].problems
    whole = path.read_bytes()
    path.write_bytes(whole[:len(whole) // 2])
    with pytest.warns(UserWarning, match="cut short") if sort == "WAVEX" else no_warning():
        (done,) = run_checks([str(path)], [Peak()]).files
    assert [p.kind for p in done.problems] == ["short"]
    assert done.problems[0].value == pytest.approx(3.0, abs=0.02)
    assert done.problems[0].threshold == pytest.approx(6.0, abs=0.02)


def test_many_channels_come_in_shorter_parts(tmp_path, monkeypatch):
    path = write(tmp_path / "wide.wav", noise(2.0, 8))
    monkeypatch.setattr(checks, "PART_SAMPLES", 8 * SR // 2)
    take = Take(0, path, kudio.audio_info(path, peak=False))
    assert [p.seconds for p in read_parts(take)] == [0.5] * 4


def test_a_long_file_comes_out_as_it_does_whole(tmp_path, monkeypatch):
    y = noise(4.0, 2)
    y[SR - 500:SR + 700] = 0                      # across the first cut
    y[2 * SR + 100:2 * SR + 900] = 0              # at the edge of one, 0.1 s long
    y[int(3.5 * SR), 1] = 0.75
    path = write(tmp_path / "take.wav", y)
    whole = run_checks([path], [Peak(), Zeros()]).files[0]
    in_parts(monkeypatch)
    parts = run_checks([path], [Peak(), Zeros()]).files[0]
    assert parts == whole
    high, first, second = whole.findings
    assert (high.name, high.channel, high.value, high.threshold) == ("peak.high", 1, 0.75, 0.5)
    assert high.text == "Peaks at 0.75."
    assert (first.start, first.end) == ((SR - 500) / SR, (SR + 700) / SR)
    assert second.end - second.start == pytest.approx(0.1)


@pytest.mark.parametrize("ticked", [Rate, Named])
def test_a_file_is_listened_to_though_no_check_needs_the_samples(tmp_path, ticked):
    """One without any sound would pass by its header, or by its name, and so would one with
    half of it gone."""
    y = noise(3.0)
    broken = y.astype(np.float32)
    broken[100] = np.nan
    files = [write(tmp_path / "good.wav", y), write(tmp_path / "silent.wav", 0 * y),
             write(tmp_path / "stuck.wav", 0 * y + 0.25), str(tmp_path / "nan.wav"),
             str(tmp_path / "short.flac")]
    sf.write(files[3], broken, SR, subtype="FLOAT")
    flac_that_says(tmp_path / "short.flac", 6 * SR, 3.0)
    done = run_checks(files, [ticked()], stop=soon()).files
    assert [[p.kind for p in c.problems] for c in done] == [
        [], ["silent"], ["stuck"], ["not-finite"], ["short"]]
    assert [c.verdict() for c in done] == [PASS, UNUSABLE, UNUSABLE, UNUSABLE, LOOK]
    assert all(answered(c) for c in done)               # and by its own check as well


def test_one_bad_file_or_check_does_not_end_the_run(tmp_path):
    y = noise(0.5)
    broken = y.astype(np.float32)
    broken[100] = np.nan
    files = [write(tmp_path / "a.wav", y), str(tmp_path / "text.wav"),
             write(tmp_path / "none.wav", y[:0]), str(tmp_path / "nan.wav"),
             str(tmp_path / "gone.wav"), str(tmp_path / "nothing.wav"),
             write(tmp_path / "zeros.wav", 0 * y), write(tmp_path / "z.wav", y)]
    (tmp_path / "text.wav").write_text("not audio")
    (tmp_path / "nothing.wav").write_bytes(b"")
    sf.write(files[3], broken, SR, subtype="FLOAT")
    done = run_checks(files, [Peak(), Breaks(), Rate(), Named()]).files
    assert [c.take.path for c in done] == files
    assert [[p.kind for p in c.problems] for c in done] == [
        [], ["unreadable"], ["empty"], ["not-finite"], ["out-of-reach"], ["empty"], ["silent"], []]
    assert [c.verdict() for c in done] == [UNSURE] + [UNUSABLE] * 3 + [UNSURE] + [UNUSABLE] * 2 + [
        UNSURE]
    # the reason, and neither the folder nor the name of a class
    assert done[4].problems[0].text == (
        "Could not be read on this computer just now: No such file or directory.")
    said = done[1].problems[0].text             # by kudio, and it depends on ffmpeg
    assert said.startswith("Would not open: ") and "recognise" in said
    assert tmp_path.name not in said and "Error" not in said
    assert done[0].outcomes["breaks"].findings[0].text == "This check ended in an error."
    assert done[7].outcomes["peak"] == done[0].outcomes["peak"]
    # what does not need the samples, or the header, is still answered
    assert [answered(done[i]) for i in (1, 2, 4)] == [["named"], ["rate", "named"], ["named"]]
    # and what was ticked and not done says so
    assert {len(c.outcomes) for c in done} == {4}
    assert done[3].outcomes["peak"].findings[0].kind == "damaged"


@contextlib.contextmanager
def held(path):
    """*path* as another program has it that lets nobody else in."""
    if sys.platform != "win32":
        os.chmod(path, 0)
        yield
        os.chmod(path, 0o600)
        return
    # not _winapi.CreateFile: in Python 3.10 that takes no path with Chinese in it
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.restype = ctypes.c_void_p
    reading, sharing_nothing, open_existing = 0x80000000, 0, 3
    handle = ctypes.c_void_p(kernel32.CreateFileW(path, reading, sharing_nothing, None,
                                                  open_existing, 0, None))
    assert handle.value != ctypes.c_void_p(-1).value, ctypes.WinError(ctypes.get_last_error())
    yield
    kernel32.CloseHandle(handle)


def test_a_file_another_program_has_open_may_be_a_good_one(tmp_path):
    path = write(tmp_path / "take.wav", noise(0.5))
    with held(path):
        (done,) = run_checks([path], [Peak(), Rate(), Named()]).files
    assert [p.kind for p in done.problems] == ["out-of-reach"] and done.verdict() == UNSURE
    assert done.problems[0].text == (
        "Could not be read on this computer just now: Permission denied.")
    assert answered(done) == ["named"]
    assert run_checks([path], [Peak()]).files[0].verdict() == PASS


def test_a_drive_that_drops_off_says_nothing_of_its_files(tmp_path, monkeypatch):
    files = [write(tmp_path / f"{i}.wav", noise(0.5)) for i in range(3)]
    read = checks.read_parts

    def drops_off(take, *a):
        if take.index == 1:                         # gone in the middle of the second
            for path in files[1:]:
                os.unlink(path)
            raise sf.LibsndfileError(2)
        yield from read(take, *a)
    monkeypatch.setattr(checks, "read_parts", drops_off)
    done = run_checks(files, [Peak()]).files
    assert [c.verdict() for c in done] == [PASS, UNSURE, UNSURE]
    assert [p.kind for c in done for p in c.problems] == ["out-of-reach"] * 2


def test_a_file_that_failed_once_and_reads_now_is_not_a_broken_one(tmp_path, monkeypatch):
    path = write(tmp_path / "take.wav", noise(0.5))

    def fails(*a):
        raise sf.LibsndfileError(2)
        yield
    monkeypatch.setattr(checks, "read_parts", fails)
    (done,) = run_checks([path], [Peak()], stop=soon()).files
    assert [p.kind for p in done.problems] == ["out-of-reach"] and done.verdict() == UNSURE


def test_a_header_the_system_does_not_give_is_no_damage(tmp_path, monkeypatch):
    path = tmp_path / "take.wav"
    path.write_bytes(b"not audio")
    assert run_checks([str(path)], [Peak()]).files[0].verdict() == UNUSABLE

    def info(p):
        raise sf.LibsndfileError(2)
    monkeypatch.setattr(sf, "info", info)
    (done,) = run_checks([str(path)], [Peak()]).files
    assert [p.kind for p in done.problems] == ["out-of-reach"] and done.verdict() == UNSURE


@pytest.mark.parametrize("where", ["kudio", "the header"])
def test_a_file_that_was_away_for_a_moment(tmp_path, monkeypatch, where):
    """A network drive that connects again when it is asked, or a program that had
    the file open: the second look finds nothing wrong."""
    path = write(tmp_path / "take.wav", noise(0.5))
    module, name = (kudio, "audio_info") if where == "kudio" else (checks, "_off_by")
    there, tries = getattr(module, name), []

    def away(*a, **k):
        tries.append(1)
        if len(tries) > 1:
            return there(*a, **k)
        if where == "kudio":
            raise kudio.AudioIOError("Could not load audio file") from RuntimeError("no such file")
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(module, name, away)
    (done,) = run_checks([path], [Peak()], stop=soon()).files
    assert [p.kind for p in done.problems] == ["out-of-reach"] and done.verdict() == UNSURE


@pytest.mark.parametrize("name, check", [("take.wav", Peak), ("take.mp3", Longest)])
def test_a_file_the_system_stops_giving_is_not_a_damaged_one(tmp_path, monkeypatch, name, check):
    """Locked from its middle on, or kept on a server that has gone: libsndfile's
    number for it is 2, at the same place every time."""
    path, read = str(tmp_path / name), sf.SoundFile.read
    sf.write(path, noise(4.0), SR)

    def stops(self, *a, **k):
        if self.tell() >= 2 * SR:
            raise sf.LibsndfileError(2)
        return read(self, *a, **k)
    monkeypatch.setattr(sf.SoundFile, "read", stops)
    in_parts(monkeypatch)
    (done,) = run_checks([path], [check()], stop=soon()).files
    assert [p.kind for p in done.problems] == ["out-of-reach"] and done.verdict() == UNSURE


@pytest.mark.parametrize("again", ["system", "gone"])
def test_a_drive_that_fails_while_the_damage_is_looked_for(tmp_path, monkeypatch, again):
    files = [write(tmp_path / "a.wav", noise(0.5)), str(tmp_path / "hurt.flac"),
             write(tmp_path / "b.wav", noise(0.5))]
    sf.write(files[1], noise(8.0), SR)
    hurt = bytearray((tmp_path / "hurt.flac").read_bytes())
    hurt[len(hurt) // 2:len(hurt) // 2 + 64] = bytes(64)
    (tmp_path / "hurt.flac").write_bytes(hurt)

    def count(path, halt):
        if again == "gone":
            os.unlink(path)
        return SR, sf.LibsndfileError(2 if again == "system" else 158)
    monkeypatch.setattr(checks, "_count", count)
    done = run_checks(files, [Peak()]).files
    assert [c.verdict() for c in done] == [PASS, UNSURE, PASS]
    assert [p.kind for p in done[1].problems] == ["out-of-reach"]


def test_a_raw_file_does_not_end_the_run(tmp_path):
    """It has no header, and soundfile asks for its rate with a TypeError."""
    (tmp_path / "take.raw").write_bytes(noise(0.5).astype("<f4").tobytes())
    files = [write(tmp_path / "a.wav", noise(0.5)), str(tmp_path / "take.raw"),
             write(tmp_path / "b.wav", noise(0.5))]
    done = run_checks(files, [Peak(), Longest()]).files
    assert [c.verdict() for c in done] == [PASS, UNUSABLE, PASS]
    assert [p.kind for p in done[1].problems] == ["unreadable"]


class Reader:
    """What audioread hands out, with ffmpeg behind it."""

    samplerate, channels, duration = SR, 1, 3.0

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __iter__(self):
        yield (noise(3.0) * 32768).astype("<i2").tobytes()


@pytest.fixture
def ffmpeg(monkeypatch):
    """A stand-in for audioread, as kudio's own tests have one: *opens* is what
    opening a file gives, a reader or an error; None is a computer without it."""
    def install(opens):
        module = None
        if opens is not None:
            module = types.ModuleType("audioread")
            module.DecodeError = type("DecodeError", (Exception,), {})
            module.available_backends = lambda flush_cache=False: [type("FFmpegAudioFile", (), {})]

            def audio_open(path, backends=None):
                if opens is DecodingFails:
                    raise module.DecodeError
                return opens()
            module.audio_open = audio_open
        monkeypatch.setitem(sys.modules, "audioread", module)
    return install


class DecodingFails:
    pass


#: a CAF that says it holds Apple Lossless: libsndfile knows the one, not the other
ALAC = (b"caff" + struct.pack(">HH", 1, 0) + b"desc" + struct.pack(">q", 32)
        + struct.pack(">d4sIIIII", 44100.0, b"alac", 0, 0, 4096, 2, 16)
        + b"data" + struct.pack(">q", 4) + bytes(4))
MP4 = b"\0\0\0\x18ftypM4A " + bytes(200)
WEBM = b"\x1aE\xdf\xa3" + bytes(200)


UNREAD = [
    # what is lacking is the program, and the file may well be good
    ("talk.m4a", MP4, None, "out-of-reach", UNSURE),
    ("talk.wav", ALAC, None, "out-of-reach", UNSURE),
    ("talk.wav", MP4, None, "out-of-reach", UNSURE),
    ("talk.mp3", WEBM, None, "out-of-reach", UNSURE),
    # with the program there, it is the file
    ("talk.m4a", MP4, DecodingFails, "unreadable", UNUSABLE),
    ("talk.wav", MP4, DecodingFails, "unreadable", UNUSABLE),
    # and no program makes a recording of these
    ("notes.wav", b"not audio", None, "unreadable", UNUSABLE),
    ("notes.mp3", b"not audio, and longer than that", None, "unreadable", UNUSABLE),
    # nor would ffmpeg be asked for what soundfile reads
    *((f"notes.{end}", b"not audio " * 50, None, "unreadable", UNUSABLE)
      for end in ("w64", "caf", "au", "rf64", "aifc", "opus")),
    # read by ffmpeg alone, which gives what it can of a damaged file
    ("take.flac", MP4, Reader, "salvaged", LOOK),
    ("talk.m4a", MP4, Reader, None, PASS),
    ("talk.wav", ALAC, Reader, None, PASS)]


@pytest.mark.parametrize("name, holds, opens, kind, verdict", UNREAD,
                         ids=[f"{name}, {kind}" for name, _, _, kind, _ in UNREAD])
def test_what_soundfile_does_not_read(tmp_path, ffmpeg, name, holds, opens, kind, verdict):
    ffmpeg(opens)
    path = tmp_path / name
    path.write_bytes(holds)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        (done,) = run_checks([str(path)], [Peak(), Longest()]).files
        (alone,) = run_checks([str(path)], [Longest()]).files
    assert [p.kind for p in done.problems] == ([kind] if kind else [])
    assert done.verdict() == alone.verdict() == verdict
    if opens is Reader:
        assert alone.outcomes["longest"].values == {"seconds": 3.0}


def test_what_audioread_reads_by_itself_is_no_program(tmp_path, ffmpeg):
    """It is installed and ffmpeg is not: its own reader has WAV and AIFF only."""
    ffmpeg(DecodingFails)
    sys.modules["audioread"].available_backends = (
        lambda flush_cache=False: [type("RawAudioFile", (), {})])
    path = tmp_path / "talk.m4a"
    path.write_bytes(MP4)
    (done,) = run_checks([str(path)], [Peak()]).files
    assert [p.kind for p in done.problems] == ["out-of-reach"] and done.verdict() == UNSURE


@pytest.mark.parametrize("name, sort, said", [
    ("take.wav", "MP3", True), ("take.wav", "FLAC", True), ("take.mp3", "WAV", True),
    ("take.aif", "AIFF", False), ("take.WAV", "WAVEX", False), ("take.wav", "RF64", False),
    ("take", "WAV", False), ("take.ogg", "OGG", False), ("take.w64", "W64", False)])
def test_a_name_that_says_another_format(tmp_path, name, sort, said):
    path = str(tmp_path / name)
    sf.write(path, noise(1.0), SR, format=sort)
    (done,) = run_checks([path], [Rate()]).files
    assert [p.kind for p in done.problems] == ["misnamed"] * said
    assert done.verdict() == (LOOK if said else PASS)
    if said:
        assert done.problems[0].text == f"Its name ends in {name[4:]}, and it holds {sort}."


def test_a_recording_that_never_moves_holds_nothing(tmp_path):
    """Whatever it is stuck at: in A-law there is no zero."""
    stuck = np.full((SR, 2), 0.25)
    files = [write(tmp_path / "both.wav", stuck), write(tmp_path / "each.wav", stuck * [1, -2]),
             write(tmp_path / "zeros.wav", 0 * stuck),
             write(tmp_path / "one.wav", stuck + noise(1.0, 2) * [1, 0])]
    done = run_checks(files, [Rate(), Zeros()]).files
    assert [[(p.kind, p.channel) for p in c.problems] for c in done] == [
        [("stuck", None)], [("stuck", None)], [("silent", None)], []]
    assert [c.verdict() for c in done][:3] == [UNUSABLE] * 3
    assert [c.problems[0].text for c in done[:3]] == [
        "Nothing was recorded: the value never changes.",
        "Nothing was recorded: the value never changes.", "No sound at all: every sample is zero."]


def test_a_recording_that_moves_late_is_not_stuck(tmp_path, monkeypatch):
    in_parts(monkeypatch)
    y = np.full(4 * SR, 0.25)
    y[-1] = 0
    assert not run_checks([write(tmp_path / "late.wav", y)], [Zeros()]).files[0].problems
    # nor one that moves right at a cut, and in neither part
    y[2 * SR:] = 0.5
    assert not run_checks([write(tmp_path / "step.wav", y)], [Zeros()]).files[0].problems


def test_too_little_memory_says_nothing_about_the_file(tmp_path, monkeypatch):
    def full(*a, **k):
        try:
            raise MemoryError("Unable to allocate 11.0 GiB")
        except MemoryError as e:
            raise kudio.AudioIOError(f"Could not load audio file: {a[0]}") from e
    path = write(tmp_path / "a.wav", noise(0.5))
    monkeypatch.setattr(kudio, "file_blocks", full)
    (done,) = run_checks([path], [Peak(), Rate()]).files
    assert [p.kind for p in done.problems] == ["memory"] and done.verdict() == UNSURE
    assert done.problems[0].detail == "MemoryError: Unable to allocate 11.0 GiB"
    assert answered(done) == ["rate"] and list(done.outcomes) == ["peak", "rate"]


def test_damage_beside_a_cut_reads_the_same_either_way(tmp_path, monkeypatch):
    """The part before the cut has it in its margin and not among its own."""
    class Strict(Zeros):
        def measure(self, part):
            assert np.isfinite(part.mean(self.margin())[0]).all()
            return super().measure(part)
    y = noise(3.0).astype(np.float32)
    y[SR + 3] = np.nan
    sf.write(str(tmp_path / "take.wav"), y, SR, subtype="FLOAT")
    path = [str(tmp_path / "take.wav")]
    whole = run_checks(path, [Strict()]).files
    in_parts(monkeypatch)
    assert run_checks(path, [Strict()]).files == whole
    assert whole[0].problems[0].text == "Samples that are not numbers (NaN or infinite): 1."
    assert whole[0].outcomes["zeros"].findings[0].kind == "damaged"


def test_a_check_that_gives_no_outcome_has_not_passed_the_file(tmp_path):
    class Forgets(Rate):
        def conclude(self, take, measured):
            Outcome()

    class ForgetsLater(Louder):
        def finish(self, tick):
            pass
    files = [write(tmp_path / f"{i}.wav", noise(0.5)) for i in range(2)]
    done = run_checks(files, [Forgets(), ForgetsLater()]).files
    assert [[f.name for f in c.findings] for c in done] == [["rate.failed", "louder.failed"]] * 2


def test_a_hundred_findings_of_a_kind_are_kept_and_all_are_counted(tmp_path):
    class Many(Rate):
        kinds = {"a": Kind("A", LOOK, "{}"), "b": Kind("B", LOOK, "{}")}

        def conclude(self, take, measured):
            return Outcome(tuple(self.found("a" if i % 4 else "b", i, channel=i % 2)
                                 for i in range(200)))
    (done,) = run_checks([write(tmp_path / "a.wav", noise(0.5))], [Many()]).files
    outcome = done.outcomes["rate"]
    assert outcome.totals == {"a": 150, "b": 50}
    assert len(outcome.findings) == 150


def test_the_hundred_are_the_first_by_time(tmp_path):
    class Many(Rate):
        def conclude(self, take, measured):
            return Outcome(tuple(self.found("other", 0, channel=c, start=at)
                                 for c in range(60) for at in (1.0, 2.0)))
    (done,) = run_checks([write(tmp_path / "a.wav", noise(0.5))], [Many()]).files
    kept = done.outcomes["rate"].findings
    assert [(f.start, f.channel) for f in kept] == (
        [(1.0, c) for c in range(60)] + [(2.0, c) for c in range(40)])


@pytest.mark.parametrize("channels", [2, 120])
def test_a_channel_with_many_findings_does_not_hide_another(tmp_path, channels):
    """Not even one whose only finding comes after all of the others."""
    class Many(Rate):
        def conclude(self, take, measured):
            found = [self.found("other", 0, channel=0, start=0.1 * k) for k in range(150)]
            return Outcome(tuple(found + [self.found("other", 0, channel=c, start=20.0 + c)
                                          for c in range(1, channels)]))
    (done,) = run_checks([write(tmp_path / "a.wav", noise(0.5))], [Many()]).files
    outcome = done.outcomes["rate"]
    kept = [(f.start, f.channel) for f in outcome.findings]
    assert outcome.totals == {"other": 149 + channels}
    assert len(kept) == 100 and kept == sorted(kept)
    assert {c for _, c in kept} == set(range(min(channels, 100)))


def test_each_file_is_told_of_once_it_was_read(tmp_path):
    """And not only at the end, with what is known by then: the check that compares them has
    not said anything yet."""
    files = [write(tmp_path / "low.wav", noise(1.0) / 8), write(tmp_path / "high.wav", noise(1.0))]
    told = []
    done = run_checks(files, [Peak({"limit": 0.9}), Louder()],
                      progress=lambda stage, n, *at: told.append((stage, n)),
                      each=lambda c: told.append(c.verdict()))
    assert [t for t in told if isinstance(t, str)] == [PASS, PASS]
    assert told.index(PASS) < told.index(("", 1)) < told.index(("Louder", 0))
    assert [c.verdict() for c in done.files] == [PASS, LOOK]
    told.clear()
    run_checks(files, [Louder()], each=lambda c: told.append(c.verdict()))
    assert told == [NOT_CHECKED, NOT_CHECKED]


def test_files_are_compared_after_the_last_one(tmp_path):
    files = [write(tmp_path / f"{i}.wav", gain * noise(0.5)) for i, gain in enumerate((1, 1, 3, 3))]
    heard = []
    done = run_checks(files, [Louder(), Named()], progress=lambda *at: heard.append(at))
    assert [bool(c.findings) for c in done.files] == [False, False, True, False]
    assert heard[0] == ("", 0, 4, "0.wav") and heard[4] == ("Louder", 0, 4, "0")
    # what no file can carry
    assert [f.text for f in done.about["named"].findings] == ["b.wav is not here."]
    assert list(done.about) == ["named"] and not done.stopped


def test_a_long_file_says_how_much_of_it_was_read(tmp_path, monkeypatch):
    in_parts(monkeypatch, 1.0)
    files = [write(tmp_path / f"{i}.wav", noise(s)) for i, s in enumerate((0.5, 4, 0.5))]
    heard = []
    run_checks(files, [Peak()], progress=lambda *at: heard.append(at))
    assert [(done, name) for _, done, _, name in heard] == [
        (0, "0.wav"), (1, "1.wav"), (1.25, "1.wav"), (1.5, "1.wav"), (1.75, "1.wav"),
        (2, "2.wav")]
    assert {(stage, total) for stage, _, total, _ in heard} == {("", 3)}


def test_what_a_file_was_when_it_was_checked_is_kept(tmp_path):
    """Whoever saves the report later would give the time of a later version."""
    class Touches(Rate):
        def conclude(self, take, measured):
            with open(take.path, "ab") as f:
                f.write(bytes(100))
            os.utime(take.path, (1, 1))
            return Outcome()
    path = write(tmp_path / "take.wav", noise(0.5))
    was = os.stat(path)
    (tmp_path / "broken.wav").write_bytes(b"RIFF")
    broken, gone = str(tmp_path / "broken.wav"), str(tmp_path / "gone.wav")
    files = run_checks([path, broken, gone], [Touches()]).files
    assert files[2].problems[0].detail == "FileNotFoundError: No such file or directory"
    takes = [c.take for c in files]
    assert (takes[0].modified, takes[0].size) == (was.st_mtime, was.st_size)
    assert os.stat(path).st_mtime == 1
    assert (takes[1].modified, takes[1].size) == (os.stat(broken).st_mtime, 4)
    assert (takes[2].modified, takes[2].size) == (None, None)


def test_a_check_has_one_run(tmp_path):
    """It holds on to the files of the last one, and would hold these against them."""
    path = write(tmp_path / "take.wav", noise(0.5))
    peak = Peak()
    assert run_checks([path], [peak]).files[0].verdict() == PASS
    for again in ([peak], [Rate(), peak]):
        with pytest.raises(ValueError, match="Peak has had its run"):
            run_checks([path], again)
    twice = Peak()
    with pytest.raises(ValueError, match="Peak has had its run"):
        run_checks([path], [twice, twice])


def test_a_saved_check_has_no_path_in_it(tmp_path):
    class Listed(Peak):
        params = (*Peak.params, Param("sums", "SHA256 list", "file"))
    listed = Listed({"limit": 0.25, "sums": str(tmp_path / "list.sha256")})
    saved = json.loads(json.dumps(listed.saved()))
    assert saved == {"code": "peak", "version": 1, "settings": {"limit": 0.25}}
    assert Listed(saved["settings"]).settings == {"limit": 0.25, "sums": ""}


def test_stop_keeps_what_was_done(tmp_path):
    files = [write(tmp_path / f"{i}.wav", noise(0.5)) for i in range(4)]
    heard = []
    done = run_checks(files, [Peak(), Louder()], progress=lambda *at: heard.append(at),
                      stop=lambda: len(heard) == 3)
    assert done.stopped and len(done.files) == 2
    assert [c.outcomes["peak"].findings for c in done.files] == [(), ()]
    # not a pass: the files were never compared
    assert [c.outcomes["louder"].findings[0].kind for c in done.files] == ["stopped"] * 2
    assert done.undone == ["Louder"] and [c.verdict() for c in done.files] == [UNSURE] * 2


class Counted(Rate):
    """Has something to say of all the files together, and leaves none of them for later."""

    code, title = "counted", "Counted"
    kinds = {"few": Kind("Few", NOTE, "{} files.")}

    def conclude(self, take, measured):
        return Outcome()

    def finish(self, tick):
        tick(0, 1, "")
        return {None: Outcome((self.found("few", len(self.files)),))}


@pytest.mark.parametrize("at, left", [
    (1, ["Counted", "Louder", "Last"]),         # while the files are read
    (2, ["Counted", "Louder", "Last"]),         # in the last step of the first
    (3, ["Louder", "Last"]), (5, ["Last"]), (6, [])])
def test_the_last_step_of_a_check_that_no_file_waits_for_is_missed_too(tmp_path, at, left):
    """All of the files have passed it, and what it has to say of them together is not said."""
    class Last(Counted):
        code, title = "last", "Last"
    files, heard = [write(tmp_path / f"{i}.wav", noise(0.5)) for i in range(2)], []
    done = run_checks(files, [Peak(), Counted(), Louder(), Last()], stop=lambda: len(heard) == at,
                      progress=lambda *step: heard.append(step))
    assert done.stopped is bool(left) and done.undone == left
    assert ("counted" in done.about) is ("Counted" not in left)


def test_a_check_that_could_not_run_is_not_called_unfinished(tmp_path):
    """Why it did not is said by itself."""
    files, heard = [write(tmp_path / "a.wav", noise(0.5))], []
    done = run_checks(files, [Louder(), Counted()], stop=lambda: bool(heard),
                      progress=lambda *step: heard.append(step))
    assert done.stopped and done.undone == ["Counted"]
    assert done.about["louder"].findings[0].kind == "missing"


def test_after_a_stop_a_file_says_what_was_not_done_and_what_was(tmp_path, chinese):
    """All of the others are done, and "stopped" alone would read as if none of it was."""
    files = [write(tmp_path / f"{i}.wav", noise(0.5)) for i in range(2)]

    class Second(Louder):
        code, title = "second", "Second"

    class Noted(Rate):
        code = "noted"
        kinds = {"note": Kind("Noted", NOTE, "Noted.")}

        def conclude(self, take, measured):
            return Outcome((self.found("note"),))

    class Alone(Rate):
        """With nothing to hold the file against, so it is not done."""
        code = "alone"

        def conclude(self, take, measured):
            return Outcome(done=False)

    class Broken(Rate):
        code = "broken"

        def conclude(self, take, measured):
            raise RuntimeError("no good")

    def said(*made):
        heard = []
        done = run_checks(files, [c() for c in made], progress=lambda *at: heard.append(at),
                          stop=lambda: len(heard) == 2)
        assert done.stopped and len(done.files) == 1 and "Louder" in done.undone
        return {f.text for f in done.files[0].findings if f.kind == "stopped"}
    class Third(Second):
        code, title = "third", "Third"
    louder, both = " before this was done: Louder.", " before these were done: Louder and Second."
    three = " before these were done: Louder, Second and Third."
    assert said(Peak, Louder, Second, Third) == {f"Nothing found, but stopped{three}"}
    assert said(Louder) == said(Broken, Louder) == said(Alone, Louder) == {f"Stopped{louder}"}
    # what was found goes first: the end of a line that is too long is not on show
    assert said(Peak, Louder) == said(Alone, Peak, Louder) == {f"Nothing found, but stopped{louder}"}
    assert said(Noted, Louder) == {f"Something found, but stopped{louder}"}
    assert said(Louder, Second) == {f"Stopped{both}"}
    assert said(Peak, Louder, Second) == {f"Nothing found, but stopped{both}"}
    assert said(Noted, Louder, Second) == {f"Something found, but stopped{both}"}
    for start, shown in zip(checks.SO_FAR, ("還沒做", "有找到東西，但還沒做", "沒有找到東西，但還沒做")):
        assert chinese(start + louder) == f"{shown}「Louder」就停了。"
        assert chinese(start + both) == f"{shown}「Louder」和「Second」就停了。"
        assert chinese(start + three) == f"{shown}「Louder」、「Second」和「Third」就停了。"
    assert chinese("Stopped before this was done: Repeated passages.") == "還沒做「重複的片段」就停了。"


def test_stop_takes_hold_inside_a_check(tmp_path):
    path = write(tmp_path / "wide.wav", noise(0.5, 8))
    seen = []

    class Slow(Peak):
        def measure(self, part):
            for i, _, _ in part.channels():
                seen.append(i)

    class SlowAtTheEnd(Rate):
        def conclude(self, take, measured):
            for _ in range(1000):
                self.halt()
                seen.append(take.index)
            return Outcome()
    for check in Slow(), SlowAtTheEnd():
        seen.clear()
        done = run_checks([path], [check], stop=lambda: len(seen) >= 3)
        assert done.stopped and not done.files and len(seen) == 3


def test_a_check_that_cannot_begin_does_not_end_the_run(tmp_path):
    path = write(tmp_path / "take.wav", noise(0.5))

    class Late(Rate):
        code = "late"

        def begin(self, files, halt):
            super().begin(files, halt)
            self.halt()
            raise OSError(13, "Permission denied")

    class Never(Rate):
        code = "never"

        def missing(self, files):
            raise RuntimeError("no good")
    done = run_checks([path], [Late(), Never(), Peak()])
    assert {code: o.findings[0].text for code, o in done.about.items()} == {
        "late": "This check ended in an error.", "never": "This check ended in an error."}
    # nor does it pass a file that another check has nothing against
    assert done.files[0].outcomes["late"] == done.about["late"]
    assert [f.name for f in done.files[0].findings] == ["late.failed", "never.failed"]
    assert done.files[0].verdict() == UNSURE
    # and Stop while it gets ready is a stop
    done = run_checks([path], [Late(), Peak()], stop=lambda: True)
    assert done.stopped and not done.files and not done.about


def test_a_check_says_what_it_is_missing(tmp_path):
    path = write(tmp_path / "take.wav", noise(0.5))

    class Listed(Rate):
        code = "listed"
        needs = ("sums",)
        params = (Param("sums", "SHA256 list", "file"),)
    assert Listed({"sums": "list.txt"}).missing(1) == ""
    assert Louder().missing(2) == ""
    done = run_checks([path], [Listed(), Louder()])
    assert {code: o.findings[0].text for code, o in done.about.items()} == {
        "listed": "Choose the SHA256 list first.", "louder": "Needs at least two files."}
    # one file alone cannot be held against another, and that is no doubt about it
    assert list(done.files[0].outcomes) == ["listed"] and done.files[0].verdict() == UNSURE
    assert run_checks([path], [Louder()]).files[0].verdict() == NOT_CHECKED
    (done,) = run_checks([path], [Listed(), Peak()]).files
    assert done.verdict() == UNSURE
    assert [f.text for f in done.findings] == ["Choose the SHA256 list first."]
    # nor about a file whose owner was told before
    done = run_checks([path], [Listed(), Peak()], told=["listed", "peak"])
    assert done.files[0].verdict() == PASS and list(done.about) == ["listed"]


def test_a_check_can_leave_a_file_out(tmp_path):
    """The first of a folder has none before it, and has not passed for that."""
    class First(Rate):
        code = "first"

        def conclude(self, take, measured):
            return super().conclude(take, measured) if take.index else Outcome(done=False)
    files = [write(tmp_path / f"{i}.wav", noise(0.5)) for i in range(2)]
    done = run_checks(files, [First()]).files
    assert [c.verdict() for c in done] == [NOT_CHECKED, PASS]
    beside = run_checks(files, [First(), Rate()]).files[0]
    assert beside.verdict() == PASS and not beside.outcomes["first"].done


def test_a_setting_that_no_check_has_is_refused(tmp_path):
    """Left out, it would pass the files it was meant to stop."""
    with pytest.raises(ValueError, match="Peak has no setting called ceiling, floor"):
        Peak({"floor": 1, "limit": 0.1, "ceiling": 2})
    with pytest.raises(ValueError, match="limit has to be a number"):
        Peak(json.loads('{"limit": NaN}'))
    assert Peak({"limit": None}).settings == {"limit": 0.5}


def test_the_user_decides_what_makes_a_file_unusable(tmp_path):
    peak = Peak({"limit": 0.01})
    (done,) = run_checks([write(tmp_path / "take.wav", noise(0.5))], [peak]).files
    assert done.verdict() == LOOK
    assert done.verdict({"peak.high": UNUSABLE}) == UNUSABLE
    assert done.verdict({"peak.high": NOTE}) == PASS
    # a check with no answer stays one, whatever is chosen for it
    (done,) = run_checks([done.take.path], [Breaks()]).files
    assert done.verdict({"breaks.failed": PASS}) == UNSURE


def test_what_decides_about_a_file_comes_first(tmp_path):
    """The page has room for one sentence, and it has to be the reason for the verdict."""
    class Several(Rate):
        kinds = {"seen": Kind("Seen", NOTE, "Seen."), "late": Kind("Late", LOOK, "Late."),
                 "early": Kind("Early", LOOK, "Early."), "bad": Kind("Bad", UNUSABLE, "Bad.")}

        def conclude(self, take, measured):
            return Outcome((self.found("seen"), self.found("late", start=3),
                            self.found("early", start=1), self.found("bad", start=4)))
    (done,) = run_checks([write(tmp_path / "a.wav", noise(0.5))], [Several(), Breaks()]).files
    for chosen, order, verdict in (
            (None, ["bad", "early", "late", "failed", "seen"], UNUSABLE),
            ({"rate.bad": NOTE, "rate.seen": UNUSABLE, "rate.late": PASS, "breaks.failed": PASS},
             ["seen", "early", "failed", "bad", "late"], UNUSABLE),
            ({"rate.bad": LOOK}, ["early", "late", "bad", "failed", "seen"], LOOK),
            ({f"rate.{k}": PASS for k in Several.kinds}, ["failed", "seen", "early", "late", "bad"],
             UNSURE)):
        assert [f.kind for f in done.ranked(chosen)] == order
        assert done.verdict(chosen) == verdict == done.ranked(chosen)[0].counts(chosen)


def test_what_is_wrong_with_a_file_comes_before_the_checks_it_kept_from_running(tmp_path):
    y = noise(1.0)
    y[5] = np.nan
    sf.write(str(tmp_path / "a.wav"), y, SR, subtype="FLOAT")
    (done,) = run_checks([str(tmp_path / "a.wav")], [Peak(), Zeros()]).files
    assert [f.kind for f in done.ranked()] == ["not-finite", "damaged", "damaged"]


def test_a_check_describes_itself_to_the_page():
    told = json.loads(json.dumps(Louder.describe()))
    assert told["needs"] == {"two files": "Needs at least two files."}
    assert told["kinds"] == {"louder": {"label": "Louder", "verdict": "look"}}
    assert json.loads(json.dumps(Peak.describe()))["params"][0]["name"] == "limit"


def test_what_every_check_can_say_is_translated():
    said = {*checks.VERDICTS.values(), checks.EACH, checks.BETWEEN,
            checks.LISTED, *checks.NEEDS.values(), *checks.NO_ANSWER.values(),
            checks.NOT_CLEAR, checks.DAMAGED,
            *(so_far + cut for so_far in checks.SO_FAR for cut in checks.CUT_OFF)}
    for kind in checks.FILE_KINDS.values():
        said |= {kind.label, kind.says}
    assert sorted(said - set(zh_TW.MESSAGES)) == []
    for text in said:
        fields = [f for _, f, _, _ in string.Formatter().parse(text) if f is not None]
        assert zh_TW.MESSAGES[text].count("{}") == len(fields), text


@pytest.fixture
def chinese():
    i18n.load("zh_TW")
    yield i18n.tr
    i18n.load("en")


#: a time in seconds, and how it is written
TIMES = [(0, "0:00"), (12, "0:12"), (3.7, "0:03.7"), (12.04, "0:12"), (0.25, "0:00.3"),
         (59.94, "0:59.9"), (59.96, "1:00"), (63.2, "1:03.2"), (1800.0, "30:00"),
         (3599.97, "1:00:00"), (3725, "1:02:05"), (3725.4, "1:02:05.4"), (360000, "100:00:00")]


def test_a_time_in_a_sentence_reads_like_the_one_on_a_button():
    assert [stamp(seconds) for seconds, _ in TIMES] == [text for _, text in TIMES]


def test_a_button_reads_like_the_time_in_a_sentence():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    module = Path(checks.__file__).parents[1] / "web" / "static" / "js" / "format.js"
    done = subprocess.run(
        [node, "--input-type=module"], capture_output=True, text=True, encoding="utf-8",
        input=f"import {{ stamp }} from {json.dumps(module.as_uri())};\n"
              f"console.log(JSON.stringify({json.dumps([s for s, _ in TIMES])}.map(stamp)));\n")
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == [text for _, text in TIMES]


def test_half_of_an_hour_is_said_in_minutes(tmp_path, chinese):
    """Beside it is a button that says 30:00."""
    path = tmp_path / "half.flac"
    flac_that_says(path, 3600 * SR, 90.0)
    (done,) = run_checks([str(path)], [Peak()]).files
    assert done.problems[0].text == "Ends at 1:30, although it is marked as 1:00:00 long."
    assert (done.problems[0].start, done.problems[0].threshold) == (90, 3600)
    assert chinese(done.problems[0].text) == "只到 1:30，檔案自己記的長度是 1:00:00。"


@pytest.mark.parametrize("bad, channel, start", [
    ([(2.6, 1), (3.1, 0)], None, 2.6), ([(3.1, 0), (3.1, 1)], None, 3.1), ([(0, 1)], 1, 0.0),
    ([(0.5, 1), (3.1, 1)], 1, 0.5)])
def test_the_first_damaged_sample_has_a_place(tmp_path, monkeypatch, bad, channel, start):
    """And its channel, when all of those that are counted are in it."""
    y = noise(4, 2).astype(np.float32)
    for at, i in bad:
        y[round(at * SR), i] = np.nan
    both, one = str(tmp_path / "both.wav"), str(tmp_path / "one.wav")
    sf.write(both, y, SR, subtype="FLOAT")
    sf.write(one, y[:, bad[0][1]], SR, subtype="FLOAT")
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        for path, where in ((both, channel), (one, None)):
            (done,) = run_checks([path], [Peak(), Zeros()]).files
            (found,) = done.problems
            assert (found.kind, found.channel, found.start) == ("not-finite", where, start)
            assert path == one or found.text.endswith(f": {len(bad)}.")


class Fails(Check):
    code = "fails"
    title = "Fails"
    error = RuntimeError("fails(): the array would need 11.0 GiB")

    def measure(self, part):
        raise self.error


def test_an_error_in_a_check_is_for_the_log(tmp_path, caplog):
    """Nobody at the page knows what the name of a function means."""
    path = write(tmp_path / "take.wav", noise(0.5))
    (done,) = run_checks([path], [Fails()]).files
    (found,) = done.findings
    assert (found.name, found.verdict) == ("fails.failed", UNSURE)
    assert "GiB" not in found.text and "()" not in found.text
    (record,) = caplog.records
    assert "take.wav" in record.getMessage() and record.exc_info[1] is Fails.error
    # whoever is asked about it can see what it was
    assert found.detail == f"RuntimeError: {Fails.error}"


@pytest.mark.parametrize("said, left", [
    (r"no such file: C:\Users\me\my takes\a b.wav", "no such file: a b.wav"),
    (r"Error opening 'D:\\rec\\day 1\\a.wav': no", "Error opening 'a.wav': no"),
    (r"\\nas\rec\a.wav and c:/rec/b.wav differ", "a.wav and b.wav differ"),
    ("/home/me/rec/a.wav: 3 of 4 blocks/chunks/markers", "a.wav: 3 of 4 blocks/chunks/markers"),
    ("", "")])
def test_the_details_of_an_error_have_no_folder_in_them(tmp_path, monkeypatch, said, left):
    monkeypatch.setattr(Fails, "error", ValueError(said))
    path = write(tmp_path / "take.wav", noise(0.5))
    (found,) = run_checks([path], [Fails()]).files[0].findings
    assert found.detail == f"ValueError: {left}".rstrip(": ")


def test_a_check_that_runs_out_of_memory_says_so(tmp_path, monkeypatch):
    path = write(tmp_path / "take.wav", noise(0.5))
    for error in (MemoryError("Unable to allocate 11.0 GiB"), kudio.AudioIOError("no")):
        monkeypatch.setattr(Fails, "error", error)
        (found,) = run_checks([path], [Fails()]).files[0].findings
        assert found.name == "fails.failed"
        assert ("not enough memory" in found.text) == isinstance(error, MemoryError)
        assert "allocate" not in found.text


@pytest.mark.parametrize("name", ["wav", "flac", "aiff", "ogg", "mp3", "w64", "caf", "au"])
def test_why_a_file_does_not_open_is_said_in_words(tmp_path, caplog, chinese, name):
    """libsndfile has a hundred and more reasons, about chunks and markers."""
    caplog.set_level("INFO", checks.log.name)
    whole = tmp_path / f"take.{name}"
    sf.write(str(whole), noise(1.0), SR)
    whole = whole.read_bytes()
    reasons = set()
    for i, holds in enumerate([*(whole[:n] for n in (4, 20, 36, 44, 60)), whole[:12] + b"U" * 400]):
        path = tmp_path / f"{i}.{name}"
        path.write_bytes(holds)
        caplog.clear()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            (done,) = run_checks([str(path)], [Rate()]).files
        for found in done.problems:
            if found.kind == "unreadable":
                reasons.add(found.text)
                (record,) = caplog.records
                assert path.name in record.getMessage()
                assert found.detail and tmp_path.name not in found.detail
                if (name, i) == ("wav", 2):
                    assert "chunk marker" in record.getMessage()
                    assert found.detail == (
                        "LibsndfileError: Error in WAV file. No 'data' chunk marker.")
    assert reasons
    for text in reasons:
        shown = chinese(text).replace(f".{name}", "")
        assert not re.search(r"[A-Za-z]{4}", shown), shown


@pytest.mark.parametrize("given, reason", [
    # "Would not open: " comes before it, and that is a colon already
    ("it is not a valid .wav file: Format not recognised.",
     "it is not a valid .wav file (format not recognised)"),
    ("it is not a valid .mp3 file: soundfile found no MP3 frame in it",
     "it is not a valid .mp3 file (soundfile found no MP3 frame in it)"),
    *((kept, kept) for kept in (
        *(f"soundfile does not {what}{then}" for what in (
            "recognise the format", "support the encoding") for then in (
            ", and it could not be decoded either: the file is damaged, cut short or holds no "
            "audio",
            ". Such a file is decoded with audioread and ffmpeg, and audioread is not installed. "
            "Install it with: pip install \"kudio[compressed]\"",
            ". Such a file is decoded with ffmpeg, and audioread found none: install ffmpeg and "
            "put it on the PATH")),
        "no samples came out of it", "no such file", "No such file or directory",
        "Permission denied"))])
def test_a_reason_that_helps_is_kept_and_is_there_in_chinese(chinese, given, reason):
    assert checks._reason(ValueError(given), "") == reason
    # and in a sentence as well, with one full stop
    for kind in ("unreadable", "out-of-reach"):
        said = checks.FILE_KINDS[kind].says.format(reason)
        shown = chinese(said)
        assert re.search(r"[^.]\.$", said) and re.search(r"[^.。]。$", shown), shown
        shown = shown.replace('pip install "kudio[compressed]"', "")
        assert not re.search(r"[A-Za-z]{2,}[ ,]+[A-Za-z]{2,}", shown), shown


def test_a_text_that_is_called_wav_is_said_to_be_none(tmp_path):
    (tmp_path / "take.wav").write_bytes(b"hello" * 100)
    (found,) = run_checks([str(tmp_path / "take.wav")], [Rate()]).files[0].problems
    assert found.text == "Would not open: it is not a valid .wav file (format not recognised)."


def test_a_reason_nobody_can_use_is_left_out(tmp_path, monkeypatch):
    path = write(tmp_path / "take.wav", noise(0.5))

    def info(*a, **k):
        raise OSError(22, "Invalid argument")
    monkeypatch.setattr(kudio, "audio_info", info)
    (done,) = run_checks([path], [Peak()]).files
    assert (done.problems[0].kind, done.verdict()) == ("out-of-reach", UNSURE)
    assert "Invalid argument" not in done.problems[0].text
    # at the second look the file is there, so what counts is the first
    assert done.problems[0].detail == "OSError: Invalid argument"


def test_no_sentence_speaks_of_a_header():
    said = [k.says for k in checks.FILE_KINDS.values()] + [
        k.label for k in checks.FILE_KINDS.values()] + list(checks.NO_ANSWER.values())
    assert [s for s in said if "header" in s or "檔頭" in zh_TW.MESSAGES[s]] == []


def test_a_choice_that_is_none_is_told_in_chinese_too(chinese):
    from kudiostudio.tools.recordings import Speech
    with pytest.raises(ValueError) as e:
        Speech({"detector": "ear"})
    shown = chinese(str(e.value))
    assert "kudio, silero" in shown and zh_TW.MESSAGES["Judged by"] in shown
    assert "has to be" not in shown
