# -*- coding: utf-8 -*-
"""The checks on a folder of recordings.

The columns of the table are held against `plain_survey.run_survey`, which reads a
file whole, and a long file read in parts against the same file read whole.
"""
import dataclasses
import json
import math
import os
import string
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

import kudio
from kudiostudio import i18n
from kudiostudio.locales import zh_TW
from kudiostudio.tools import checks, recordings, survey
from kudiostudio.tools.checks import (
    LOOK, NOT_CHECKED, NOTE, PASS, UNSURE, UNUSABLE, Checked, Outcome, run_checks)
from kudiostudio.tools.recordings import (
    CHECKS, Changed, Dropouts, Format, Join, Level, Repeats, Speech, Tones, Unlike, in_order)
from plain_survey import run_survey

SR = 8000


def noise(seconds, channels=1, level=0.05, seed=0):
    y = level * np.random.default_rng(seed).standard_normal((round(seconds * SR), channels))
    return y[:, 0] if channels == 1 else y


def sine(seconds, hz, level=0.5):
    return level * np.sin(2 * np.pi * hz * np.arange(round(seconds * SR)) / SR)


def write(path, y, subtype="PCM_16", sr=SR):
    sf.write(str(path), y, sr, subtype=subtype)
    return str(path)


def in_parts(monkeypatch, seconds=1.0):
    monkeypatch.setattr(checks, "WHOLE_FRAMES", int(seconds * SR))
    monkeypatch.setattr(checks, "PART_SECONDS", seconds)


def look(paths, *made):
    """The findings of each file and its figures."""
    files = run_checks([paths] if isinstance(paths, str) else paths, made).files
    out = []
    for c in files:
        values = {}
        for o in c.outcomes.values():
            values.update(o.values)
        out.append((c.findings, values))
    return out[0] if isinstance(paths, str) else out


def verdict(findings):
    return Checked(None, outcomes={"": Outcome(tuple(findings))}).verdict()


def kinds(findings):
    return [(f.kind, f.channel) for f in findings]


def same(a, b):
    if isinstance(a, np.ndarray):
        return np.array_equal(a, b)
    return a == b or (isinstance(a, float) and math.isnan(a) and math.isnan(b))


