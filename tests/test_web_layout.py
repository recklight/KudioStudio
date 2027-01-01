# -*- coding: utf-8 -*-
"""The window as a browser lays it out: sizes and scrolling, which the
stand-in document of test_web_views.py has no notion of.

Measured in a headless Chrome, Chromium or Edge, driven with the DevTools
client tools/screenshots.py makes the user guide's pictures with. Skipped
where none of them is installed or the one found will not start.
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import threading
import time
from pathlib import Path

import numpy as np
import pytest

import kudio
from kudiostudio import theme
from kudiostudio.session import Marker
from kudiostudio.tools import recordings
from kudiostudio.web.app import WINDOW_SIZE
from kudiostudio.web.panels import survey
from kudiostudio.web.server import STATIC, LocalServer
from kudiostudio.web.studio import Prefs, Studio

SCREENSHOTS = Path(__file__).resolve().parent.parent / "tools" / "screenshots.py"

#: the page in the smallest window, inside its frame: what settings.js leaves it however
#: large the interface is set
SMALLEST = tuple(int(n) for n in re.search(
    r"ROOM = \{ width: (\d+), height: (\d+) \}",
    (STATIC / "js" / "settings.js").read_text(encoding="utf-8")).groups())

#: Where the side panel's parts are, after the file list is scrolled to its
#: end: [top, bottom] in page pixels.
MEASURE = """(() => {
  const list = document.getElementById('file-list');
  list.scrollTop = list.scrollHeight;
  const box = (el) => { const r = el.getBoundingClientRect(); return [r.top, r.bottom]; };
  return {
    side: box(list.closest('aside')),
    list: box(list),
    last: box(list.lastElementChild),
    markers: box(document.getElementById('marker-list').closest('section')),
    marker_buttons: box(document.getElementById('marker-import')),
    scrolls: list.scrollHeight > list.clientHeight,
  };
})()"""

#: Put before the page's own scripts: it counts what they ask the server for, and how much of
#: that is still to come.
COUNTED = """
  const ask = window.fetch;
  window.asked = window.waiting = 0;
  window.fetch = async (...args) => {
    window.asked += 1;
    window.waiting += 1;
    try {
      const response = await ask(...args);
      await response.clone().arrayBuffer();
      return response;
    } finally {
      window.waiting -= 1;
    }
  };"""

#: Ends when all of it is here and drawn. The plots ask 40 ms after they were changed, and
#: some of what is drawn asks for more.
QUIET = """(async () => {
  const frame = () => new Promise((done) => requestAnimationFrame(done));
  for (let n = 0; n < 300; n += 1) {
    const { asked, waiting } = window;
    await frame();
    await new Promise((done) => setTimeout(done, 100));
    if (!waiting && !window.waiting && asked === window.asked) { await frame(); return true; }
  }
  return false;
})()"""


def _rest(window) -> None:
    """Return once the page has done all that it was told to: the answers it asked for are
    there, so are the events the window sent, and what came of them is drawn."""
    studio, page, _ = window
    said = "document.getElementById('status').textContent"
    assert page.js(QUIET), "the page goes on asking"
    deadline = time.monotonic() + 30
    mark = f"checkpoint {time.monotonic_ns()}"
    studio.say(mark)
    while page.js(said) != mark:
        assert time.monotonic() < deadline, "the page does not hear the window"
        time.sleep(0.02)
        studio.say(mark)                # another line may have come over it
    assert page.js(QUIET), "the page goes on asking"


def _screenshots():
    spec = importlib.util.spec_from_file_location("_screenshots_for_layout", SCREENSHOTS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def window(tmp_path_factory):
    """A Studio, its server, and a headless browser showing the page at the
    window's own default size."""
    shots = _screenshots()
    try:
        shots.browser()
    except SystemExit:
        pytest.skip("no Chrome, Chromium or Edge to lay the page out")
    scratch = tmp_path_factory.mktemp("layout")
    studio = Studio(prefs=Prefs(scratch / "window.json"), language="en")
    server = LocalServer(studio, 0)
    server.start()
    try:
        process, tools = shots.open_browser(scratch / "profile")
    except SystemExit as e:
        server.close()
        studio.shutdown()
        pytest.skip(f"the browser did not start: {e}")
    try:
        page = shots.Page(tools, "", scratch, "en")
        page.size(*WINDOW_SIZE)
        tools.call("Page.enable")
        tools.call("Page.addScriptToEvaluateOnNewDocument", source=COUNTED)
        page.open(server.url)
        page.click("document.getElementById('page-edit')")      # it begins with the checks
        yield studio, page, scratch
    finally:
        shots.close_browser(process, tools)
        server.close()
        studio.shutdown()


def test_a_browser_that_cannot_be_talked_to_is_closed(window, tmp_path, monkeypatch):
    shots, real, started = _screenshots(), subprocess.Popen, []

    def start(*args, **kwargs):
        started.append(real(*args, **kwargs))
        return started[-1]

    def refuse(url):
        raise ConnectionError("no answer")

    monkeypatch.setattr(subprocess, "Popen", start)
    monkeypatch.setattr(shots, "DevTools", refuse)
    with pytest.raises(ConnectionError):
        shots.open_browser(tmp_path / "profile")
    assert [p.poll() is not None for p in started] == [True]


def _show(window, n: int, size=WINDOW_SIZE) -> dict:
    """*n* short takes in the file list of a window *size* big, and the side
    panel measured."""
    studio, page, scratch = window
    page.size(*size)
    folder = scratch / "takes"
    folder.mkdir(exist_ok=True)
    y = (0.1 * np.sin(2 * np.pi * 440 * np.arange(800) / 8000)).astype(np.float32)
    paths = []
    for i in range(n):
        path = folder / f"take_{i:03d}.wav"
        if not path.exists():
            kudio.save_wave(path, y, 8000)
        paths.append(str(path))
    with studio.lock:
        studio.files.clear()
    studio.call("open_files", [paths])
    page.wait(f"document.getElementById('file-list').children.length === {n}",
              what=f"{n} files in the list")
    _rest(window)
    return page.js(MEASURE)


