# -*- coding: utf-8 -*-
"""The window's back end: the plot data, the player, the Studio commands
and the local server. No browser; the page itself is checked by hand in a
browser and in the window."""
from __future__ import annotations

import ast
import http.client
import json
import re
import socket
import sys
import threading
import time
import tracemalloc
from fnmatch import fnmatch
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

import kudio
from kudiostudio import i18n
from kudiostudio.shapes import SHAPES
from kudiostudio.web import analysis
from kudiostudio.web.player import Player
from kudiostudio.web.server import STATIC, LocalServer, colormap_bytes, theme_css
from kudiostudio.web.studio import AUDIO_TYPES, Prefs, Studio

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def english_afterwards():
    """A Studio loads its language into `tr`; the tests that follow expect English."""
    yield
    i18n.load(i18n.DEFAULT)


@pytest.fixture
def quiet(monkeypatch):
    """Playback that reports success and plays nothing."""
    played = []

    def play_audio(y, rate=None, **_):
        played.append((len(y), rate))

    monkeypatch.setattr(kudio, "play_audio", play_audio)
    return played


@pytest.fixture
def studio(tmp_path, quiet):
    s = Studio(prefs=Prefs(tmp_path / "window.json"), language="en")
    yield s
    s.shutdown()


@pytest.fixture
def server(studio):
    srv = LocalServer(studio, 0)
    srv.start()
    yield srv
    srv.close()


def _events(studio):
    seen = []
    q = studio.events.subscribe()

    def drain():
        while not q.empty():
            seen.append(q.get_nowait())
        return seen

    return drain


# ------------------------------------------------------------------ analysis

def test_peaks_hold_each_columns_lowest_and_highest_sample():
    sr = 1000
    y = np.zeros(1000, np.float32)
    y[10], y[20] = 0.9, -0.7          # both in the first of ten columns
    y[950] = 0.5                      # the last column
    p = analysis.peaks(y, sr, 0.0, 1.0, 10)
    assert p.kind == "peaks"
    assert p.values.shape == (10, 2)
    assert tuple(p.values[0]) == pytest.approx((-0.7, 0.9))
    assert tuple(p.values[9]) == pytest.approx((0.0, 0.5))
    assert p.step == pytest.approx(0.1, rel=0.01)


def test_zoomed_in_far_the_samples_themselves_are_sent():
    sr = 1000
    y = np.arange(1000, dtype=np.float32) / 1000
    p = analysis.peaks(y, sr, 0.5, 0.51, 400)
    assert p.kind == "samples"
    assert p.start == pytest.approx(0.5)
    assert p.step == pytest.approx(1 / sr)
    assert p.values[0] == pytest.approx(0.5)


def test_peaks_outside_the_clip_are_empty():
    p = analysis.peaks(np.ones(100, np.float32), 100, 5.0, 6.0, 10)
    assert p.kind == "samples" and len(p.values) == 0


def test_stereo_is_mixed_down_across_the_channels():
    """(frames, channels), as kudio.file_load gives it -- also for a clip of
    fewer frames than channels, where guessing by the shorter side mixes
    the frames together instead."""
    left_right = np.stack([np.ones(50), -np.ones(50) * 0.5], axis=1)
    assert analysis.mono(left_right).shape == (50,)
    assert analysis.mono(left_right)[0] == pytest.approx(0.25)
    one_frame = np.array([[0.2, 0.6]], np.float32)
    assert analysis.mono(one_frame).tolist() == pytest.approx([0.4])


def test_settings_refuse_what_kudio_would_choke_on():
    with pytest.raises(ValueError, match="unknown view"):
        analysis.Settings(mode="cqt").checked()
    with pytest.raises(ValueError, match="n_fft"):
        analysis.Settings(n_fft=16).checked()
    assert "n_mfcc=13" in analysis.Settings(mode="mfcc", n_mfcc=13).call()