@pytest.fixture
def folder(tmp_path):
    """A take of each sort `AudioReport.problems` tells apart, and one recording
    in three files with a loss before the last."""
    hiss = noise(3)
    write(tmp_path / "bits.wav", np.round(hiss * 256) / 256)
    write(tmp_path / "ceiling.wav", sine(3, 70, 0.98))
    write(tmp_path / "clipped.wav", np.clip(sine(3, 440, 1.6), -1, 1))
    write(tmp_path / "hum.wav", sum(sine(3, 50 * k, 0.05) for k in range(1, 8)) + hiss / 50)
    write(tmp_path / "offset.wav", hiss + 0.1)
    write(tmp_path / "over.wav", sine(3, 100, 1.4), "FLOAT")
    write(tmp_path / "pauses.wav", hiss * (np.arange(len(hiss)) < SR))
    write(tmp_path / "quiet.wav", hiss / 50, "PCM_24")
    write(tmp_path / "short.wav", hiss[:40])
    write(tmp_path / "stereo.wav", np.stack([np.clip(sine(3, 440, 2), -1, 1), hiss], 1))
    write(tmp_path / "upsampled.wav", kudio.resample(hiss.astype("f4"), SR // 2, SR), "PCM_24")
    whole = np.convolve(noise(9.1, level=0.5), np.ones(8) / 8, "same")
    for i, (a, b) in enumerate(((0, 3), (3, 6), (6.1, 9.1))):
        write(tmp_path / f"z{i}.wav", whole[int(a * SR):int(b * SR)], "PCM_24")
    return sorted(str(p) for p in tmp_path.iterdir())


@pytest.mark.parametrize("clip_run", [3, 1])
def test_every_column_is_what_the_survey_has(folder, clip_run):
    old = run_survey(folder, clip_run=clip_run, voice=True, seams=True)
    new = look(folder, Level({"clip_run": str(clip_run)}), Tones(), Speech(), Join())
    for row, (_, values) in zip(old, new):
        del values["flat_tops"], values["lufs"]     # which it does not look for
        for f in dataclasses.fields(row):
            if f.name in values:
                assert same(getattr(row, f.name), values[f.name]), (row.name, f.name)
        missing = {f.name for f in dataclasses.fields(row)} - set(values)
        assert missing - {"join_ratio", "repeats"} == {
            "path", "folder", "sr", "seconds", "modified", "error", "flat_tops", "noise_dbfs",
            "snr_db", "lufs",
            "spectrum_off"}
    # the first of the folder is joined to nothing, and its columns stay blank
    assert "join_ratio" not in new[0][1] and "join_ratio" in new[1][1]


#: what `Level` says that `AudioReport` knows nothing of
OF_ITS_OWN = {"flat", "flat-quiet", "flat-coarse", "same", "same-inverted", "same-quiet",
              "same-short", "same-unread"}


def test_each_problem_of_a_report_is_one_finding(folder):
    """By the same limits: a kind of finding for every line of
    `AudioReport.problems`, on files of one channel."""
    seen = set()
    for path, (findings, values) in zip(folder, look(folder, Level())):
        if "stereo" not in path:
            told = {f.kind for f in findings} - {"short"} - OF_ITS_OWN      # kudio does not say
            assert len(told) == len(values["problems"]), path
            seen |= {f.kind for f in findings}
    # and what it has no line for, or not of these
    assert seen - OF_ITS_OWN == set(Level.kinds) - OF_ITS_OWN - {
        "mirror", "sparse", "opposed", "lossy"}


def test_a_high_band_that_was_made_up_is_told_from_one_that_is_missing(tmp_path):
    y = noise(3)
    path = write(tmp_path / "drawn.wav", np.interp(np.arange(2 * len(y) - 1) / 2,
                                                   np.arange(len(y)), y), "PCM_24", 2 * SR)
    findings, _ = look(path, Level())
    assert "mirror" in [f.kind for f in findings] and "band" not in [f.kind for f in findings]
    assert findings[0].text.startswith("Above 4000 Hz there is only a mirror image")


def test_a_few_samples_are_too_few(tmp_path):
    for n, said in ((40, UNSURE), (2047, UNSURE), (2048, PASS)):
        findings, _ = look(write(tmp_path / f"{n}.wav", noise(1)[:n]), Level())
        assert verdict(findings) == said, n
    assert findings and "short" not in [f.kind for f in findings]


def test_hardly_any_clipping_is_not_none_at_all(tmp_path):
    y = noise(10)
    y[500:503] = 1.0
    (first, *_), _ = look(write(tmp_path / "take.wav", y), Level())
    assert first.text == "Samples flattened at full scale: 3, <0.01% of all."


def test_the_first_clipped_run_is_found_among_peaks_that_are_not(monkeypatch):
    """A float file can be full of peaks over full scale that are no clipping.
    Every one of them is counted twice at the most."""
    y = np.zeros(40000, np.float32)
    y[::20] = 1.2                                   # alone, so no flat top
    y[31005:31015] = y[35005:35015] = 1.0
    counted = []
    whole = kudio.audio_report

    def counts(x, *a, **k):
        counted.append(len(x))
        return whole(x, *a, **k)
    monkeypatch.setattr(kudio, "audio_report", counts)
    assert recordings._clipping(y, SR, 3) == (20, 31005)
    assert sum(counted[1:]) <= 1.1 * counted[0]
    assert recordings._clipping(y[31005:], SR, 3) == (20, 0)
    assert recordings._clipping(y[:31000], SR, 3) == (0, None)


def test_a_long_file_measures_as_it_does_whole(tmp_path, monkeypatch):
    y = noise(8, 2, seed=3)
    y[:, 0] += sine(8, 1000, 0.05)
    y[SR - 2:SR + 2, 1] = 1.0                       # two and two, across a cut
    y[2 * SR - 4:2 * SR, 1] = -1.0                  # up to one
    y[3 * SR - 1:3 * SR + 1, 1] = 1.0               # two are no clipping
    y[int(4.5 * SR):int(5.8 * SR), 1] = 1.0         # over a cut and longer than the margin
    path = write(tmp_path / "take.wav", y)
    whole, figures = look(path, Level(), Dropouts(), Tones(), Speech())
    in_parts(monkeypatch)
    parts, close = look(path, Level(), Dropouts(), Tones(), Speech())
    assert sorted(kinds(parts)) == sorted(kinds(whole))
    clipped = [f for f in whole if f.kind == "clipped"]
    assert kinds(clipped) == [("clipped", 1)]
    assert clipped[0].value == 4 + 4 + round(1.3 * SR) and clipped[0].start == (SR - 2) / SR
    assert [f for f in parts if f.kind in ("clipped", "stuck")] == [
        f for f in whole if f.kind in ("clipped", "stuck")]
    for name in ("peak_dbfs", "clipped", "full_scale", "grid_bits", "clipped_by_channel",
                 "peak_dbfs_by_channel", "band_limited", "lines"):
        assert close[name] == figures[name], name
    assert close["rms_dbfs"] == pytest.approx(figures["rms_dbfs"], abs=0.01)
    assert close["rms_dbfs_by_channel"] == pytest.approx(figures["rms_dbfs_by_channel"])
    assert close["strongest_hz"] == pytest.approx(1000, abs=0.5)
    # the bins of the tone; the noise around it is averaged over fewer segments
    tone = slice(1000 * survey.SPECTRUM_SIZE // SR - 2, 1000 * survey.SPECTRUM_SIZE // SR + 3)
    assert close["spectrum"][tone].sum() == pytest.approx(figures["spectrum"][tone].sum(), rel=0.1)


LONG = {
    # the loud second is a tenth of it, and the rest is 55 dB under
    "mostly silence": lambda y: y * np.where(np.arange(len(y)) < SR, 1, 1 / 600),
    "with an offset": lambda y: y * np.where(np.arange(len(y)) < SR, 1, 1 / 600) + 0.05,
    "one knock": lambda y: y / 100 + np.where(np.arange(len(y)) // 80 == 300, y * 9, 0),
    "steady": lambda y: y,
    "two levels": lambda y: y * np.where(np.arange(len(y)) < 5 * SR, 1, 1 / 10),
    "zeros between": lambda y: y * (np.arange(len(y)) // SR % 4 == 0),
    "coarse": lambda y: np.round(y * 128) / 128,
    "clipped": lambda y: np.clip(y * 40, -1, 1),
    "low": lambda y: kudio.resample(y[::2].astype("f4"), SR // 2, SR)[:len(y)],
}


@pytest.mark.parametrize("sort", LONG)
@pytest.mark.parametrize("channels", [1, 2])
def test_a_long_file_is_told_the_same_as_a_short_one(tmp_path, monkeypatch, sort, channels):
    y = LONG[sort](noise(10, seed=4))
    y = y if channels == 1 else np.stack([y, y / 8], 1)
    path = write(tmp_path / "take.wav", y, "PCM_24")
    whole, _ = look(path, Level(), Dropouts())
    in_parts(monkeypatch)
    parts, _ = look(path, Level(), Dropouts())
    assert kinds(parts) == kinds(whole)
    if sort in ("mostly silence", "with an offset"):
        (pauses,) = [f for f in parts if f.kind == "pauses"]
        assert pauses.value == pytest.approx(0.9, abs=0.01)
        assert "even" not in [f.kind for f in parts]


@pytest.mark.parametrize("level", [0.05, 2e-5])
def test_a_dropout_is_the_same_wherever_the_file_is_cut(tmp_path, monkeypatch, level):
    """At 2e-5 the hiss is under one step of 16 bits, and stays on one value
    for long stretches by itself."""
    y = noise(6, 2, level, seed=1)
    rng = np.random.default_rng(2)
    for at in (SR, 2 * SR + 30, 3 * SR - 420, 4 * SR - 1, *rng.integers(0, 5.8 * SR, 4)):
        y[at:at + 420, 0] = 0
    y[int(2.5 * SR):int(4.7 * SR), 1] = 0.25        # longer than two parts
    path = write(tmp_path / "take.wav", y)
    whole, _ = look(path, Dropouts())
    in_parts(monkeypatch)
    assert look(path, Dropouts())[0] == whole
    if level == 0.05:
        assert {f.kind for f in whole if f.channel == 0} == {"gap"}
        assert [(f.kind, f.start, f.end) for f in whole if f.channel == 1] == [
            ("stuck", 2.5, 4.7)]
    else:
        assert [f.verdict for f in whole if f.kind == "faint"] == [UNSURE] * 2


CHEAP = ("clipped", "peak_dbfs", "rms_dbfs", "flat_tops")


@pytest.mark.parametrize("full", [False, True])
def test_the_figures_of_a_channel_are_those_of_a_file_with_that_one_alone(tmp_path, full):
    y = noise(3, 4)
    y[:, 0] = np.clip(40 * y[:, 0], -1, 1)
    y[:, 1] = kudio.resample(y[::2, 1].astype("f4"), SR // 2, SR)[:len(y)] + 0.1
    y[:, 2] = np.round(y[:, 2] * 256) / 256
    y[:, 3] = 0
    _, values = look(write(tmp_path / "four.wav", y), Level({"every_channel": full}))
    alone = [look(write(tmp_path / f"{i}.wav", y[:, i]), Level())[1] for i in range(4)]
    for name in (*CHEAP, *(("full_scale", "grid_bits", "band_edge_hz") if full else ())):
        assert values.pop(f"{name}_by_channel") == pytest.approx(
            [v[name] for v in alone], abs=1e-4, nan_ok=True), name
    # the loudest channel alone has the others without the tick, and a file with one has none
    assert not [k for v in (values, *alone) for k in v if k.endswith("_by_channel")]


@pytest.mark.parametrize("full", [False, True])
@pytest.mark.parametrize("level", [0, 0.25, 1])
def test_a_file_that_stands_still_has_the_figures_of_each_channel(tmp_path, level, full):
    """Nothing else is said of it, and which channels it has is still to be seen."""
    y = np.full((SR, 2), [level, -level / 2])
    findings, values = look(write(tmp_path / "two.wav", y), Level({"every_channel": full}))
    assert not [f for f in findings if f.check == "level"]
    alone = [look(write(tmp_path / f"{i}.wav", y[:, i]), Level())[1] for i in (0, 1)]
    for name in (*CHEAP, *(("full_scale", "grid_bits", "band_edge_hz") if full else ())):
        assert values.pop(f"{name}_by_channel") == pytest.approx(
            [v[name] for v in alone], abs=1e-4, nan_ok=True), name
    assert not [k for v in (values, *alone) for k in v if k.endswith("_by_channel")]


def test_a_long_file_has_the_figures_of_each_channel_as_it_does_whole(tmp_path, monkeypatch):
    y = noise(8, 4, seed=7)
    y[:, 0] = np.clip(40 * y[:, 0], -1, 1)
    y[:, 1] = kudio.resample(y[::2, 1].astype("f4"), SR // 2, SR)[:len(y)]
    y[:, 2] = np.round(y[:, 2] * 256) / 256
    y[:, 3] = 0
    path = write(tmp_path / "four.wav", y)
    _, whole = look(path, Level({"every_channel": True}))
    in_parts(monkeypatch)
    _, parts = look(path, Level({"every_channel": True}))
    for name in ("clipped", "full_scale", "peak_dbfs", "grid_bits"):
        name += "_by_channel"
        assert parts[name] == pytest.approx(whole[name], nan_ok=True), name
    assert whole["full_scale_by_channel"][0] > SR and whole["grid_bits_by_channel"][2] == 9
    assert parts["rms_dbfs_by_channel"] == pytest.approx(whole["rms_dbfs_by_channel"])
    # it is that of the loudest part
    edges = parts["band_edge_hz_by_channel"]
    assert edges == pytest.approx(whole["band_edge_hz_by_channel"], abs=30, nan_ok=True)
    assert edges[1] == pytest.approx(SR / 4, rel=0.05) and math.isnan(edges[0])


def test_what_is_wrong_in_one_channel_is_said_of_that_channel(tmp_path):
    """The average of the two is under full scale, and moves all the time."""
    hiss = noise(3, seed=5)
    loud = np.clip(sine(3, 440, 2) * (np.arange(3 * SR) > SR) + hiss / 50, -1, 1)
    path = write(tmp_path / "left.wav", np.stack([loud, hiss], 1))
    findings, values = look(path, Level())
    assert values["clipped"] == 0 and values["clipped_by_channel"][0] > SR
    first = next(f for f in findings if f.kind == "clipped")
    assert first.channel == 0 and first.start == pytest.approx(1.0, abs=0.01)

    hiss = noise(3, 4, seed=6)
    hiss[:, 1] = 0
    hiss[:, 2] /= 300
    findings, _ = look(write(tmp_path / "four.wav", hiss, "PCM_24"), Dropouts())
    assert kinds(findings) == [("dead", 1), ("weak", 2)]
    assert findings[1].value == pytest.approx(20 * math.log10(300), abs=0.5)
    assert not look(str(tmp_path / "four.wav"), Dropouts({"quieter": 60}))[0][1:]


def test_two_channels_turned_against_each_other_are_heard(tmp_path):
    """The average of the two is nothing at all."""
    def opposite(name, y):
        y = np.round(y * 32768) / 32768
        path = write(tmp_path / name, np.stack([y, -y], 1))
        assert not kudio.file_load(path, sr=None, mono=True)[0].any()
        return look(path, Level(), Speech(), Tones())
    findings, values = opposite("quiet.wav", noise(3) / 20)
    assert [(f.kind, f.channel) for f in findings if f.verdict == LOOK] == [
        ("quiet", 0), ("quiet", 1), ("opposed", None)]
    assert values["peak_dbfs"] == -math.inf          # the table has the average
    findings, _ = opposite("coarse.wav", np.round(noise(3) * 128) / 128)
    assert ("bits", 0) in kinds(findings)            # and the preview the channel
    findings, _ = opposite("hum.wav", noise(3) / 50 + sine(3, 300, 0.05) + sine(3, 600, 0.05)
                           + sine(3, 900, 0.05))
    assert ("comb", 0) in kinds(findings)
    findings, values = opposite("talk.wav", talk(6))
    assert ("speech", 0) in kinds(findings) and values["voice"] > 0.3


def test_one_knock_does_not_make_it_a_matter_of_that_channel(tmp_path, monkeypatch):
    y = np.round(noise(5, 16, 0.01) * 512) / 512
    y[2 * SR:3 * SR, 3] = np.round(noise(1, level=0.2) * 512) / 512
    path = write(tmp_path / "wide.wav", y)
    in_parts(monkeypatch)
    findings, _ = look(path, Level())
    assert ("bits", None) in kinds(findings)


def test_too_few_bits_in_every_channel_are_said_once(tmp_path):
    """Averaged, six of them have the steps in between."""
    path = write(tmp_path / "six.wav", np.round(noise(3, 6) * 128) / 128)
    findings, values = look(path, Level())
    assert math.isnan(values["grid_bits"])
    (bits,) = [f for f in findings if f.kind == "bits"]
    assert (bits.channel, bits.text) == (None, "The samples use only 8.0 bits.")


def test_two_channels_that_cancel_are_worth_a_look(tmp_path):
    """A plug with the wires crossed: at a good level, and gone from every
    average of the two."""
    y = noise(5)
    more = np.stack([y, -y, noise(5, level=0.01, seed=1)], 1)
    for name, sound, said in (("crossed", np.stack([y, -0.95 * y], 1), True),
                              ("one", np.stack([y, 0 * y], 1), False),
                              ("same", np.stack([y, y], 1), False),
                              ("apart", noise(5, 2), False), ("three", more, False)):
        findings, _ = look(write(tmp_path / f"{name}.wav", sound), Level())
        assert ("opposed" in [f.kind for f in findings]) == said, name
        assert verdict(findings) == (LOOK if said else PASS), name


def turned_down(level=0.7, seconds=5):
    return level * np.clip(sine(seconds, 300, 2.5) + noise(seconds, level=0.002), -1, 1)


@pytest.mark.parametrize("subtype", ["PCM_16", "PCM_24", "FLOAT"])
@pytest.mark.parametrize("level", [0.7, 0.1])
def test_a_recording_that_clipped_and_was_turned_down_is_told(tmp_path, monkeypatch, level,
                                                              subtype):
    """The same in parts, and the cuts at every quarter of a second are in flat tops too."""
    y = turned_down(level)
    y[:SR + SR // 2] = noise(1.5, level=0.01)
    path = write(tmp_path / "down.wav", y, subtype)
    (found,), values = look(path, Level())
    tops = len(kudio.find_flat_tops(kudio.file_load(path)[0], SR))
    assert (found.kind, found.verdict, found.channel) == ("flat", LOOK, None)
    assert found.value == values["flat_tops"] == tops and 1900 < tops <= 2100
    assert found.start == values["first_flat_top"] == pytest.approx(1.5, abs=0.002)
    db = {0.7: "-3.1", 0.1: "-20.0"}[level]
    assert found.text == (f"Tops cut off flat under full scale: {tops}, at {db} dBFS, as when a "
                          f"clipped recording is turned down.")
    for seconds in (1.0, 0.25):
        in_parts(monkeypatch, seconds)
        parts, close = look(path, Level())
        assert parts == [found] and close["flat_tops"] == tops


def test_the_flat_tops_of_each_channel_are_its_own(tmp_path, monkeypatch):
    """In the average of the two hardly any is flat. One that clips at full scale is told by
    that, though it is cut off under it on the other side, and counts none."""
    hiss, down = noise(5, level=0.05), turned_down()
    hot = np.maximum(turned_down(1), -0.5)
    paths = [write(tmp_path / f"{name}.wav", np.stack(y, 1)) for name, y in (
        ("right", (hiss, down)), ("left", (hot, hiss)), ("both", (hot, down)), ("hot", (hot, hot)))]
    alone = look(write(tmp_path / "alone.wav", down), Level())[1]["flat_tops"]
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        right, left, both, twice = look(paths, Level())
        for (findings, values), said, counts, all_of_them in (
                (right, [("flat", 1)], (0, alone), alone),
                (left, [("clipped", 0)], (math.nan, 0), 0),
                (both, [("clipped", 0), ("flat", 1)], (math.nan, alone), alone),
                (twice, [("clipped", 0), ("clipped", 1)], (math.nan, math.nan), math.nan)):
            assert sorted(kinds(f for f in findings if f.kind in ("clipped", "flat"))) == said
            assert values["flat_tops_by_channel"] == pytest.approx(counts, nan_ok=True)
            assert values["flat_tops"] == pytest.approx(all_of_them, nan_ok=True)
            assert ("first_flat_top" in values) == (all_of_them > 0)


def test_none_in_one_channel_and_no_telling_in_the_other_is_not_none(tmp_path):
    """A recorder for two microphones with one of them plugged in."""
    faint = noise(5, level=5e-4)
    for name, y, counted, told in (("talk", noise(5, level=0.05), 0, False),
                                   ("down", turned_down(), 1000, True)):
        path = write(tmp_path / f"{name}.wav", np.stack([y, faint], 1), "PCM_24")
        findings, values = look(path, Level())
        assert ("flat-quiet", 1) in kinds(findings) and (("flat", 0) in kinds(findings)) == told
        one, other = values["flat_tops_by_channel"]
        assert one >= counted and math.isnan(other) and ("first_flat_top" in values) == told
        assert values["flat_tops"] == pytest.approx(one if told else math.nan, nan_ok=True)


def test_a_recording_that_clips_late_is_told_for_that_alone(tmp_path, monkeypatch):
    """What comes before is flat too, and its highest for as long as it goes on."""
    path = write(tmp_path / "late.wav", np.concatenate([turned_down(), turned_down(1, 2)]))
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        findings, values = look(path, Level())
        assert [f.kind for f in findings if f.verdict == LOOK] == ["clipped"]
        assert math.isnan(values["flat_tops"]) and "first_flat_top" not in values


def test_round_tops_are_not_flat(tmp_path):
    """And where nobody can tell, that is what it says, and not that there are none."""
    talk = sine(3, 300, 0.3) * (0.6 + 0.4 * sine(3, 2, 1)) + noise(3, level=0.01)
    told = {name: look(write(tmp_path / f"{name}.wav", y, subtype), Level())
            for name, y, subtype in (("fine", talk, "PCM_16"), ("quiet", talk / 50, "PCM_24"),
                                     ("8 bits", talk, "PCM_U8"), ("phone", talk, "ULAW"))}
    findings, values = told["fine"]
    assert not findings and values["flat_tops"] == 0 and "first_flat_top" not in values
    for name, kind, text in (
            ("quiet", "flat-quiet", "Too quiet to tell whether it was clipped and then turned down."),
            ("8 bits", "flat-coarse", "The samples have too few levels, as in 8 bits, to tell "
                                      "whether it was clipped and then turned down."),
            ("phone", "flat-coarse", None)):
        findings, values = told[name]
        (found,) = [f for f in findings if f.kind.startswith("flat")]
        assert (found.kind, found.verdict) == (kind, NOTE) and text in (found.text, None)
        assert math.isnan(values["flat_tops"]) and "first_flat_top" not in values
        # a call passes all the same
        assert verdict(findings) == (LOOK if name == "quiet" else PASS)


def test_a_part_inside_one_long_clipped_run_has_an_answer(tmp_path, monkeypatch):
    """The average is over full scale for two parts, and the second channel is not."""
    y = np.stack([noise(5), turned_down()], 1)
    y[SR:4 * SR] = 3.0, -0.9
    path = write(tmp_path / "held.wav", y, "FLOAT")
    in_parts(monkeypatch)
    findings, values = look(path, Level(), Dropouts())
    assert "failed" not in [f.kind for f in findings]
    assert ("clipped", 0) in kinds(findings) and "flat_tops" not in values


def test_what_is_kept_of_a_part_is_not_its_samples():
    y = turned_down().astype("f4")
    block, tops = recordings._flat_tops(y, SR, 1000, 2000, 30000)
    assert (block.offset, block.before, block.after, len(block.samples)) == (2920, 80, 80, 28160)
    assert block.samples.strides == (0,) and len(tops) > 1900


def later(y, samples):
    return np.concatenate([np.zeros(samples), y[:len(y) - samples]])


@pytest.mark.parametrize("second, kind, figures, text", [
    (lambda y: y, "same", (0.0, 0, False), "0.0 dB, 0 samples"),
    (lambda y: y / 2, "same", (-6.0, 0, False), "-6.0 dB, 0 samples"),
    (lambda y: 1.5 * later(y, 3), "same", (3.5, 3, False), "+3.5 dB, +3 samples"),
    (lambda y: -later(y, 40), "same-inverted", (0.0, 40, True), "0.0 dB, +40 samples"),
    (lambda y: -y, "same-inverted", (0.0, 0, True), "0.0 dB, 0 samples")],
    ids=["as it is", "quieter", "later", "upside down and later", "upside down"])
def test_one_recording_in_both_channels_is_a_note(tmp_path, monkeypatch, second, kind, figures,
                                                  text):
    y = noise(5)
    path = write(tmp_path / "two.wav", np.stack([y, second(y)], 1))
    other = write(tmp_path / "turned.wav", np.stack([second(y), y], 1))
    said = {"same": "One recording in both channels. The second against the first: ",
            "same-inverted": "One recording in both channels, the second upside down. Against the "
                             "first: "}[kind]
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        findings, values = look(path, Level())
        (found,) = [f for f in findings if f.kind.startswith("same")]
        assert (found.kind, found.verdict, found.channel, found.start) == (kind, NOTE, None, None)
        assert found.text == said + text + " (+ is later)."
        assert values["same_channels"] is True
        gain, delay, inverted = figures
        assert (values["same_gain_db"], values["same_delay"], values["same_inverted"]) == (
            pytest.approx(gain, abs=0.05), delay, inverted)
        # and the other way about
        _, values = look(other, Level())
        assert values["same_gain_db"] == pytest.approx(-gain, abs=0.05)
        assert values["same_delay"] == -delay


def test_two_microphones_are_two_recordings(tmp_path, monkeypatch):
    y = noise(5)
    beside = y + noise(5, level=0.005, seed=1)
    paths = [write(tmp_path / f"{i}.wav", np.stack(channels, 1) if len(channels) > 1 else y)
             for i, channels in enumerate(((y, beside), (y, 0 * y), (y,), (y, y, y)))]
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        told = look(paths, Level())
        assert not [f for findings, _ in told for f in findings if f.kind.startswith("same")]
        # not looked at with one channel or three
        assert [values.get("same_channels") for _, values in told] == [False, False, None, None]
        assert not [k for _, values in told for k in values if k in (
            "same_gain_db", "same_delay", "same_inverted")]


def test_two_channels_that_cannot_be_compared_are_not_two_recordings(tmp_path):
    faint = noise(3, level=1e-4)
    for name, y, kind, text in (
            ("quiet", faint, "same-quiet", "Too quiet to tell whether both channels have one "
                                           "recording."),
            ("short", noise(0.5), "same-short", "Too short to tell whether both channels have one "
                                                "recording.")):
        findings, values = look(write(tmp_path / f"{name}.wav", np.stack([y, y], 1), "PCM_24"),
                                Level())
        (found,) = [f for f in findings if f.kind.startswith("same")]
        assert (found.kind, found.verdict, found.text) == (kind, NOTE, text)
        assert "same_channels" not in values


def test_stop_takes_hold_while_two_channels_are_compared(tmp_path, monkeypatch):
    """A long file is read for it once more, a second at a time here."""
    y = noise(5)
    path = write(tmp_path / "two.wav", np.stack([y, y], 1))
    in_parts(monkeypatch)
    monkeypatch.setattr(recordings, "READ_AGAIN", SR)
    read, blocks = [], kudio.file_blocks

    def counted(path, **how):
        for block in blocks(path, **how):
            if "margin" not in how:                 # the second time
                read.append(len(block.samples))
            yield block
    monkeypatch.setattr(kudio, "file_blocks", counted)
    done = run_checks([path], [Level()], stop=lambda: len(read) >= 2)
    assert done.stopped and not done.files and read == [SR, SR]


def test_a_file_that_goes_before_its_channels_are_compared_keeps_what_was_found(
        tmp_path, monkeypatch):
    y = turned_down()
    path = write(tmp_path / "two.wav", np.stack([y, y], 1))
    in_parts(monkeypatch)
    blocks = kudio.file_blocks

    def gone(path, **how):
        if "margin" not in how:
            raise kudio.AudioIOError("the drive is gone")
        return blocks(path, **how)
    monkeypatch.setattr(kudio, "file_blocks", gone)
    findings, values = look(path, Level())
    assert kinds(findings)[:2] == [("flat", 0), ("flat", 1)] and "same_channels" not in values
    (found,) = [f for f in findings if f.kind.startswith("same")]
    assert (found.kind, found.verdict) == ("same-unread", NOTE)
    assert found.text == ("The two channels were not compared: the file could not be read a second "
                          "time.")


def seldom(seconds, of, loud=0.05, floor=2e-4):
    """Room noise that nobody hears, with *seconds* of sound in the middle."""
    y = noise(of, level=floor)
    at = int((of - seconds) / 2 * SR)
    y[at:at + int(seconds * SR)] += noise(seconds, level=loud, seed=1)
    return y


def click(y, at=-0.2):
    y = y.copy()
    at = int(at * SR) % len(y)
    y[at:at + 80] += 0.5 * np.exp(-np.arange(80) / 20) * np.cos(np.arange(80))
    return y


def blank(y, seconds):
    """*y* with *seconds* of nothing in front."""
    return np.concatenate([np.zeros(round(seconds * SR)), y])


def murmur():
    """A low voice after noise reduction: 46 dB under full scale for two fifths of the
    time, with peaks a good way over it, and nothing in between."""
    y = noise(20, level=0.0045)
    y[::400] = 0.035
    return y * (np.arange(len(y)) % SR < 0.42 * SR)


@pytest.mark.parametrize("name, sound, said", [
    ("a click as it is stopped", click(noise(20, level=4e-4)), ["sparse"]),
    ("a click and blank at the start", blank(click(noise(13.2, level=4e-4)), 1.8), ["sparse"]),
    ("two seconds in a minute", seldom(2, 60), ["sparse"]),
    # more than a twentieth of it, so it is what the rest is held against
    ("five seconds in a minute", seldom(5, 60), ["pauses"]),
    # and less than that is too, when it is longer than a knock
    ("four seconds in a hundred", seldom(4, 100), ["pauses"]),
    ("no click", noise(20, level=4e-4), ["quiet"]),
    ("a click over a sound that can be heard", click(noise(20, level=0.01)), []),
    ("a low voice with blank pauses", murmur(), []),
    # the click is all there is
    ("in silence", click(0 * noise(20)), ["pauses"])], ids=lambda v: v if type(v) is str else "")
def test_a_few_moments_do_not_make_a_recording(tmp_path, monkeypatch, name, sound, said):
    path = write(tmp_path / "take.wav", sound)
    for seconds in (60.0, 5.0):
        in_parts(monkeypatch, seconds)
        findings, _ = look(path, Level())
        assert [f.kind for f in findings if f.verdict == LOOK] == said
        assert verdict(findings) == (LOOK if said else PASS)
        if said == ["sparse"]:
            assert "even" not in [f.kind for f in findings]
            assert findings[0].value == pytest.approx(-68 if "click" in name else -74, abs=1)
            assert findings[0].text == (
                "Very quiet but for a few moments: the rest is at "
                f"{findings[0].value:.0f} dBFS or less.")
    # beside another channel too, each by its own
    in_parts(monkeypatch, 60.0)
    if said == ["sparse"]:
        for i, two in enumerate(([sound, sound / 4], [noise(len(sound) / SR), sound])):
            path = write(tmp_path / f"{i}.wav", np.stack(two, 1), "PCM_24")
            findings, _ = look(path, Level())
            assert [f.channel for f in findings if f.kind == "sparse"] == [[0, 1], [1]][i]
            assert verdict(findings) == LOOK


def test_one_who_hardly_speaks_is_no_few_moments(tmp_path, monkeypatch):
    """Twelve seconds in five minutes. Three seconds on end that can be heard are no
    knock, and where a microphone goes after so many, `Dropouts` says so."""
    y = noise(300, 2, level=0.001)
    y[:, 0] *= 50
    for k in range(5):
        y[int((60 * k + 20.5) * SR):int((60 * k + 22.9) * SR), 1] *= 80
    path = write(tmp_path / "take.wav", y)
    for seconds in (600.0, 7.3):
        in_parts(monkeypatch, seconds)
        findings, _ = look(path, Level(), Dropouts())
        assert [f.kind for f in findings if f.verdict == LOOK] == []


@pytest.mark.parametrize("subtype", ["PCM_U8", "ULAW", "ALAW", "PCM_16"])
def test_a_call_is_clipped_at_the_top_of_its_own_scale(tmp_path, monkeypatch, subtype):
    """mu-law ends at 0.980, A-law at 0.984, and 8 bits at 0.992 on one side.
    That they step in fewer than 16 bits is no fault of the call."""
    t = np.arange(5 * SR) / SR
    hiss = noise(5, level=0.002)
    call = 0.3 * np.sin(2 * np.pi * 440 * t) * (0.6 + 0.4 * np.sin(6 * np.pi * t)) + hiss
    call = write(tmp_path / "call.wav", call, subtype)
    assert verdict(look(call, Level())[0]) == PASS
    # no whole number of rounds in a second, so the cuts are inside clipped runs
    hot = np.clip(3 * np.sin(2 * np.pi * 441.3 * t) + hiss, -1, 1)
    hot[:SR] = hiss[:SR]
    paths = [write(tmp_path / "hot.wav", hot, subtype),
             write(tmp_path / "beside.wav", np.stack([hot, hiss], 1), subtype)]
    pinned = np.count_nonzero(np.abs(hot) >= 0.999)
    counted = set()
    for seconds in (60.0, 1.0, 0.25):
        in_parts(monkeypatch, seconds)
        for channel, path in ((None, paths[0]), (0, paths[1])):
            findings, _ = look(path, Level())
            (found,) = [f for f in findings if f.verdict == LOOK and f.kind != "quiet"]
            assert (found.kind, found.channel) == ("clipped", channel)
            # one or two in a row are no clipping; and a peak that ends right under
            # the top is on the same step
            assert 0.99 * pinned < found.value < 1.1 * pinned
            assert found.start == pytest.approx(1.0, abs=0.01)
            counted.add(found.value)
    assert len(counted) == 1
    # half of it, on one side alone
    half = write(tmp_path / "half.wav", np.maximum(hot, -0.5), subtype)
    assert "clipped" in [f.kind for f in look(half, Level())[0]]
    # and the other, where 8 bits go a step further than 127, and not in every sample
    low = np.minimum(hot, 0.5)
    flat = np.flatnonzero(low <= -0.999)
    if subtype == "PCM_U8":
        low[flat[::2]] = -127 / 128
    (found,) = [f for f in look(write(tmp_path / "low.wav", low, subtype), Level())[0]
                if f.kind == "clipped"]
    assert 0.99 * len(flat) < found.value < 1.1 * len(flat)


def test_the_table_has_the_clipped_samples_the_survey_has(tmp_path):
    path = write(tmp_path / "hot.wav", np.clip(sine(3, 440, 3), -1, 1), "ULAW")
    (row,) = run_survey([path])
    findings, values = look(path, Level())
    assert values["clipped"] == row.clipped == 0 < findings[0].value


@pytest.mark.parametrize("subtype, said", [
    ("PCM_16", True), ("PCM_24", True), ("PCM_32", True), ("FLOAT", True), ("DOUBLE", True),
    ("PCM_U8", False), ("ULAW", False), ("ALAW", False), ("GSM610", False)])
def test_steps_that_are_the_formats_own_are_no_fault(tmp_path, subtype, said):
    path = write(tmp_path / "take.wav", np.round(noise(3) * 64) / 64, subtype)
    assert ("bits" in [f.kind for f in look(path, Level())[0]]) == said


@pytest.mark.parametrize("name", ["take.mp3", "take.ogg", "take.wav", "call.mp3", "call.ogg"])
def test_an_mp3_has_no_high_band_to_miss(tmp_path, name):
    """The encoder leaves it out; in a WAV somebody lost it, and so in an MP3 that was
    made of a phone call."""
    y = 0.05 * np.random.default_rng(0).standard_normal(5 * 44100).astype("f4")
    path = str(tmp_path / name)
    lost = name not in ("take.mp3", "take.ogg")
    if lost:
        low = 22050 if name == "take.wav" else 8000
        y = kudio.resample(kudio.resample(y, 44100, low), low, 44100)
    with sf.SoundFile(path, "w", 44100, 1) as f:
        for k in range(0, len(y), 4096):            # a second of Vorbis at once is too much
            f.write(y[k:k + 4096])
    findings, values = look(path, Level())
    assert values["band_limited"]
    assert [(f.kind, f.verdict) for f in findings if f.kind in ("band", "lossy")] == (
        [("band", LOOK)] if lost else [("lossy", NOTE)])
    assert verdict(findings) == (LOOK if lost else PASS)


@pytest.mark.parametrize("sr, low, said", [
    (44100, 23000, "lossy"), (44100, 21000, "band"),        # 10.9 kHz lies between them
    (16000, 11025, "lossy"), (16000, 8800, "band")])        # and here 0.6 of the band does
def test_how_high_an_mp3_has_to_reach(tmp_path, sr, low, said):
    y = 0.05 * np.random.default_rng(0).standard_normal(5 * sr).astype("f4")
    path = str(tmp_path / "take.mp3")
    sf.write(path, kudio.resample(kudio.resample(y, sr, low), low, sr), sr)
    findings, _ = look(path, Level())
    assert [f.kind for f in findings if f.kind in ("band", "lossy")] == [said]


@pytest.mark.parametrize("name, said", [
    ("take.m4a", "lossy"), ("take.WMA", "lossy"), ("take.webm", "lossy"), ("take.mkv", "band")])
def test_what_ffmpeg_reads_goes_by_its_ending(tmp_path, name, said):
    """It gives no name for how the file is stored, and an .m4a that was chosen in the
    dialog had lost its high band every time."""
    assert high_band_of(tmp_path, name) == [said]


def high_band_of(tmp_path, name):
    """What is said of the missing high band of *name*, as if ffmpeg had read it."""
    y = 0.05 * np.random.default_rng(0).standard_normal(5 * 44100).astype("f4")
    path = write(tmp_path / "take.wav", kudio.resample(kudio.resample(y, 44100, 32000), 32000,
                                                       44100), sr=44100)
    level, take = Level(), checks.Take(0, path, kudio.audio_info(path, peak=False))
    measured = [level.measure(part) for part in checks.read_parts(take, level.margin())]
    take = checks.Take(0, name, dataclasses.replace(take.info, subtype=None, format=None))
    findings = level.conclude(take, measured).findings
    return [f.kind for f in findings if f.kind in ("band", "lossy")]


def box(name, inside=b"", length=None):
    """A box of an MP4, with its length in 64 bits when *length* is 1."""
    size = (8 if length is None else 16) + len(inside)
    wide = b"" if length is None else size.to_bytes(8, "big")
    return (size if length is None else length).to_bytes(4, "big") + name + wide + inside


def stored_as(codec, tag=b""):
    entry = box(codec, bytes(28))
    return box(b"moov", box(b"mvhd", bytes(100)) + box(b"trak", box(
        b"stsd", bytes(4) + (1).to_bytes(4, "big") + entry)) + box(b"udta", tag))


@pytest.mark.parametrize("boxes, said", [
    ([box(b"ftyp", b"M4A "), stored_as(b"alac"), box(b"mdat", bytes(99))], "band"),
    ([box(b"ftyp", b"M4A "), box(b"mdat", bytes(99), 1), stored_as(b"alac")], "band"),
    ([box(b"ftyp", b"M4A "), stored_as(b"mp4a", b"alac Malacca"), box(b"mdat")], "lossy"),
    ([box(b"ftyp", b"M4A "), box(b"mdat", b"stsd" + bytes(12) + b"alac")], "lossy"),
    ([box(b"ftyp", b"M4A "), bytes(8), stored_as(b"alac")], "lossy"),
    ([(1).to_bytes(4, "big") + b"free" + b"\xff" * 8, stored_as(b"alac")], "lossy")],
    ids=["ALAC", "after the sound", "AAC", "no moov", "a box of no length", "and of too much"])
def test_an_m4a_can_leave_nothing_out(tmp_path, boxes, said):
    """A phone can record in ALAC, under the same ending as AAC."""
    path = tmp_path / "memo.m4a"
    path.write_bytes(b"".join(boxes))
    assert high_band_of(tmp_path, str(path)) == [said]


def test_two_who_take_turns_leave_no_silence(tmp_path):
    """The louder one is heard for a third of the time, and somebody always is."""
    t = np.arange(20 * SR) / SR
    first = t % 2 < 0.6
    level = np.stack([np.where(first, 0.08, 5e-5), np.where(first, 5e-5, 0.04)], 1)
    y = noise(20, 2, 1.0) * level
    assert verdict(look(write(tmp_path / "call.wav", y), Level())[0]) == PASS
    y[:, 1] /= 1000
    findings, _ = look(write(tmp_path / "alone.wav", y), Level())
    assert [f.kind for f in findings if f.verdict == LOOK] == ["quiet", "pauses"]
    # where the two cancel, the average is all silence and says nothing
    y = np.stack([y[:, 0], -y[:, 0]], 1)
    assert "pauses" in [f.kind for f in look(write(tmp_path / "crossed.wav", y), Level())[0]]


def test_a_recording_stuck_at_one_value_is_told_once(tmp_path, monkeypatch):
    """As one of all zeros is. In A-law there is no zero to be stuck at."""
    paths = [write(tmp_path / "alaw.wav", np.zeros((3 * SR, 2)), "ALAW"),
             write(tmp_path / "offset.wav", np.full((3 * SR, 2), 0.25))]
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        for findings, values in look(paths, Level(), Dropouts(), Tones()):
            assert [f.name for f in findings] == ["file.stuck"]
            assert verdict(findings) == UNUSABLE and values["peak_dbfs"] > -math.inf


def test_a_buffer_that_was_lost_is_found_as_it_is(tmp_path):
    """1024 samples at 48 kHz are 21 ms."""
    y = 0.05 * np.random.default_rng(0).standard_normal(10 * 48000)
    for k in range(50):
        at = int((0.1 + 0.19 * k) * 48000)
        y[at:at + 1024] = 0
    path = write(tmp_path / "buffers.wav", y, sr=48000)
    findings, _ = look(path, Dropouts())
    assert kinds(findings) == [("gap", None)] * 50 and verdict(findings) == LOOK
    assert findings[0].start == pytest.approx(0.1)
    assert findings[0].value == pytest.approx(1024 / 48000)
    assert not look(path, Dropouts({"least": 0.05}))[0]


def lost(channels, *places, level=0.05, seconds=3, seed=0):
    """Noise in so many channels with zeros at each (from, to, channels) of *places*."""
    y = noise(seconds, channels, level, seed)
    for start, stop, which in places:
        y[round(start * SR):round(stop * SR), which] = 0
    return y


ALL = slice(None)


@pytest.mark.parametrize("channels", [2, 40])
def test_what_all_channels_lost_is_one_place(tmp_path, channels):
    """40 channels and three places came to 120, of which a hundred were kept."""
    y = lost(channels, *((at, at + 0.1, ALL) for at in (0.5, 1.5, 2.5)))
    path = write(tmp_path / "take.wav", y)
    outcome = run_checks([path], [Dropouts()]).files[0].outcomes["dropouts"]
    assert outcome.totals == {"gap": 3}
    assert [(f.channel, f.start, f.end, round(f.value, 6)) for f in outcome.findings] == [
        (None, at, at + 0.1, 0.1) for at in (0.5, 1.5, 2.5)]


def test_a_quiet_sound_with_zeros_of_its_own_beside_a_loss(tmp_path):
    """Then the zeros begin and end a few samples apart in every channel."""
    y = lost(16, (1, 1.1, ALL), level=2 / 32768)
    findings, _ = look(write(tmp_path / "take.wav", y), Dropouts())
    assert kinds(findings) == [("gap", None)]
    alone = [look(write(tmp_path / f"{i}.wav", c), Dropouts())[0][0] for i, c in enumerate(y.T)]
    assert len({f.start for f in alone}) > 1 and len({f.end for f in alone}) > 1
    # the shortest is what all of them have
    assert findings[0].value == min(f.value for f in alone)


@pytest.mark.parametrize("places, said", [
    # one of three is not all of them
    ([(1, 1.2, 0)], [("gap", 0)]),
    ([(1, 1.2, slice(0, 2))], [("gap", 0), ("gap", 1)]),
    # nor are three that only overlap
    ([(1, 1.2, 0), (1.1, 1.3, 1), (1.05, 1.25, 2)], [("gap", 0), ("gap", 2), ("gap", 1)]),
    # a few samples more or less are the sound's own
    ([(1, 1.2, 0), (1.005, 1.2, slice(1, 3)), (2, 2.2, ALL)], [("gap", None)] * 2),
    # and one that lost more beside what all of them did
    ([(1, 1.2, ALL), (0.5, 0.6, 1), (2, 2.1, 1)], [("gap", 1), ("gap", None), ("gap", 1)]),
    ([(0, 0.2, ALL), (2.7, 3, ALL)], [("edge", None), ("edge", None)])])
def test_what_some_channels_lost_is_told_of_each(tmp_path, places, said):
    findings, _ = look(write(tmp_path / "take.wav", lost(3, *places)), Dropouts())
    assert kinds(findings) == said


def test_a_dead_channel_is_not_asked_about_a_loss(tmp_path):
    two_dead = lost(4, (0, 3, slice(2, 4)), (1, 1.1, ALL))
    findings, _ = look(write(tmp_path / "a.wav", two_dead), Dropouts())
    assert kinds(findings) == [("gap", None), ("dead", 2), ("dead", 3)]
    # and beside a dead one, the other is where it was
    findings, _ = look(write(tmp_path / "b.wav", two_dead[:, 1:3]), Dropouts())
    assert kinds(findings) == [("gap", 0), ("dead", 1)]


def test_microphones_that_went_together_went_once(tmp_path):
    y = noise(60, 2)
    y[30 * SR:] /= 1000
    y[30 * SR:, 1] *= 1.5
    findings, _ = look(write(tmp_path / "take.wav", y, "PCM_24"), Dropouts())
    (gone,) = [f for f in findings if f.kind == "falls-silent"]
    assert (gone.channel, gone.start, gone.end) == (None, 30, 60)


def words(seconds, floor=0.0, bits=16):
    """Half a second of a word, half a second of none, over and over."""
    t = np.arange(round(seconds * SR)) / SR
    buzz = 0.15 * sum(np.sin(2 * np.pi * 140 * k * t) / k for k in range(1, 20))
    y = buzz * np.maximum(np.sin(2 * np.pi * t), 0) ** 2 + noise(seconds, level=floor)
    return np.round(y * 2 ** (bits - 1)) / 2 ** (bits - 1)


def test_a_pause_is_no_dropout(tmp_path, monkeypatch):
    """Noise suppression leaves zeros between the words, and so do 8 bits, where
    the hiss is under one step. In A-law it is another value."""
    gate = np.where(np.sin(2 * np.pi * np.arange(12 * SR) / SR) > 0, 1, 0)
    paths = [write(tmp_path / "gated.wav", words(12, 0.001) * gate),
             write(tmp_path / "phone.wav", words(12, 0.001, 8), "PCM_U8"),
             write(tmp_path / "alaw.wav", words(12, 1e-6), "ALAW"),
             write(tmp_path / "clean.wav", words(12, 1e-6))]
    paths.append(write(tmp_path / "two.wav", np.stack([words(12, 0.001) * gate] * 2, 1)))
    # the word breaks off where it is loudest, and the hiss with it
    cut = words(12, 0.001)
    cut[int(3.2 * SR):int(3.5 * SR)] = 0
    paths.append(write(tmp_path / "cut.wav", cut))
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        *pauses, (lost, _) = look(paths, Dropouts())
        for path, (findings, _) in zip(paths, pauses):
            (found,) = [f for f in findings if f.kind != "edge"]
            assert (found.kind, found.channel) == ("gated", None), path
            # in 8 bits a pause moves by a step now and then
            assert 11 <= found.value <= 16 and verdict(findings) == PASS, path
        assert kinds(lost) == [("gap", None)] and lost[0].start == pytest.approx(3.2, abs=0.01)


def test_a_word_that_begins_at_once_ends_a_pause_too(tmp_path):
    """The 20 ms after the pause are as loud as any, and still the first sample is
    no more than a step from nothing. One that was lost jumps."""
    t = np.arange(12 * SR) / SR
    sharp = np.clip(np.minimum(t % 1, 0.5 - t % 1) / 0.01, 0, 1) ** 2
    y = sharp * 0.2 * np.sin(2 * np.pi * 150 * t)
    for name, scale, bits, subtype in (("bits", 1, 8, "PCM_U8"), ("quiet", 1 / 100, 16, "PCM_16")):
        y8 = np.round(y * scale * 2 ** (bits - 1)) / 2 ** (bits - 1)
        findings, _ = look(write(tmp_path / f"{name}.wav", y8, subtype), Dropouts())
        assert {f.kind for f in findings} <= {"gated", "edge"} and verdict(findings) == PASS
        y8[int(3.2 * SR) + 13:int(3.3 * SR)] = 0
        findings, _ = look(write(tmp_path / f"{name}.wav", y8, subtype), Dropouts())
        assert [f.kind for f in findings if f.verdict == LOOK] == ["gap"]


def test_a_pause_beside_a_cut_is_still_one(tmp_path, monkeypatch):
    """The part after the cut looks back 0.12 s, which can begin inside the 20 ms
    that tell a pause from a loss."""
    y = noise(40)
    for k in range(1, 39):
        at = int((k + 0.86 + 0.0008 * k) * SR)          # up to 0.89, each a little later
        y[at - 240:at + 640] /= 100
        y[at:at + 400] = 0
    path = write(tmp_path / "take.wav", np.round(y * 32768) / 32768)
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        (found,), _ = look(path, Dropouts())
        assert (found.kind, found.value) == ("gated", 38)


def test_a_pause_that_ends_where_a_part_stops_looking_is_still_one(tmp_path, monkeypatch):
    """A part looks 0.12 s past the cut. Of a pause that ends less than 20 ms before
    that, only the next part hears what comes after."""
    y = noise(20)
    for k in range(1, 19):
        at = int((k + 0.05 + 0.0005 * k) * SR)
        y[at - 240:at + 640] /= 100
        y[at:at + 400] = 0
    path = write(tmp_path / "take.wav", np.round(y * 32768) / 32768)
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        (found,), _ = look(path, Dropouts())
        assert (found.kind, found.value) == ("gated", 18)


@pytest.mark.parametrize("quieter", [1, 1 / 3, 1 / 10])
def test_a_pause_across_a_cut_is_one_whatever_comes_after(tmp_path, monkeypatch, quieter):
    """Both parts see all of it, and only the first of them the 20 ms before."""
    y = noise(12)
    for k in range(1, 11):
        at = int((k + 0.89) * SR)
        y[at - 800:at + 2000] /= 100
        y[at + 1200:at + 2000] *= quieter
        y[at:at + 1200] = 0
    path = write(tmp_path / "take.wav", y, "PCM_24")
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        (found,), _ = look(path, Dropouts())
        assert (found.kind, found.value) == ("gated", 10)


def test_a_low_voice_in_8_bits_has_pauses_too(tmp_path):
    """All of it averaged is under three steps, and the words are not."""
    y = words(12, 0.0003)
    y = np.round(y * 128 / 3.5) / 128
    assert 20 * math.log10(y.std()) < 20 * math.log10(3 / 128)
    findings, _ = look(write(tmp_path / "phone.wav", y, "PCM_U8"), Level(), Dropouts())
    assert "gated" in [f.kind for f in findings] and verdict(findings) == PASS


@pytest.mark.parametrize("bits, subtype", [(8, "PCM_U8"), (16, "PCM_16")])
@pytest.mark.parametrize("hiss", [0.15, 0.2, 0.25])
def test_hiss_that_shows_now_and_then_is_no_sound_that_goes_on(tmp_path, bits, subtype, hiss):
    """At a fifth of a step a sample in eighty is off by one, and most of a pause is
    not blank for 20 ms on end."""
    path = write(tmp_path / "take.wav", words(12, hiss / 2 ** (bits - 1), bits), subtype)
    findings, _ = look(path, Dropouts())
    assert "gated" in [f.kind for f in findings] and verdict(findings) == PASS


def test_a_hole_in_the_noise_of_a_machine_is_no_pause(tmp_path, monkeypatch):
    """It idles for most of the time, more than 20 dB under the average of it all. Were
    the holes pauses, the rest of the idling would be blank as well."""
    y = noise(60, level=0.004)
    y[30 * SR:int(32.4 * SR)] *= 60
    for k in range(20):
        y[(k + 5) * SR:(k + 5) * SR + 200] = 0
    path = write(tmp_path / "machine.wav", y, "PCM_24")
    for seconds in (60.0, 7.0):
        in_parts(monkeypatch, seconds)
        findings, _ = look(path, Level(), Dropouts())
        assert [f.kind for f in findings if f.verdict == LOOK] == ["gap"] * 20


@pytest.mark.parametrize("share, said", [(0.2, "gap"), (0.3, "gated")])
def test_how_much_of_the_quiet_is_blank_tells_a_pause_from_a_hole(tmp_path, share, said):
    """A quarter of it is where one ends and the other begins."""
    y = noise(60, level=0.004)
    y[30 * SR:int(32.4 * SR)] *= 60
    for k in (*range(1, 29), *range(34, 59)):
        y[k * SR:k * SR + int(share * SR)] = 0
    findings, _ = look(write(tmp_path / "take.wav", y, "PCM_24"), Dropouts())
    assert {f.kind for f in findings} == {said}


def test_a_pause_that_breaks_into_a_word_is_a_gap(tmp_path):
    """The sound had died away before the blank, and after it there is a word from the
    middle on: what is missing is how it began."""
    y = words(12, 0.001) * (np.sin(2 * np.pi * np.arange(12 * SR) / SR) > 0)
    y[3 * SR:int(3.2 * SR)] = 0
    findings, _ = look(write(tmp_path / "take.wav", y), Dropouts())
    (lost,) = [f for f in findings if f.verdict == LOOK]
    assert (lost.kind, lost.end) == ("gap", pytest.approx(3.2, abs=0.01))


def test_a_pause_is_held_against_what_is_as_quiet_as_its_quieter_side(tmp_path):
    """Half a second of room before each, and next to nothing after it. The room is
    louder than that, so it is no sign that the pause should have gone on."""
    y = noise(20)
    for k in range(1, 19):
        at = int((k + 0.6) * SR)
        y[at - SR // 2:at] /= 100
        y[at:at + 400] = 0
        y[at + 400:at + 640] /= 2000
    (found,), _ = look(write(tmp_path / "take.wav", y, "PCM_24"), Dropouts())
    assert (found.kind, found.value) == ("gated", 18)


@pytest.mark.parametrize("under, said", [(16, "gap"), (24, "gated")])
def test_a_sound_has_died_away_20_db_under_the_rest(tmp_path, under, said):
    y = noise(20)
    for k in range(1, 19):
        y[k * SR - 240:k * SR + 640] /= 10 ** (under / 20)
        y[k * SR:k * SR + 400] = 0
    findings, _ = look(write(tmp_path / "take.wav", y, "PCM_24"), Dropouts())
    assert {f.kind for f in findings} == {said}


def test_a_room_that_is_twice_as_loud_is_not_what_a_pause_is_held_against(tmp_path):
    """It is 6 dB over what is beside the blanks, which are all there is of that."""
    y = noise(20)
    for k in range(1, 19):
        at = int((k + 0.6) * SR)
        y[at - SR // 2:at] /= 50
        y[at - 240:at] /= 2
        y[at:at + 400] = 0
        y[at + 400:at + 640] /= 100
    (found,), _ = look(write(tmp_path / "take.wav", y, "PCM_24"), Dropouts())
    assert (found.kind, found.value) == ("gated", 18)


def test_no_pause_lasts_for_ever(tmp_path, monkeypatch):
    said = words(12, 0.001) * (np.sin(2 * np.pi * np.arange(12 * SR) / SR) > 0)
    y = np.concatenate([said, np.zeros(8 * SR), said, np.zeros(11 * SR), said])
    path = write(tmp_path / "take.wav", y)
    for seconds in (60.0, 7.0):
        in_parts(monkeypatch, seconds)
        findings, _ = look(path, Dropouts())
        (lost,) = [f for f in findings if f.verdict == LOOK]
        assert (lost.kind, lost.value) == ("gap", pytest.approx(11.5, abs=0.02))
        assert [f.kind for f in findings if f.verdict == NOTE and f.kind != "edge"] == ["gated"]


def test_the_note_on_blank_pauses_says_where_the_longest_is(tmp_path):
    """It can be a loss that fell into a pause, so there has to be a place to look."""
    y = noise(12)
    for k in range(1, 11):
        rest = 0.4 if k == 7 else 0.05
        y[int(k * SR) - 240:int((k + rest) * SR) + 240] /= 100
        y[int(k * SR):int((k + rest) * SR)] = 0
    path = write(tmp_path / "take.wav", np.round(y * 32768) / 32768)
    (found,), _ = look(path, Dropouts())
    assert (found.kind, found.value) == ("gated", 10)
    assert found.text == ("Pauses that are blank, as after noise reduction or in 8 bits: 10. "
                          "The longest is 0.40 s long, at 0:07.")


def test_a_quiet_recording_is_no_pause(tmp_path):
    """The hiss is all there is, and it stays on one value now and then."""
    for level in (1e-5, 2e-5):
        hiss = np.round(noise(20, level=level) * 32768) / 32768
        hiss[SR:SR + 420] = 0
        findings, _ = look(write(tmp_path / "hiss.wav", hiss), Dropouts())
        assert verdict(findings) == UNSURE and "gated" not in [f.kind for f in findings]


def test_where_a_file_begins_and_ends_a_blank_is_meant(tmp_path, monkeypatch):
    """Of a set of cut takes each has half a second of nothing on both sides. One
    that is longer may be a microphone that went."""
    y = noise(5)
    pad = np.zeros(SR // 2)
    middle = y.copy()
    middle[2 * SR:2 * SR + SR // 2] = 0
    fade = noise(8, level=0.2) * np.minimum(10 ** (np.arange(8 * SR, 0, -1) / SR - 5.5), 1)
    fade = np.round(fade * 32768) / 32768
    paths = [write(tmp_path / "padded.wav", np.concatenate([pad, y, pad])),
             write(tmp_path / "ends.wav", np.concatenate([y, pad, pad, pad, pad, pad])),
             write(tmp_path / "middle.wav", middle), write(tmp_path / "fade.wav", fade),
             write(tmp_path / "high.wav", np.concatenate([y, np.full(SR // 2, 0.5)]))]
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        padded, ends, dropped, faded, high = (found for found, _ in look(paths, Dropouts()))
        assert [(f.kind, f.start, f.end) for f in padded] == [("edge", 0, 0.5), ("edge", 5.5, 6)]
        assert verdict(padded) == PASS
        assert [(f.kind, f.start, f.end) for f in ends] == [("long-edge", 5, 7.5)]
        assert verdict(ends) == LOOK
        assert [(f.kind, f.start) for f in dropped] == [("gap", 2)] and verdict(dropped) == LOOK
        assert [f.end for f in faded if f.kind == "edge"] == [8] and verdict(faded) == PASS
        # no silence is at half of full scale
        assert [f.kind for f in high] == ["stuck"]


@pytest.mark.parametrize("before", [2.4, 3.1])
def test_two_seconds_at_the_end_are_two_whatever_comes_before(tmp_path, before):
    """4.4 - 2.4 is a hair over 2."""
    y = np.concatenate([noise(before), np.zeros(2 * SR)])
    for sound, start in ((y, before), (y[::-1], 0)):
        (found,), _ = look(write(tmp_path / "take.wav", sound), Dropouts())
        assert (found.kind, found.start) == ("edge", start)


def test_two_seconds_are_two_when_the_sound_begins_with_a_zero(tmp_path):
    y = np.concatenate([np.zeros(2 * SR + 3), noise(3)])
    (found,), _ = look(write(tmp_path / "take.wav", y), Dropouts())
    assert (found.kind, found.verdict) == ("edge", NOTE)
    assert found.text == "Blank for 2.00 s, where the file begins or ends."


def test_a_blank_that_all_but_touches_the_end_is_there(tmp_path, monkeypatch):
    """5 ms of hiss before the gate closes."""
    y = np.concatenate([noise(0.005), np.zeros(SR // 2), noise(5)])
    for sound, start in ((y, 0.005), (y[::-1], 5)):
        path = write(tmp_path / "take.wav", sound)
        for seconds in (60.0, 1.0):
            in_parts(monkeypatch, seconds)
            (found,), _ = look(path, Dropouts())
            assert (found.kind, found.start, found.value) == ("edge", start, 0.5)


def test_a_long_gap_is_found_in_parts_that_are_shorter(tmp_path, monkeypatch):
    """As those of a thousand channels are."""
    y = noise(8, 8)
    y[2 * SR:5 * SR, 3] = 0
    y[int(6.1 * SR):int(6.7 * SR), 3] = 0
    path = write(tmp_path / "wide.wav", y)
    whole, _ = look(path, Dropouts({"least": 1.0}))
    monkeypatch.setattr(checks, "PART_SAMPLES", 8 * SR // 4)
    findings, _ = look(path, Dropouts({"least": 1.0}))
    assert findings == whole
    assert [(f.kind, f.channel, f.start, f.end) for f in findings] == [("gap", 3, 2, 5)]


@pytest.mark.parametrize("level, said", [(-52, ["sparse"]), (-48, [])])
def test_what_is_under_50_dbfs_is_not_heard(tmp_path, level, said):
    path = write(tmp_path / "take.wav", click(noise(20, level=10 ** (level / 20))))
    findings, _ = look(path, Level())
    assert [f.kind for f in findings if f.verdict == LOOK] == said


def test_a_microphone_that_went_is_told_where(tmp_path, monkeypatch):
    """What is left is the noise of the preamplifier, which never stops moving."""
    y = noise(60, 2)
    y[26 * SR:, 0] /= 500
    y[int(12.4 * SR):, 1] /= 500
    y = np.round(y * 32768) / 32768
    rests = noise(60)
    rests[20 * SR:40 * SR] /= 500                   # and comes back
    short = noise(60)
    short[51 * SR:] /= 500
    near = noise(60)
    near[26 * SR:] /= 50                            # 34 dB
    zeros = noise(60)
    zeros[26 * SR:] = 0
    held = noise(60)
    held[26 * SR:] = 0.25
    paths = [write(tmp_path / f"{name}.wav", sound) for name, sound in (
        ("one", y[:, 0]), ("two", y), ("rests", rests), ("short", short), ("near", near),
        ("zeros", zeros), ("held", held))]
    for seconds in (60.0, 7.0):
        in_parts(monkeypatch, seconds)
        one, two, *others, (blank, _), (stuck, _) = look(paths, Dropouts())
        ((found,), _) = one
        assert (found.kind, found.start, found.end, found.verdict) == ("falls-silent", 26, 60, LOOK)
        assert found.value == pytest.approx(54, abs=1)
        assert found.text == "From 0:26 on there is hardly anything: 54 dB under what was before."
        assert [(f.kind, f.channel, f.start) for f in two[0]] == [
            ("falls-silent", 1, 13), ("falls-silent", 0, 26)]
        assert not any(findings for findings, _ in others)
        assert kinds(blank) == [("long-edge", None)] and kinds(stuck) == [("stuck", None)]


def test_a_microphone_that_went_early_is_told_too(tmp_path, monkeypatch):
    """Three seconds of sound on end are enough. A few knocks are not, and a few words
    now and then are."""
    y = noise(300, 2)
    y[10 * SR:, 1] /= 500
    room = noise(300, 2, 1e-4)
    room[:, 0] *= 30
    knocks, words = room.copy(), room.copy()
    for at in (20, 90, 170):
        knocks[at * SR:at * SR + 800, 1] += noise(0.1, level=0.3)
    for at in range(0, 200, 20):                    # nowhere for ten seconds on end
        words[at * SR:(at + 3) * SR, 1] += noise(3, level=0.1)
    paths = [write(tmp_path / f"{name}.wav", sound, "PCM_24")
             for name, sound in (("early", y), ("knocks", knocks), ("words", words))]
    for seconds in (300.0, 60.0):
        in_parts(monkeypatch, seconds)
        (early, _), (knocks, _), (words, _) = look(paths, Dropouts())
        assert [(f.kind, f.channel, f.start) for f in early] == [("falls-silent", 1, 10)]
        assert not knocks
        assert [(f.kind, f.channel, f.start) for f in words] == [("falls-silent", 1, 183)]


@pytest.mark.parametrize("seconds", [60, 300])
@pytest.mark.parametrize("at, said", [
    (2, ["sparse"]), (2.2, ["sparse"]), (3, ["sparse", "falls-silent"]), (4, ["falls-silent"])])
def test_a_microphone_that_went_at_once_left_a_few_moments(tmp_path, seconds, at, said):
    """One check or the other has it, wherever in a second it was."""
    y = noise(seconds, 2)
    y[int(at * SR):, 1] /= 180
    findings, _ = look(write(tmp_path / "take.wav", y, "PCM_24"), Level(), Dropouts())
    assert [(f.kind, f.channel) for f in findings if f.verdict == LOOK] == [(k, 1) for k in said]


@pytest.mark.parametrize("at, under", [(50, 54), (26, 42)])
def test_ten_seconds_and_40_db_are_enough_to_be_gone(tmp_path, at, under):
    y = noise(60)
    y[at * SR:] /= 10 ** (under / 20)
    (found,), _ = look(write(tmp_path / "take.wav", y, "PCM_24"), Dropouts())
    assert (found.kind, found.start) == ("falls-silent", at)
    assert found.value == pytest.approx(under, abs=0.5)


def test_a_channel_that_is_quiet_is_said_to_be(tmp_path):
    """38 dB under the other is not far enough for `Dropouts`."""
    hiss = noise(3, 2, 0.08)
    hiss[:, 1] /= 80
    findings, _ = look(write(tmp_path / "two.wav", hiss, "PCM_24"), Level(), Dropouts())
    assert [(f.kind, f.channel) for f in findings if f.verdict == LOOK] == [("quiet", 1)]


def test_every_channel_can_be_looked_at_in_full(tmp_path):
    coarse, fine = np.round(noise(3) * 256) / 256, noise(3, seed=1)
    path = write(tmp_path / "take.wav", np.stack([2 * fine, coarse], 1))
    assert "bits" not in {f.kind for f in look(path, Level())[0]}
    full = look(path, Level({"every_channel": True}))[0]
    assert [f.channel for f in full if f.kind == "bits"] == [1]
    # one channel is not reported twice, once as the average and once as itself
    alone = write(tmp_path / "alone.wav", coarse)
    assert look(alone, Level({"every_channel": True}))[0] == look(alone, Level())[0]


def test_silence_is_said_once(tmp_path):
    path = write(tmp_path / "zeros.wav", np.zeros((SR, 2)))
    findings, _ = look(path, Level(), Dropouts(), Tones())
    assert [f.name for f in findings] == ["file.silent"] and verdict(findings) == UNUSABLE


def test_the_format_is_held_against_what_was_asked_for(tmp_path):
    path = write(tmp_path / "take.wav", noise(2, 2))
    assert Format().missing(1) == "Fill in at least one of these first."
    right = {"channels": 2, "rate": SR, "bits": "16-bit", "shortest": 2, "longest": 2}
    assert look(path, Format(right))[0] == []
    wrong = {"channels": 1, "rate": 48000, "bits": "24-bit", "shortest": 3}
    findings, _ = look(path, Format(wrong))
    assert [f.text for f in findings] == [
        "Channels: 2, not 1.", "Is at 8000 Hz, not 48000 Hz.", "Is stored as 16-bit, not as 24-bit.",
        "Is 2 s long, shorter than 3 s."]
    assert verdict(findings) == UNUSABLE


@pytest.mark.parametrize("name", ["half.mp3", "half.ogg", "half.wav", "piped.flac"])
def test_the_length_that_is_asked_for_is_the_one_there_is(tmp_path, name):
    """The header of half an MP3 says all of it, and one of a FLAC that was piped
    nothing."""
    path = tmp_path / name
    sf.write(str(path), noise(8), SR)
    whole = bytearray(path.read_bytes())
    if name == "piped.flac":
        whole[21] &= 0xF0
        whole[22:26] = bytes(4)
        path.write_bytes(whole)
    else:
        path.write_bytes(whole[:len(whole) // 2])
    for asked, said in (({"shortest": 9}, ["shorter"]), ({"longest": 9}, []),
                        ({"shortest": 6}, [] if name == "piped.flac" else ["shorter"])):
        rounds = []                 # a count that has lost its end is stopped, and fails here
        (alone,) = run_checks([str(path)], [Format(asked)],
                              stop=lambda: rounds.append(1) or len(rounds) >= 200).files
        assert [f.kind for f in alone.outcomes["format"].findings] == said
        (beside,) = run_checks([str(path)], [Format(asked), Level()]).files
        assert alone.outcomes["format"] == beside.outcomes["format"]
        # an OGG that was cut does not show it
        whole = PASS if name in ("piped.flac", "half.ogg") else LOOK
        assert alone.verdict() == (UNUSABLE if said else whole)


def test_a_tone_has_to_last_for_half_of_a_long_file(tmp_path, monkeypatch):
    y = noise(8, level=0.01) + sum(sine(8, hz, 0.05) for hz in (300, 600, 900))
    y[:2 * SR] += sine(2, 2345, 0.05)
    path = write(tmp_path / "take.wav", y)
    in_parts(monkeypatch)
    findings, values = look(path, Tones())
    assert values["lines"] == 3 and values["comb_hz"] == pytest.approx(300, abs=0.5)
    assert findings[0].kind == "comb" and verdict(findings) == PASS


def voice(times=1):
    """Three words of half a second with pauses, each at a pitch of its own that moves."""
    words = []
    for low, high in ((220, 222), (190, 170), (240, 262)):
        turns = 2 * np.pi * np.cumsum(np.linspace(low, high, SR // 2)) / SR
        words += [sum(np.sin(k * turns) / k for k in range(1, 12)) * np.hanning(SR // 2),
                  np.zeros(3 * SR // 10)]
    y = 0.1 * np.tile(np.concatenate(words), times)
    return y + noise(len(y) / SR, level=0.0005)


def motor(seconds, swell=0.0):
    t = np.arange(round(seconds * SR)) / SR
    turn = sum(np.sin(2 * np.pi * 49.3 * k * t) / k for k in range(1, 9))
    return 0.02 * turn * (1 + swell * np.sin(np.pi * t)) + noise(seconds, level=0.005)


@pytest.mark.parametrize("times", [1, 5])
def test_a_voice_is_no_steady_tone(tmp_path, times):
    """It stands out like one where a file is short, but it pauses and its pitch moves."""
    y = voice(times)
    findings, values = look(write(tmp_path / "voice.wav", y), Tones())
    assert not findings and (values["lines"] or times > 1)           # the table has it
    hum = sine(len(y) / SR, 50, 2 ** 0.5 * y.std() * 10 ** (-10 / 20))
    (found,), _ = look(write(tmp_path / "hum.wav", y + hum), Tones())
    assert found.text.startswith("Steady tones: 1, the clearest at ")
    assert found.value == pytest.approx(50, abs=0.5)


@pytest.mark.parametrize("seconds, said", [(2, []), (4, [("tones", None)])])
def test_a_tone_goes_on_for_three_seconds(tmp_path, seconds, said):
    y = noise(20, level=0.001)
    y[5 * SR:(5 + seconds) * SR] += sine(seconds, 1000, 0.05)
    findings, values = look(write(tmp_path / "take.wav", y), Tones())
    assert kinds(findings) == said and values["lines"] == 1


@pytest.mark.parametrize("seconds", [2.5, 10])
def test_a_motor_that_swells_is_steady_all_the_same(tmp_path, seconds):
    (found,), _ = look(write(tmp_path / "take.wav", motor(seconds, 0.5)), Tones())
    assert found.kind == "comb" and found.value == pytest.approx(49.3, abs=0.2)


@pytest.mark.parametrize("seconds, hz, said", [
    (3, 15, []), (3, 25, [("tones", None)]), (0.9, 1000, []), (1, 1000, [("tones", None)])])
def test_what_nobody_hears_or_is_over_at_once_is_no_steady_tone(tmp_path, seconds, hz, said):
    y = noise(seconds, level=0.0005) + sine(seconds, hz, 0.05)
    findings, values = look(write(tmp_path / "take.wav", y), Tones())
    assert kinds(findings) == said and values["lines"] == 1


def test_the_lines_that_go_on_are_told_without_the_one_that_does_not(tmp_path):
    """300, 600 and 900 Hz would be a hum, but the last is there for a moment only."""
    y = noise(8, level=0.0005) + sine(8, 300, 0.02) + sine(8, 600, 0.01)
    y[3 * SR:5 * SR] += sine(2, 900, 0.2)
    (found,), values = look(write(tmp_path / "take.wav", y), Tones())
    assert found.text.startswith("Steady tones: 2, the clearest at ")
    assert found.value == pytest.approx(300, abs=0.5)
    assert values["lines"] == 3 and values["comb_hz"] == pytest.approx(300, abs=0.5)
    assert values["strongest_hz"] == pytest.approx(900, abs=0.5)


def test_the_hum_that_goes_on_is_told_and_not_a_fuller_one_that_does_not(tmp_path):
    y = noise(8, level=0.0005) + sum(sine(8, 300 * k, 0.01) for k in (1, 2, 3))
    y[3 * SR:5 * SR] += sum(sine(2, 410 * k, 0.05) for k in range(1, 7))
    (found,), values = look(write(tmp_path / "take.wav", y), Tones())
    assert found.kind == "comb" and found.value == pytest.approx(300, abs=0.5)
    assert values["comb_hz"] == pytest.approx(410, abs=0.5)


@pytest.mark.parametrize("drop, said", [(10, [("tones", None)]), (16, [])])
def test_a_tone_may_get_quieter_but_not_go(tmp_path, drop, said):
    y = sine(8, 1000, 0.05)
    y[np.arange(8 * SR) // SR % 2 == 1] *= 10 ** (-drop / 20)
    findings, values = look(write(tmp_path / "take.wav", y + noise(8, level=0.0002)), Tones())
    assert kinds(findings) == said and values["lines"] == 1


def test_a_tone_may_wander_a_little(tmp_path):
    t = np.arange(round(2.5 * SR)) / SR
    y = 0.05 * np.sin(2 * np.pi * 100 * t + 25 * np.sin(2 * np.pi * 0.2 * t))      # by 5 Hz
    (found,), _ = look(write(tmp_path / "take.wav", y + noise(2.5, level=0.001)), Tones())
    assert found.value == pytest.approx(100, abs=1)


def test_steady_tones_are_the_same_in_parts(tmp_path, monkeypatch):
    y = voice(10)
    paths = [write(tmp_path / f"{i}.wav", y) for i, y in enumerate(
        (y, y + sine(len(y) / SR, 50, 0.03), y + motor(len(y) / SR, 0.5)))]
    whole = look(paths, Tones())
    in_parts(monkeypatch, 6.0)
    parts = look(paths, Tones())
    assert [kinds(f) for f, _ in whole] == [kinds(f) for f, _ in parts] == [
        [], [("tones", None)], [("comb", None)]]
    for (a, _), (b, _) in zip(whole[1:], parts[1:]):
        assert a[0].value == pytest.approx(b[0].value, abs=0.2)


def talk(seconds, seed=0):
    """What the detector takes for speech: a buzz that comes and goes."""
    t = np.arange(round(seconds * SR)) / SR
    buzz = sum(np.sin(2 * np.pi * 140 * k * t) / k for k in range(1, 20))
    return 0.05 * buzz * (np.sin(2 * np.pi * 2.5 * t) > 0) + noise(seconds, level=0.001, seed=seed)


def test_a_little_talk_in_a_long_file_is_found(tmp_path, monkeypatch):
    y = noise(30, level=0.01)
    y[12 * SR:14 * SR] += talk(2)
    path = write(tmp_path / "take.wav", y)
    findings, values = look(path, Speech())
    assert not findings                             # two seconds of thirty
    in_parts(monkeypatch)
    findings, values = look(path, Speech())
    (found,) = findings
    assert (found.start, found.end) == (12.0, 14.0)
    assert values["voice"] < 0.1 < found.value


def test_a_little_talk_is_found_in_a_file_of_any_length(tmp_path, monkeypatch):
    """Eight seconds are a tenth of a hundred, and nearly half of twenty."""
    for seconds, at in ((20, None), (100, 0), (130, 130 / 3)):
        y = noise(seconds, level=0.01)
        start = int(((at or 0) + 5) * SR)
        y[start:start + 8 * SR] += talk(8)
        path = write(tmp_path / f"{seconds}.wav", y)
        findings, values = look(path, Speech())
        (found,) = findings
        assert verdict(findings) == LOOK
        # the figures of the table are those of all of it
        (row,) = run_survey([path], voice=True)
        assert (values["voice"], values["voice_control"]) == (row.voice, row.voice_control)
        assert found.text.startswith("Someone may be talking: ")
        if at is None:
            assert found.start is None and found.end is None        # it can be anywhere
        else:
            assert found.start == pytest.approx(at, abs=0.001)
            assert found.end - found.start == pytest.approx(seconds / math.ceil(seconds / 60))
    # one who never stops is no matter of when either
    (found,), _ = look(write(tmp_path / "all.wav", talk(130)), Speech())
    assert found.start is None
    assert "% of that stretch sounds like speech" in found.text


def test_stop_takes_hold_between_the_pieces_of_a_long_file(tmp_path, monkeypatch):
    """Five minutes at 8 kHz are one part, and Silero takes its time over it."""
    judged = []
    monkeypatch.setattr(survey, "voice_share", lambda *a: judged.append(a) or (0.0, 0.0))
    path = write(tmp_path / "take.wav", noise(300))
    done = run_checks([path], [Speech()], stop=lambda: len(judged) >= 3)
    assert done.stopped and not done.files and len(judged) == 3


def test_a_detector_that_is_not_here_is_told(tmp_path, monkeypatch):
    """A set of checks saved where Silero is installed opens anywhere."""
    path = write(tmp_path / "take.wav", noise(1))
    for there in (False, True):
        monkeypatch.setattr(survey, "silero_available", lambda: there)
        assert Speech({"detector": "silero"}).missing(1) == (
            "" if there else "Silero VAD is not installed.")
        assert Speech().missing(1) == ""
    monkeypatch.setattr(survey, "silero_available", lambda: False)
    (done,) = run_checks([path], [Speech({"detector": "silero"}), Dropouts()]).files
    assert done.verdict() == UNSURE


def test_too_little_to_judge_is_not_a_pass(tmp_path):
    path = write(tmp_path / "blip.wav", noise(0.05))
    findings, values = look(path, Speech())
    assert verdict(findings) == UNSURE and math.isnan(values["voice"])


def test_a_file_is_joined_to_the_one_before_it(tmp_path, monkeypatch):
    # low enough for a loss to show at the cut
    whole = np.convolve(noise(12, level=0.5), np.hanning(80) / 40, "same")
    (tmp_path / "other").mkdir()
    cuts = {"a_8.wav": (0, 2), "a_9.wav": (2, 4), "a_10.wav": (4.1, 6), "a_11.wav": (5.9, 8),
            "a_13.wav": (8, 9), "a_14.wav": (9, 10), "other/a_15.wav": (10, 11)}
    paths = [write(tmp_path / name, whole[round(a * SR):round(b * SR)], "PCM_24")
             for name, (a, b) in cuts.items()]
    (tmp_path / "a_12.wav").write_bytes(b"RIFF")
    write(tmp_path / "a_16.wav", noise(1), sr=2 * SR)
    paths = in_order(paths + [str(tmp_path / "a_12.wav"), str(tmp_path / "a_16.wav")])
    done = look(paths, Join())
    said = [[f.text for f in findings if f.check == "join"] for findings, _ in done]
    assert said == [
        [], [], ["Does not carry on from the end of a_9.wav."],
        ["Begins with samples that a_10.wav ended on."],
        ["Not run, because no sound could be read from the file."],
        ["Comes after a_12.wav, which could not be used, so there was nothing to compare."], [],
        ["Comes after a_14.wav, which is at another sample rate."], [SINGLE]]
    lost = done[2][0][0]
    assert (lost.start, lost.other, lost.other_start) == (0, paths[1], 2.0)
    # the end of a long file is put together from its parts
    in_parts(monkeypatch, 0.5)
    parts = look(paths, Join())
    assert [f for f, _ in parts] == [f for f, _ in done]
    assert all(same(v, b[k]) for (_, a), (_, b) in zip(done, parts) for k, v in a.items())


def smooth(seconds, seed=0):
    """Low enough for a loss to show at the cut."""
    return np.convolve(noise(seconds, level=0.5, seed=seed), np.hanning(80) / 40, "same")


def cut(folder, sound, *names):
    """*sound* in as many files as there are *names*."""
    return [write(folder / name, part, "PCM_24")
            for name, part in zip(names, np.array_split(sound, len(names)))]


def test_another_recording_in_the_folder_is_not_one_that_goes_on(tmp_path):
    paths = cut(tmp_path, smooth(4), "am_1.wav", "am_2.wav") + cut(
        tmp_path, smooth(6, seed=1), "pm.wav", "pm (2).wav", "pm-3.wav")
    # the numbers are of the name, and the 3 of MP3 is not
    paths = in_order(reversed(paths))
    assert [Path(p).name for p in paths] == [
        "am_1.wav", "am_2.wav", "pm.wav", "pm (2).wav", "pm-3.wav"]
    done = run_checks(paths, [Join()])
    assert [c.verdict() for c in done.files] == [NOT_CHECKED, PASS, NOT_CHECKED, PASS, PASS]
    assert not done.about
    # and where none has a name like another, nothing was held against anything
    done = run_checks([paths[0], paths[2]], [Join()])
    assert [f.text for f in done.about["join"].findings] == [ALONE]


ALONE = ("Nothing was compared: no two files that follow each other in one folder have names that "
         "differ only by the last number or a time.")
SINGLE = ("Nothing to compare it with: no file before or after it in the same folder has a name that "
          "differs only by the last number or a time.")


@pytest.mark.parametrize("names, compared", [
    # two days, two takes and two microphones
    (("day1_01.wav", "day1_02.wav", "day2_01.wav", "day2_02.wav"), (0, 1, 0, 1)),
    (("S01_1.wav", "S01_2.wav", "S02_1.wav"), (0, 1, 0)),
    # a recorder that writes both, and one with a file for each side
    (("rec_1.mp3", "rec_1.wav", "rec_2.mp3", "rec_2.wav"), (0, 0, 0, 0)),
    (("rec_1_L.wav", "rec_1_R.wav", "rec_2_L.wav", "rec_2_R.wav"), (0, 0, 0, 0)),
    # a time is one number, however many it is written in
    (("20261223_095959.wav", "20261223_100959.wav", "20261224_101959.wav"), (0, 1, 1)),
    (("mic 2026-12-23 09-59-59.WAV", "mic 2026-12-23 10-09-59.wav"), (0, 1)),
    # and beside it no other number may differ
    (("mic1_20261223_101500.wav", "mic1_20261223_101505.wav",
      "mic2_20261223_101500.wav", "mic2_20261223_101505.wav"), (0, 1, 0, 1)),
    (("rec_001_20261223_101500.wav", "rec_002_20261223_101505.wav"), (0, 0))],
    ids=lambda v: v[0] if type(v[0]) is str else "")
def test_which_files_are_one_recording(tmp_path, names, compared):
    paths = []
    for i, name in enumerate(names):
        paths.append(str(tmp_path / name))
        sf.write(paths[-1], smooth(2, seed=i), SR)
    assert in_order(paths) == paths
    done = run_checks(paths, [Join()])
    assert [c.outcomes["join"].done for c in done.files] == [bool(c) for c in compared]
    assert [c.verdict() for c in done.files] == [LOOK if c else NOT_CHECKED for c in compared]
    # the first of a recording is held against the one after it, and says nothing of itself
    alone = [not any(compared[i:i + 2]) for i in range(len(paths))]
    assert ["single" in {f.kind for f in c.findings} for c in done.files] == alone
    assert [f.text for o in done.about.values() for f in o.findings] == (
        [] if any(compared) else [ALONE])


@pytest.mark.parametrize("hz, sr", [(440, 48000), (440, 44100), (50, 48000), (997, 48000),
                                    (1000, 8000)])
def test_a_test_tone_comes_round_again(tmp_path, hz, sr):
    """440 Hz is the same to the last bit after 1200 samples at 48 kHz."""
    y = 0.25 * np.sin(2 * np.pi * hz * np.arange(8 * sr) / sr)
    paths = [write(tmp_path / f"tone_{i}.wav", part, sr=sr) for i, part in enumerate(
        (y[:4 * sr], y[4 * sr:]))]
    assert recordings.survey.join(*(sf.read(p)[0] for p in paths))[1]       # found, all the same
    assert not look(paths, Join())[1][0]


def test_what_is_the_same_by_chance_is_no_repeat(tmp_path):
    """Pauses in 8 bits are zeros but for a step here and there, and a test tone
    comes round again."""
    t = np.arange(4 * SR) / SR
    buzz = 0.15 * sum(np.sin(2 * np.pi * 140 * k * t) / k for k in range(1, 20))
    buzz *= (t > 1) & (t < 3)
    calls = [write(tmp_path / f"call_{i}.wav",
                   np.round((buzz + noise(4, level=0.2 / 128, seed=i)) * 128) / 128, "PCM_U8")
             for i in range(6)]
    tone = np.round(8192 * np.sin(2 * np.pi * np.arange(6 * SR) / 8)) / 32768
    tones = cut(tmp_path, tone, "tone_1.wav", "tone_2.wav")
    for paths in (calls, tones):
        done = look(paths, Join())
        assert not [f for findings, _ in done for f in findings if f.kind == "again"]
        # the table has what the survey has
        rows = run_survey(paths, seams=True)
        assert [v.get("repeats", False) for _, v in done] == [r.repeats for r in rows]
        assert any(r.repeats for r in rows)
    # a hundred samples that were written twice are one
    y = smooth(4)
    paths = [write(tmp_path / "twice_1.wav", y[:2 * SR], "PCM_24"),
             write(tmp_path / "twice_2.wav", y[2 * SR - 100:], "PCM_24")]
    findings, _ = look(paths, Join())[1]
    assert [f.kind for f in findings] == ["again"] and verdict(findings) == LOOK


def test_the_first_of_a_folder_is_held_against_nothing(tmp_path):
    """Not even for the table, and the survey has nothing there either."""
    y = smooth(3)
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    paths = cut(tmp_path, y, "a/take_1.wav", "a/take_2.wav", "b/take_3.wav")
    done = run_checks(paths, [Join()])
    assert [bool(c.outcomes["join"].values) for c in done.files] == [False, True, False]
    assert [c.verdict() for c in done.files] == [NOT_CHECKED, PASS, NOT_CHECKED]


def test_files_with_no_neighbours_are_not_said_to_join(tmp_path):
    paths = []
    for name in "ab":
        (tmp_path / name).mkdir()
        paths.append(write(tmp_path / name / "take.wav", noise(0.5)))
    done = run_checks(paths, [Join()])
    assert [f.text for f in done.about["join"].findings] == [ALONE]
    assert [c.verdict() for c in done.files] == [NOT_CHECKED] * 2
    paths.append(write(tmp_path / "b" / "take_2.wav", noise(0.5)))
    done = run_checks(paths, [Join()])
    assert not done.about
    assert [c.verdict() for c in done.files] == [NOT_CHECKED, NOT_CHECKED, LOOK]


def test_a_file_with_nothing_to_hold_it_against_does_not_pass(tmp_path):
    """Not with what the other checks say of it alone. A recording in two files is held
    together in one place, and that is both of them."""
    paths = cut(tmp_path, smooth(3), "take_1.wav", "take_2.wav")
    paths.append(write(tmp_path / "z.wav", noise(1)))
    done = run_checks(paths, [Tones(), Join()])
    assert [c.verdict() for c in done.files] == [PASS, PASS, UNSURE]
    assert [f.text for f in done.files[2].findings] == [SINGLE]
    # and what is wrong with it goes first
    sf.write(paths[2], np.zeros(SR), SR)
    assert run_checks(paths, [Tones(), Join()]).files[2].verdict() == "unusable"


def test_files_go_by_the_numbers_in_their_names():
    names = ["b/rec_1.wav", "a/x/rec_1.wav", "a/rec_10.wav", "a/rec_9.wav", "a/Rec_1.wav",
             "a/y.wav", "a10/1.wav", "a9/1.wav"]
    assert in_order(names) == ["a/Rec_1.wav", "a/rec_9.wav", "a/rec_10.wav", "a/y.wav",
                               "a/x/rec_1.wav", "a9/1.wav", "a10/1.wav", "b/rec_1.wav"]
    # many programs number the second one first
    names = ["take.wav", "take.mp3", "take (2).wav", "take (10).wav"]
    assert in_order(names[::-1]) == ["take.mp3", "take.wav", "take (2).wav", "take (10).wav"]


def test_a_file_that_changed_since_the_list_was_made(tmp_path):
    from kudiostudio.session import file_digest
    day = tmp_path / "day 1"
    day.mkdir()
    paths = [write(day / f"{name}.wav", noise(0.2, seed=i)) for i, name in enumerate("abcd")]
    (day / "broken.wav").write_bytes(b"not audio")
    paths.append(str(day / "broken.wav"))
    sums = [file_digest(p) for p in paths]
    listed = tmp_path / "all.sha256"
    listed.write_text("\n".join([
        "# made by hand", f"{sums[0]}  day 1/a.wav", f"{'0' * 64} *./day 1/b.wav",
        # as sha256sum has a name with backslashes, and a day 2 that has a c too
        f"\\{sums[2].upper()} *day 1\\\\c.wav",
        f"{'1' * 64}  day 2/c.wav", f"{sums[4]}  broken.wav"]), encoding="utf-8")
    done = run_checks(paths, [Changed({"sums": str(listed)})])
    assert [[f.kind for f in c.findings if f.check == "changed"] for c in done.files] == [
        [], ["changed"], [], ["unlisted"], []]
    assert done.files[0].outcomes["changed"].values == {"sha256": sums[0]}
    # what the folder lacks belongs to no file
    assert [f.text for f in done.about["changed"].findings] == [
        "day 2/c.wav is in the list and not here."]

    (tmp_path / "empty.txt").write_text("nothing here")
    for name, said in (("empty.txt", "There is no SHA256 sum in that list."),
                       ("gone.txt", "The SHA256 list could not be opened."),
                       ("", "Choose the SHA256 list first.")):
        chosen = str(tmp_path / name) if name else ""
        assert Changed({"sums": chosen}).missing(5) == said


class Listed:
    """Recordings in folders, and what is said of each against a list."""

    def __init__(self, root):
        self.root, self.sums = root, {}

    def add(self, *names):
        for name in names:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            write(path, noise(0.05, seed=len(self.sums)))
            self.sums[name] = recordings.file_digest(path)
        return self

    def change(self, name):
        write(self.root / name, noise(0.05, seed=99))

    def against(self, where, lines, encoding="utf-8"):
        listed = self.root / where
        listed.parent.mkdir(parents=True, exist_ok=True)
        listed.write_text("".join(f"{s}  {name}\n" for s, name in lines), encoding=encoding)
        here = [n for n in self.sums if (self.root / n).exists()]
        done = run_checks([str(self.root / n) for n in here], [Changed({"sums": str(listed)})])
        said = {n: "".join(f.kind for f in c.findings if f.check == "changed")
                for n, c in zip(here, done.files)}
        return said, [f.other for f in done.about["changed"].findings]


@pytest.mark.parametrize("names, about", [
    (("a_1.wav", "a_2.wav", "a_3.wav"), []), (("a.wav", "b.wav", "c.wav"), [ALONE])],
    ids=["neighbours", "none"])
def test_after_a_stop_the_neighbours_that_were_read_have_been_compared(tmp_path, names, about):
    """So it is not among the unfinished at the top, and the lines of the files say the same.
    That there are none is in the names, and holds after a stop as well."""
    paths, stages = cut(tmp_path, noise(3), *names), []
    done = run_checks(paths, [Join(), Repeats()], stop=lambda: len(stages) == 3,
                      progress=lambda *at: stages.append(at))
    assert done.stopped and len(done.files) == 2 and done.undone == ["Repeated passages"]
    assert [f.text for o in done.about.values() for f in o.findings] == about
    assert [f.text for f in done.files[1].findings] == [
        *([SINGLE] if about else []), ("Stopped" if about else "Nothing found, but stopped")
        + " before this was done: Repeated passages."]


def test_a_stop_before_the_list_was_gone_through_says_so(tmp_path):
    """Every file is where the list has it and has passed, and one is gone."""
    files = Listed(tmp_path).add("a.wav", "b.wav", "c.wav")
    listed = tmp_path / "l.sha256"
    listed.write_text("".join(f"{s}  {name}\n" for name, s in files.sums.items()))
    (tmp_path / "c.wav").unlink()
    here, stages = [str(tmp_path / n) for n in ("a.wav", "b.wav")], []

    def run(stop):
        return run_checks(here, [Repeats({"least": 0.1}), Changed({"sums": str(listed)})],
                          progress=lambda stage, *at: stages.append(stage), stop=stop)
    done = run(lambda: Changed.title in stages)
    assert done.stopped and done.undone == ["Changed since the list"]
    assert [c.verdict() for c in done.files] == ["pass", "pass"] and not done.about
    done = run(lambda: False)
    assert not done.undone and [f.other for f in done.about["changed"].findings] == ["c.wav"]


def test_a_list_is_about_the_folder_it_is_in(tmp_path):
    files = Listed(tmp_path).add("day 1/a.wav", "day 1/b.wav", "day 2/a.wav")
    lines = [(files.sums["day 1/a.wav"], "a.wav"), (files.sums["day 1/b.wav"], "b.wav")]
    good = {"day 1/a.wav": "", "day 1/b.wav": "", "day 2/a.wav": "unlisted"}
    assert files.against("day 1/l.sha256", lines) == (good, [])
    files.change("day 1/a.wav")
    assert files.against("day 1/l.sha256", lines) == ({**good, "day 1/a.wav": "changed"}, [])
    (tmp_path / "day 1/a.wav").unlink()
    del good["day 1/a.wav"]
    assert files.against("day 1/l.sha256", lines) == (good, ["a.wav"])
    # one that was only moved is still the file in the list
    (tmp_path / "day 1/b.wav").replace(tmp_path / "day 2/b.wav")
    files.add("day 1/c.wav")
    files.sums["day 2/b.wav"] = files.sums["day 1/b.wav"]
    assert files.against("day 1/l.sha256", [*lines, (files.sums["day 1/c.wav"], "c.wav")]) == (
        {"day 2/a.wav": "unlisted", "day 1/c.wav": "", "day 2/b.wav": ""}, ["a.wav"])


def test_a_list_kept_somewhere_else(tmp_path):
    files = Listed(tmp_path).add("rec/day 1/a.wav", "rec/day 2/a.wav", "rec/day 2/b.wav")
    one, two, b = files.sums.values()
    assert files.against("lists/l.txt", [(one, "day 1/a.wav"), (two, "day 2/a.wav")]) == (
        dict(zip(files.sums, ("", "", "unlisted"))), [])
    # with nothing but the names, the sums tell the two of them apart
    assert files.against("lists/l.txt", [(one, "a.wav"), (b, "b.wav")]) == (
        dict(zip(files.sums, ("", "unlisted", ""))), [])
    assert files.against("lists/l.txt", [(one, "a.wav"), (two, "a.wav")])[0] == (
        dict(zip(files.sums, ("", "", "unlisted"))))
    # until the one that is meant has changed: it can be either
    files.change("rec/day 1/a.wav")
    assert files.against("lists/l.txt", [(one, "a.wav"), (b, "b.wav")]) == (
        dict(zip(files.sums, ("alike", "alike", ""))), [])
    assert files.against("lists/l.txt", [(one, "a.wav"), (two, "a.wav")])[0] == (
        dict(zip(files.sums, ("alike", "", "unlisted"))))


def test_a_list_that_moved_still_tells_what_changed(tmp_path):
    files = Listed(tmp_path).add("day 1/a.wav", "day 1/b.wav")
    lines = [(s, name[-5:]) for name, s in files.sums.items()]
    files.change("day 1/b.wav")
    assert files.against("lists/l.txt", lines) == (
        {"day 1/a.wav": "", "day 1/b.wav": "changed"}, [])


def test_with_no_sum_met_a_name_is_not_enough_to_say_it_changed(tmp_path):
    """A list of day 1, whose files are gone, against the one day 2 has of that name."""
    files = Listed(tmp_path).add("day 2/a.wav", "day 2/c.wav")
    assert files.against("day 1/l.txt", [("0" * 64, "a.wav"), ("1" * 64, "b.wav")]) == (
        {"day 2/a.wav": "perhaps", "day 2/c.wav": "unlisted"}, ["b.wav"])


@pytest.mark.parametrize("root", ["D:\\rec", "/home/me/rec", None])
def test_a_list_of_whole_paths(tmp_path, root):
    """Of a folder that has moved since, or is where it was."""
    files = Listed(tmp_path).add("day 1/a.wav", "day 2/a.wav", "day 2/b.wav")
    lines = [(s, f"{root or tmp_path}/{name}") for name, s in files.sums.items()]
    assert files.against("l.txt", lines) == (dict.fromkeys(files.sums, ""), [])
    files.change("day 2/a.wav")
    (tmp_path / "day 2/b.wav").unlink()
    assert files.against("lists/l.txt", lines) == (
        {"day 1/a.wav": "", "day 2/a.wav": "changed"}, [lines[2][1]])


@pytest.mark.parametrize("other", ["E:/rec/c.wav", "//localhost/none/rec/c.wav"])
def test_a_list_of_whole_paths_on_two_drives(tmp_path, other):
    """They have no folder in common, so each name keeps its drive, and that is a step
    more than there are folders above the file."""
    files = Listed(tmp_path).add("day 1/a.wav", "day 1/b.wav")
    lines = [(s, str(tmp_path / name)) for name, s in files.sums.items()] + [("0" * 64, other)]
    assert files.against("lists/l.txt", lines) == (dict.fromkeys(files.sums, ""), [other])
    files.change("day 1/b.wav")
    assert files.against("lists/l.txt", lines) == (
        {"day 1/a.wav": "", "day 1/b.wav": "changed"}, [other])


def test_a_list_with_a_whole_path_beside_a_bare_name(tmp_path):
    """Made in two goes: once for the whole path, and once from inside the folder."""
    files = Listed(tmp_path).add("day 1/a.wav", "day 1/b.wav")
    a, b = files.sums.values()
    lines = [(a, str(tmp_path / "day 1/a.wav")), (b, "b.wav")]
    assert files.against("day 1/l.txt", lines) == (dict.fromkeys(files.sums, ""), [])
    # both ways of writing it are of the one file, which has either sum
    lines += [(b, str(tmp_path / "day 1/b.wav")), ("0" * 64, "a.wav")]
    assert files.against("day 1/l.txt", lines) == (dict.fromkeys(files.sums, ""), [])
    # and one in another folder that was not chosen is there all the same
    lines.append((files.add("day 2/c.wav").sums.pop("day 2/c.wav"), str(tmp_path / "day 2/c.wav")))
    assert files.against("day 1/l.txt", lines) == (dict.fromkeys(files.sums, ""), [""])


def test_a_file_with_a_whole_path_beside_a_bare_name_can_have_changed(tmp_path):
    """The file is where its line says, so it is that one, and it is not what it was."""
    files = Listed(tmp_path).add("day 1/a.wav", "day 1/b.wav", "day 2/c.wav")
    a, b, c = files.sums.values()
    lines = [(a, str(tmp_path / "day 1/a.wav")), (b, "b.wav"),
             (c, str(tmp_path / "day 2/c.wav"))]
    files.change("day 1/a.wav")
    files.change("day 2/c.wav")
    assert files.against("day 1/l.txt", lines) == (
        {"day 1/a.wav": "changed", "day 1/b.wav": "", "day 2/c.wav": "changed"}, [])


def test_a_list_that_was_added_to(tmp_path):
    files = Listed(tmp_path).add("a.wav", "b.wav")
    a, b = files.sums.values()
    for older in (a, "0" * 64):
        lines = [(older, "a.wav"), (b, "b.wav"), (a, "a.wav")]
        assert files.against("l.sha256", lines) == ({"a.wav": "", "b.wav": ""}, [])


def test_a_file_that_cannot_be_read_now_is_still_here(tmp_path, monkeypatch):
    files = Listed(tmp_path).add("a.wav")

    def locked(*a):
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(recordings, "file_digest", locked)
    assert files.against("l.sha256", [(files.sums["a.wav"], "a.wav")]) == (
        {"a.wav": "failed"}, [])


def test_a_list_that_powershell_wrote(tmp_path):
    files = Listed(tmp_path).add("\u9304\u97f3.wav")
    lines = [(s, name) for name, s in files.sums.items()]
    assert files.against("l.sha256", lines, "utf-16") == (dict.fromkeys(files.sums, ""), [])


@pytest.mark.skipif(os.name != "nt", reason="the encoding of the system is one of Windows")
def test_a_list_in_the_encoding_of_the_system(tmp_path):
    """What Set-Content writes in Windows PowerShell."""
    try:
        name = "\u9304\u97f3.wav"
        name.encode("mbcs", "strict")
    except UnicodeEncodeError:
        name = "\u00e9t\u00e9.wav"
    files = Listed(tmp_path).add(name)
    assert files.against("l.sha256", [(files.sums[name], name)], "mbcs") == ({name: ""}, [])


def test_a_recording_chosen_as_the_list_is_told(tmp_path):
    path = write(tmp_path / "take.wav", noise(1))
    assert Changed({"sums": path}).missing(1) in (
        "There is no SHA256 sum in that list.", "The SHA256 list cannot be read as text.")


@pytest.mark.parametrize("line", [
    "SHA256 ({name}) = {sum}", "SHA256({name})= {sum}", "SHA2-256({name})= {sum}",
    "{sum}\t{name}", "{sum} {name}"])
def test_a_list_that_another_program_made(tmp_path, line):
    files = Listed(tmp_path).add("a (1).wav", "b.wav")
    files.change("b.wav")
    listed = tmp_path / "l.sha256"
    listed.write_text("".join(line.format(name=n, sum=s) + "\n" for n, s in files.sums.items()))
    done = run_checks([str(tmp_path / n) for n in files.sums], [Changed({"sums": str(listed)})])
    assert [c.verdict() for c in done.files] == [PASS, UNUSABLE]
    assert not done.about["changed"].findings


def test_lines_that_are_not_understood_are_counted(tmp_path):
    files = Listed(tmp_path).add("a.wav", "b.wav")
    a, b = files.sums.values()
    listed = tmp_path / "l.sha256"
    table = f"SHA256          {b.upper()}       C:\\rec\\b.wav\n"        # Get-FileHash
    listed.write_text(f"{a}  a.wav\n{table}")
    done = run_checks([str(tmp_path / n) for n in files.sums], [Changed({"sums": str(listed)})])
    assert [c.verdict() for c in done.files] == [PASS, LOOK]
    (found,) = done.about["changed"].findings
    assert (found.verdict, found.text) == (
        UNSURE, "Lines with a SHA256 that are not understood: 1.")
    listed.write_text(table)
    assert Changed({"sums": str(listed)}).missing(1) == (
        "No line with a SHA256 in that list is understood.")


def test_what_is_there_but_was_not_chosen_is_not_gone(tmp_path):
    """sha256sum * has the notes as well, and the list itself."""
    files = Listed(tmp_path).add("a.wav", "day 2/b.wav")
    (tmp_path / "notes.txt").write_text("take 1 is good")
    a, b = files.sums.values()
    lines = [(a, "a.wav"), (b, "day 2/b.wav"), ("0" * 64, "notes.txt"), ("1" * 64, "l.sha256"),
             ("2" * 64, "c.wav")]
    listed = tmp_path / "l.sha256"
    listed.write_text("".join(f"{s}  {n}\n" for s, n in lines))
    done = run_checks([str(tmp_path / "a.wav")], [Changed({"sums": str(listed)})])
    assert done.files[0].verdict() == PASS
    assert [(f.verdict, f.text) for f in done.about["changed"].findings] == [
        (LOOK, "c.wav is in the list and not here."),
        (NOTE, "In the list and here, but not chosen: 3.")]
    assert [f.name for f in done.about["changed"].findings] == [
        "changed.gone", "changed.not-chosen"]


@pytest.mark.parametrize("whole", [False, True])
def test_what_was_not_chosen_is_looked_for_beside_what_was(tmp_path, whole):
    """The list is kept elsewhere, or the folder has moved since."""
    files = Listed(tmp_path).add("rec/day 1/a.wav", "rec/day 2/b.wav")
    (tmp_path / "rec/notes.txt").write_text("take 1 is good")
    (tmp_path / "rec/day 1/c.wav").write_bytes(b"")
    a, _ = files.sums.values()
    names = ["day 1/a.wav", "day 2/b.wav", "day 1/c.wav", "notes.txt", "day 2/c.wav"]
    listed = tmp_path / "lists" / "l.txt"
    listed.parent.mkdir()
    listed.write_text("".join(f"{a if i == 0 else str(i) * 64}  {'E:/old/' * whole}{name}\n"
                              for i, name in enumerate(names)))
    done = run_checks([str(tmp_path / "rec/day 1/a.wav")], [Changed({"sums": str(listed)})])
    assert done.files[0].verdict() == PASS
    assert [(f.kind, f.value) for f in done.about["changed"].findings] == [
        ("gone", None), ("not-chosen", 3)]


def test_what_lies_beside_the_list_is_there_though_nothing_matched(tmp_path):
    """The only file that was chosen has changed, so no other tells where to look."""
    files = Listed(tmp_path).add("a.wav", "b.wav")
    listed = tmp_path / "l.sha256"
    listed.write_text("".join(f"{s}  {name}\n" for name, s in files.sums.items()))
    files.change("a.wav")
    done = run_checks([str(tmp_path / "a.wav")], [Changed({"sums": str(listed)})])
    assert [f.kind for f in done.files[0].findings] == ["changed"]
    assert [f.kind for f in done.about["changed"].findings] == ["not-chosen"]


def test_stop_takes_hold_while_the_rest_of_a_list_is_looked_for(tmp_path):
    files = Listed(tmp_path).add("a.wav")
    listed = tmp_path / "l.sha256"
    listed.write_text(f"{files.sums['a.wav']}  a.wav\n" + "".join(
        f"{i:064x}  gone_{i}.wav\n" for i in range(500)))
    heard = []
    done = run_checks([str(tmp_path / "a.wav")], [Changed({"sums": str(listed)})],
                      progress=lambda *at: heard.append(at), stop=lambda: len(heard) > 100)
    assert done.stopped and "changed" not in done.about
    assert heard[-1][0] == "Changed since the list" and heard[-1][2] == 501


def test_stop_takes_hold_while_a_long_file_is_summed(tmp_path):
    listed = tmp_path / "l.sha256"
    listed.write_text(f"{'0' * 64}  take.wav\n")
    asked = []
    for seconds in (1, 600):
        path = write(tmp_path / "take.wav", np.zeros(seconds * SR))
        asked.append(0)

        def stop():
            asked[-1] += 1
        run_checks([path], [Changed({"sums": str(listed)})], stop=stop)
    assert asked[1] >= asked[0] + 5


def test_stop_takes_hold_while_the_list_is_read(tmp_path):
    """Any file can be chosen for it, a table of 300 MB too."""
    listed = tmp_path / "l.sha256"
    listed.write_text("".join(f"{i:064x}  gone_{i}.wav\n" for i in range(5000)))
    asked = []
    done = run_checks([write(tmp_path / "a.wav", noise(0.1))], [Changed({"sums": str(listed)})],
                      stop=lambda: asked.append(1) or len(asked) >= 100)
    assert done.stopped and not done.files and len(asked) == 100


def checked(root, *names):
    """A second of noise in each of *names* under *root*, as `run_checks` leaves them."""
    for i, name in enumerate(names):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        write(root / name, noise(1, seed=i))
    paths = [str(root / name) for name in names]
    return [c.take for c in run_checks(paths, [Format({"rate": SR})]).files]


def test_a_list_that_was_saved_is_one_that_is_understood(tmp_path):
    takes = checked(tmp_path, "day 1/a.wav", "day 2/a.wav", "歌 (1).wav")
    listed = tmp_path / "list.sha256"
    heard = []
    assert recordings.write_sums(str(listed), takes, lambda *at: heard.append(at)) == {}
    # as sha256sum has it, which wants no \r and no \ there
    assert listed.read_bytes().decode("utf-8") == "".join(
        f"{recordings.file_digest(t.path)}  {n}\n"
        for t, n in zip(takes, ("day 1/a.wav", "day 2/a.wav", "歌 (1).wav")))
    assert heard == [(0, 3, "a.wav"), (1, 3, "a.wav"), (2, 3, "歌 (1).wav")]
    paths = [t.path for t in takes]
    done = run_checks(paths, [Changed({"sums": str(listed)})])
    assert [c.verdict() for c in done.files] == [PASS] * 3
    assert done.about["changed"].findings == ()
    write(paths[1], noise(1, seed=9))
    done = run_checks(paths, [Changed({"sums": str(listed)})])
    assert [c.verdict() for c in done.files] == [PASS, UNUSABLE, PASS]


def test_what_is_not_what_was_checked_is_not_in_the_list(tmp_path):
    names = ["a.wav", "longer.wav", "same size.wav", "gone.wav", "back.wav", "y/b.wav"]
    takes = checked(tmp_path, *names)
    # by a program that puts the time back as it was
    was = os.stat(takes[1].path)
    write(takes[1].path, noise(2))
    os.utime(takes[1].path, ns=(was.st_atime_ns, was.st_mtime_ns))
    write(takes[2].path, noise(1, seed=9))
    os.utime(takes[2].path, (1, 1))
    os.remove(takes[3].path)
    # it was on a drive that came loose
    takes[4] = dataclasses.replace(takes[4], modified=None, size=None)
    listed = tmp_path / "list.sha256"
    left = recordings.write_sums(str(listed), takes)
    assert [line.split("  ")[1] for line in listed.read_text("utf-8").splitlines()] == [
        "a.wav", "y/b.wav"]
    assert left == {takes[1].path: "changed", takes[2].path: "changed",
                    takes[3].path: "unread", takes[4].path: "unseen"}


def test_a_file_that_is_written_to_while_it_is_summed_is_left_out(tmp_path, monkeypatch):
    (take,) = checked(tmp_path, "a.wav")

    def digest(path, halt):
        with open(path, "ab") as f:
            f.write(bytes(10))
        return "0" * 64
    monkeypatch.setattr(recordings, "file_digest", digest)
    left = recordings.write_sums(str(tmp_path / "list.sha256"), [take])
    assert left == {take.path: "changed"} and not (tmp_path / "list.sha256").exists()


def test_a_list_that_is_there_stays_until_there_is_another(tmp_path):
    (take,) = checked(tmp_path, "a.wav")
    listed = tmp_path / "list.sha256"
    listed.write_text("the last one")

    def halt():
        raise checks.Stopped
    with pytest.raises(checks.Stopped):
        recordings.write_sums(str(listed), [take], halt=halt)
    os.utime(take.path, (1, 1))
    assert len(recordings.write_sums(str(listed), [take])) == 1
    assert listed.read_text() == "the last one"


def test_a_sum_that_the_check_took_is_not_taken_again(tmp_path, monkeypatch):
    takes = checked(tmp_path, "a.wav", "b.wav", "c.wav")
    known = {t.path: recordings.file_digest(t.path) for t in takes[:2]}
    os.utime(takes[1].path, (1, 1))
    read, digest = [], recordings.file_digest
    monkeypatch.setattr(recordings, "file_digest",
                        lambda path, halt: read.append(path) or digest(path, halt))
    listed = tmp_path / "list.sha256"
    left = recordings.write_sums(str(listed), takes, known=known)
    assert read == [takes[2].path]
    assert left == {takes[1].path: "changed"}
    assert listed.read_text("utf-8").splitlines() == [
        f"{known[takes[0].path]}  a.wav", f"{digest(takes[2].path)}  c.wav"]


def test_one_file_that_was_chosen_twice_is_one(tmp_path):
    a, b = (write(tmp_path / name, noise(1)) for name in ("a.wav", "b.wav"))
    other_way = os.path.join(str(tmp_path), "x", "..", "a.wav").replace("\\", "/")
    assert recordings.once([a, other_way, b, a]) == [a, b]
    if os.name == "nt":
        assert recordings.once([a, b, a.upper().replace("\\", "/")]) == [a, b]
    # and two that are not there are as many as are named
    gone = str(tmp_path / "gone.wav")
    assert recordings.once([gone, gone.replace("gone", "GONE")]) == [
        gone, gone.replace("gone", "GONE")]


def test_only_the_detectors_that_are_here_can_be_chosen(monkeypatch):
    for silero, there in ((False, ["kudio"]), (True, ["kudio", "silero"])):
        monkeypatch.setattr(recordings.survey, "silero_available", lambda silero=silero: silero)
        (detector,) = Speech.describe()["params"]
        assert [value for value, _ in detector["choices"]] == there
    assert detector["choices"] == [["kudio", "kudio's rules"], ["silero", "Silero VAD"]]
    # where the values are words, they are their own names
    assert Format.describe()["params"][2]["choices"][:2] == ["any", "16-bit"]


@pytest.mark.parametrize("names, said", [
    (["rec/a.wav", "rec/b.wav"], ["a.wav", "b.wav"]),
    (["rec/1/a.wav", "rec/2/a.wav"], ["1/a.wav", "2/a.wav"])])
def test_a_list_saved_somewhere_else_gives_no_folder_away(tmp_path, names, said):
    takes = checked(tmp_path, *names)
    (tmp_path / "desk").mkdir()
    listed = tmp_path / "desk" / "list.sha256"
    recordings.write_sums(str(listed), takes)
    assert [line.split("  ")[1] for line in listed.read_text("utf-8").splitlines()] == said
    done = run_checks([t.path for t in takes], [Changed({"sums": str(listed)})])
    assert [c.verdict() for c in done.files] == [PASS] * 2


@pytest.mark.skipif(os.name != "nt", reason="there are drives in Windows alone")
def test_files_on_two_drives_have_whole_paths():
    apart = ["D:\\rec\\a.wav", "E:\\b.wav"]
    assert recordings.sums_from("C:\\desk\\list.sha256", apart) == ""
    assert recordings.names_from("", apart) == ["D:/rec/a.wav", "E:/b.wav"]
    one = ["C:\\rec\\1\\a.wav"]
    assert recordings.sums_from("c:\\Rec\\list.sha256", one) == "c:\\Rec"
    assert recordings.names_from("c:\\Rec", one) == ["1/a.wav"]


def test_a_saved_set_of_checks_has_no_path_in_it(tmp_path):
    made = [c({"sums": str(tmp_path / "l.sha256")} if c is Changed else {}) for c in CHECKS]
    saved = json.dumps([c.saved() for c in made])
    assert "sha256" not in saved and tmp_path.name not in saved
    again = Changed(json.loads(saved)[-1]["settings"])
    assert again.missing(1) == "Choose the SHA256 list first."


def test_a_folder_that_was_renamed_still_has_what_is_in_the_list(tmp_path):
    files = Listed(tmp_path).add("day 1 copy/a.wav", "day 1 copy/b.wav")
    a, _ = files.sums.values()
    (tmp_path / "l.sha256").write_text(f"{a}  day 1/a.wav\n{'0' * 64}  day 1/b.wav\n")
    done = run_checks([str(tmp_path / n) for n in files.sums],
                      [Changed({"sums": str(tmp_path / "l.sha256")})])
    (same_as,), (other,) = (c.findings for c in done.files)
    # the name alone: the rest of it can be somebody's own folder
    assert (same_as.verdict, same_as.text, same_as.other) == (
        NOTE, "The same as a.wav in the list, under another name or in another folder.",
        "day 1/a.wav")
    assert (other.kind, other.verdict) == ("unlisted", LOOK)
    assert [f.other for f in done.about["changed"].findings] == ["day 1/b.wav"]
    # a file that is where the list says and holds another one has changed
    (tmp_path / "day 1").mkdir()
    write(tmp_path / "day 1/b.wav", noise(0.05, seed=0))
    done = run_checks([str(tmp_path / "day 1/b.wav")],
                      [Changed({"sums": str(tmp_path / "l.sha256")})])
    assert done.files[0].verdict() == UNUSABLE


def test_two_names_with_one_sum_are_two_files(tmp_path):
    files = Listed(tmp_path).add("day 1 copy/a.wav", "day 1 copy/a_copy.wav")
    a = files.sums["day 1 copy/a.wav"]
    write(tmp_path / "day 1 copy/a_copy.wav", noise(0.05, seed=0))
    listed = tmp_path / "l.sha256"
    listed.write_text(f"{a}  day 1/a.wav\n{a}  day 1/a_copy.wav\n")
    both = [str(tmp_path / name) for name in files.sums]
    for paths, gone in ((both, []), (both[:1], ["day 1/a_copy.wav"])):
        done = run_checks(paths, [Changed({"sums": str(listed)})])
        assert [c.verdict() for c in done.files] == [PASS] * len(paths)
        assert [f.other for f in done.about["changed"].findings] == gone


def test_a_copy_goes_by_the_name_that_no_file_here_has(tmp_path):
    """The other name is that of the file it was copied from, which is here too."""
    files = Listed(tmp_path).add("day 1/a.wav")
    a = files.sums["day 1/a.wav"]
    files.sums["renamed.wav"] = a
    (tmp_path / "renamed.wav").write_bytes((tmp_path / "day 1/a.wav").read_bytes())
    assert files.against("l.sha256", [(a, "day 1/a.wav"), (a, "day 1/a_copy.wav")]) == (
        {"day 1/a.wav": "", "renamed.wav": "elsewhere"}, [])


def test_every_file_that_is_gone_is_named(tmp_path):
    files = Listed(tmp_path).add("a.wav")
    lines = [(files.sums["a.wav"], "a.wav")] + [(f"{i:064x}", f"gone_{i}.wav") for i in range(150)]
    assert files.against("l.sha256", lines) == ({"a.wav": ""}, [name for _, name in lines[1:]])


def test_a_file_that_nothing_was_checked_in_has_not_passed(tmp_path):
    path = write(tmp_path / "take.wav", noise(0.5))
    for made in ([Level()], []):
        made.append(Changed({"sums": str(tmp_path / "gone.sha256")}))
        done = run_checks([path], made)
        assert done.files[0].verdict() == UNSURE
        for told in (done.files[0].findings, done.about["changed"].findings):
            assert told[-1].text == "The SHA256 list could not be opened."


def repeats(paths, progress=None, **settings):
    """The findings of each file, or its verdict where there are none."""
    done = run_checks([str(p) for p in paths], [Repeats(settings)], progress=progress).files
    return [c.outcomes["repeats"].findings or c.verdict() for c in done]


def told(paths, **settings):
    return [f if isinstance(f, str) else [(g.kind, g.verdict) for g in f]
            for f in repeats(paths, **settings)]


def test_a_copy_of_a_whole_file_is_found_however_short(tmp_path):
    """The passages have a shortest length, and a word is over sooner. A copy in another
    format is one too, and so is one of a recording that is nearly all zeros."""
    word, few = noise(0.4), noise(1, seed=1)[:60]
    quiet = np.round(0.13 * np.random.default_rng(2).standard_normal(4 * SR)) / 32768
    # as whole steps: of floats, libsndfile rounds some another way for FLAC
    paths = [write(tmp_path / name, np.round(32768 * y).astype("i2")) for name, y in (
        ("a.wav", word), ("b.flac", word), ("c.wav", noise(0.4, seed=3)), ("few.wav", few),
        ("few.flac", few), ("quiet.wav", quiet), ("quiet.flac", quiet))]
    copy = [("copy", LOOK)]
    assert told(paths) == [PASS, copy, PASS, [("short", UNSURE)], copy, PASS, copy]
    (found,), = repeats([paths[0], paths[1]])[1:]
    assert (found.text, found.other) == ("The same as a.wav, sample for sample.", paths[0])


def test_what_only_begins_like_another_is_no_copy(tmp_path, monkeypatch):
    """Nor the same samples at another rate, or shared out over two channels."""
    in_parts(monkeypatch, 0.2)
    y, other = noise(0.4), noise(0.4)
    other[-1] = -other[-1]
    first = other.copy()
    first[0] = -first[0]
    paths = [write(tmp_path / "a.wav", y), write(tmp_path / "end.wav", other),
             write(tmp_path / "start.wav", first), write(tmp_path / "slow.wav", y, sr=SR // 2),
             write(tmp_path / "two.wav", y.reshape(-1, 2))]
    assert told(paths) == [PASS] * 5
    assert told([*paths, write(tmp_path / "z.wav", y)])[-1] == [("copy", LOOK)]


@pytest.mark.parametrize("beside", [[], [Dropouts]], ids=["alone", "with a margin"])
def test_a_passage_of_another_file_is_told_with_both_places(tmp_path, monkeypatch, beside):
    in_parts(monkeypatch)
    one, two = noise(5), noise(6, seed=1)
    two[3 * SR:5 * SR] = one[SR:3 * SR]
    paths = [write(tmp_path / "a.wav", one), write(tmp_path / "b.wav", two)]
    done = run_checks(paths, [c() for c in beside] + [Repeats()]).files
    assert done[0].verdict() == PASS
    (found,) = done[1].outcomes["repeats"].findings
    assert (found.kind, found.verdict, found.other) == ("shared", LOOK, paths[0])
    assert (found.start, found.end, found.other_start) == pytest.approx((3, 5, 1), abs=0.001)
    assert (found.value, found.unit, found.threshold) == (pytest.approx(2, abs=0.001), "s", 0.5)
    assert found.text == "The 2.00 s from 0:03 on are also in a.wav, from 0:01 on."


def test_a_passage_that_comes_back_in_the_same_file(tmp_path):
    y = noise(6)
    y[4 * SR:5 * SR] = y[SR:2 * SR]
    path = write(tmp_path / "a.wav", y)
    ((found,),) = repeats([path])
    assert (found.kind, found.verdict, found.other) == ("within", LOOK, path)
    assert found.text == "The 1.00 s from 0:04 on are the same as those from 0:01 on."


def test_a_passage_has_to_be_as_long_as_was_set(tmp_path):
    one, two = noise(3), noise(3, seed=1)
    two[SR:SR + 3200] = one[:3200]              # 0.4 s
    paths = [write(tmp_path / "a.wav", one), write(tmp_path / "b.wav", two)]
    assert told(paths) == [PASS, PASS]
    assert told(paths, least=0.3) == [PASS, [("shared", LOOK)]]


def test_a_file_of_too_few_samples_was_not_looked_through(tmp_path):
    paths = [write(tmp_path / f"{n}.wav", noise(1, seed=n)[:n]) for n in (127, 128)]
    assert told(paths) == [[("short", UNSURE)], PASS]
    assert repeats(paths)[0][0].text == (
        "Only compared as a whole: 127 samples are too few to look for a passage in.")


@pytest.mark.parametrize("sr, seconds, longest", [(1000, 0.1, 1 << 21), (96000, 0.5, 40000)])
def test_a_rate_the_passages_do_not_go_with_ends_it_for_that_file_alone(
        tmp_path, monkeypatch, sr, seconds, longest):
    monkeypatch.setattr(recordings, "PASSAGE", (128, longest))
    y = noise(2)
    pasted = np.concatenate([noise(1, seed=1), y])
    paths = [write(tmp_path / "a.wav", y),
             write(tmp_path / "other.wav", noise(200000 / SR), sr=sr),
             write(tmp_path / "b.wav", pasted)]
    assert told(paths, least=seconds) == [PASS, [("rate", UNSURE)], [("shared", LOOK)]]
    assert f"at {sr} Hz, passages of {seconds} s" in repeats(paths, least=seconds)[1][0].text


def test_a_file_no_passage_has_room_in_passes_at_any_rate(tmp_path, monkeypatch):
    monkeypatch.setattr(recordings, "PASSAGE", (128, 40000))
    assert told([write(tmp_path / "a.wav", noise(0.4), sr=96000)]) == [PASS]


def test_what_is_not_there_any_more_ends_it_for_that_file_alone(tmp_path):
    y = noise(2)
    paths = [write(tmp_path / "a.wav", y), write(tmp_path / "gone.wav", noise(2, seed=1)),
             write(tmp_path / "new.wav", noise(2, seed=2)),
             write(tmp_path / "z.wav", np.append(noise(1, seed=3), y))]

    def meanwhile(stage, done, total, name):
        if name == "z.wav" and not stage:
            Path(paths[1]).unlink(missing_ok=True)
            write(paths[2], noise(3, seed=2))
    unread = [("unread", UNSURE)]
    found = repeats(paths, meanwhile)
    assert [f if isinstance(f, str) else [(g.kind, g.verdict) for g in f] for f in found] == [
        PASS, unread, unread, [("shared", LOOK)]]
    assert found[3][0].other == paths[0]


def test_a_long_mp3_is_compared_as_a_whole_and_that_is_a_note(tmp_path, monkeypatch):
    """It would be decoded whole, and in a folder of meetings each is an hour long. What
    kudio reads in pieces can be of any length."""
    monkeypatch.setattr(recordings, "MOST_DECODED", 2 * SR)
    y = noise(3)
    paths = [str(tmp_path / name) for name in ("a.mp3", "b.mp3", "c.ogg", "d.wav", "e.mp3")]
    for path, seconds in zip(paths, (3, 3, 3, 3, 1)):
        sf.write(path, y[:seconds * SR], SR)
    write(tmp_path / "f.wav", np.append(noise(1, seed=1), y))
    long = [("long", NOTE)]
    assert told([*paths, tmp_path / "f.wav"]) == [
        long, [("copy", LOOK)], long, PASS, PASS, [("shared", LOOK)]]
    done = run_checks(paths[:1], [Repeats()]).files[0]
    assert done.verdict() == PASS and "only compared as a whole" in done.findings[0].text


def with_length(path, at, length):
    """The file at *path* with *length* written over the one in its header."""
    data = bytearray(Path(path).read_bytes())
    data[at:at + len(length)] = length
    Path(path).write_bytes(data)
    return str(path)


@pytest.mark.parametrize("name, at, length", [
    ("a.wav", 40, bytes(4)), ("a.flac", 22, bytes(4)), ("a.flac", 22, (4 * SR).to_bytes(4, "big"))],
    ids=["a WAV with none", "a FLAC with none", "a FLAC with too much"])
def test_a_long_file_whose_header_has_another_length_is_compared_as_a_whole(
        tmp_path, monkeypatch, name, at, length):
    """A recorder that lost its power leaves such a WAV. Without a length to go by it is
    decoded whole, as an MP3 is: ten hours of it would take over ten GB."""
    path = with_length(write(tmp_path / name, noise(3)), at, length)
    monkeypatch.setattr(recordings, "MOST_DECODED", 2 * SR)
    done = run_checks([str(path)], [Repeats()]).files[0]
    (found,) = done.outcomes["repeats"].findings
    assert (found.kind, found.verdict) == ("long", NOTE) and done.take.info.frames == 3 * SR
    assert "if its header has the right length" in found.text


def test_a_long_wav_from_a_program_that_was_piped_is_looked_through(tmp_path, monkeypatch):
    monkeypatch.setattr(recordings, "MOST_DECODED", SR)
    y = noise(2)
    piped = with_length(write(tmp_path / "a.wav", np.append(noise(1, seed=1), y)), 40, b"\xff" * 4)
    assert told([write(tmp_path / "b.wav", y), piped]) == [PASS, [("shared", LOOK)]]


def test_a_flac_that_ends_before_its_header_says_is_not_held_against_the_others(tmp_path):
    # as whole steps: of floats, libsndfile rounds some another way for FLAC
    y = np.round(32768 * noise(2)).astype("i2")
    paths = [write(tmp_path / f"{i}.flac", np.append(np.round(
        32768 * noise(1, seed=i)).astype("i2"), y)) for i in range(1, 5)]
    with_length(paths[0], 22, (4 * SR).to_bytes(4, "big"))
    with_length(paths[1], 22, b"\xff" * 4)
    half = Path(paths[2]).read_bytes()
    Path(paths[2]).write_bytes(half[:len(half) // 2])
    shared = [("shared", LOOK)]
    # the first has none, and is shorter than it says
    assert told([*paths, write(tmp_path / "e.wav", y)]) == [
        LOOK, shared, [("skipped", UNSURE)], shared, shared]


def test_a_long_file_whose_header_cannot_be_read_again_is_compared_as_a_whole(
        tmp_path, monkeypatch):
    path = write(tmp_path / "a.wav", noise(3))
    monkeypatch.setattr(recordings, "MOST_DECODED", 2 * SR)

    def refused(path):
        raise sf.LibsndfileError(2)
    monkeypatch.setattr(recordings.sf, "info", refused)
    take = checks.Take(0, path, kudio.audio_info(path, peak=False))
    check = Repeats()
    check.begin([path], lambda: None)
    assert [f.kind for f in check.conclude(take, []).findings] == ["long"]


def test_a_short_file_without_a_length_is_looked_through(tmp_path):
    y = noise(2)
    paths = [write(tmp_path / "a.wav", y),
             write(tmp_path / "b.wav", np.append(noise(1, seed=1), y))]
    with_length(paths[1], 40, bytes(4))
    assert told(paths) == [PASS, [("shared", LOOK)]]


def test_a_damaged_file_is_not_held_against_the_others(tmp_path):
    y = noise(2)
    bad = noise(2, seed=1)
    bad[5] = np.nan
    (tmp_path / "c.wav").write_bytes(b"RIFF1234")
    paths = [write(tmp_path / "a.wav", y), write(tmp_path / "b.wav", bad, "FLOAT"),
             str(tmp_path / "c.wav"), write(tmp_path / "d.wav", np.append(noise(1, seed=2), y))]
    assert told(paths) == [PASS, [("damaged", UNSURE)], [("skipped", UNSURE)],
                           [("shared", LOOK)]]


def test_two_files_of_one_name_are_told_apart(tmp_path):
    for day in ("day 1", "day 2"):
        (tmp_path / day).mkdir()
    y = noise(2)
    paths = [write(tmp_path / "day 1" / "a.wav", y), write(tmp_path / "day 2" / "a.wav", y),
             write(tmp_path / "day 2" / "b.wav", np.append(noise(1, seed=1), y))]
    texts = [f[0].text for f in repeats(paths)[1:]]
    assert all("day 1/a.wav" in text for text in texts) and len(texts) == 2


def test_looking_for_passages_says_how_far_it_is_and_can_be_stopped(tmp_path):
    paths = [write(tmp_path / f"{i}.wav", noise(2, seed=i)) for i in range(3)]
    heard, stop = [], []

    def progress(stage, done, total, name):
        if stage:
            heard.append((stage, done, total, name))
            stop.append(done == 2)
    repeats(paths, progress)
    assert heard[0][0] == Repeats.title and heard[-1][1:] == (3, 3, "2.wav")
    stop.clear()
    done = run_checks(paths, [Repeats()], progress=progress, stop=lambda: any(stop))
    assert done.stopped and [f.kind for c in done.files for f in c.findings] == ["stopped"] * 3


def alike(tmp_path, n=12, **others):
    """*n* files that sound alike, in two folders, and *others*, by their names."""
    for day in "ab":
        (tmp_path / day).mkdir()
    return [write(tmp_path / f"{'ab'[i % 2]}/{i:02}.wav", noise(1, seed=i)) for i in range(n)] + [
        write(tmp_path / f"{name}.wav", *(y if isinstance(y, tuple) else (y,)))
        for name, y in others.items()]


def against(paths, *made):
    """What `Unlike` says of each of the last files, by name, with the figures; of all of
    them; and the run."""
    done = run_checks(paths, [*made, Unlike()])
    return ({Path(c.take.path).stem: (c.outcomes["unlike"].findings, c.outcomes["unlike"].values)
             for c in done.files}, [f.text for f in done.about["unlike"].findings], done)


def test_what_is_far_from_the_other_files_is_a_note(tmp_path):
    """One of each: turned up, turned down, under what can be measured, and dull."""
    y = noise(1, seed=90)
    paths = alike(tmp_path, loud=4 * y, low=y / 4, faint=(y / 2000, "FLOAT"),
                  dull=(2 * kudio.lowpass(y, SR, 800), "FLOAT"))
    said, about, done = against(paths, Level())
    usual = np.median([kudio.loudness(sf.read(p)[0], SR) for p in paths[:12]])
    assert about == [f"Loudness: the median of 16 files is {usual:.1f} LUFS. Unlike the others: 3.",
                     "Spectrum: 16 files compared. Unlike the others: 1."]
    (loud,), values = said["loud"]
    assert loud.kind == "louder" and loud.value == pytest.approx(12.04, abs=0.3)
    assert (loud.unit, loud.threshold, loud.start, loud.channel) == ("dB", 6.0, None, None)
    assert loud.text == (f"{loud.value:.1f} dB louder than the median of the files, at "
                         f"{kudio.loudness(4 * y, SR):.1f} LUFS.")
    assert values["loudness_off"] == loud.value and values["unlike"] == "loudness"
    assert values["spectrum_off"] < 2
    (low,), _ = said["low"]
    assert low.kind == "quieter" and low.value == pytest.approx(-12.04, abs=0.3)
    assert low.text.startswith(f"{-low.value:.1f} dB quieter than")
    (faint,), _ = said["faint"]         # nobody knows by how much more
    assert faint.text == (f"At least {70 + usual:.1f} dB quieter than the median of the files, "
                          "and under -70 LUFS.")
    (dull,), values = said["dull"]
    assert dull.kind == "spectrum" and dull.value == values["spectrum_off"] > dull.threshold >= 7
    hz, db = values["spectrum_off_hz"], values["spectrum_off_db"]
    assert dull.text == (f"The shape of the spectrum is {dull.value:.1f} dB from the median of the "
                         f"files. It differs most at {hz:.0f} Hz, by {db:+.1f} dB.")
    assert hz > 2000 and db < -20 and values["unlike"] == "spectrum"
    # it is no reason to look at one that passed without it, and the others have nothing
    passed = [c.verdict() for c in run_checks(paths, [Level()]).files]
    assert [c.verdict() for c in done.files] == passed and passed[12] == PASS
    assert not [name for name, (found, _) in said.items() if found and name.isdigit()]
    assert all(c.outcomes["unlike"].done for c in done.files)


def test_what_is_not_compared_says_so(tmp_path):
    """Too short for either figure, or at a lower rate. Without a sound is the file itself, and
    like one that will not open it is not among those that are compared."""
    y = noise(1, seed=90)
    paths = alike(tmp_path, short=y[:2000], still=0 * y, slow=(y[:4500], "PCM_16", 4000))
    (tmp_path / "words.wav").write_text("not a recording")
    said, about, done = against([*paths, str(tmp_path / "words.wav")], Level())
    assert about[0].startswith("Loudness: the median of 13 files is")
    assert about[1].startswith("Spectrum: 12 files compared")
    short, values = said["short"]
    assert kinds(short) == [("no-loudness", None), ("no-spectrum", None)]
    assert math.isnan(values["loudness_off"]) and "spectrum_off_hz" not in values
    assert values["unlike"] == "" and not done.files[12].outcomes["unlike"].done
    assert str(said["still"]) == "((), {'loudness_off': nan, 'spectrum_off': nan})"
    assert not done.files[13].outcomes["unlike"].done
    assert kinds(said["slow"][0]) == [("other-rate", None)]
    assert kinds(said["words"][0]) == [("skipped", None)]


def test_files_without_a_sound_do_not_move_the_median(tmp_path):
    """Zeros, or a microphone that holds one value: more of them than of the others."""
    still = {f"z{i}": 0 * noise(1) + 0.1 * (i == 3) for i in range(15)}
    paths = alike(tmp_path, loud=4 * noise(1, seed=90), **still)
    said, about, done = against(paths, Level())
    alone, heard, _ = against(paths[:13], Level())
    assert about == heard and len(about) == 2 and about[0].endswith("Unlike the others: 1.")
    assert {name: repr(said[name]) for name in alone} == {k: repr(v) for k, v in alone.items()}
    assert [kinds(said[name][0]) for name in ("loud", *still)] == [[("louder", None)]] + [[]] * 15
    assert {c.verdict() for c in done.files[13:]} == {UNUSABLE}
    # nor do they make up for files that are not there
    said, about, _ = against([*paths[:5], *paths[13:]], Level())
    assert about == ["Nothing was compared: that takes at least 10 files whose sound can be read, "
                     "and there are 5 here."]
    assert {str(values) for _, values in said.values()} == {
        "{'loudness_off': nan, 'spectrum_off': nan}"}
    said, about, _ = against(paths[13:], Level())
    assert about[0].endswith("and there are 0 here.") and math.isnan(said["z3"][1]["loudness_off"])


@pytest.mark.parametrize("seconds", [60, 1], ids=["whole", "in parts"])
def test_channels_that_cancel_are_as_loud_as_the_loudest(tmp_path, monkeypatch, seconds):
    """In the average of the two there is next to nothing, and that would be a quiet file of
    another sound. One that is only partly cancelled, or not to the end, goes by what is
    left."""
    in_parts(monkeypatch, seconds)
    y = noise(4, seed=90)
    hiss = np.random.default_rng(1).standard_normal((2, len(y))) / 1e4
    # each of the two with a noise of its own while nobody speaks, and that is most of it
    pauses = y * (np.arange(len(y)) >= 2.6 * SR)
    end = 0.4 * y * (np.arange(len(y)) >= 3 * SR)
    others = {"opposed": np.stack([y, -y], 1), "nearly": np.stack([0.9 * y, hiss[0], -y], 1),
              "pauses": np.stack([pauses, -pauses], 1) + hiss.T,
              "partly": np.stack([y, -0.7 * y], 1), "end": np.stack([y, 2 * end - y], 1)}
    paths = [write(tmp_path / f"{i:02}.wav", noise(1, seed=i)) for i in range(12)] + [
        write(tmp_path / f"{name}.wav", x) for name, x in others.items()]
    said, about, done = against(paths, Level())
    lufs = {Path(c.take.path).stem: c.outcomes["level"].values["lufs"] for c in done.files}
    for name, heard in (("opposed", y), ("nearly", y), ("pauses", pauses), ("partly", 0.15 * y),
                        ("end", end)):
        assert lufs[name] == pytest.approx(kudio.loudness(heard, SR), abs=0.02), name
        assert said[name][1]["spectrum_off"] < 3, name
    assert [kinds(said[name][0]) for name in others] == [[], [], []] + 2 * [[("quieter", None)]]
    assert about[0].startswith("Loudness: the median of 17 files")
    # the folder spectra have it too
    power = done.files[12].outcomes["level"].values["spectrum"]
    assert 10 * np.log10(power.mean() / survey.take_spectrum(y, SR).mean()) == pytest.approx(
        0, abs=0.2)


@pytest.mark.parametrize("n, made, about", [
    (9, [Level], ["Nothing was compared: that takes at least 10 files whose sound can be read, "
                  "and there are 9 here."]),
    (12, [Dropouts], ["The loudness and the spectrum were not compared: they are figures of Level "
                      "and quality, which was not ticked."])], ids=["files", "figures"])
def test_with_nothing_compared_no_file_has_passed_for_it(tmp_path, n, made, about):
    paths = alike(tmp_path, n)
    (tmp_path / "words.wav").write_text("not a recording")
    said, heard, done = against([*paths, str(tmp_path / "words.wav")], *(c() for c in made))
    assert heard == about and done.about["unlike"].findings[0].verdict == UNSURE
    assert not any(found for name, (found, _) in said.items() if name != "words")
    assert not any(c.outcomes["unlike"].done for c in done.files[:n])
    # blank is a figure that nothing measured
    assert {str({k: v for k, v in values.items() if k.endswith("_off")})
            for name, (_, values) in said.items() if name != "words"} == {
        "{'loudness_off': nan, 'spectrum_off': nan}" if n < 10 else "{}"}
    # with nothing else ticked none of them was checked
    alone = against(paths)[2]
    assert {c.verdict() for c in alone.files} == {NOT_CHECKED}


def test_a_figure_that_too_few_files_have_is_not_compared(tmp_path):
    """Said once for all of them, and the other figure is compared."""
    paths = alike(tmp_path, 7, **{f"s{i}": noise(0.45, seed=20 + i) for i in range(6)})
    said, about, _ = against(paths, Level())
    assert about[0].startswith("Loudness: the median of 13 files")
    assert about[1:] == ["The spectrum was not compared: that takes 8 files that have one, and "
                         "there are 7 here."]
    assert not any(found for found, _ in said.values())
    assert all(math.isnan(v["spectrum_off"]) for _, v in said.values())


class Background(Format):
    """A check with the figures that *of* gives for the file at a place in the list."""
    code = "noise"

    def __init__(self, of):
        super().__init__()
        self.of = of

    def missing(self, files):
        return ""

    def conclude(self, take, measured):
        return Outcome(values=self.of(take.index))


def test_noise_that_was_turned_up_with_the_rest_is_said_once(tmp_path):
    """Its floor is as far from the median as one that is listed."""
    said, about, _ = against(alike(tmp_path), Background(lambda i: {
        "lufs": -24.0 + 12 * (i == 2), "noise_dbfs": -60.0 + 12 * (i in (2, 7))}))
    assert [text.split()[-1] for text in about] == ["1.", "1."]
    assert said["02"][1]["floor_off"] == said["07"][1]["floor_off"] == 12.0
    assert [kinds(said[name][0]) for name in ("02", "07")] == [
        [("louder", None)], [("noisier", None)]]
    assert [said[name][1]["unlike"] for name in ("02", "07")] == ["loudness", "floor"]


def test_the_noise_and_the_snr_are_compared_once_a_check_has_them(tmp_path):
    said, about, _ = against(alike(tmp_path), Background(lambda i: {
        "noise_dbfs": {3: -40.0, 4: -90.0}.get(i, -62 - i % 3),
        "snr_db": {3: 15.0, 5: math.nan, 6: 70.0}.get(i, 38 + i % 3)}))
    assert about == ["Noise: the median of 12 files is -63.0 dBFS. Unlike the others: 2.",
                     "SNR: the median of 11 files is 39.0 dB. Unlike the others: 2.",
                     "The loudness and the spectrum were not compared: they are figures of Level "
                     "and quality, which was not ticked."]
    assert {name: [f.text for f in found] for name, (found, _) in said.items() if found} == {
        "03": ["23.0 dB more noise than the median of the files, at -40.0 dBFS.",
               "The SNR is 24.0 dB under the median of the files, at 15.0 dB."],
        "04": ["27.0 dB less noise than the median of the files, at -90.0 dBFS."],
        "05": ["The SNR was not compared: there is no figure of it for this file."],
        "06": ["The SNR is 31.0 dB over the median of the files, at 70.0 dB."]}
    assert said["03"][1]["floor_off"] == 23.0 and said["03"][1]["unlike"] == "floor snr"


def test_the_loudness_of_a_long_file_is_that_of_what_is_loud_in_it(tmp_path, monkeypatch):
    """Or one that is mostly pauses would be quieter than the short ones beside it."""
    y = noise(12)
    y[2 * SR:] /= 30
    path = write(tmp_path / "take.wav", y, "PCM_24")
    in_parts(monkeypatch)
    _, values = look(path, Level())
    assert values["lufs"] == pytest.approx(kudio.loudness(y, SR), abs=0.5)
    assert look(write(tmp_path / "still.wav", 0 * y), Level())[1]["lufs"] == -math.inf


def test_the_loudness_of_a_long_file_is_that_of_its_moments_and_not_of_its_parts(
        tmp_path, monkeypatch):
    """A door in a minute that is quiet otherwise is half a second of the file, and not a
    minute. What is silent does not lower the mean that the gate goes by. And an offset is
    heard as a knock where a file begins, but not where a part does."""
    door = noise(12)
    door[8 * SR:] *= 0.002
    door[10 * SR:10 * SR + SR // 2] = 4 * noise(0.5, seed=1)
    pauses = 0 * noise(60)
    pauses[:6 * SR], pauses[6 * SR:30 * SR] = noise(6), noise(24, seed=1) / 8
    paths = [write(tmp_path / f"{name}.wav", y, "PCM_24")
             for name, y in (("door", door), ("pauses", 0.2 + pauses))]
    whole = [kudio.loudness(sf.read(p)[0], SR) for p in paths]
    in_parts(monkeypatch, 4)
    for (_, values), lufs in zip(look(paths, Level()), whole):
        assert values["lufs"] == pytest.approx(lufs, abs=0.02)
    # parts that are shorter than what is measured, as with very many channels
    in_parts(monkeypatch, 0.1)
    monkeypatch.setattr(recordings, "RUN_ON", 0.1)
    assert math.isnan(look(paths[0], Level())[1]["lufs"])


def test_all_of_them_at_once_and_none_ends_in_an_error(folder):
    settings = {"format": {"rate": SR}, "changed": {"sums": __file__}}
    done = run_checks(folder, [c(settings.get(c.code)) for c in CHECKS])
    assert not [f for c in done.files for f in c.findings if f.kind == "failed"]
    assert {*done.about} == {"changed", "unlike"}   # there is no sum in this file
    assert len({c.code for c in CHECKS}) == len(CHECKS)
    assert [c.code for c in CHECKS if c.on] == ["level", "dropouts", "tones", "repeats"]
    assert json.dumps([c.describe() for c in CHECKS])


def test_what_the_checks_say_is_translated():
    said = ["Fill in at least one of these first.", "The SHA256 list could not be opened.",
            "There is no SHA256 sum in that list.", "The SHA256 list cannot be read as text.",
            "No line with a SHA256 in that list is understood.", "Silero VAD is not installed."]
    for check in CHECKS:
        said += [check.title, check.about, check.group]
        for kind in check.kinds.values():
            said += [kind.label, kind.says]
        for p in check.params:
            said += [p.label, p.text, p.tip, p.special, p.title, p.placeholder]
            said += [c for c in p.names or p.choices if not c.isdigit()]
    said = {s for s in said if s}
    assert sorted(said - set(zh_TW.MESSAGES)) == []
    for text in said:
        fields = [f for _, f, _, _ in string.Formatter().parse(text) if f is not None]
        assert zh_TW.MESSAGES[text].count("{}") == len(fields), text


def test_the_limits_are_kudios():
    from kudio.core import io, report
    from kudio.core import repeats as kudio_repeats
    assert recordings.FULL_SCALE == report._CLIP_LEVEL
    assert recordings.SILENT_UNDER == report._SILENCE_REL_DB
    assert recordings.BAND_FRAMES == report._BAND_LIMIT_MIN_SAMPLES
    assert recordings.PASSAGE == (kudio_repeats._SHORTEST, kudio_repeats._LONGEST)
    assert sorted(recordings.IN_PIECES) == sorted(io._EXACT)


@pytest.fixture
def chinese():
    i18n.load("zh_TW")
    yield i18n.tr
    i18n.load("en")


def test_what_is_over_full_scale_has_a_place(tmp_path, monkeypatch):
    y = noise(5, 2)
    y[round(1.2 * SR), 0], y[round(3.4 * SR), 1], y[round(4.1 * SR), 1] = 1.2, 1.3, -1.6
    path = write(tmp_path / "take.wav", y, "FLOAT")
    one = write(tmp_path / "one.wav", y[:, 1], "FLOAT")
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        for p, places in ((path, [(0, 1.2), (1, 4.1)]), (one, [(None, 4.1)])):
            findings, _ = look(p, Level())
            assert [(f.channel, f.start) for f in findings if f.kind == "over"] == places
    # a file that clips later on is clipped there, and not where it is only over
    y[2 * SR:2 * SR + 40, 0] = 1.0
    for seconds in (60.0, 1.0):
        in_parts(monkeypatch, seconds)
        findings, _ = look(write(tmp_path / "both.wav", y[:, 0], "FLOAT"), Level())
        assert [(f.kind, f.start) for f in findings if f.verdict == LOOK] == [("clipped", 2.0)]


def test_a_hair_over_full_scale_is_not_over_by_nothing(tmp_path):
    y = noise(5)
    for peak, said in ((1.0005, "<0.1"), (1.0116, "0.1"), (1.2, "1.6")):
        y[SR] = peak
        findings, _ = look(write(tmp_path / "take.wav", y, "FLOAT"), Level())
        (found,) = [f for f in findings if f.kind == "over"]
        assert found.verdict == LOOK and found.text.startswith(f"Goes {said} dB over")


def test_no_sentence_has_a_power_of_ten_in_it(tmp_path):
    """One step of 16 bits is 3.05176e-05, and says nothing to anybody."""
    y = noise(4, 2)
    y[SR:2 * SR, 0] = 1 / 32768 * 600
    y[:, 1] = -1 / 32768
    findings, _ = look(write(tmp_path / "take.wav", y), Dropouts())
    assert kinds(findings) == [("stuck", 0), ("dead", 1)]
    for f in findings:
        assert "never changes" in f.text and "0.0" not in f.text and "e-" not in f.text


def test_a_hum_of_odd_multiples_is_no_matter_of_spacing(tmp_path, chinese):
    """These are 100 Hz apart, and multiples of 50."""
    y = sum(sine(10, hz, 0.05) for hz in (50, 150, 250, 350)) + noise(10, level=0.001)
    (found,), _ = look(write(tmp_path / "hum.wav", y), Tones())
    assert (found.kind, found.value) == ("comb", pytest.approx(50, abs=0.1))
    figure = f"{found.value:.2f} Hz"
    assert f"multiples of {figure}" in found.text and f"{figure} 的倍數" in chinese(found.text)


def test_the_lengths_to_fill_in_are_called_lengths(chinese):
    labels = {p.name: p.label for p in Format.params}
    for name in ("shortest", "longest"):
        assert "length" in labels[name] and "長度" in chinese(labels[name])


@pytest.mark.parametrize("name, subtype, said, shown", [
    ("a.wav", "PCM_U8", "8-bit", "8 位元"), ("a.aiff", "PCM_S8", "8-bit", "8 位元"),
    ("a.wav", "DOUBLE", "64-bit float", "64 位元浮點"),
    ("a.mp3", "MPEG_LAYER_III", "MP3", "MP3"), ("a.ogg", "VORBIS", "Vorbis", "Vorbis"),
    ("a.opus", "OPUS", "Opus", "Opus"), ("a.wav", "ULAW", "mu-law", "μ-law"),
    ("a.wav", "ALAW", "A-law", "A-law"),
    # read by ffmpeg, which gives no name for it
    ("a.m4a", None, "M4A", "M4A"), ("a", None, "?", "?")])
def test_how_a_file_is_stored_is_said_in_words(tmp_path, chinese, name, subtype, said, shown):
    path = write(tmp_path / "take.wav", noise(1))
    take = checks.Take(0, name, dataclasses.replace(kudio.audio_info(path, peak=False),
                                                    subtype=subtype))
    (found,) = Format({"bits": "16-bit"}).conclude(take, []).findings
    assert found.text == f"Is stored as {said}, not as 16-bit."
    assert chinese(found.text) == f"存成 {shown}，不是 16 位元。"


@pytest.mark.parametrize("seconds, limits, has, limit", [
    (10800.04, {"longest": 10800}, "10800.04", "10800"),
    (123456.78, {"shortest": 123456.79}, "123456.78", "123456.79"),
    (2.5, {"longest": 2}, "2.5", "2")])
def test_two_lengths_that_differ_do_not_read_alike(tmp_path, seconds, limits, has, limit):
    path = write(tmp_path / "take.wav", noise(1))
    take = checks.Take(0, path, dataclasses.replace(kudio.audio_info(path, peak=False),
                                                    duration=seconds))
    (found,) = Format(limits).conclude(take, []).findings
    assert found.text.startswith(f"Is {has} s long, ") and found.text.endswith(f" than {limit} s.")


@pytest.mark.parametrize("sr", [1000, 6000])
def test_a_voice_at_a_low_rate_is_judged_too(tmp_path, sr):
    """Speech is looked for up to 4 kHz, or as far as the rate goes."""
    y = kudio.resample(talk(20).astype("f4"), SR, sr)
    findings, values = look(write(tmp_path / "take.wav", y, sr=sr), Speech())
    assert "failed" not in [f.kind for f in findings]
    assert not math.isnan(values["voice"])
    if sr == 6000:
        assert verdict(findings) == LOOK and values["voice"] > values["voice_control"] + 0.1


def test_the_band_of_speech_ends_where_the_rate_does(monkeypatch):
    bands = []
    monkeypatch.setattr(kudio, "speech_ratio", lambda y, sr, band=None: bands.append(band) or 0.0)
    for sr in (150, 1000, 6000, 8000, 48000):
        survey.voice_share(noise(1), sr)
    # one for the sound and one for its copy
    assert bands[::2] == bands[1::2] == [None, (100, 500), (100, 3000), (100, 4000), (100, 4000)]


def test_a_file_that_could_be_read_is_not_said_to_have_failed(tmp_path):
    """It has a damaged sample, or none at all, so there is no end to go by."""
    y = smooth(6).astype(np.float32)
    y[3 * SR] = np.nan
    for middle in (y[2 * SR:4 * SR], y[:0]):
        paths = [write(tmp_path / f"a_{i}.wav", part, "FLOAT") for i, part in enumerate(
            (y[:2 * SR], middle, y[4 * SR:]))]
        (found,) = [f for f in look(paths, Join())[2][0] if f.check == "join"]
        assert (found.kind, found.verdict, found.other) == ("unread", UNSURE, paths[1])
        assert "a_1.wav" in found.text and "could not be read" not in found.text


def test_two_channels_have_no_others(tmp_path):
    (found,), _ = look(write(tmp_path / "take.wav", noise(5, 2) * [1, 0.001], "PCM_24"),
                       Dropouts())
    assert (found.kind, found.channel, round(found.value)) == ("weak", 1, 60)
    assert "60 dB" in found.text and "others" not in found.text


def gone(tmp_path, *names):
    """What is said of *names*, which are in a list and nowhere else."""
    path = write(tmp_path / "here.wav", noise(0.05))
    listed = tmp_path / "l.sha256"
    listed.write_text("".join(f"{n:064x}  {name}\n" for n, name in enumerate(names)))
    done = run_checks([path], [Changed({"sums": str(listed)})])
    found = done.about["changed"].findings
    assert [(f.kind, f.verdict, f.other) for f in found] == [("gone", LOOK, n) for n in names]
    return [f.text.removesuffix(" is in the list and not here.") for f in found]


def test_a_file_that_is_gone_goes_by_its_name(tmp_path):
    """The folders above it have the user's name in them more often than not."""
    assert gone(tmp_path, "C:\\Users\\me\\rec\\a.wav", "/home/me/rec/b.wav", "day 1/c.wav",
                "d.wav") == ["a.wav", "b.wav", "c.wav", "d.wav"]


def test_two_of_one_name_that_are_gone_can_be_told_apart(tmp_path):
    root = "C:\\Users\\me\\rec\\"
    assert gone(tmp_path, root + "day 1\\a.wav", root + "day 2\\a.wav", root + "day 2\\b.wav",
                "a.wav") == ["day 1/a.wav", "day 2/a.wav", "b.wav", "a.wav"]
    assert gone(tmp_path, "x/mic 1/day 1/a.wav", "x/mic 2/day 1/a.wav") == [
        "mic 1/day 1/a.wav", "mic 2/day 1/a.wav"]


def test_one_that_is_gone_is_not_taken_for_one_that_is_here(tmp_path):
    files = Listed(tmp_path).add("day 1/a.wav")
    listed = tmp_path / "l.sha256"
    listed.write_text(f"{files.sums['day 1/a.wav']}  day 1/a.wav\n{'0' * 64}  day 2/a.wav\n")
    done = run_checks([str(tmp_path / "day 1/a.wav")], [Changed({"sums": str(listed)})])
    assert done.files[0].verdict() == PASS
    assert [f.text for f in done.about["changed"].findings] == [
        "day 2/a.wav is in the list and not here."]


def test_several_of_a_name_go_by_it_and_not_by_a_path(tmp_path):
    for i, day in enumerate("xy"):
        (tmp_path / day).mkdir()
        write(tmp_path / day / "a.wav", noise(0.05, seed=i))
    listed = tmp_path / "l.sha256"
    listed.write_text(f"{'0' * 64}  D:\\rec\\a.wav\n")
    done = run_checks([str(tmp_path / day / "a.wav") for day in "xy"],
                      [Changed({"sums": str(listed)})])
    for c in done.files:
        (found,) = c.findings
        assert found.kind == "alike" and found.text.startswith("2 files here are called a.wav, ")


def dithered():
    y = 3000 * noise(5, level=1)
    y[2 * SR:2 * SR + SR // 4] = 0
    rng = np.random.default_rng(1)
    return np.round(y + rng.random(len(y)) - rng.random(len(y))) / 32768


def whispered():
    t = np.arange(20 * SR) / SR
    return noise(20, level=0.02) * (np.sin(2 * np.pi * 2.5 * t) > 0) + noise(20, level=0.0005,
                                                                           seed=1)


@pytest.mark.parametrize("check, sounds, told, shown", [
    (Level, [kudio.resample(turned_down().astype("f4"), SR, 6000)], "resampled",
     "換取樣率"),
    (Dropouts, [dithered()], "dither", "抖動"),
    (Speech, [whispered()], "whisper", "耳語"),
    (Speech, [talk(20) + noise(20, level=0.1, seed=2)], "background", "背景"),
    (Join, [noise(2), noise(2, seed=2)], "file that is missing", "少了一整支"),
    (Repeats, [noise(2), noise(2, level=0.02)], "louder or quieter", "調過音量"),
    (Repeats, [noise(2, 2), np.stack([noise(2, 2)[:, 0], noise(2, seed=1)], 1)],
     "only some of the channels", "一部分聲道")],
    ids=["resampled", "dithered", "whispered", "under noise", "one is missing",
         "a quieter copy", "a copy of one channel"])
def test_what_a_check_does_not_find_is_in_its_description(tmp_path, chinese, check, sounds, told,
                                                          shown):
    paths = [write(tmp_path / f"take_{2 * i + 1}.wav", y) for i, y in enumerate(sounds)]
    findings, _ = look(paths, check())[-1]
    assert verdict(findings) == PASS
    assert told in check.about.lower() and shown in chinese(check.about)


def test_an_ogg_that_was_cut_is_found_by_its_length_alone(tmp_path, chinese):
    path = tmp_path / "half.ogg"
    sf.write(str(path), noise(8), SR)
    path.write_bytes(path.read_bytes()[:path.stat().st_size // 2])
    done = run_checks([str(path)], [Level(), Dropouts()]).files[0]
    assert done.verdict() == PASS
    assert run_checks([str(path)], [Format({"shortest": 8})]).files[0].verdict() == UNUSABLE
    assert "OGG that was cut" in Format.about and "剪斷的 OGG" in chinese(Format.about)


def test_what_makes_a_file_worth_a_look_is_in_the_description(chinese):
    """And the words that the table and the setting beside it use."""
    for word, shown in (("clipped", "破音（削波）"), ("mostly silence", "大部分是靜音"),
                        ("off centre", "波形偏一邊")):
        assert word in Level.about and shown in chinese(Level.about)
    assert "sample format" in Format.about and chinese("Sample format") in chinese(Format.about)
    assert "at 16 kHz" in Join.about and "137" not in Join.about + chinese(Join.about)
    assert "speech" in Speech.about.split("cycles, ")[1].split(".")[0]
    assert "recorded" not in Dropouts.about and "刻意留的靜音" in chinese(Dropouts.about)