@pytest.mark.parametrize("size", [WINDOW_SIZE, SMALLEST], ids=["default", "smallest"])
def test_a_long_file_list_scrolls_inside_the_side_panel(window, size):
    """A folder of a few hundred takes grew the list past the bottom of the
    window: the files below it could not be reached, since nothing scrolled,
    and the markers went with them."""
    got = _show(window, 300, size)
    side_bottom = got["side"][1]
    assert got["scrolls"]
    assert got["list"][1] <= side_bottom + 0.5
    # scrolled to its end, the last file is inside the list's own box
    assert got["list"][0] - 0.5 <= got["last"][0] and got["last"][1] <= got["list"][1] + 0.5
    # and the markers, buttons and all, are still on screen
    assert got["markers"][1] <= side_bottom + 0.5
    assert got["marker_buttons"][1] <= side_bottom + 0.5
    # of which at least two can be read
    window[0].session.set_markers([Marker(i / 100, i / 100) for i in range(12)])
    markers = "document.getElementById('marker-list')"
    window[1].wait(f"{markers}.children.length === 12", what="the markers")
    assert window[1].js(f"{markers}.clientHeight / {markers}.children[0].offsetHeight") > 1.9
    assert window[1].js(MEASURE)["marker_buttons"][1] <= side_bottom + 0.5


def test_a_wide_file_list_gives_way_to_the_plots(window):
    """The width is the one it was dragged to last, in a window that may have been larger."""
    studio, page, _ = window
    width = "(s) => document.querySelector(s).getBoundingClientRect().width"
    parts = f"['.sidebar', '.stage', '.tools'].map({width})"
    studio.call("set_sidebar_width", [640])
    try:
        _show(window, 1)
        assert page.js(parts) == [640, WINDOW_SIZE[0] - 640 - 372, 372]
        _show(window, 1, SMALLEST)
        assert page.js(parts) == [SMALLEST[0] - 360 - 372, 360, 372]
    finally:
        studio.call("set_sidebar_width", [232])
        _show(window, 1)


def test_a_hint_that_warns_looks_like_a_warning(window):
    """The Record panel has one, for when live monitoring stops."""
    assert window[1].js("""(() => {
      const p = document.createElement('p');
      p.className = 'hint warn';
      p.textContent = 'stopped';
      document.getElementById('panel').append(p);
      const seen = [getComputedStyle(p).color, getComputedStyle(p, '::before').content];
      p.className = '';
      p.style.color = 'var(--warn)';
      const same = seen[0] === getComputedStyle(p).color;
      p.remove();
      return [same, seen[1].includes('▲')];
    })()""") == [True, True]


def test_a_short_file_list_leaves_the_rest_to_the_markers(window):
    """Three files take the room three files need; the markers have the
    remainder, as they always had."""
    got = _show(window, 3)
    side = got["side"][1] - got["side"][0]
    assert not got["scrolls"]
    assert got["markers"][1] - got["markers"][0] > side / 2


#: What does not fit on the page for one file: a part that sticks out of its row or lies
#: over the next one, and a button that cuts its own name.
MISFITS = """(() => {
  const shown = (root, selector) => [...root.querySelectorAll(selector)]
    .filter((e) => e.getClientRects().length && getComputedStyle(e).position !== 'absolute');
  const box = (e) => e.getBoundingClientRect();
  const wrong = [];
  const rows = ['.topbar', '.editbar', '.from-check', '.plot-head', '.transport:not(.check-bar)',
                '.transport-left', '.transport-mid', '.transport-right', '.statusbar', '.rail',
                '.sidebar', '.side-section'];
  for (const row of shown(document, rows.join())) {
    const all = box(row);
    const parts = shown(row, ':scope > *');
    parts.forEach((part, i) => {
      const b = box(part);
      if (b.left < all.left - 0.5 || b.right > all.right + 0.5
          || b.top < all.top - 0.5 || b.bottom > all.bottom + 0.5) wrong.push([part.outerHTML, 'out']);
      for (const c of parts.slice(i + 1).map(box)) {
        if (b.left < c.right - 0.5 && c.left < b.right - 0.5
            && b.top < c.bottom - 0.5 && c.top < b.bottom - 0.5) wrong.push([part.outerHTML, 'over']);
      }
    });
  }
  for (const e of shown(document, '.btn, .rail button, .menu-title')) {
    if (e.scrollWidth > e.clientWidth + 1) wrong.push([e.outerHTML, 'cut']);
  }
  return wrong;
})()"""


@pytest.mark.parametrize("language", ["en", "zh_TW"])
@pytest.mark.parametrize("size", [WINDOW_SIZE, SMALLEST], ids=["default", "smallest"])
def test_everything_on_the_page_for_one_file_has_its_room(window, size, language):
    studio, page, _ = window
    _show(window, 8, size)

    def speak(code):
        studio.call("set_language", [code])
        page.open(page.js("location.href"))
        assert page.js("document.documentElement.lang") == code.replace("_", "-")
        page.click("document.getElementById('page-edit')")
        _rest(window)

    speak(language)
    page.js("""document.getElementById('from-check-said').textContent = 'word '.repeat(60);
               document.getElementById('from-check').hidden = false;""")
    _rest(window)
    assert page.js(MISFITS) == []
    height = "(s) => document.querySelector(s).getBoundingClientRect().height"
    assert page.js(f"['.topbar', '.editbar', '.transport', '.statusbar'].map({height})") == [
        44, 40, 56, 24]
    wave, spec = page.js(f"['#wave-card .plot-body', '#spec-card .plot-body'].map({height})")
    assert spec > 1.5 * wave > 90
    # a call that would be cut is not shown at all
    call = page.js("""(() => { const e = document.getElementById('call-hint');
                      return e.clientWidth ? e.scrollWidth <= e.clientWidth : null; })()""")
    assert call is (None if size == SMALLEST else True)
    if language != "en":
        speak("en")


