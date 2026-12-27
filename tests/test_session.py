# -*- coding: utf-8 -*-
"""AudioSession: loading, editing, undo and selection arithmetic."""
from __future__ import annotations

import contextlib
import sys
import types
from pathlib import Path

import numpy as np
import pytest

import kudio


def test_load_sets_audio_and_original(session, tone):
    assert session.has_audio
    assert session.sr == 16000
    assert session.name == tone.name
    assert abs(session.duration - 1.0) < 1e-3
    original = session.original()
    assert original is not None
    assert np.allclose(original[0], session.y)


def test_the_channels_of_the_file_are_known_after_they_are_mixed(session, tmp_path, monkeypatch):
    path = tmp_path / "take.wav"
    kudio.save_wave(path, np.zeros((1600, 2), np.float32), 16000)
    session.load_file(path)
    assert session.mixed_from == 2 and session.y.ndim == 1
    session.set_audio(session.y[:800], session.sr, undo_label="cut", keep_original=True)
    assert session.mixed_from == 2                      # an edit does not take them apart
    session.set_audio(np.zeros(1600, np.float32), 16000, name="recording")
    assert session.mixed_from == 1
    # what libsndfile does not read says it through audioread
    ffmpeg = types.ModuleType("audioread")
    ffmpeg.audio_open = lambda name: contextlib.nullcontext(types.SimpleNamespace(channels=6))
    monkeypatch.setitem(sys.modules, "audioread", ffmpeg)
    monkeypatch.setattr(kudio, "file_load", lambda *a, **k: (np.zeros(1600, np.float32), 16000))
    path = tmp_path / "take.m4a"
    path.write_bytes(b"\0\0\0\x20ftypM4A ")
    session.load_file(path)
    assert session.mixed_from == 6


def test_edit_pushes_undo_and_keeps_original(session):
    before = session.y.copy()
    session.set_audio(session.y * 0.5, session.sr,
                      undo_label="gain", keep_original=True)

    assert session.can_undo()
    assert np.allclose(session.y, before * 0.5)
    assert np.allclose(session.original()[0], before)

    assert session.undo() is True
    assert np.allclose(session.y, before)
    assert session.can_undo() is False


def test_revert_drops_every_edit(session):
    before = session.y.copy()
    for scale in (0.5, 0.25):
        session.set_audio(session.y * scale, session.sr,
                          undo_label="gain", keep_original=True)
    assert session.revert() is True
    assert np.allclose(session.y, before)
    assert session.history == ()


def test_undo_takes_a_revert_back(session, tmp_path):
    """The edits, the markers and what a file holds are as they were, and the script has
    every step again."""
    first = session.y.copy()
    session.set_audio(session.y * 0.5, session.sr, undo_label="gain", keep_original=True,
                      code="y = y * 0.5")
    session.save(tmp_path / "half.wav")
    session.set_audio(session.y * 0.5, session.sr, undo_label="gain", keep_original=True,
                      code="y = y * 0.5")
    session.add_marker(0.2, label="here")
    edited, history = session.y.copy(), session.history
    script = session.edit_script()
    said = []
    session.message.connect(said.append)

    session.revert()
    assert np.array_equal(session.y, first) and not session.markers
    assert session.undo() and np.array_equal(session.y, edited)
    assert session.history == history and session.edit_script() == script
    assert [m.label for m in session.markers] == ["here"] and session.has_unsaved_audio()
    assert session.redo() and np.array_equal(session.y, first) and session.history == ()
    session.undo()
    # and from there on back, step by step
    assert session.undo() and not session.has_unsaved_audio()       # half.wav holds it
    assert session.undo() and not session.can_undo()
    assert np.array_equal(session.y, first)
    assert said[:3] == ["Reverted to the original audio. Undo brings the edits back.",
                        "Undo: revert to original", "Redo: revert to original"]


def test_what_a_revert_took_out_is_lost_with_the_clip(session, tmp_path):
    """The audio is the file's own again, so it counts as saved. The edits are only in
    Undo, and that goes when another file is opened."""
    def edit():
        session.set_audio(session.y * 0.5, session.sr, undo_label="gain", keep_original=True)

    def both():
        return session.has_unsaved_audio(), session.would_lose_audio()
    assert both() == (False, False)
    edit()
    assert both() == (True, True)
    session.revert()
    assert both() == (False, True)
    session.add_marker(0.5)
    assert both() == (False, True)
    session.undo()
    assert both() == (True, True)
    session.save(tmp_path / "half.wav")
    session.revert()
    assert both() == (False, False)                         # half.wav has them
    session.undo()
    edit()
    session.undo()
    assert both() == (False, False)                         # taken back one at a time
    session.redo()
    session.revert()
    session.undo()
    session.redo()
    assert both() == (False, True)


