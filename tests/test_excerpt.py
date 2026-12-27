# -*- coding: utf-8 -*-
"""The stretch of a recording that the page of the checks plays."""
from __future__ import annotations

import io

import numpy as np
import pytest
import soundfile as sf

import kudio
from kudiostudio.locales import zh_TW
from kudiostudio.tools import excerpt
from kudiostudio.tools.excerpt import MEAN, read_excerpt, stretch, why

SR = 8000


def noise(seconds, channels=1, seed=0, sr=SR):
    return np.round(0.1 * np.random.default_rng(seed).standard_normal(
        (int(seconds * sr), channels)) * 32768).astype(np.int16)


def write(path, y, sr=SR, **how):
    # by the second: libsndfile runs out of stack on a long OGG that comes in one go
    with sf.SoundFile(str(path), "w", sr, y.shape[1], **how) as f:
        for at in range(0, len(y), sr):
            f.write(y[at:at + sr])
    return str(path)


# ---------------------------------------------------------------- which stretch

@pytest.mark.parametrize("start, end, read, play_from", [
    (None, None, (0.0, 60.0), 0.0),
    (5.0, 6.0, (0.0, 21.0), 4.0),
    (0.4, None, (0.0, 15.4), 0.0),
    (119.0, 119.5, (104.0, 134.5), 118.0),
    (40.0, 140.0, (25.0, 85.0), 39.0),        # the beginning of a long one
    (40.0, 70.0, (25.0, 85.0), 39.0)])
def test_fifteen_seconds_either_side_and_never_more_than_a_minute(start, end, read, play_from):
    assert stretch(start, end) == (*read, play_from)


def test_what_is_read_is_that_stretch_of_the_file(tmp_path):
    y = noise(120)
    path = write(tmp_path / "a.wav", y)
    for start, end, first, last in ((5.0, 6.0, 0, 21), (119.0, None, 104, 120),
                                    (10.0, 110.0, 0, 60), (None, None, 0, 60)):
        got = read_excerpt(path, MEAN, start, end)
        assert (got.start, got.end, got.seconds, got.sr) == (first, last, 120.0, SR)
        assert np.array_equal(got.y, y[first * SR:last * SR, 0] / np.float32(32768))
        assert got.play_from == (0 if start is None else start - 1)


@pytest.mark.parametrize("name, how", [
    ("a.wav", {}), ("a.flac", {}), ("a.ogg", {}), ("a.mp3", {}),
    ("float.wav", {"subtype": "FLOAT"})])
def test_it_has_the_samples_that_were_checked(tmp_path, name, how):
    """Those of the whole file. An OGG that is wound to a place gives others at first."""
    sr = 16000
    path = write(tmp_path / name, noise(50, 2, sr=sr), sr, **how)
    y, _ = kudio.file_load(path, sr=None, mono=False)
    got = read_excerpt(path, 1, 30.0, 31.0)
    assert got.start == 15.0 and got.end == 46.0
    assert np.array_equal(got.y, y[15 * sr:46 * sr, 1])


def test_one_channel_or_the_average(tmp_path):
    y = noise(20, 3)
    y[5 * SR:6 * SR, 0] = 32767                 # one of them is clipped
    path = write(tmp_path / "a.wav", y)
    parts = y / np.float32(32768)
    for channel, there in ((0, parts[:, 0]), (2, parts[:, 2]), (MEAN, parts.mean(axis=1))):
        got = read_excerpt(path, channel, 5.0, 6.0)
        assert np.array_equal(got.y, there), channel
        assert (got.channel, got.channels) == (channel, 3)
        assert got.peak == np.abs(there).max()
    # the other file of a finding can have fewer
    assert read_excerpt(path, 3).channel == MEAN