def test_space_plays_after_a_click_on_a_switch_and_moves_one_that_tab_came_to(window):
    """The mouse leaves the focus on what it clicked, and Space has always played then. To
    somebody without a mouse it is the only key a switch has."""
    studio, page, _ = window
    _show(window, 1)

    def key(name, code, **more):
        for kind in ("keyDown", "keyUp"):
            page.tools.call("Input.dispatchKeyEvent", type=kind, key=name, code=name,
                            windowsVirtualKeyCode=code, **more)
        _rest(window)

    played = []
    plays, studio.commands["toggle_play"] = studio.commands["toggle_play"], lambda: played.append(1)
    loop = "document.getElementById('loop')"
    try:
        x, y = page.js("""(() => { const r = document.querySelector('#loop-wrap .switch')
                          .getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()""")
        for kind in ("mousePressed", "mouseReleased"):
            page.tools.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1)
        _rest(window)
        clicked = page.js(f"document.activeElement === {loop} && {loop}.checked")
        key(" ", 32)
        assert clicked and page.js(f"{loop}.checked") and played == [1]
        key("Tab", 9, modifiers=8)          # back and forth
        key("Tab", 9)
        assert page.js(f"document.activeElement === {loop}")
        key(" ", 32)
        assert not page.js(f"{loop}.checked") and played == [1]
    finally:
        studio.commands["toggle_play"] = plays
        page.js("document.activeElement.blur()")


#: What the tests of the checks ask with. `box` is [left, top, right, bottom]; `squeezed`
#: names the buttons whose words do not fit, and the rows that are wider than their room.
CHECKS = """
  const $ = (id) => document.getElementById(id);
  const all = (selector) => [...document.querySelectorAll(selector)]
    .filter((e) => e.getClientRects().length);
  const box = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
  const squeezed = () => all(`#check :is(button, .found-verdict, .start-h, .found-acts, .tally,
      .found-foot, .excerpt-foot, .check-go, .run-stop, .source, .listen)`)
    .filter((e) => e.scrollWidth > e.clientWidth + 1).map((e) => `${e.className} ${e.textContent}`);
"""


def _choose(window, folder) -> None:
    """*folder* is dropped on the page of the checks, and the page has it listed. The one
    chosen before is on it until then: a test that is run at more than one size needs a
    folder of its own for each, or it goes on with what the last one left."""
    studio, page, _ = window
    studio.events.publish("dropped", paths=[str(folder)], folders=[str(folder)], unplaced=[])
    page.wait(f"""(() => {{
      const card = document.querySelector("#check-start .source");
      return card?.querySelector(".source-name").textContent === {json.dumps(str(folder))}
        // there is a Stop on it while the files are being counted
        && [...card.querySelectorAll("button")].every((b) => b.textContent !== "Stop")
        && !document.querySelector(".check-go .btn.primary").disabled;
    }})()""", what=f"{folder.name} to be listed")


SIZES = pytest.mark.parametrize("size, zoom", [(WINDOW_SIZE, 1), (SMALLEST, 1), ((1650, 960), 1.5)],
                                ids=["default", "smallest", "at 150%"])


@pytest.fixture
def checks(window, size, zoom):
    """The page of the checks in a window *size* big, at *zoom*."""
    studio, page, scratch = window
    page.size(*size)
    studio.call("options.set", ["zoom", zoom])
    page.wait(f"document.documentElement.style.zoom === '{zoom}'", what="the zoom")
    page.click("document.getElementById('page-check')")
    page.js("HTMLMediaElement.prototype.play = async () => {};")        # it is seen, not heard
    _rest(window)

    def ask(body):
        return page.js(f"(() => {{ {CHECKS} {body} }})()")
    yield ask
    studio.call("options.set", ["zoom", 1])
    page.wait("document.documentElement.style.zoom === '1'", what="the zoom")
    page.click("document.getElementById('page-edit')")


def _press(page, key: str, text: str = "", modifiers: int = 0) -> None:
    """*key* on the keyboard, as the browser gets it: with what it does by itself."""
    code = {"Tab": 9, "Enter": 13, "Escape": 27, " ": 32, "ArrowDown": 40, ",": 188}[key]
    for kind, typed in (("keyDown", {"text": text} if text else {}), ("keyUp", {})):
        page.tools.call("Input.dispatchKeyEvent", type=kind, key=key, modifiers=modifiers,
                        windowsVirtualKeyCode=code, **typed)
    # what it scrolled is built again with the next frame
    page.js("new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))")


@SIZES
def test_the_page_before_the_run(window, checks, size):
    """What was chosen and what starts it are in view, and the checks beside what the one that
    is picked is about."""
    _, page, scratch = window
    if page.js("document.getElementById('check-start').hidden"):
        page.click("document.getElementById('found-again')")
    folder = scratch / str(size[0]) / "a folder with a long name for the recordings of the second day"
    folder.mkdir(parents=True)
    kudio.save_wave(folder / "a.wav", np.full(800, 0.1, np.float32), 8000)
    (folder / "notes.m4a").write_bytes(b"")
    _choose(window, folder)
    got = checks("""
      document.querySelector('[data-check=level]').click();
      const [main, side, go] = ["start-main", "start-side", "check-go"].map((id) => box($(id)));
      return { page: box($("check")), top: box(document.querySelector(".topbar")),
               status: box(document.querySelector(".statusbar")), main, side, go,
               others: ["stage", "file-list", "panel", "time"].filter(
                 (id) => $(id).getClientRects().length),
               source: box(document.querySelector(".source")),
               rows: all(".check-row").map((row) => [...row.children].map(box)),
               scrolls: $("start-side").scrollHeight > $("start-side").clientHeight,
               wide: document.documentElement.scrollWidth > innerWidth, squeezed: squeezed() };""")
    assert got["others"] == got["squeezed"] == [] and not got["wide"]
    _, top, right, bottom = got["page"]
    assert top == pytest.approx(got["top"][3], abs=1) and right == pytest.approx(size[0], abs=1)
    assert bottom == pytest.approx(got["status"][1], abs=1)
    assert got["go"][3] == pytest.approx(bottom, abs=1) and got["main"][3] <= got["go"][1] + 1
    assert got["main"][1] <= got["source"][1] and got["source"][3] <= got["main"][3]
    assert got["main"][2] <= got["side"][0] + 1 and got["side"][2] <= right + 1
    # the file itself and those that can be ticked: the name, and what it is about beside it
    assert len(got["rows"]) == 1 + len(recordings.CHECKS)
    for _, name, about, *_ in got["rows"]:
        assert name[2] <= about[0] and name[1] < about[3] and about[1] < name[3]
    # with the keys: the boxes can be come to, and what is built again keeps its place
    assert checks("""
      const holds = (find) => { find().focus(); find().click(); return document.activeElement === find(); };
      const tick = () => document.querySelector("[data-check=tones] input");
      const unfolds = () => document.querySelector("[data-unfolds]");
      const output = () => document.querySelectorAll(".outputs input[type=checkbox]")[1];
      return [tick, tick, unfolds, output, output, unfolds].map(holds);""") == [True] * 6
    # and a long path does not make it wider
    assert checks("""
      const hint = document.querySelector(".outputs .start-h .hint");
      hint.textContent = `In D:/${"recordings".repeat(20)}, once all of it is checked`;
      return $("start-main").scrollWidth <= $("start-main").clientWidth;""")


