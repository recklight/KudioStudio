# -*- coding: utf-8 -*-
"""The Files and Markers column: its width, dragged and kept, and the long
names in it, cut in the middle so the start and the extension stay."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from kudiostudio.web.studio import SIDEBAR_WIDTH, SIDEBAR_WIDTHS, Prefs, Studio

STATIC = Path(__file__).resolve().parent.parent / "kudiostudio" / "web" / "static"


def _node(tmp_path, body: str):
    """*body* run in node with sidebar.js imported; what it prints is JSON."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    script = tmp_path / "t.mjs"
    script.write_text(
        f"import {{ clampWidth, middleEllipsis, resizable }} from "
        f"{json.dumps((STATIC / 'js' / 'sidebar.js').as_uri())};\n" + body,
        encoding="utf-8")
    done = subprocess.run([node, str(script)], capture_output=True, timeout=60,
                          encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


# ------------------------------------------------------------------ the width

def test_the_width_is_kept_for_the_next_run(tmp_path):
    prefs = tmp_path / "window.json"
    studio = Studio(prefs=Prefs(prefs), language="en")
    try:
        assert studio.call("state")["sidebar"] == {
            "width": SIDEBAR_WIDTH, "default": SIDEBAR_WIDTH,
            "min": SIDEBAR_WIDTHS[0], "max": SIDEBAR_WIDTHS[1]}
        assert studio.call("set_sidebar_width", [431.6]) == 432
    finally:
        studio.shutdown()
    again = Studio(prefs=Prefs(prefs), language="en")
    try:
        assert again.call("state")["sidebar"]["width"] == 432
    finally:
        again.shutdown()


@pytest.mark.parametrize("asked, kept", [(20, SIDEBAR_WIDTHS[0]), (5000, SIDEBAR_WIDTHS[1]),
                                         ("300", 300)])
def test_the_width_is_held_to_its_range(tmp_path, asked, kept):
    studio = Studio(prefs=Prefs(tmp_path / "window.json"), language="en")
    try:
        assert studio.call("set_sidebar_width", [asked]) == kept
    finally:
        studio.shutdown()


@pytest.mark.parametrize("saved", ["wide", None, True, float("nan")])
def test_a_width_edited_into_nonsense_is_the_default(tmp_path, saved):
    prefs = Prefs(tmp_path / "window.json")
    prefs.set("sidebar_width", saved)
    studio = Studio(prefs=prefs, language="en")
    try:
        assert studio.call("state")["sidebar"]["width"] == SIDEBAR_WIDTH
    finally:
        studio.shutdown()


# ------------------------------------------------------------------ the names

def test_a_long_name_is_cut_in_the_middle_and_keeps_its_extension(tmp_path):
    """Letters of one width, so a fit is a count: 28 letters is the example in
    the user guide."""
    shown = _node(tmp_path, """
        const fits = (n) => (text) => text.length <= n;
        const name = "very_long_recording_session_take3.wav";
        process.stdout.write(JSON.stringify({
          whole: middleEllipsis(name, fits(100)),
          cut: middleEllipsis(name, fits(28)),
          short: middleEllipsis(name, fits(12)),
          no_ext: middleEllipsis("a_take_with_no_extension_at_all", fits(16)),
          dotted: middleEllipsis("session.2026.11.28.take.flac", fits(16)),
        }));
    """)
    assert shown["whole"] == "very_long_recording_session_take3.wav"
    assert shown["cut"] == "very_long_recordi…_take3.wav"
    assert len(shown["short"]) <= 12 and shown["short"].startswith("very_")
    assert shown["short"].endswith(".wav") and "…" in shown["short"]
    assert len(shown["no_ext"]) <= 16 and shown["no_ext"].startswith("a_take")
    assert shown["dotted"].endswith(".flac") and len(shown["dotted"]) <= 16


def test_the_width_held_on_the_page_leaves_the_plots_their_room(tmp_path):
    held = _node(tmp_path, """
        const bounds = { default: 248, min: 200, max: 640 };
        process.stdout.write(JSON.stringify([
          clampWidth(100, bounds), clampWidth(900, bounds), clampWidth(333.4, bounds),
          clampWidth(600, bounds, 1280, 780), clampWidth(600, bounds, 900, 780),
        ]));
    """)
    assert held == [200, 640, 333, 500, 200]


def test_a_drag_moves_the_guide_and_lays_out_once_when_let_go(tmp_path):
    """While the edge moves only the guide does: the column, and with it the
    plots, change once, when the button is let go. A double-click is the
    default width."""
    seen = _node(tmp_path, """
        const listeners = {};
        const laid = [];
        const taken = [];
        const app = {
          clientWidth: 1280,
          getBoundingClientRect: () => ({ left: 0, width: 1280 }),
          style: { setProperty: (name, value) => laid.push([name, value]) },
          classList: { add() {}, remove() {} },
        };
        const handle = {
          addEventListener: (type, fn) => { listeners[type] = fn; },
          setPointerCapture() {},
        };
        const guide = { style: {}, hidden: true };
        resizable(app, handle, guide, {
          bounds: () => ({ default: 248, min: 200, max: 640 }), room: 780,
          done: (width) => taken.push(width) });
        const at = (x) => ({ button: 0, pointerId: 1, clientX: x, preventDefault() {} });
        listeners.pointerdown(at(250));
        const moves = [];
        for (const x of [300, 360, 420]) {
          listeners.pointermove(at(x));
          moves.push([guide.style.left, guide.hidden, laid.length]);
        }
        listeners.pointerup(at(430));
        const released = { laid: [...laid], taken: [...taken], hidden: guide.hidden };
        listeners.dblclick();
        process.stdout.write(JSON.stringify({ moves, released, laid, taken }));
    """)
    assert seen["moves"] == [["300px", False, 0], ["360px", False, 0], ["420px", False, 0]]
    assert seen["released"] == {"laid": [["--side-w", "430px"]], "taken": [430], "hidden": True}
    assert seen["laid"][-1] == ["--side-w", "248px"] and seen["taken"] == [430, 248]


def test_the_page_has_the_edge_and_says_the_whole_name():
    page = (STATIC / "index.html").read_text(encoding="utf-8")
    assert 'id="side-handle"' in page and 'id="side-guide"' in page
    main = (STATIC / "js" / "main.js").read_text(encoding="utf-8")
    assert "li.title = `${file.name}\\n${file.path}`;" in main
    assert "fitNames(list);" in main
    css = (STATIC / "css" / "app.css").read_text(encoding="utf-8")
    assert "grid-template-columns: min(var(--side-w), max(200px, 100% - 732px))" in css