def test_samples_that_are_no_numbers_are_nothing(tmp_path):
    y = np.full((2 * SR, 2), 0.5, np.float32)
    y[SR, 0], y[SR + 1, 0], y[SR + 2, 0] = np.nan, np.inf, -np.inf
    path = write(tmp_path / "a.wav", y, subtype="FLOAT")
    with pytest.warns(UserWarning, match="not finite"):
        left, both = read_excerpt(path, 0), read_excerpt(path, MEAN)
    assert left.y[SR - 1:SR + 4].tolist() == [0.5, 0, 0, 0, 0.5]
    # and take nothing from the other channel
    assert both.y[SR - 1:SR + 4].tolist() == [0.5, 0.25, 0.25, 0.25, 0.5]


def test_the_page_gets_a_wav_of_it(tmp_path):
    got = read_excerpt(write(tmp_path / "a.flac", noise(3, 2)), 1)
    y, sr = sf.read(io.BytesIO(got.wav()), dtype="float32")
    assert sr == SR and np.array_equal(y, got.y)
    info = sf.info(io.BytesIO(got.wav()))
    assert (info.format, info.subtype, info.channels) == ("WAV", "FLOAT", 1)


def test_the_reading_can_stop_at_every_second(tmp_path):
    path, asked = write(tmp_path / "a.wav", noise(20)), []

    def halt():
        asked.append(1)
        if len(asked) == 3:
            raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        read_excerpt(path, halt=halt)
    asked.append(1)
    read_excerpt(path, halt=lambda: asked.append(1))
    assert len(asked) == 4 + 20


# --------------------------------------------------------- nothing to hear

def refusing(monkeypatch, error):
    def refuse(*a, **k):
        raise error
    monkeypatch.setattr(excerpt, "open", refuse, raising=False)


def said(path, *what):
    with pytest.raises(Exception) as caught:
        read_excerpt(str(path), *what)
    return why(caught.value)


def test_why_there_is_nothing_to_hear(tmp_path, monkeypatch):
    path = write(tmp_path / "a.wav", noise(12.5))
    assert said(tmp_path / "gone.wav") == excerpt.WHY["gone"]
    (tmp_path / "words.wav").write_text("not a recording")
    assert said(tmp_path / "words.wav") == excerpt.WHY["other"]
    assert said(write(tmp_path / "none.wav", noise(0))) == excerpt.WHY["other"]
    assert said(path, MEAN, 13.0) == ("The file is only 12.5 s long now and does not get this "
                                      "far.")
    assert said(path, MEAN, 90.0, 95.0) == said(path, MEAN, 13.0)
    refusing(monkeypatch, PermissionError(13, "Permission denied", path))
    assert said(path) == excerpt.WHY["locked"]


@pytest.mark.parametrize("wrapped", [False, True])
def test_a_lack_of_memory_is_no_fault_of_the_file(tmp_path, monkeypatch, wrapped):
    def blocks(*a, **k):
        if wrapped:
            raise kudio.AudioIOError("Could not read audio file") from MemoryError()
        raise MemoryError
        yield
    monkeypatch.setattr(kudio, "file_blocks", blocks)
    assert said(write(tmp_path / "a.wav", noise(1))) == excerpt.WHY["memory"]


def test_a_place_at_the_very_end_is_there(tmp_path):
    """As the end of the file before, where the next does not carry on."""
    got = read_excerpt(write(tmp_path / "a.wav", noise(20)), MEAN, 20.0)
    assert (got.start, got.end, got.play_from) == (5.0, 20.0, 19.0)


def test_a_damaged_file_is_heard_up_to_there(tmp_path):
    path = tmp_path / "hurt.flac"
    write(path, noise(20))
    whole = bytearray(path.read_bytes())
    middle = len(whole) // 2
    whole[middle:middle + 64] = bytes(64)
    path.write_bytes(whole)
    got = read_excerpt(str(path), MEAN, 9.9)
    assert 8.0 <= got.end <= 10.0
    assert said(path, MEAN, 12.0).startswith("The file is only")


def test_the_reasons_are_translated():
    for text in excerpt.WHY.values():
        assert zh_TW.MESSAGES[text].count("{}") == text.count("{}"), text