@pytest.mark.parametrize("size, zoom", [(WINDOW_SIZE, 1)], ids=["default"])
def test_a_click_on_the_name_of_a_check(window, checks):
    """It shows what the check is about at the side, and ticks nothing: whoever reads them one
    by one would run without them. The box ticks, and so does the room around it."""
    _, page, _ = window
    if page.js("document.getElementById('check-start').hidden"):
        page.click("document.getElementById('found-again')")
    names, said, boxes = checks("""
      const click = (code) => {
        document.querySelector(`[data-check=${code}] .check-name`).click();
        return $("start-side").querySelector("h2")?.textContent;
      };
      return [[click("file"), click("format"), click("tones")],
              ...[".unfold", "input"].map((part) => all(`.check-row ${part}`).map(
                (e) => e.getAttribute("aria-label")))];""")
    assert names == ["The file itself", "Recording format", "Steady tones and hum"]
    # and whoever hears the page read can tell the buttons apart, and the boxes
    ticked = len(recordings.CHECKS)
    assert said[0] == "Settings for The file itself" and len(set(said)) == len(said) == ticked + 1
    assert "Steady tones and hum" in boxes and len(set(boxes)) == len(boxes) == ticked

    def ticked_at(part, x, y):
        """Whether Steady tones is ticked after a click *x* and *y* of the way over *part*."""
        at = checks(f"return box(document.querySelector('[data-check=tones] {part}'));")
        for kind in ("mousePressed", "mouseReleased"):
            page.tools.call("Input.dispatchMouseEvent", type=kind, button="left", clickCount=1,
                            x=at[0] + x * (at[2] - at[0]), y=at[1] + y * (at[3] - at[1]))
        _rest(window)
        return page.js("document.querySelector('[data-check=tones] input').checked")
    before = ticked_at(".check-name", 0.1, 0.5)
    assert ticked_at(".check-name", 0.1, 0.5) is ticked_at(".check-about", 0.5, 0.5) is before
    assert ticked_at(".check", 0.05, 0.1) is not before
    assert ticked_at(".check", 0.95, 0.9) is before
    wide, high = checks("""const [left, top, right, bottom] = box(document.querySelector(".check-row .check"));
                           return [right - left, bottom - top];""")
    assert wide >= 44 and high >= 43


@SIZES
def test_a_long_path_leaves_room_for_what_came_of_it(window, checks, size):
    """The folder's own name is the last of it to go, and the facts are all there."""
    _, page, scratch = window
    if page.js("document.getElementById('check-start').hidden"):
        page.click("document.getElementById('found-again')")
    folder = scratch / str(size[0]) / ("a folder with a long name " * 3).strip() / "and another one" / "day 2"
    folder.mkdir(parents=True)
    kudio.save_wave(folder / "a.wav", np.full(8000, 0.1, np.float32), 8000)
    _choose(window, folder)
    page.click("document.querySelector('.check-go .btn.primary')")
    page.wait("!document.getElementById('check-results').hidden"
              " && document.getElementById('found-run').textContent.includes('day 2')",
              what="the results")
    got = checks("""
      const run = $("found-run");
      const [where, facts] = run.children, [before, own] = where.children;
      facts.append("; stopped before the end, not finished: Repeated passages, "
                   + "Changed since the list");
      const range = document.createRange();
      range.selectNodeContents(facts);
      return { run: box(run), own: box(own), said: own.textContent, title: where.title,
               facts: [...range.getClientRects()].map((r) => [r.left, r.top, r.right, r.bottom]),
               acts: box(document.querySelector(".found-acts")), before: box(before),
               cut: [before, own].map((e) => e.scrollWidth > e.clientWidth), squeezed: squeezed() };""")
    assert got["said"].endswith("day 2") and got["title"] == str(folder)
    assert got["cut"] == [True, False] and got["squeezed"] == []
    assert got["before"][2] - got["before"][0] > 60             # the drive, and where it goes on
    left, top, right, bottom = got["run"]
    for x0, y0, x1, y1 in (got["own"], *got["facts"]):
        assert left - 1 <= x0 and x1 <= right + 1 and top - 1 <= y0 and y1 <= bottom + 1
    assert right <= got["acts"][0]


def test_the_menu_of_a_button_is_under_it(window):
    """Pressed with a key, it has no pointer to be at, and the keys go to it."""
    studio, page, _ = window
    page.size(*WINDOW_SIZE)
    page.click("document.getElementById('page-check')")
    _rest(window)
    if page.js("document.getElementById('check-start').hidden"):
        page.click("document.getElementById('found-again')")
    button = "[...document.querySelectorAll('.source button')].at(-1)"
    where = f"""(() => {{
      const menu = document.querySelector('.context-menu')?.getBoundingClientRect();
      const button = {button}.getBoundingClientRect();
      const on = document.activeElement;
      return [menu ? [menu.left - button.left, menu.top - button.bottom] : null,
              on === {button} ? "button" : on.closest('.context-menu') ? "menu" : on.tagName];
    }})()"""
    try:
        page.js(f"{button}.focus()")
        _press(page, "Enter", "\r")
        assert page.js(where) == [[pytest.approx(0, abs=1), pytest.approx(2, abs=1)], "menu"]
        _press(page, "Escape")
        assert page.js(where) == [None, "button"]
    finally:
        page.click("document.getElementById('page-edit')")