def test_a_revert_of_markers_alone_loses_no_audio(session):
    session.add_marker(0.5)
    assert session.revert() and not session.would_lose_audio()


def test_a_revert_with_nothing_to_revert_is_no_step(session):
    said = []
    session.message.connect(said.append)
    assert session.revert() and not session.can_undo()
    assert said == ["This is the original audio already."]
    # markers alone are something
    session.add_marker(0.2)
    session.revert()
    assert not session.markers and session.undo() and len(session.markers) == 1


def test_new_audio_becomes_the_new_baseline(session):
    fresh = np.zeros(8000, dtype=np.float32)
    session.set_audio(fresh, 8000, name="recording")

    assert session.sr == 8000
    assert session.can_undo() is False
    assert np.allclose(session.original()[0], fresh)


def test_selection_maps_to_samples(session):
    session.set_selection(0.25, 0.75)
    assert session.selection() == (0.25, 0.75)
    assert session.selected_slice() == slice(4000, 12000)
    assert len(session.selected_audio()) == 8000

    session.clear_selection()
    assert session.selection() is None
    assert len(session.selected_audio()) == len(session.y)


def test_replace_selection_splices_in_place(session):
    n = len(session.y)
    session.set_selection(0.25, 0.75)
    session.replace_selection(np.zeros(8000, dtype=np.float32),
                              undo_label="silence")

    assert len(session.y) == n
    assert np.allclose(session.y[4000:12000], 0.0)
    assert not np.allclose(session.y[:4000], 0.0)
    assert session.can_undo()


def test_replace_selection_handles_length_change(session):
    session.set_selection(0.25, 0.75)
    session.replace_selection(np.zeros(100, dtype=np.float32),
                              undo_label="stretch")
    assert len(session.y) == 4000 + 100 + 4000


def test_compare_is_refused_until_something_has_changed(session):
    assert session.can_compare() is False
    assert session.set_compare(True) is False
    assert session.comparing is False

    session.set_audio(session.y * 0.5, session.sr,
                      undo_label="gain", keep_original=True)
    assert session.can_compare() is True


def test_compare_swaps_what_preview_returns_but_not_y(session):
    edited = session.y * 0.5
    session.set_audio(edited, session.sr, undo_label="gain", keep_original=True)
    session.set_loudness_match(False)
    original = session.original()[0]

    seen = []
    session.compare_changed.connect(seen.append)

    assert session.set_compare(True) is True
    y, sr = session.preview()
    assert np.allclose(y, original)
    assert sr == session.sr
    assert np.allclose(session.y, edited)       # the panels' view is untouched
    assert seen == [True]

    session.set_compare(False)
    assert np.allclose(session.preview()[0], edited)
    assert seen == [True, False]


def test_loudness_match_levels_the_original_to_the_edit(session):
    """A -6 dB edit must not be compared against a 6 dB louder original."""
    session.set_audio(session.y * 0.5, session.sr,
                      undo_label="gain", keep_original=True)
    assert session.loudness_matched is True, "the fair comparison is the default"
    assert session.loudness_gap() == pytest.approx(6.02, abs=0.05)

    session.set_compare(True)
    matched = session.preview()[0]
    assert np.allclose(matched, session.y, atol=1e-6)   # gain-only edit cancels

    session.set_loudness_match(False)
    assert np.allclose(session.preview()[0], session.original()[0])


def test_turning_the_match_on_or_off_announces_the_change(session):
    session.set_audio(session.y * 0.5, session.sr,
                      undo_label="gain", keep_original=True)
    session.set_compare(True)

    seen = []
    session.compare_changed.connect(seen.append)
    session.set_loudness_match(False)
    session.set_loudness_match(False)        # no change, no signal
    session.set_loudness_match(True)
    assert seen == [True, True], "still comparing, but preview() changed"


def test_loudness_gap_is_none_when_it_cannot_be_measured(session, tone):
    """Shorter than BS.1770's 400 ms block: report honestly, do not guess."""
    short = session.y[:2000]                 # 0.125 s at 16 kHz
    session.load_file(tone)
    session.set_audio(short, session.sr, undo_label="trim", keep_original=True)

    assert session.loudness_gap() is None
    session.set_compare(True)
    assert np.allclose(session.preview()[0], session.original()[0]), \
        "unmatched rather than wrongly matched"