@pytest.mark.parametrize("mode, top", [("stft", 4000.0), ("mel", 32.0), ("mfcc", 20.0)])
def test_each_view_spans_what_its_axis_says(mode, top):
    sr = 8000
    t = np.arange(sr) / sr
    y = (0.5 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    img = analysis.image(y, sr, analysis.Settings(mode=mode, n_mels=32, n_mfcc=20))
    assert img.data.ndim == 2 and img.data.shape[0] > 10
    assert img.y_max == top
    assert img.duration == pytest.approx(1.0)
    assert img.levels[1] > img.levels[0]


def test_the_slice_puts_the_highest_bin_in_the_top_row():
    data = np.zeros((100, 8), np.float32)
    data[:, -1] = 1.0
    img = analysis.Image(data, 1.0, 8.0, "Frequency", "Hz", (0.0, 1.0))
    part = analysis.image_slice(img, 0.0, 1.0, columns=50, rows=8)
    assert part.pixels.shape == (8, 50)
    assert part.pixels.dtype == np.uint8
    assert (part.pixels[0] == 255).all() and (part.pixels[1:] == 0).all()


def test_a_one_frame_click_survives_the_zoomed_out_slice():
    data = np.zeros((10000, 4), np.float32)
    data[5003, 2] = 1.0
    img = analysis.Image(data, 10.0, 4.0, "Frequency", "Hz", (0.0, 1.0))
    part = analysis.image_slice(img, 0.0, 10.0, columns=100, rows=4)
    assert part.pixels.max() == 255


def test_a_zoom_into_the_axis_gets_its_bins_at_full_resolution():
    data = np.zeros((10, 1000), np.float32)
    data[:, 10] = 1.0                       # one bin near the bottom
    img = analysis.Image(data, 1.0, 1000.0, "Frequency", "Hz", (0.0, 1.0))
    whole = analysis.image_slice(img, 0.0, 1.0, columns=10, rows=50)
    assert whole.pixels.shape == (50, 10)   # pooled 20 bins to a row
    low = analysis.image_slice(img, 0.0, 1.0, columns=10, rows=50, y0=0.0, y1=50.0)
    assert low.pixels.shape == (50, 10)     # 50 bins, one each
    assert (low.y0, low.y1) == (0.0, 50.0)
    lit = np.flatnonzero(low.pixels[:, 0])
    assert lit.tolist() == [50 - 1 - 10]    # bin 10, counted from the top


def test_the_slice_reports_the_whole_frames_it_covers():
    img = analysis.Image(np.zeros((100, 4), np.float32), 1.0, 4.0, "", None, (0.0, 1.0))
    part = analysis.image_slice(img, 0.234, 0.5, columns=1000, rows=4)
    assert part.t0 == pytest.approx(0.23)
    assert part.t1 == pytest.approx(0.50)
    assert part.pixels.shape == (4, 27)


# -------------------------------------------------------------------- player

def test_the_player_says_when_it_ran_out(quiet):
    done = threading.Event()
    ends = []
    player = Player(on_finished=lambda end: (ends.append(end), done.set()))
    # short enough to wait for; whether it still plays when play() returns
    # depends on how long the first sounddevice import took
    playback = player.play(np.zeros(800, np.float32), 16000, t0=1.0)
    assert playback.start == 1.0 and playback.end == pytest.approx(1.05)
    assert done.wait(5.0)
    assert ends == [pytest.approx(1.05)]
    assert not player.playing
    assert player.position == pytest.approx(1.05)


def test_stopping_is_not_running_out(quiet):
    ends = []
    player = Player(on_finished=ends.append)
    player.play(np.zeros(16000, np.float32), 16000)
    time.sleep(0.05)
    where = player.stop()
    assert 0.0 < where < 1.0
    time.sleep(0.05)
    assert ends == [] and not player.playing


def test_a_backend_that_raises_is_reported_not_raised(monkeypatch):
    def broken(*_, **__):
        raise OSError("no output device")

    monkeypatch.setattr(kudio, "play_audio", broken)
    failed = threading.Event()
    messages = []
    player = Player(on_failed=lambda m: (messages.append(m), failed.set()))
    player.play(np.zeros(1600, np.float32), 16000)
    assert failed.wait(2.0)
    assert "no output device" in messages[0]
    assert not player.playing


def test_a_playback_failure_reads_in_chinese(tmp_path):
    studio = Studio(prefs=Prefs(tmp_path / "window.json"), language="zh_TW")
    try:
        drain = _events(studio)
        studio._on_play_failed("DependencyError: 'sounddevice' is required for this feature. "
                               "Install it with: pip install kudio[audio]")
        said = [e["text"] for e in drain() if e["type"] == "message"]
        assert said == ["播放失敗 — DependencyError: 'sounddevice' is required for this "
                        "feature. Install it with: pip install kudio[audio]"]
    finally:
        studio.shutdown()


def test_gain_is_applied_and_clipped(quiet, monkeypatch):
    got = []
    monkeypatch.setattr(kudio, "play_audio", lambda y, rate=None: got.append(np.array(y)))
    player = Player()
    player.play(np.full(100, 0.5, np.float32), 1000, gain_db=12.0)
    player.stop()
    assert got[0].max() == 1.0


def test_a_clip_is_played_as_it_is_where_nothing_has_to_change(monkeypatch):
    """A copy of half an hour is 256 MB. The samples are the session's own, so what does
    have to be clipped is clipped in another array."""
    got = []
    monkeypatch.setattr(kudio, "play_audio", lambda y, rate=None: got.append(y))
    fine = np.array([-1, 0.5, 1], np.float32)
    hot = np.array([-1.5, 0.5, 1.25, np.nan], np.float32)
    player = Player()
    for y, gain in ((fine, 0.0), (hot, 0.0), (fine, 6.0)):
        before = y.copy()
        player.play(y, 1000, gain_db=gain)
        player.stop()
        assert np.array_equal(y, before, equal_nan=True)
    assert np.shares_memory(got[0], fine)
    assert np.array_equal(got[1], np.array([-1, 0.5, 1, np.nan], np.float32), equal_nan=True)
    assert np.allclose(got[2], [-1, 0.5 * 10 ** 0.3, 1])


# -------------------------------------------------------------------- studio

def test_the_first_state_showing_new_audio_has_a_new_version(studio, tone):
    """Loading clears the selection before it announces the audio. Were the
    version a count of signals, a state pushed in between would carry the
    new audio under the old number, and the page would keep its view of the
    last clip's timeline."""
    drain = _events(studio)
    before = studio.version
    studio.call("open_files", [[str(tone)]])
    states = [e["state"] for e in drain() if e["type"] == "state"]
    with_audio = [s for s in states if s["has_audio"]]
    assert with_audio
    assert all(s["version"] > before for s in with_audio)
    assert len({s["version"] for s in with_audio}) == 1


def test_a_selection_is_not_new_audio_but_ab_is(studio, tone):
    studio.call("open_files", [[str(tone)]])
    first = studio.call("state")["version"]
    studio.call("set_selection", [0.1, 0.4])
    assert studio.call("state")["version"] == first
    y, sr = studio.session.y, studio.session.sr
    studio.session.set_audio(y * 0.5, sr, undo_label="halve", keep_original=True)
    edited = studio.call("state")["version"]
    assert edited > first
    state = studio.call("set_compare", [True])
    assert state["comparing"] and state["version"] > edited


def test_a_tiny_drag_clears_the_selection(studio, tone):
    studio.call("open_files", [[str(tone)]])
    assert studio.call("set_selection", [0.2, 0.5])["selection"] == [0.2, 0.5]
    assert studio.call("set_selection", [0.3, 0.30001])["selection"] is None


def test_the_file_list_keeps_each_file_once(studio, tone):
    studio.call("open_files", [[str(tone)]])
    state = studio.call("open_files", [[str(tone)]])
    assert [f["name"] for f in state["files"]] == ["tone.wav"]
    assert state["name"] == "tone.wav" and state["sr"] == 16000


def test_a_file_that_will_not_open_is_reported(studio, tmp_path):
    drain = _events(studio)
    bad = tmp_path / "not-audio.wav"
    bad.write_text("hello")
    state = studio.call("open_files", [[str(bad)]])
    assert not state["has_audio"]
    assert any(e["type"] == "message" and "not-audio.wav" in e["text"] for e in drain())


def test_every_kind_of_file_the_open_dialog_offers_opens(studio, tmp_path):
    """kudio reads through soundfile, so the dialog offers what soundfile
    reads; a file of a pattern that it has no format for never opens."""
    y = (0.3 * np.sin(2 * np.pi * 440 * np.arange(16000) / 16000)).astype(np.float32)
    extensions = re.findall(r"\*\.(\w+)", AUDIO_TYPES[0])
    assert "wav" in extensions
    for ext in extensions:
        container = {"aif": "AIFF"}.get(ext, ext.upper())
        assert container in sf.available_formats(), f"soundfile reads no .{ext}"
        path = tmp_path / f"clip.{ext}"
        sf.write(str(path), y, 16000, format=container)
        state = studio.call("load", [str(path)])
        assert state["name"] == path.name and state["sr"] == 16000, ext


def test_analysis_settings_are_checked_and_kept(studio, tmp_path):
    state = studio.call("set_analysis", kwargs={"mode": "mel", "n_mels": "48"})
    assert state["analysis"]["mode"] == "mel" and state["analysis"]["n_mels"] == 48
    assert "n_mels=48" in state["call"]
    with pytest.raises(ValueError):
        studio.call("set_analysis", kwargs={"n_fft": 4})
    again = Studio(prefs=Prefs(tmp_path / "window.json"), language="en")
    assert again.settings.mode == "mel" and again.settings.n_mels == 48


def test_playback_events_carry_the_timeline(studio, tone, quiet):
    studio.call("open_files", [[str(tone)]])
    studio.call("set_selection", [0.25, 0.5])
    drain = _events(studio)
    result = studio.call("play")
    assert result["playing"] and quiet
    stopped = studio.call("stop")
    assert not stopped["playing"]
    events = [e for e in drain() if e["type"] == "playback"]
    assert events[0] == {"type": "playback", "playing": True, "start": 0.25,
                         "end": pytest.approx(0.5)}
    assert events[-1]["playing"] is False
    assert 0.25 <= events[-1]["position"] <= 0.5


def test_seeking_moves_the_playhead_inside_the_clip(studio, tone):
    studio.call("open_files", [[str(tone)]])
    assert studio.call("seek", [0.4])["position"] == pytest.approx(0.4)
    assert studio.call("seek", [9.0])["position"] == pytest.approx(1.0)


def test_levels_are_measured_once_per_version(studio, tone):
    studio.call("open_files", [[str(tone)]])
    first = studio.call("levels")
    assert first["peak_dbfs"] == pytest.approx(20 * np.log10(0.4), abs=0.1)
    assert first["lufs"] is not None and not first["clipped"]
    assert studio.call("levels") is first
    # one second is shorter than the short-term window: no curve, not a bad one
    assert first["curve"] is None and first["short_term_s"] == kudio.SHORT_TERM


@pytest.mark.parametrize("language, said", [
    ("en", "There was not enough memory for this."), ("zh_TW", "記憶體不夠，這一步沒有做完。")])
def test_the_page_hears_that_there_was_no_memory(server, studio, tone, monkeypatch, language, said):
    _post(server, "set_language", {"args": [language]})
    _post(server, "open_files", {"args": [[str(tone)]]})

    def none_left(*args):
        raise MemoryError("Unable to allocate 513. MiB for an array with shape (67200000,)")
    monkeypatch.setattr("kudiostudio.web.studio.measure", none_left)
    monkeypatch.setattr(analysis, "image", none_left)
    assert _post(server, "levels")[1] == {"ok": False, "error": said}
    response, body = _get(server, "/data/image?t0=0&t1=1", {"X-Kudio-Token": server.token})
    assert response.status == 422 and json.loads(body)["error"] == said


def test_the_loudness_curve_comes_with_the_levels(studio, tmp_path):
    sr = 16000
    t = np.arange(6 * sr) / sr
    y = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    path = tmp_path / "six.wav"
    kudio.save_wave(path, y, sr)
    studio.call("open_files", [[str(path)]])
    curve = studio.call("levels")["curve"]
    assert len(curve["times"]) == len(curve["lufs"]) > 10
    assert all(isinstance(v, float) or v is None for v in curve["lufs"])
    loud = [v for v in curve["lufs"] if v is not None]
    assert max(loud) == pytest.approx(-13.7, abs=1.5)


def test_switching_language_measures_the_problems_again(studio, tone):
    """The problem lines are translated as they are measured, so the cached
    ones would stay in the old language."""
    studio.call("open_files", [[str(tone)]])
    english = studio.call("levels")
    table = studio.call("set_language", ["zh_TW"])
    assert table["language"] == "zh_TW" and table["messages"]
    chinese = studio.call("levels")
    assert chinese is not english
    assert chinese["problems"] == [i18n.translate(p, "zh_TW") for p in english["problems"]]


def test_settings_survive_a_damaged_file(tmp_path):
    path = tmp_path / "window.json"
    path.write_text("{not json")
    prefs = Prefs(path)
    assert prefs.get("language") is None
    prefs.set("language", "zh_TW")
    assert Prefs(path).get("language") == "zh_TW"


# -------------------------------------------------------------------- server

def _get(server, path, headers=None, host=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
    if host is not None:
        conn.putrequest("GET", path, skip_host=True)
        conn.putheader("Host", host)
        for k, v in (headers or {}).items():
            conn.putheader(k, v)
        conn.endheaders()
    else:
        conn.request("GET", path, headers=headers or {})
    response = conn.getresponse()
    body = response.read()
    conn.close()
    return response, body


def _post(server, name, payload=None, token=True, raw=None):
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=30)
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Kudio-Token"] = server.token
    body = raw if raw is not None else json.dumps(payload or {}).encode()
    conn.request("POST", f"/api/{name}", body=body, headers=headers)
    response = conn.getresponse()
    data = json.loads(response.read())
    conn.close()
    return response.status, data


def _until_closed(sock):
    received = b""
    while True:
        chunk = sock.recv(65536)
        if not chunk:
            return received
        received += chunk


def test_the_page_gets_the_token_only_from_a_request_that_had_it(server):
    _, without = _get(server, "/")
    assert server.token.encode() not in without
    assert b'name="kudio-token" content=""' in without
    _, with_token = _get(server, f"/?token={server.token}")
    assert server.token.encode() in with_token


def test_another_host_name_is_refused(server):
    response, _ = _get(server, f"/?token={server.token}", host="attacker.example:80")
    assert response.status == 403
    response, _ = _get(server, "/", host=f"localhost:{server.port}")
    assert response.status == 200


def test_commands_need_the_token(server):
    status, data = _post(server, "state", token=False)
    assert status == 403 and data == {"ok": False, "error": "token"}
    status, data = _post(server, "state")
    assert status == 200 and data["ok"] and data["result"]["has_audio"] is False


def test_a_refused_post_does_not_poison_the_next_request(server):
    """The body of a refused POST has to be read off the kept-alive
    connection, or it is taken for the next request line (a 501)."""
    body = b'{"args":[],"kwargs":{}}'
    refused = (f"POST /api/state HTTP/1.1\r\nHost: 127.0.0.1:{server.port}\r\n"
               f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n"
               ).encode() + body
    following = f"GET /theme.css HTTP/1.1\r\nHost: 127.0.0.1:{server.port}\r\n\r\n".encode()
    with socket.create_connection(("127.0.0.1", server.port), timeout=5) as s:
        s.sendall(refused + following)
        received = b""
        try:
            while True:
                chunk = s.recv(65536)
                if not chunk:
                    break
                received += chunk
        except socket.timeout:
            pass
    assert received.startswith(b"HTTP/1.1 403")
    assert b"Connection: close" in received
    assert b" 501 " not in received


def test_a_refused_post_is_answered_after_its_body_arrives(server):
    """http.client sends the headers and the body in two writes, and on a busy
    machine the body can trail by a while. If the server answers the headers
    alone and closes, the body lands on a closed socket and draws a reset,
    and on Windows the client loses the 403 it has not read yet (WinError
    10053 in getresponse). The pauses stand in for the busy machine."""
    body = b'{"args":[],"kwargs":{}}'
    head = (f"POST /api/state HTTP/1.1\r\nHost: 127.0.0.1:{server.port}\r\n"
            f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n"
            ).encode()
    for _ in range(3):
        with socket.create_connection(("127.0.0.1", server.port), timeout=10) as s:
            s.sendall(head)
            time.sleep(0.1)
            s.sendall(body)
            time.sleep(0.1)
            received = _until_closed(s)
        assert received.startswith(b"HTTP/1.1 403")
        assert received.endswith(b'{"ok": false, "error": "token"}')


def test_a_refused_post_claiming_a_huge_body_is_not_waited_for(server):
    """Only a body up to REFUSED_BODY_LIMIT is waited for. One that claims a
    terabyte gets its 403 at once, instead of the server reading for as long
    as the client cares to send."""
    head = (f"POST /api/state HTTP/1.1\r\nHost: 127.0.0.1:{server.port}\r\n"
            f"Content-Type: application/json\r\nContent-Length: {10 ** 12}\r\n\r\n"
            ).encode()
    with socket.create_connection(("127.0.0.1", server.port), timeout=5) as s:
        s.sendall(head)
        received = _until_closed(s)
    assert received.startswith(b"HTTP/1.1 403")
    assert received.endswith(b'{"ok": false, "error": "token"}')


def test_unknown_commands_and_bad_bodies(server):
    assert _post(server, "no_such_thing")[0] == 404
    assert _post(server, "state", raw=b"{nope")[0] == 400
    status, data = _post(server, "set_selection", {"args": ["a", "b", "c"]})
    assert status == 400 and not data["ok"]


def test_a_failing_command_answers_instead_of_dropping(server, monkeypatch):
    def boom():
        raise RuntimeError("disk on fire")

    monkeypatch.setitem(server.studio.commands, "revert", boom)
    status, data = _post(server, "revert")
    assert status == 200 and data == {"ok": False, "error": "RuntimeError: disk on fire"}


def test_plot_data_comes_as_bytes_with_its_description(server, tone):
    _post(server, "open_files", {"args": [[str(tone)]]})
    headers = {"X-Kudio-Token": server.token}
    response, body = _get(server, "/data/peaks?t0=0&t1=1&columns=100", headers)
    assert response.getheader("X-Kudio-Kind") == "peaks"
    values = np.frombuffer(body, "<f4").reshape(-1, 2)
    assert values.shape == (100, 2)
    assert values.max() == pytest.approx(0.4, abs=0.01)

    response, body = _get(server, "/data/image?t0=0&t1=1&columns=64&rows=32", headers)
    rows, columns = int(response.getheader("X-Kudio-Rows")), int(response.getheader("X-Kudio-Columns"))
    assert len(body) == rows * columns and rows <= 32 and columns <= 64
    assert response.getheader("X-Kudio-Units") == "Hz"
    assert float(response.getheader("X-Kudio-Ymax")) == 8000.0
    # 440 Hz sits low on the axis, so near the bottom row of the image
    pixels = np.frombuffer(body, np.uint8).reshape(rows, columns)
    assert pixels.mean(axis=1).argmax() > rows * 0.8

    # zoomed to 0-1000 Hz, the same tone is near the middle
    response, body = _get(server, "/data/image?t0=0&t1=1&columns=64&rows=32&y0=0&y1=1000",
                          headers)
    y1 = float(response.getheader("X-Kudio-Y1"))
    assert float(response.getheader("X-Kudio-Y0")) == 0.0 and 1000 <= y1 < 1032
    rows = int(response.getheader("X-Kudio-Rows"))
    pixels = np.frombuffer(body, np.uint8).reshape(rows, -1)
    assert 0.35 < pixels.mean(axis=1).argmax() / rows < 0.65

    response, _ = _get(server, "/data/peaks?t0=0&t1=1&columns=100")
    assert response.status == 403


def test_no_audio_is_an_empty_answer_not_an_error(server):
    headers = {"X-Kudio-Token": server.token}
    response, body = _get(server, "/data/image?t0=0&t1=1&columns=64&rows=32", headers)
    assert response.status == 200 and body == b""
    assert response.getheader("X-Kudio-Kind") == "empty"


def test_static_files_stay_inside_the_static_folder(server):
    response, body = _get(server, "/static/js/main.js")
    assert response.status == 200
    assert response.getheader("Content-Type").startswith("text/javascript")
    for sneaky in ("/static/../server.py", "/static/..%2fserver.py", "/static/%2e%2e/studio.py"):
        assert _get(server, sneaky)[0].status == 404


def test_theme_icons_and_colours_come_from_the_python_side(server):
    response, css = _get(server, "/theme.css")
    assert b"--base:" in css and b"--primary-soft:" in css
    assert css.decode() == theme_css()
    _, icons = _get(server, "/icons.json")
    assert json.loads(icons) == SHAPES
    _, lut = _get(server, "/colormap.bin")
    assert lut == colormap_bytes() and len(lut) == 768


def test_the_event_stream_starts_with_the_state(server):
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
    conn.request("GET", f"/events?token={server.token}")
    response = conn.getresponse()
    assert response.getheader("Content-Type").startswith("text/event-stream")
    line = response.fp.readline()
    conn.close()
    event = json.loads(line.decode()[len("data: "):])
    assert event["type"] == "state" and "version" in event["state"]


# ---------------------------------------------------------------------- page

#: names the page shows as they are: kudio's own parameter names, Python's
#: None where a seed is left to chance (as the call reads), and the
#: language menu's title, which is in both languages on purpose
UNTRANSLATED = {"STFT", "Mel", "MFCC", "n_fft", "hop_length", "n_mels", "n_mfcc",
                "None", "Language / 語言"}

#: a keyword name, as the parameter lists label a parameter ("cutoff",
#: "db_range low"), a special value ("random"), or the kudio function a box
#: is for ("kudio.f0 (pYIN)", "kudio.record / kudio.StreamRecorder"): shown
#: as it is
IDENTIFIER = re.compile(r"^[a-z][a-z0-9_.]*( (low|high))?$"
                        r"|^kudio\.[\w.]+( \([^)]*\))?( / kudio\.[\w.]+)?$")

_JS_STRING = r'"((?:[^"\\]|\\.)*)"'
#: where the page modules hand English to `t`, directly or through a helper
_JS_CALLS = re.compile(
    r"(?:\bt|menuText|section|button|check|hint|\.row)\(\s*" + _JS_STRING)
#: and to `put`, which fills in the names
_JS_PUT = re.compile(r'\bput\(\s*"([^"]*\{\}[^"]*)"')
_JS_KEYS = re.compile(
    r"\b(?:label|title|tip|text|placeholder|submit|special)\s*:\s*(?:t\()?" + _JS_STRING)
#: the TIPS table in main.js: id -> tooltip
_JS_TIPS = re.compile(r'^\s*"?[\w-]+"?\s*:\s*' + _JS_STRING + r",?\s*$", re.M)


def _js_strings(text):
    found = set()
    for pattern in (_JS_CALLS, _JS_KEYS, _JS_PUT):
        found |= {json.loads(f'"{s}"') for s in pattern.findall(text)}
    tips = text.split("const TIPS = {", 1)
    if len(tips) == 2:
        block = tips[1].split("};", 1)[0]
        found |= {json.loads(f'"{s}"') for s in _JS_TIPS.findall(block)}
    return found


def _page_strings():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    found = {m.group(1).strip()
             for m in re.finditer(r"<\w+[^>]*\bdata-t\b(?!-)[^>]*>([^<]*)<", html)}
    found |= set(re.findall(r'data-t-title="([^"]*)"', html))
    for js in (STATIC / "js").rglob("*.js"):
        found |= _js_strings(js.read_text(encoding="utf-8"))
    return {s for s in found if s and re.search(r"[A-Za-z]", s)}


def _needs_translation(text):
    return text not in UNTRANSLATED and not IDENTIFIER.match(text)


def _tool_strings():
    """What the panels' Python halves put on the page: the parameter lists'
    labels, tooltips, check box texts, notes, placeholders and dialog titles;
    the tool modules' tips, notes and choices; and the busy labels jobs run
    under, which the status bar shows."""
    import kudiostudio.tools as tools_package
    from kudiostudio.tools import effects, enhance, metrics, pitch
    found = set()
    for params in effects.PARAMS.values():
        for p in params:
            found |= {p.label, p.text, p.tip, p.placeholder, p.title, p.special}
    for module in (effects, enhance, metrics, pitch):
        for name, value in vars(module).items():
            if name.isupper() and isinstance(value, str) and \
                    re.search(r"(_TIP|_HINT|_NOTE|^NOTHING_)", name):
                found.add(value)
    found |= {label for label, _, _ in pitch.RANGES}
    found |= set(metrics.REFERENCES)
    found |= {text for text, _ in enhance.OTHER_METHODS}
    panels = Path(tools_package.__file__).parent.parent / "web" / "panels"
    for source in panels.glob("*.py"):
        found |= set(re.findall(r'start_job\(\s*"([^"]+)"', source.read_text(encoding="utf-8")))
    return {s for s in found if s}


def test_every_string_on_the_page_has_a_chinese_translation():
    strings = _page_strings() | _tool_strings()
    assert "Waveform" in strings and "Select all" in strings
    assert "Cu&t\tCtrl+X" in strings                     # a menu entry
    assert "zero-phase (no time shift)" in strings       # from tools.effects
    table = i18n.table("zh_TW")
    missing = sorted(s for s in strings if _needs_translation(s) and s not in table)
    assert missing == []


@pytest.mark.parametrize("module", sorted(p.relative_to(STATIC).as_posix()
                                          for p in (STATIC / "js").rglob("*.js")))
def test_every_page_module_parses(module):
    """A broken module loads as a blank panel, or a blank window, and says
    so only in the browser's console. Node reads them the way the page does."""
    import shutil
    import subprocess
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    done = subprocess.run([node, "--input-type=module", "--check"],
                          input=(STATIC / module).read_text(encoding="utf-8"),
                          capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr


def test_every_page_file_is_packaged():
    try:
        import tomllib
    except ImportError:
        tomllib = pytest.importorskip("tomli")
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    patterns = config["tool"]["setuptools"]["package-data"]["kudiostudio"]
    package = ROOT / "kudiostudio"
    window_icon = package / "assets" / "logo.ico"
    def matches(relative, pattern):
        # as setuptools globs: a * stays inside one folder, which fnmatch's
        # does not -- "js/*.js" must not cover "js/panels/effects.js"
        parts, wanted = relative.split("/"), pattern.split("/")
        return len(parts) == len(wanted) and all(map(fnmatch, parts, wanted))

    for path in [window_icon, *STATIC.rglob("*")]:
        if path.is_file() and "__pycache__" not in path.parts:
            relative = path.relative_to(package).as_posix()
            assert any(matches(relative, p) for p in patterns), relative
    # the window is the program, so what draws it is no extra
    needs = " ".join(config["project"]["dependencies"]).lower()
    assert "pywebview" in needs


def test_kudio_5_5_0_is_the_floor_and_sounddevice_the_one_sound_backend():
    """kudio records both kinds of take through sounddevice, which its [audio] brings,
    so PyAudio is asked for nowhere. 5.4 is refused at install: it has no find_flat_tops
    and no same_channels, and Level and quality needs both."""
    try:
        import tomllib
    except ImportError:
        tomllib = pytest.importorskip("tomli")
    from packaging.requirements import Requirement
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    extras = project["optional-dependencies"]
    kudios = [Requirement(spec) for spec in
              [*project["dependencies"], *extras["eval"], *extras["dnsmos"]]
              if Requirement(spec).name == "kudio"]
    assert [sorted(r.extras) for r in kudios] == [["audio", "viz"], ["eval"], ["dnsmos"]]
    for r in kudios:
        assert not r.specifier.contains("5.4.0") and r.specifier.contains("5.5.0"), r
    every = [*project["dependencies"], *(s for specs in extras.values() for s in specs)]
    assert not [s for s in every if Requirement(s).name.lower() in ("pyaudio", "sounddevice")]
    assert extras["audio"] == []


# ----------------------------------------------------- the same clip, edited

def test_an_edit_of_the_same_clip_keeps_the_colour_scale(studio, tone):
    """A denoised clip drawn on its own levels looks as bright as the noisy
    one: the colour scale has to stay put while the clip is the same."""
    studio.call("open_files", [[str(tone)]])
    first = studio.image()[0].levels
    s = studio.session
    s.set_audio(s.y * 0.01, s.sr, undo_label="40 dB down", keep_original=True)
    assert studio.image()[0].levels == first
    # what frame-based processing gives back, 128 samples short, is the same clip
    s.set_audio(s.y[:-128], s.sr, undo_label="denoise", keep_original=True)
    assert studio.image()[0].levels == first
    # a trim is not, and neither is a view made another way
    s.set_audio(s.y[:len(s.y) // 4], s.sr, undo_label="trim", keep_original=True)
    trimmed = studio.image()[0].levels
    assert trimmed != first
    studio.call("set_analysis", kwargs={"n_fft": 1024})
    assert studio.image()[0].levels != trimmed


def test_another_file_of_the_same_length_gets_its_own_scale(studio, tone, tmp_path):
    studio.call("open_files", [[str(tone)]])
    first = studio.image()[0].levels
    y, sr = kudio.file_load(str(tone), sr=None)
    other = tmp_path / "quiet.wav"
    kudio.save_wave(other, (y * 0.01).astype(np.float32), sr)
    studio.call("open_files", [[str(other)]])
    assert studio.image()[0].levels != first


def test_a_pause_breaks_the_loudness_curve_rather_than_sinking_it(studio, tmp_path):
    """After sound, a pause measures the weighting filter's tail -- finite,
    and thousands of LU down -- not -inf. Drawn as a level it drags the
    curve's axis down with it."""
    from kudiostudio.web.studio import SILENCE_LUFS
    sr = 16000
    t = np.arange(12 * sr) / sr
    y = 0.3 * np.sin(2 * np.pi * 440 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.3 * t))
    y[4 * sr:8 * sr] = 0.0
    path = tmp_path / "pause.wav"
    kudio.save_wave(path, y.astype(np.float32), sr)
    studio.call("open_files", [[str(path)]])
    lufs = studio.call("levels")["curve"]["lufs"]
    assert None in lufs, "the pause is a gap"
    assert min(v for v in lufs if v is not None) >= SILENCE_LUFS


# ------------------------------------------------------------ the server, worn

def test_a_missing_logo_is_a_404_not_a_dropped_connection(server, monkeypatch, tmp_path):
    from kudiostudio.web import server as module
    monkeypatch.setattr(module, "LOGO", tmp_path / "logo.png")
    response, _ = _get(server, "/assets/logo.png")
    assert response.status == 404
    assert _get(server, "/theme.css")[0].status == 200


def test_a_request_the_page_gave_up_on_prints_no_traceback(server, capsys):
    """The page drops a request for peaks or an image whenever a newer one
    replaces it; the write into the closed socket is not worth a traceback.
    Anything else still is."""
    try:
        raise ConnectionAbortedError(10053, "the page went away")
    except ConnectionAbortedError:
        server.handle_error(None, ("127.0.0.1", 1))
    assert capsys.readouterr().err == ""
    try:
        raise ValueError("a real fault")
    except ValueError:
        server.handle_error(None, ("127.0.0.1", 1))
    assert "a real fault" in capsys.readouterr().err


# ------------------------------------------------ the analysis at high rates

def test_the_frame_reaches_65536_points_and_no_further():
    """2.9 Hz a bin at 192 kHz, fine enough to part the lines of a 50 Hz hum;
    the box stopped at 8192, 23 Hz."""
    assert analysis.Settings(n_fft=65536, hop_length=16384).checked().n_fft == 65536
    with pytest.raises(ValueError, match="n_fft"):
        analysis.Settings(n_fft=131072).checked()


def test_an_image_too_large_to_hold_is_refused_with_what_to_change():
    y = np.zeros(192000 * 60, np.float32)
    with pytest.raises(ValueError, match="raise hop_length or lower n_fft"):
        analysis.image(y, 192000, analysis.Settings(n_fft=65536, hop_length=64))


def test_a_frame_that_is_long_for_its_hop_is_refused_as_well():
    """3.8 seconds at 32 kHz: all of it would be one part, and that 2 GB."""
    settings = analysis.Settings(n_fft=65536, hop_length=16)
    with pytest.raises(ValueError, match="raise hop_length or lower n_fft"):
        analysis.image(np.zeros(121_600, np.float32), 32000, settings)


def test_five_minutes_at_48_khz_are_worked_out_in_one_go(monkeypatch):
    """In parts that takes three times as long."""
    calls = []
    monkeypatch.setattr(analysis, "_whole_image", lambda y, *a: calls.append(len(y)) or np.zeros((2, 2)))
    monkeypatch.setattr(analysis, "_long_image", lambda *a: pytest.fail("in parts"))
    analysis.image(np.zeros(48000 * 300, np.float32), 48000, analysis.Settings())
    assert calls == [48000 * 300]


SLICES = ((0.0, 99.0, 300, 100, False), (0.0, 99.0, 300, 100, True), (0.7, 2.05, 5000, 4000, False))


@pytest.mark.parametrize("sound", ["steady", "pauses", "rising", "silent", "quiet"])
@pytest.mark.parametrize("settings", [
    dict(), dict(n_fft=1023, hop_length=100), dict(n_fft=4096, hop_length=300), dict(mode="mel"),
    dict(mode="mfcc"), dict(mode="mfcc", n_mfcc=13, n_fft=2048, hop_length=512)], ids=str)
def test_a_long_clip_is_drawn_as_it_is_whole(monkeypatch, settings, sound):
    """Worked out in parts and kept in bytes, on the scale that all of it has together."""
    sr, n = 8000, 8000 * 6 + 77
    y = 0.05 * np.random.default_rng(0).standard_normal(n) + 0.2 * np.sin(np.arange(n) / 5)
    y = {"steady": y, "pauses": y * (np.arange(n) % 9000 < 3000), "silent": 0 * y,
         "quiet": 2e-5 * y, "rising": y * np.linspace(0, 1, n) ** 4}[sound].astype(np.float32)
    settings = analysis.Settings(**settings)
    whole = analysis.image(y, sr, settings)
    monkeypatch.setattr(analysis, "WHOLE_VALUES", 9_000)
    monkeypatch.setattr(analysis, "PART_VALUES", 9_000)
    long = analysis.image(y, sr, settings)
    assert whole.data.dtype == np.float32 and long.data.dtype == np.uint8
    assert whole.data.shape == long.data.shape
    # BLAS rounds the last bit of a mel band by what is in the same call
    exact = settings.mode == "stft"
    assert long.levels == (whole.levels if exact else pytest.approx(whole.levels, abs=1e-4))
    for t0, t1, columns, rows, log in SLICES:
        a, b = (analysis.image_slice(i, t0, t1, columns, rows, log=log) for i in (whole, long))
        assert (a.t0, a.t1, a.y0, a.y1, a.log) == (b.t0, b.t1, b.y0, b.y1, b.log)
        off = np.abs(a.pixels.astype(int) - b.pixels)
        assert off.max() <= (0 if exact else 1) and np.count_nonzero(off) <= off.size / 1000


def test_a_long_clip_with_broken_samples_says_how_many(monkeypatch):
    y = np.zeros(8000 * 6, np.float32)
    y[[100, 200, -100]] = np.nan
    monkeypatch.setattr(analysis, "WHOLE_VALUES", 9_000)
    with pytest.raises(kudio.FeatureError, match="got 3 sample"):
        analysis.image(y, 8000, analysis.Settings())


def test_a_long_clip_is_never_in_memory_as_a_whole_spectrum(monkeypatch):
    monkeypatch.setattr(analysis, "WHOLE_VALUES", 4_000_000)
    y = 0.1 * np.random.default_rng(0).standard_normal(16000 * 300).astype(np.float32)
    analysis.image(y[:16000], 16000, analysis.Settings())       # what scipy keeps from then on
    tracemalloc.start()
    try:
        img = analysis.image(y, 16000, analysis.Settings())
        kept, high = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert img.data.shape == (18751, 257)
    # the complex64 spectrum of all of it is eight times the size
    assert kept < 1.1 * img.data.size and high < 8 * img.data.size + (30 << 20)


def test_an_edit_of_a_long_clip_keeps_the_colour_scale(studio, tone, monkeypatch):
    monkeypatch.setattr(analysis, "WHOLE_VALUES", 5_000)
    studio.call("open_files", [[str(tone)]])
    first = studio.image()[0]
    s = studio.session
    s.set_audio(s.y * 0.01, s.sr, undo_label="40 dB down", keep_original=True)
    second = studio.image()[0]
    assert first.data.dtype == second.data.dtype == np.uint8
    assert second.levels == first.levels and second.data.mean() < 0.5 * first.data.mean()


def test_settings_that_are_refused_do_not_cost_the_colour_scale(studio, tone, monkeypatch):
    studio.call("open_files", [[str(tone)]])
    first = studio.image()[0].levels
    s = studio.session
    s.set_audio(s.y * 0.01, s.sr, undo_label="40 dB down", keep_original=True)
    with monkeypatch.context() as m:
        m.setattr(analysis, "MAX_IMAGE_VALUES", 1000)
        studio.call("set_analysis", kwargs={"n_fft": 4096})
        with pytest.raises(ValueError, match="too large to hold"):
            studio.image()
    studio.call("set_analysis", kwargs={"n_fft": 512})
    assert studio.image()[0].levels == first


def test_a_log_axis_spaces_the_rows_evenly_in_log_frequency():
    """Bins 1 Hz apart, 0-1000 Hz; lit at 10 and at 100 Hz. On a log axis
    from 1 to 1000 Hz each decade takes a third of the rows, so the two are
    a third of the height apart, where a linear axis puts them 9% apart."""
    data = np.zeros((10, 1000), np.float32)
    data[:, 10] = data[:, 100] = 1.0
    img = analysis.Image(data, 1.0, 1000.0, "Frequency", "Hz", (0.0, 1.0))
    part = analysis.image_slice(img, 0.0, 1.0, columns=10, rows=300, log=True)
    assert part.log and part.y0 == pytest.approx(1000 / 999) and part.y1 == 1000.0
    lit = np.flatnonzero(part.pixels[:, 0])
    rows_up = 300 - 1 - lit                 # counted from the bottom
    for hz in (10, 100):
        expected = 300 * np.log(hz / part.y0) / np.log(part.y1 / part.y0)
        assert np.any(np.abs(rows_up - expected) <= 3), (hz, rows_up)
    assert not analysis.image_slice(img, 0.0, 1.0, columns=10, rows=300).log


def test_a_log_axis_is_left_to_images_in_hz():
    img = analysis.Image(np.ones((10, 64), np.float32), 1.0, 64.0, "Mel band", None, (0.0, 1.0))
    assert not analysis.image_slice(img, 0.0, 1.0, columns=10, rows=64, log=True).log


def test_a_mel_image_carries_the_frequency_of_each_band():
    sr = 16000
    y = (0.1 * np.random.default_rng(0).standard_normal(sr)).astype(np.float32)
    img = analysis.image(y, sr, analysis.Settings(mode="mel", n_mels=32))
    assert len(img.bands_hz) == 32
    assert 0 < img.bands_hz[0] < img.bands_hz[-1] < sr / 2
    assert np.all(np.diff(img.bands_hz) > 0)


@pytest.mark.parametrize("sr, n_mels", [(2, 8), (8000, 16), (11025, 4096), (16000, 40),
                                        (44100, 128), (48000, 64), (192000, 256)])
def test_the_mel_axis_is_kudios_to_the_bit(sr, n_mels):
    """The axis comes from the same place as the filters of the image,
    kudio.mel_band_hz, not from a second working of the scale that could part
    from it in the last digits."""
    assert analysis.mel_bands_hz(sr, n_mels) == tuple(kudio.mel_band_hz(n_mels, sr).tolist())
    assert not hasattr(analysis, "hz_to_mel") and not hasattr(analysis, "mel_to_hz")


def test_mel_bands_a_whole_mel_apart_are_where_the_scale_says():
    """Nyquist at 15 mel and 14 bands, then at 42 mel and 41 bands: the
    centres are the whole mels between, whose frequencies can be written
    down. 24 and 33 mel are a third and two thirds of the 27 above the knee,
    the cube root of 6.4 and its square."""
    assert analysis.mel_bands_hz(2000, 14) == pytest.approx([k * 200 / 3 for k in range(1, 15)])
    bands = analysis.mel_bands_hz(12800, 41)
    assert len(bands) == 41
    assert bands[:15] == pytest.approx([k * 200 / 3 for k in range(1, 16)])
    assert (bands[23], bands[32]) == pytest.approx((1856.6355, 3447.0955), abs=1e-4)


@pytest.mark.parametrize("sr, n_mels", [(8000, 16), (16000, 32), (48000, 40)])
def test_a_tone_at_a_band_centre_is_loudest_in_that_band(sr, n_mels):
    """The frequencies on the axis and the filters that make the image are
    worked out in two places, here and in kudio."""
    settings = analysis.Settings(mode="mel", n_mels=n_mels, n_fft=4096, hop_length=1024)
    t = np.arange(8192) / sr
    for band, hz in enumerate(analysis.mel_bands_hz(sr, n_mels)):
        img = analysis.image(0.5 * np.sin(2 * np.pi * hz * t), sr, settings)
        assert np.argmax(img.data[len(img.data) // 2]) == band, hz


@pytest.mark.parametrize("sr, n_mels", [
    (2, 8), (200, 256), (1999, 8), (2000, 14), (8000, 64), (11025, 4096), (16000, 128),
    (22050, 64), (44100, 256), (48000, 2048), (192000, 256)])
def test_mel_bands_are_where_librosa_puts_them(sr, n_mels):
    librosa = pytest.importorskip("librosa")
    theirs = librosa.mel_frequencies(n_mels=n_mels + 2, fmin=0.0, fmax=sr / 2.0)[1:-1]
    assert np.array(analysis.mel_bands_hz(sr, n_mels)) == pytest.approx(theirs, rel=1e-12)


def test_the_mel_view_is_drawn_without_librosa(monkeypatch):
    # None there makes importing it fail, as it does where it is not installed
    monkeypatch.setitem(sys.modules, "librosa", None)
    monkeypatch.setattr(kudio, "melspectrogram",
                        lambda y, n_mels, **_: np.zeros((10, n_mels), np.float32))
    img = analysis.image(np.zeros(2000, np.float32), 2000,
                         analysis.Settings(mode="mel", n_mels=14))
    assert img.bands_hz == pytest.approx([k * 200 / 3 for k in range(1, 15)])


def test_no_module_of_the_package_imports_librosa():
    """It is not one of the dependencies. Where it is installed, something
    else brought it."""
    modules = sorted((ROOT / "kudiostudio").rglob("*.py"))
    assert ROOT / "kudiostudio" / "web" / "analysis.py" in modules
    found = []
    for path in modules:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                names = [node.value]            # import_module("librosa.core")
            else:
                continue
            if any(name.split(".")[0] == "librosa" for name in names):
                found.append(f"{path.relative_to(ROOT).as_posix()}:{node.lineno}")
    assert found == []


def test_the_mfcc_takes_the_frame():
    sr = 16000
    y = (0.1 * np.random.default_rng(0).standard_normal(sr)).astype(np.float32)
    settings = analysis.Settings(mode="mfcc", n_mfcc=20, n_fft=1024, hop_length=160)
    assert settings.call() == "kudio.mfcc(y, sr, n_mfcc=20, n_fft=1024, hop_length=160)"
    img = analysis.image(y, sr, settings)
    assert img.data.shape == (1 + sr // 160, 20)
    want = kudio.mfcc(y, sr, n_mfcc=20, n_fft=1024, hop_length=160)
    assert np.array_equal(img.data, np.asarray(want[0], np.float32))


def test_the_log_axis_comes_with_where_it_starts(server, tone):
    _post(server, "open_files", {"args": [[str(tone)]]})
    _post(server, "set_analysis", {"kwargs": {"log_freq": True}})
    headers = {"X-Kudio-Token": server.token}
    response, body = _get(server, "/data/image?t0=0&t1=1&columns=64&rows=32", headers)
    assert response.getheader("X-Kudio-Scale") == "log"
    assert float(response.getheader("X-Kudio-Ymin")) == pytest.approx(8000 / 256)
    _post(server, "set_analysis", {"kwargs": {"mode": "mel"}})
    response, _ = _get(server, "/data/image?t0=0&t1=1&columns=64&rows=32", headers)
    assert response.getheader("X-Kudio-Scale") == "linear"
    assert len(response.getheader("X-Kudio-Bands-Hz").split(",")) == 64


@pytest.mark.parametrize("mode", ["mel", "mfcc"])
def test_the_size_guard_counts_the_full_stft_every_view_starts_from(monkeypatch, mode):
    """All n_fft // 2 + 1 bins are computed before the mel or MFCC image
    keeps a few dozen rows of them, so the guard has to count those:
    60 s at 192 kHz, mel, n_fft 65536 and a hop of 256 keeps 64 rows but
    computes a complex64 STFT of 45,001 x 32,769, about 11.8 GB."""
    # 1 s at 16 kHz: 32 frames of 1025 bins at n_fft 2048 and hop 512, 32,800
    # values; the 64 mel rows or 40 coefficients alone are 2,048 or 1,280
    monkeypatch.setattr(analysis, "MAX_IMAGE_VALUES", 10_000)
    y = np.random.default_rng(0).standard_normal(16000).astype(np.float32)
    settings = analysis.Settings(mode=mode, n_fft=2048, hop_length=512)
    with pytest.raises(ValueError, match="32 frames of 1025 STFT bins") as refused:
        analysis.image(y, 16000, settings)
    assert "raise hop_length" in str(refused.value)
    monkeypatch.setattr(analysis, "MAX_IMAGE_VALUES", 40_000)
    assert analysis.image(y, 16000, settings).data.size > 0


def test_the_page_can_ask_for_many_things_while_the_program_is_busy():
    """Windows refuses a connection there is no room for, and the page has no answer."""
    server = LocalServer(None, 0)               # it takes none of them, not being started
    asking = []
    try:
        for _ in range(16):
            asking.append(socket.create_connection(server.server_address, timeout=1))
    finally:
        for connection in asking:
            connection.close()
        server.server_close()


def test_a_port_a_browser_will_not_load_from_is_given_back(monkeypatch):
    """Where Windows hands out ports from 1024 up, the system can choose
    6000 or 10080, from which Chrome, WebView2 and node will not load the
    page. The server binds again until it has one they will."""
    from kudiostudio.web import server as server_module

    class FirstThreeBlocked:
        def __init__(self):
            self.seen = []

        def __contains__(self, port):
            self.seen.append(port)
            return len(self.seen) <= 3

    blocked = FirstThreeBlocked()
    monkeypatch.setattr(server_module, "BLOCKED_PORTS", blocked)
    local = server_module.LocalServer(None, 0)
    try:
        assert len(blocked.seen) == 4 and local.port == blocked.seen[-1]
        assert local.socket.getsockname()[1] == local.port
    finally:
        local.server_close()


def test_a_port_asked_for_is_kept_even_if_a_browser_would_refuse_it(monkeypatch):
    from kudiostudio.web import server as server_module

    free = server_module.LocalServer(None, 0)
    port = free.port
    free.server_close()
    monkeypatch.setattr(server_module, "BLOCKED_PORTS", frozenset({port}))
    local = server_module.LocalServer(None, port)
    try:
        assert local.port == port
    finally:
        local.server_close()