@pytest.mark.parametrize("size, zoom", [(WINDOW_SIZE, 1)], ids=["default"])
def test_a_question_outlasts_the_double_click_that_opened_it(window, checks):
    """The second half of it lands beside the box, and that is Cancel at any other time."""
    studio, page, scratch = window
    panel = studio.panel("survey")
    if page.js("document.getElementById('check-start').hidden"):
        page.click("document.getElementById('found-again')")
    folder = scratch / "asked"
    folder.mkdir()
    kudio.save_wave(folder / "a.wav", np.full(8000, 0.1, np.float32), 8000)
    _choose(window, folder)
    page.click("document.querySelector('.check-go .btn.primary')")
    page.wait("!document.getElementById('check-results').hidden", what="the results")
    with studio.lock:
        panel._report.seconds = 90.0
        panel._tell()
    _rest(window)
    page.click("document.getElementById('found-again')")
    left, top, right, bottom = checks("return box(document.querySelector('.check-go .btn.primary'));")

    def click(count):
        for kind in ("mousePressed", "mouseReleased"):
            page.tools.call("Input.dispatchMouseEvent", type=kind, button="left", clickCount=count,
                            x=(left + right) / 2, y=(top + bottom) / 2)
    asked = "Boolean(document.querySelector('.prompt-backdrop'))"
    click(1)
    click(2)
    _rest(window)
    try:
        assert page.js(asked) and page.js("document.activeElement.textContent") == "Cancel"
        page.settle(0.6)
        click(1)
        assert not page.js(asked)
        assert not page.js("document.getElementById('check-start').hidden")     # nothing began
    finally:
        with studio.lock:
            panel._report.seconds = 0.0
            panel._tell()


def test_nothing_is_dropped_past_a_box(window):
    """What is behind it would be another page when it is answered."""
    _, page, scratch = window
    (scratch / "dropped.wav").write_bytes(b"")
    page.js("""window.drops = 0;
               document.addEventListener("drop", () => { window.drops += 1; });""")

    def drop():
        seen = []
        for kind in ("dragEnter", "dragOver", "drop"):
            page.tools.call("Input.dispatchDragEvent", type=kind, x=300, y=300, data={
                "items": [], "files": [str(scratch / "dropped.wav")], "dragOperationsMask": 1})
            seen.append(page.js("document.getElementById('app').classList.contains('dragging')"))
        return seen, page.js("window.drops")
    assert drop() == ([False, True, False], 1)
    _press(page, ",", modifiers=2)
    page.wait("document.querySelector('.prompt-backdrop')", what="the settings")
    assert drop() == ([False] * 3, 1)
    _press(page, "Escape")
    page.wait("!document.querySelector('.prompt-backdrop')", what="the page")
    assert drop() == ([False, True, False], 2)


@pytest.mark.parametrize("size, zoom", [(SMALLEST, 1)], ids=["smallest"])
def test_a_long_list_is_left_with_the_tab_key(window, checks):
    """Its lines are built again as it scrolls, and the key goes on from where it was."""
    _, page, scratch = window
    if page.js("document.getElementById('check-start').hidden"):
        page.click("document.getElementById('found-again')")
    folder = scratch / "long"
    folder.mkdir(exist_ok=True)
    y = (0.1 * np.sin(2 * np.pi * 440 * np.arange(32000) / 8000)).astype(np.float32)
    y[4000:12000] = y[16000:24000] = 0
    for i in range(30):
        y[0] = i / 100
        kudio.save_wave(folder / f"take_{i:02d}.wav", y, 8000)
    _choose(window, folder)
    page.click("document.querySelector('.check-go .btn.primary')")
    page.wait("!document.getElementById('check-results').hidden"
              " && document.querySelector('.found-more')", what="the results")
    on = """(() => { const e = document.activeElement;
      return e.id || e.closest('.found-line')?.querySelector('.found-file')?.textContent; })()"""
    _rest(window)
    _press(page, "Tab")                 # after a click there would be no frame around it
    page.js("document.getElementById('found-list').focus()")
    # it is seen to be there before any line is picked
    assert checks("return getComputedStyle($('found-list')).outlineStyle;") == "solid"
    came = []
    while page.js(on) != "found-files" and len(came) < 40:
        _press(page, "Tab")
        came.append(page.js(on))
    assert came == [*(f"take_{i:02d}.wav" for i in range(30)), "found-files"]
    # the line that is picked has the frame, and the list has none then
    page.js("document.getElementById('found-list').focus()")
    _press(page, "ArrowDown")
    assert checks("""return [$("found-list"), document.querySelector(".found-line.picked")].map(
      (e) => getComputedStyle(e).outlineStyle);""") == ["none", "solid"]
    # Enter opens the other places in the file, and the key is where it was
    page.js("document.getElementById('found-list').scrollTop = 0")
    _rest(window)
    page.js("document.querySelector('.found-more').focus()")
    _press(page, "Enter", "\r")
    page.wait("document.querySelector('.found-line.place')", what="the other places")
    assert page.js(on) == "take_00.wav"

    # a box that Tab came to keeps Space, which plays otherwise
    page.click("document.getElementById('found-spectra')")
    page.wait("document.querySelector('#found-view input[type=checkbox]')", what="the spectra")
    pressed = "document.getElementById('found-spectra').getAttribute('aria-pressed')"
    assert page.js(pressed) == "true"
    page.js("[...document.querySelectorAll('#found-view select')].at(-1).focus()")
    _press(page, "Tab")
    _press(page, " ", " ")
    assert page.js("document.activeElement.type") == "checkbox"
    assert not page.js("document.activeElement.checked")
    _press(page, " ", " ")
    page.click("document.getElementById('found-lines')")
    assert page.js(pressed) == "false"


@SIZES
def test_the_page_with_nothing_chosen(window, checks, size):
    """The place for the folder is a card over the checks, with its words beside its buttons
    or over them, and the side says what comes there in the middle of it. A check that is
    ticked is not looked at for that."""
    studio, page, _ = window
    studio.panel("survey")._source = studio.panel("survey")._report = None   # as at the start
    page.open(page.js("location.href"))
    page.click("document.getElementById('page-check')")
    page.wait("document.querySelector('.check-row')", what="the checks")
    _rest(window)
    got = checks("""
      const card = document.querySelector(".source"), tick = $("start-main").querySelector("input");
      tick.click();
      tick.click();
      return { card: box(card), main: box($("start-main")), row: box(all(".check-row")[0]),
               words: box(card.querySelector(".words")), buttons: all(".source button").map(box),
               side: box($("start-side")), hint: box(document.querySelector("#start-side .hint")),
               start: document.querySelector(".check-go .btn.primary").disabled,
               squeezed: squeezed() };""")
    assert got["squeezed"] == [] and got["start"] and len(got["buttons"]) == 2
    left, top, right, bottom = got["card"]
    assert got["main"][0] < left and right < got["main"][2] and bottom < got["row"][1]
    assert all(left < b[0] and b[2] < right and top < b[1] and b[3] < bottom
               for b in (got["words"], *got["buttons"]))
    for i in (0, 1):
        assert got["hint"][i] + got["hint"][i + 2] == pytest.approx(
            got["side"][i] + got["side"][i + 2], abs=4)