def test_the_loudness_gap_is_remeasured_after_a_new_edit(session):
    session.set_audio(session.y * 0.5, session.sr,
                      undo_label="gain", keep_original=True)
    assert session.loudness_gap() == pytest.approx(6.02, abs=0.05)

    session.set_audio(session.y * 0.5, session.sr,
                      undo_label="gain", keep_original=True)
    assert session.loudness_gap() == pytest.approx(12.04, abs=0.05)


def test_compare_ends_when_the_audio_changes(session):
    session.set_audio(session.y * 0.5, session.sr,
                      undo_label="gain", keep_original=True)
    session.set_compare(True)

    session.set_audio(session.y * 0.5, session.sr,
                      undo_label="gain again", keep_original=True)
    assert session.comparing is False


def test_compare_survives_a_length_changing_edit(session):
    """A trim leaves the two buffers different lengths; preview must still work."""
    session.set_audio(session.y[:4000], session.sr,
                      undo_label="trim", keep_original=True)
    assert session.can_compare() is True

    session.set_compare(True)
    y, sr = session.preview()
    assert len(y) == 16000
    assert len(session.y) == 4000


def test_a_marker_file_is_replaced_whole_or_not_at_all(session, monkeypatch):
    session.add_marker(0.2, label="kept")
    path = session.save_markers()
    before, folder = path.read_bytes(), sorted(path.parent.iterdir())

    def full(to, labels):
        Path(to).write_text('[{"start": 0.2,', encoding="utf-8")
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(kudio, "save_labels", full)
    session.add_marker(0.7)
    with pytest.raises(OSError):
        session.save_markers()
    assert path.read_bytes() == before and sorted(path.parent.iterdir()) == folder


def test_save_round_trips(session, tmp_path):
    import kudio
    out = session.save(tmp_path / "out.wav")
    y, sr = kudio.file_load(out)
    assert sr == session.sr
    assert len(y) == len(session.y)


def test_replacing_the_clip_loses_nothing_only_when_a_file_holds_it(tone, tmp_path):
    """What a new take would throw away. The file opened holds the audio;
    an edit is held by nothing until it is saved; a take is held by nothing
    until it is written; and a file saved over no longer holds what it did."""
    from kudiostudio.session import AudioSession
    s = AudioSession()
    assert s.has_unsaved_audio() is False                    # nothing open
    s.load_file(tone)
    assert s.has_unsaved_audio() is False
    s.set_audio(s.y * 0.5, s.sr, undo_label="gain", keep_original=True)
    assert s.has_unsaved_audio() is True
    s.save(tmp_path / "half.wav")
    assert s.has_unsaved_audio() is False
    s.undo()
    assert s.has_unsaved_audio() is False                    # tone.wav holds it
    s.set_audio(s.y * 0.25, s.sr, undo_label="gain", keep_original=True)
    assert s.has_unsaved_audio() is True                     # one step, other audio
    s.save(tone)                                             # over the original
    s.revert()
    assert s.has_unsaved_audio() is True                     # nothing holds it now
    s.set_audio(np.zeros(1600, np.float32), s.sr, name="recording")
    assert s.has_unsaved_audio() is True                     # a take is on no disk
    s.save(tmp_path / "take.wav")
    assert s.has_unsaved_audio() is False
    s.set_selection(0.0, s.duration)
    s.cut()
    assert not s.has_audio and s.has_unsaved_audio()         # Undo still has it


def test_the_file_a_clip_goes_by_may_not_have_it(tone, tmp_path):
    """After Save As the clip has the new file's name, and going back takes it to what only
    the one it was opened from has. No audio is lost by that."""
    from kudiostudio.session import AudioSession
    s = AudioSession()
    assert not s.in_its_file                                 # nothing open
    s.load_file(tone)
    assert s.in_its_file
    s.set_audio(s.y * 0.5, s.sr, undo_label="gain", keep_original=True)
    assert not s.in_its_file
    s.save(tmp_path / "half.wav")
    assert s.in_its_file
    for back, again in ((s.revert, s.undo), (s.undo, s.redo)):
        assert back() and s.name == "half.wav"
        assert not s.in_its_file and not s.would_lose_audio()
        assert again() and s.in_its_file
    s.set_audio(np.zeros(1600, np.float32), s.sr, name="recording")
    assert not s.in_its_file                                 # a take has no file