@SIZES
def test_the_page_of_a_run(window, checks, size, monkeypatch):
    _, page, scratch = window
    if page.js("document.getElementById('check-start').hidden"):
        page.click("document.getElementById('found-again')")
    folder = scratch / str(size[0]) / "running"
    folder.mkdir(parents=True)
    for i in range(4):
        kudio.save_wave(folder / f"take_{i}.wav", np.full(800, 0.1, np.float32), 8000)
    go, run = threading.Event(), survey.run_checks

    def slow(files, made, progress, stop, each, **more):
        progress("", 1.5, 4, "day 1/" + "a very long name " * 20 + ".wav")
        assert go.wait(20)
        return run(files, made, progress=progress, stop=stop, each=each, **more)
    monkeypatch.setattr(survey, "run_checks", slow)
    _choose(window, folder)
    page.click("document.querySelector('.check-go .btn.primary')")
    page.wait("document.querySelector('.run-now')?.textContent.startsWith('day 1')", what="the run")
    got = checks("""
      const run = document.querySelector(".run-box");
      const [part, whole] = [".check-fill", ".check-track"].map((c) => box(run.querySelector(c)));
      return { page: box($("check")), run: box(run), squeezed: squeezed(),
               share: (part[2] - part[0]) / (whole[2] - whole[0]),
               scrolls: $("check-run").scrollHeight > $("check-run").clientHeight };""")
    go.set()
    page.wait("!document.getElementById('check-results').hidden", what="the results")
    assert got["squeezed"] == [] and not got["scrolls"]
    left, top, right, bottom = got["run"]
    assert got["page"][0] < left < right < got["page"][2]
    assert left + right == pytest.approx(got["page"][2], abs=2)
    assert got["page"][1] < top < bottom < got["page"][3]
    assert got["share"] == pytest.approx(1.5 / 4, abs=0.02)


@SIZES
def test_the_page_of_the_results(window, checks, size, zoom):
    _, page, scratch = window
    if page.js("document.getElementById('check-start').hidden"):
        page.click("document.getElementById('found-again')")
    folder = scratch / str(size[0]) / "found"
    folder.mkdir(parents=True)
    y = (0.1 * np.sin(2 * np.pi * 440 * np.arange(16000) / 8000)).astype(np.float32)
    for i in range(6):
        y[4000 + 800 * i:4800 + 800 * i] = 0
        kudio.save_wave(folder / f"take_{i}.wav", y, 8000)
    (folder / "0.wav").write_text("not a recording")
    (folder / "notes.m4a").write_bytes(b"")
    _choose(window, folder)
    page.click("document.querySelector('.check-go .btn.primary')")
    page.wait("!document.getElementById('check-results').hidden"
              " && document.querySelectorAll('.found-line.file').length > 6", what="the results")
    page.click("document.querySelectorAll('.found-line.file')[3]")
    page.wait("!document.getElementById('excerpt-plots').hidden", what="the preview")
    got = checks("""
      const lines = all(".found-line");
      return { page: box($("check")), head: box(document.querySelector(".found-head")),
               list: box($("found-list")), foot: box(document.querySelector(".found-foot")),
               side: box($("excerpt")), squeezed: squeezed(),
               parts: [...$("excerpt").querySelector(".excerpt-plots").children].map(box),
               below: box(document.querySelector(".excerpt-foot")),
               heights: [...new Set(lines.map((line) => line.offsetHeight))],
               lines: lines.filter((line) => line.className.includes("file")).map(
                 (line) => [...line.children].filter((e) => e.getClientRects().length).map(box)),
               strips: all(".found-strip").length, narrow: document.querySelector(".found").clientWidth,
               wide: document.documentElement.scrollWidth > innerWidth };""")
    assert got["squeezed"] == [] and not got["wide"]
    # js/results.js counts with this height to know which lines are in view
    assert got["heights"] == [56]
    for line in got["lines"]:                   # nothing on a line runs into what is beside it
        assert all(left[2] <= right[0] for left, right in zip(line, line[1:]))
    # where in the file it is has no room in a small window
    assert bool(got["strips"]) == (got["narrow"] > 760)
    assert got["head"][3] <= got["list"][1] + 1 and got["list"][3] <= got["foot"][1] + 1
    assert got["foot"][3] == pytest.approx(got["page"][3], abs=1)
    assert got["list"][2] <= got["side"][0] + 1 and got["side"][2] <= got["page"][2] + 1
    # the two plots with what plays between them, and the way on under them
    wave, listen, spec = got["parts"]
    assert wave[3] <= listen[1] and listen[3] <= spec[1] and spec[3] <= got["below"][1]
    assert got["below"][3] <= got["side"][3]
    assert min(wave[3] - wave[1], spec[3] - spec[1]) > 60 * zoom

    # so it is in the table, where the head and the names stay while the rest is moved
    page.click("document.getElementById('found-table')")
    page.wait("document.querySelector('.figure-line.file')", what="the table")
    page.js("""(() => {
      const box = document.querySelector('.figure-box');
      Object.assign(box.style, { flex: 'none', height: '120px' });     // or all of it is in view
      box.scrollTo(200, 60);
    })()""")
    _rest(window)
    outer, head, name, heights = checks("""
      const lines = all(".figure-line");
      return [box(document.querySelector(".figure-box")), box(lines[0]), box(lines[1].children[0]),
              [...new Set(lines.map((e) => e.offsetHeight))]];""")
    assert heights == [28]
    assert head[1] == pytest.approx(outer[1] + zoom, abs=1)
    assert name[0] == pytest.approx(outer[0] + zoom, abs=1)
    page.click("document.getElementById('found-lines')")


@pytest.mark.parametrize("size, zoom", [(WINDOW_SIZE, 1), (SMALLEST, 1)])
def test_the_channels_come_under_the_files_where_the_table_is(window, checks, size):
    """The line that is picked is lit up to the edge of the table, and stays in its place with
    the key on the box that was ticked."""
    _, page, scratch = window
    if page.js("document.getElementById('check-start').hidden"):
        page.click("document.getElementById('found-again')")
    folder = scratch / str(size[0]) / "channels"
    folder.mkdir(parents=True)
    y = 0.1 * np.random.default_rng(1).standard_normal((4000, 2)).astype(np.float32)
    for i in range(30):
        kudio.save_wave(folder / f"take_{i:02d}.wav", y, 8000)
    _choose(window, folder)
    page.click("document.querySelector('.check-go .btn.primary')")
    page.wait("!document.getElementById('check-results').hidden", what="the results")
    page.click("document.getElementById('found-table')")
    _rest(window)                       # the table of the run before is there until then
    page.js("document.querySelector('.figure-box').scrollTop = 28 * 10")
    _rest(window)
    page.js("""[...document.querySelectorAll('.figure-line.file')].find(
      (line) => line.textContent.startsWith('take_11')).click()""")
    picked = """
      const [line, edge] = [document.querySelector(".figure-line.picked"),
                            document.querySelector(".figure-box")];
      return [box(line)[1], box(line)[2] >= box(edge)[2] - 20, getComputedStyle(line).backgroundColor,
              all(".figure-line.picked").length, document.activeElement.type];"""
    page.js("document.querySelector('.figure-page select').focus()")
    _press(page, "Tab")
    top, *there = checks(picked)
    lit = "rgb({}, {}, {})".format(*_rgb("PRIMARY_SOFT", page.js(
        "document.documentElement.dataset.theme")))
    assert there == [True, lit, 1, "checkbox"]
    _press(page, " ", " ")
    page.wait("document.querySelector('.figure-line.channel')", what="the channels")
    _rest(window)
    assert checks(picked) == [pytest.approx(top, abs=1), True, lit, 3, "checkbox"]
    _press(page, " ", " ")
    _rest(window)
    assert checks(picked) == [pytest.approx(top, abs=1), True, lit, 1, "checkbox"]
    page.click("document.getElementById('found-lines')")


@pytest.mark.parametrize("size, zoom", [(SMALLEST, 1)])
def test_the_checks_are_reached_with_the_tab_key(window, checks):
    """The box is drawn by what is beside it, and is there for Tab all the same."""
    _, page, _ = window
    if page.js("document.getElementById('check-start').hidden"):
        page.click("document.getElementById('found-again')")
    assert checks("""
      const boxes = all(".check-row input");
      boxes[1].focus();
      const drawn = getComputedStyle(boxes[1].nextElementSibling);
      return [boxes.length, document.activeElement === boxes[1], boxes[1].tabIndex,
              boxes[1].matches(":focus-visible") ? drawn.outlineStyle : "solid"];
    """) == [len(recordings.CHECKS), True, 0, "solid"]


#: Of the open file: its name, how much of the height of its plot the waveform takes up, and
#: whether its line in the Files list is in view. The trace fades towards its middle, so it
#: is told by its hue: nothing else on that plot is nearly as blue.
OPENED = """(() => {
  const canvas = document.getElementById('wave');
  const { data } = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height);
  const rows = [];
  for (let at = 0; at < data.length; at += 4) {
    if (data[at + 2] - data[at] > 100) {
      rows.push(Math.floor(at / 4 / canvas.width));
    }
  }
  const list = document.getElementById('file-list').getBoundingClientRect();
  const line = document.querySelector('#file-list .current').getBoundingClientRect();
  return [document.getElementById('file-name').textContent,
          (rows.at(-1) - rows[0]) / canvas.height, list.top <= line.top && line.bottom <= list.bottom];
})()"""


@pytest.mark.parametrize("size, zoom", [(WINDOW_SIZE, 1)])
def test_a_file_opened_from_the_checks_fills_its_plot(window, checks, monkeypatch):
    """The page it opens on is not on show then, and nothing on it has a size: not even
    once, for the first of them."""
    studio, page, scratch = window
    folder = scratch / "levels"
    folder.mkdir()
    tone = np.sin(2 * np.pi * 440 * np.arange(16000) / 8000).astype(np.float32)
    levels = {"1_quiet.wav": 2e-4, "2_loud.wav": 0.9, "3_quiet.wav": 2e-4}
    for name, level in levels.items():
        kudio.save_wave(folder / name, level * tone, 8000, subtype="PCM_24")
    _show(window, 100)                          # so many that a new one is below the end of it
    # with a file open already it would begin with the page that is not to be seen yet
    monkeypatch.setitem(studio.commands, "first_page", lambda: {"page": "check", "tool": ""})
    page.open(page.js("location.href"))
    _choose(window, folder)
    page.click("document.querySelector('.check-go .btn.primary')")
    seen = []
    for name in levels:
        line = f"[...document.querySelectorAll('.found-line.file')].find((e) => e.textContent.includes('{name}'))"
        page.wait(line, what=name)
        page.click(line)
        page.wait(f"document.getElementById('excerpt-name').textContent === '{name}'"
                  " && !document.getElementById('excerpt-edit').disabled", what=f"the preview of {name}")
        page.click("document.getElementById('excerpt-edit')")
        page.wait(f"document.getElementById('file-name').textContent === '{name}'", what=f"{name} to edit")
        _rest(window)
        seen.append(page.js(OPENED))
        page.click("document.getElementById('page-check')")
    assert [name for name, _, _ in seen] == list(levels)
    assert [share for _, share, _ in seen] == pytest.approx([seen[1][1]] * 3, abs=0.01)
    assert seen[1][1] > 0.7
    assert all(in_view for _, _, in_view in seen)


def _rgb(name: str, look: str) -> tuple:
    colour = theme.in_look(name, look)
    if colour == "var(--text)":
        colour = theme.in_look("TEXT_COLOR", look)
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


@pytest.fixture
def looks(window):
    """``looks(js)``: what an expression comes to in each look."""
    studio, page, _ = window

    def looks(js: str) -> dict:
        seen = {}
        for look in ("light", "dark"):
            studio.call("options.set", ["look", look])
            page.wait(f"document.documentElement.dataset.theme === '{look}'", what=look)
            _rest(window)
            seen[look] = page.js(js)
        return seen

    yield looks
    studio.call("options.reset")


def test_each_look_has_its_own_way_to_say_that_something_is_on(window, looks):
    """Paper turns it dark, with white on it, and nothing on it shines. The dark look has a
    cyan edge around it and a glow under the main buttons, the ones that can be pressed."""
    _, page, _ = window
    page.js("""document.body.insertAdjacentHTML("beforeend", `<div id="lit" style="display: none">
      <button class="btn primary"></button><button class="play"></button>
      <label class="toggle"><input type="checkbox" checked><span class="switch"></span></label>
      <button class="btn primary" disabled></button><button class="play" disabled></button>
      <label class="toggle disabled"><input type="checkbox" checked><span class="switch"></span></label>
      <button class="btn primary recording"></button>
      <button class="btn on"></button><div class="segmented"><button class="active"></button></div>
      <div class="table-wrap"></div><div class="found-list"></div><div class="check-list"></div>
      <div class="found-view"></div><div class="figure-line"><b></b></div></div>`)""")
    seen = looks("""(() => {
      const of = (what, prop) => [...document.querySelectorAll(what)].map((e) => getComputedStyle(e)[prop]);
      const [on, one] = ["#lit .btn.on", "#lit .segmented .active"];
      return {
        glow: of("#lit :is(.btn:not(.on), .play, .switch)", "boxShadow").map((s) => s !== "none"),
        mark: of(".brand-mark", "filter")[0], ground: of("body", "backgroundImage")[0],
        CHOSEN_COLOR: [...of(on, "backgroundColor"), ...of(one, "backgroundColor")],
        CHOSEN_INK: [...of(on, "color"), ...of(one, "color")],
        CHOSEN_EDGE: of(on, "borderTopColor"), ring: of(one, "boxShadow")[0],
        LIST_COLOR: of("#lit :is(.table-wrap, .found-list, .check-list, .found-view, .figure-line b)",
                       "backgroundColor"),
        CLOCK_COLOR: of(".clock .time", "color") };
    })()""")
    page.js("document.getElementById('lit').remove()")
    assert not any(seen["light"]["glow"])
    assert {seen["light"][name] for name in ("ring", "mark", "ground")} == {"none"}
    assert seen["dark"]["glow"] == [True] * 3 + [False] * 4
    assert seen["dark"]["ring"] == "rgb({}, {}, {}) 0px 0px 0px 1px inset".format(*_rgb("CHOSEN_EDGE", "dark"))
    assert seen["dark"]["mark"].startswith("drop-shadow(")
    assert seen["dark"]["ground"].count("radial-gradient(") == 2
    for look, page_has in seen.items():
        for name in ("CHOSEN_COLOR", "CHOSEN_INK", "CHOSEN_EDGE", "LIST_COLOR", "CLOCK_COLOR"):
            assert set(page_has[name]) == {"rgb({}, {}, {})".format(*_rgb(name, look))}, (look, name)


def test_the_trace_fades_to_its_middle_in_the_dark_look_only(window, looks):
    """The strip with the whole clip is as faint all through. The frame on it is the colour
    of what can be pressed, and not the selection's, which the dark look has another for."""
    studio, page, scratch = window
    path = scratch / "noise.wav"
    kudio.save_wave(path, 0.5 * np.random.default_rng(1).uniform(-1, 1, 40000).astype(np.float32), 8000)
    studio.call("open_files", [[str(path)]])
    page.wait("document.getElementById('file-name').textContent === 'noise.wav'", what="the file")
    _rest(window)
    seen = looks("""(() => {
      const at = (id, x, y) => {
        const c = document.getElementById(id);
        return [...c.getContext('2d').getImageData(x * (c.width - 1), y * (c.height - 1), 1, 1).data];
      };
      const wave = document.getElementById('wave');
      const column = [...wave.getContext('2d').getImageData(wave.width >> 1, 0, 1, wave.height).data];
      // the middle of the trace, and near the top of it
      const rows = Array.from({ length: wave.height }, (_, y) => column.slice(4 * y, 4 * y + 3));
      const blue = rows.filter(([r, , b]) => b - r > 45);
      return { middle: blue[blue.length >> 1], top: blue[4], strip: at('overview', 0.5, 0.5),
               frame: at('overview', 1, 0.5) };
    })()""")
    for look, page_has in seen.items():
        assert tuple(page_has["frame"][:3]) == _rgb("PRIMARY_COLOR", look)
        assert tuple(page_has["strip"][:3]) == _rgb("WAVE_COLOR", look)
    light, dark = seen["light"], seen["dark"]
    assert light["middle"] == light["top"] == light["strip"][:3] and light["strip"][3] == 255
    assert dark["strip"][3] == round(0.55 * 255)
    assert dark["top"] == pytest.approx(_rgb("WAVE_COLOR", "dark"), abs=15)
    assert sum(dark["middle"]) < 0.8 * sum(dark["top"])


def test_what_is_long_in_a_panel_goes_on_the_next_line(window):
    """A path has no space to break at, and a button is as long as its words are in the font
    there is. The column scrolled sideways."""
    _, page, _ = window
    tools = page.js("[...document.querySelectorAll('#rail [data-tool]')].map((b) => b.dataset.tool)")
    wide, cut, lines, named = {}, [], 0, 0
    for tool in tools:
        page.tool(tool)
        _rest(window)
        room, wanted, count, buttons = page.js("""(() => {
          const panel = document.getElementById('panel');
          const said = [...panel.querySelectorAll('.readout-line, .verdict, .hint, .scope-line')]
            .filter((e) => e.getClientRects().length);
          for (const line of said) line.textContent = 'C:/recordings_of_november/'.repeat(8);
          const buttons = [...panel.querySelectorAll('.button-row.wrap .btn')]
            .filter((e) => e.getClientRects().length);
          for (const b of buttons) b.append(', and every other one like it in the list'.repeat(3));
          return [panel.clientWidth, panel.scrollWidth, said.length, buttons.map(
            (b) => b.scrollWidth > b.clientWidth + 1 || b.scrollHeight > b.clientHeight + 1)];
        })()""")
        lines += count
        named += len(buttons)
        if any(buttons):
            cut.append(tool)
        if wanted > room:
            wide[tool] = wanted - room
    page.open(page.js("location.href"))
    page.click("document.getElementById('page-edit')")
    assert lines > 10 and named > 10 and wide == {} and cut == []
