# -*- coding: utf-8 -*-
"""The page for checking recordings, as its scripts run: in node, on stand-ins for the
parts of a browser that they touch. What is behind it is in test_survey_page.py."""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

import kudio
import test_web_views
from kudiostudio import i18n
from kudiostudio.locales import zh_TW
from kudiostudio.tools import checkset, recordings
from kudiostudio.tools.report import Report
from kudiostudio.web.panels import survey as survey_page
from kudiostudio.web.server import STATIC, LocalServer
from kudiostudio.web.studio import Prefs, Studio
from test_survey_page import SR, noise, slow, write

KINDS = checkset.kinds()


def _url(name: str) -> str:
    return json.dumps((STATIC / "js" / name).as_uri())


def _node(script: str):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    done = subprocess.run([node, "--input-type=module"], input=script, check=False,
                          capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


# ------------------------------------------------- the plots, of a stretch of a file

#: A plot 1,000 px wide inside its axes, over a canvas that keeps what is done to it.
PLOT = """
globalThis.document = { documentElement: {}, createElement: () => ({}) };
globalThis.getComputedStyle = () => ({ getPropertyValue: (name) => name });
globalThis.ResizeObserver = class { observe() {} };
globalThis.window = { devicePixelRatio: 1 };
globalThis.requestAnimationFrame = () => {};
const drawn = [];
const pen = new Proxy({}, {
  get: (_, name) => (...args) => { drawn.push([name, ...args]); return { addColorStop() {} }; },
  set: (_, name, value) => { drawn.push([name, value]); return true; },
});
const canvas = { clientWidth: 1078, clientHeight: 200, getContext: () => pen, style: {},
  addEventListener() {}, setPointerCapture() {},
  getBoundingClientRect: () => ({ left: 0, top: 0, width: 1078, height: 200 }) };
const { TimeView } = await import(%(view)s);
const { TimePlot } = await import(%(timeplot)s);
const view = new TimeView();
view.reset(10, 16000);
const said = [];
const sized = (plot) => Object.assign(plot, { width: 1078, height: 200, dpr: 1 });
const drag = (plot, from, to, keys = {}) => {
  plot.pointerDown({ button: 0, clientX: plot.timeToX(from), clientY: 100, pointerId: 1, ...keys });
  plot.pointerMove({ clientX: plot.timeToX(to), clientY: 100 });
  plot.pointerUp({ clientX: plot.timeToX(to), clientY: 100 });
};
""" % {"view": _url("view.js"), "timeplot": _url("timeplot.js")}


def test_the_axis_of_a_stretch_has_the_times_of_its_file():
    """Ten seconds from the start of a file have a line at every second. Ten seconds from
    48.2 s on have theirs at 49, 50 ... and not at 48.2, 49.2 ..."""
    seen = _node(PLOT + """
const ticks = (origin) => {
  const plot = sized(new TimePlot(canvas, view));
  if (origin) plot.origin = origin;
  drawn.length = 0;
  plot.drawTimeGrid(pen, plot.area);
  const lines = drawn.filter(([name]) => name === "moveTo").map(([, x]) => x);
  drawn.length = 0;
  plot.drawTimeAxis(pen, plot.area);
  return { lines, words: drawn.filter(([name]) => name === "fillText")
                              .map(([, text, x]) => [text, Math.round(x)]) };
};
console.log(JSON.stringify([ticks(0), ticks(48.2)]));
""")
    whole, later = seen
    assert whole["lines"] == [64.5 + 100 * i for i in range(11)]
    assert whole["words"] == [[str(i), 64 + 100 * i] for i in range(1, 10)]
    assert later["lines"] == [144.5 + 100 * i for i in range(10)]
    assert later["words"] == [[str(49 + i), 144 + 100 * i] for i in range(10)]


def test_a_drag_on_a_plot_that_selects_nothing_changes_nothing():
    """Its mark stays where it was put, and letting go of the drag is no click either. A
    click still is."""
    seen = _node(PLOT + """
const plot = sized(new TimePlot(canvas, view, {
  onSeek: (time) => said.push(["seek", time]), onSelecting: (s) => said.push(["selecting", s]) }));
plot.setSelection([3, 6]);
drag(plot, 1, 5);
drag(plot, 3, 8);                       // from the edge of the mark
drag(plot, 1, 5, { shiftKey: true });
plot.pointerMove({ clientX: plot.timeToX(3), clientY: 100 });
const before = { said: [...said], selection: [...plot.selection], cursor: canvas.style.cursor };
drag(plot, 7, 7);
console.log(JSON.stringify({ ...before, after: said }));
""")
    assert seen == {"said": [], "selection": [3, 6], "cursor": "", "after": [["seek", 7]]}


def test_the_mark_has_its_time_beside_it_where_there_is_room():
    """At the left of the place, and at its right where the plot begins."""
    seen = _node(PLOT.split("const { TimeView }", 1)[0] + f"""
globalThis.document.querySelector = () => ({{ content: "token" }});
pen.toString;
const {{ TimeView }} = await import({_url("view.js")});
const {{ WaveformPlot }} = await import({_url("waveform.js")});
""" + """
const view = new TimeView();
view.reset(10, 16000);
const measured = new Proxy(pen, { get: (target, name) => (name === "measureText"
  ? (text) => ({ width: 7 * text.length }) : target[name]) });
const plot = Object.assign(new WaveformPlot(canvas, view), { width: 1078, height: 200, dpr: 1 });
const draw = (from, flag) => {
  plot.selection = [from, from];
  plot.flag = flag;
  drawn.length = 0;
  plot.drawSelection(measured, plot.area);
  const said = drawn.find(([name]) => name === "fillText");
  return said ? said.slice(1, 3).concat(drawn.findLast(([name]) => name === "fillRect").slice(1, 4))
    : null;
};
console.log(JSON.stringify([draw(5, "0:40.1"), draw(0.1, "0:40.1"), draw(5, "")]));
""")
    # 6 letters of 7 px, and 6 px on either side of them
    assert seen == [["0:40.1", 564 - 54 + 6, 564 - 54, 10, 54], ["0:40.1", 74 + 6, 74, 10, 54],
                    None]


def test_only_a_plot_that_is_told_to_asks_for_the_stretch():
    """The address of the open clip says nothing of whose it is."""
    seen = _node("""
globalThis.document = { querySelector: () => ({ content: "token" }), documentElement: {},
                        createElement: () => ({}) };
""" + PLOT.split("\n", 2)[2] + f"""
const asked = [];
globalThis.fetch = async (url) => {{ asked.push(url); throw Object.assign(new Error(), {{ name: "AbortError" }}); }};
const {{ WaveformPlot }} = await import({_url("waveform.js")});
const {{ SpectrogramPlot }} = await import({_url("spectrogram.js")});
""" + """
for (const Plot of [WaveformPlot, SpectrogramPlot]) {
  for (const of of ["", "survey"]) {
    const plot = sized(new Plot(canvas, view));
    if (of) plot.of = of;
    Object.assign(plot, { version: 3, lut: [] });
    await plot.fetch();
  }
}
console.log(JSON.stringify(asked));
""")
    assert seen == ["/data/peaks?t0=0&t1=10&columns=1000",
                    "/data/peaks?t0=0&t1=10&columns=1000&of=survey",
                    "/data/image?t0=0&t1=10&columns=1000&rows=166",
                    "/data/image?t0=0&t1=10&columns=1000&rows=166&of=survey"]


# ----------------------------------------------------------------- the page itself

#: A sound that is played by nobody: the test moves its clock.
SOUND = """
class Sound extends Element {
  constructor() { super("audio"); this.paused = true; this.currentTime = 0; sounds.push(this); }
  set src(value) { this.from = value; this.paused = true; this.currentTime = 0; }
  get src() { return this.from; }
  async play() {
    if (this.refuses) throw Object.assign(new Error("no"), { name: this.refuses });
    this.paused = false;
    this.dispatch("play");
    this.dispatch("playing");
  }
  pause() { if (!this.paused) { this.paused = true; this.dispatch("pause"); } }
}
const sounds = [];
const named = (root, name) => [...root.within()].filter(
  (e) => e.names.has(name) || String(e.className ?? "").split(" ").includes(name));
const labelled = (text, root = $("check-start")) => [...root.within()].find(
  (e) => (e.tagName === "BUTTON" || e.tagName === "LABEL") && e.textContent === text);
/** The box in front of the check called *title*. */
const boxOf = (title) => [...$("check-start").within()].find(
  (e) => e.attributes?.["aria-label"] === title && e.type === "checkbox");
const click = (text, root) => labelled(text, root).dispatch("click");
const unfold = (what) => [...$("check-start").within()].find(
  (e) => e.dataset.unfolds === what || e.dataset.check === what).dispatch("click");
const lines = () => named($("found-list"), "found-line");
const figures = () => named($("found-view"), "figure-line").filter((e) => !e.names.has("figure-head")
  && !e.className.includes("figure-head"));
/** Press *key*; whether the browser is kept from doing its own with it. */
const type = (key, more = {}) => {
  let kept = false;
  for (const fn of onDocument.keydown) {
    fn({ key, target: document.body, preventDefault() { kept = true; }, stopPropagation() {}, ...more });
  }
  return kept;
};
/** Type *text* in the box that comes up. */
async function answer(text) {
  const box = await until(() => document.body.children.at(-1));
  [...box.within()].find((e) => e.tagName === "INPUT").value = text;
  box.children[0].dispatch("submit");
  await until(() => !document.body.children.length);
}
"""

STANDS_IN = (
    ("const elements = new Map();", SOUND + "\nconst elements = new Map();"),
    ("createElement: (tag) => new Element(tag),",
     'createElement: (tag) => (tag === "audio" ? new Sound() : new Element(tag)),'
     "createElementNS: (space, tag) => new Element(tag),"),
    ("  matches() { return false; }", """  matches() {
    return ["SELECT", "TEXTAREA"].includes(this.tagName)
      || (this.tagName === "INPUT" && this.type !== "checkbox");
  }
  select() {}
  setAttribute(name, value) { (this.attributes ||= {})[name] = value; }
  prepend(node) { node.parentNode = this; this.children.unshift(node); }
  get previousElementSibling() {
    const { children } = this.parentNode;
    return children[children.indexOf(this) - 1];
  }
  replaceWith(node) {
    const { parentNode } = this;
    parentNode.children = parentNode.children.map((c) => (c === this ? node : c));
    node.parentNode = parentNode;
  }"""),
    ("globalThis.window = globalThis;", """globalThis.window = globalThis;
globalThis.Option = function (text, value) {
  return Object.assign(new Element("option"), { textContent: text, value });
};"""),
    # a text keeps its place among the elements that it is put between
    ("this.own += node; continue; }", """
        if (!this.children.length) this.own += node;
        else this.children.push(Object.assign(new Element("#text"), { own: node, parentNode: this }));
        continue;
      }"""),
    # the page has these in it from the start
    ('document.getElementById("show-loudness").disabled = true;',
     """document.getElementById("show-loudness").disabled = true;
for (const id of ["start-main", "start-side", "check-go"]) {
  document.getElementById("check-start").append(document.getElementById(id));
}"""),
    # what the window said of a file it was opened with comes right after "Ready."
    ('await until(() => $("status").textContent === "Ready.");',
     'await until(() => answered.includes("about"));'),
    ('await import(moduleUrl("main.js"));', """let checks;
const { CheckPage } = await import(moduleUrl("check.js"));
const openPage = CheckPage.prototype.open;
CheckPage.prototype.open = function () { checks = this; return openPage.call(this); };
const cameFrom = (found) => checks.shell.cameFrom(found);
await import(moduleUrl("main.js"));"""),
    ("const scope = { ", "const scope = { cameFrom, sounds, named, labelled, boxOf, click, unfold, lines, figures, type, answer, "),
)


@pytest.fixture
def studio(tmp_path, monkeypatch):
    monkeypatch.setattr(kudio, "play_audio", lambda *a, **k: None)
    s = Studio(prefs=Prefs(tmp_path / "window.json"), language="en")
    yield s
    s.shutdown()
    i18n.load(i18n.DEFAULT)


@pytest.fixture
def called(studio, monkeypatch):
    """What the page has sent, with all that was in it."""
    sent, call = [], studio.call

    def keep(name, args=(), kwargs=None):
        sent.append((name, *args))
        return call(name, args, kwargs)
    monkeypatch.setattr(studio, "call", keep)
    return lambda name: [args for n, *args in sent if n == name]


@pytest.fixture
def begin(studio, called, tmp_path, monkeypatch):
    """main.js in node, as the window opens, each time that it is called."""
    script = test_web_views.PAGE
    for old, new in STANDS_IN:
        assert script.count(old) == 1, old
        script = script.replace(old, new)
    monkeypatch.setattr(test_web_views, "PAGE", script)
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    server = LocalServer(studio, 0)
    server.start()
    pages = []

    def open_page():
        pages.append(test_web_views.Page(node, server, tmp_path / "page.mjs"))
        return pages[-1]
    yield open_page
    for p in pages:
        p.close()
    server.close()


@pytest.fixture
def begun(begin):
    """On the page for a single file."""
    p = begin()
    p.run("""$("page-edit").dispatch("click");""")
    return p


@pytest.fixture
def page(begin):
    p = begin()
    p.run("""await until(() => labelled("Start checking") && answered.includes("survey.missing")
                              && asked.length === answered.length);""")
    return p


@pytest.fixture
def rec(tmp_path):
    """A stereo file with a clipped left channel from 40 s on, one with two holes, a good one,
    its copy, one that is no recording, and one that is not looked at."""
    root = tmp_path / "rec"
    hot = noise(70, 2, 1)
    hot[40 * SR:41 * SR, 0] = np.tile([32767] * 4 + [-32768] * 4, SR // 8)
    holes = noise(20, 1, 2)
    holes[5 * SR:6 * SR] = holes[12 * SR:13 * SR] = 0
    good = noise(20, 1, 3)
    for name, y in (("1_hot", hot), ("2_holes", holes), ("3_good", good), ("5_copy", good)):
        write(root / f"{name}.wav", y)
    (root / "4_words.wav").write_text("not a recording")
    (root / "notes.m4a").write_bytes(b"")
    return root


def type_of(page, key):
    """*key* is pressed; whether the page did something with it."""
    return page.run("""return type(key);""", key=key)


def drop(page, studio, *paths):
    """*paths* are dropped on the window, folders among them, and the page has them listed."""
    paths = [str(p) for p in paths]
    studio.events.publish("dropped", paths=paths, unplaced=[],
                          folders=[p for p in paths if Path(p).is_dir()])
    page.catch_up(studio)           # they can be on the page already, from the last time
    page.run("""await until(() => $("check-start").textContent.includes(name)
                  && !labelled("Stop") && labelled("Start checking")?.disabled === false
                  && asked.length === answered.length);""", name=paths[0])


def check(page, studio, *paths):
    drop(page, studio, *paths)
    page.run("""click("Start checking");
                await until(() => !$("check-results").hidden && lines().length);""")
    page.catch_up(studio)


#: the names and what they say, down the list
SHOWN = """return lines().map((line) => line.textContent);"""
#: the line that says *text* is clicked, and the server has answered
LOOK = """
    const n = answered.filter((a) => a === "survey.look").length;
    lines().find((line) => line.textContent.includes(text)).dispatch("click");
    await until(() => answered.filter((a) => a === "survey.look").length > n
                      && $("excerpt-name").textContent === name);
"""


#: the finding called *label* counts as one that makes a recording unusable, from now on
COUNTS_AS = """
        const all = [...$("check-start").within()];
        const some = all.filter((e) => e.tagName === "SELECT").find((e) => (
          e.parentNode.parentNode.children.some((c) => c.textContent === label)));
        const row = some.parentNode.parentNode.children;
        const select = row[row.findIndex((c) => c.textContent === label) + 1].children[0];
        select.value = "unusable";
        select.dispatch("change");
"""
#: the window is in Chinese from now on
CHINESE = """type(",", { ctrlKey: true });
             const box = await until(() => document.body.children[0]);
             const languages = [...box.within()].find((e) => e.tagName === "SELECT"
               && e.children.some((o) => o.value === "zh_TW"));
             languages.value = "zh_TW";
             languages.dispatch("change");"""


def slow_source(monkeypatch):
    """What is chosen next is not listed until it is let go; gives (it has begun, let it go)."""
    began, go, of = threading.Event(), threading.Event(), survey_page.Source.of

    def wait(*a):
        began.set()
        assert go.wait(20)
        return of(*a)
    monkeypatch.setattr(survey_page.Source, "of", wait)
    return began, go


# ------------------------------------------------------------- one page or the other

@pytest.mark.parametrize("given, shown, tool", [
    ([], "check", "inspect"), (["3_good.wav"], "edit", "inspect"),
    (["mixed.json"], "edit", "manifest"), (["3_good.wav", "mixed.json"], "edit", "manifest")])
def test_the_window_begins_with_the_checks_or_with_what_is_open(begin, studio, rec, given, shown,
                                                                tool):
    good = str(rec / "3_good.wav")
    (rec / "mixed.json").write_text(json.dumps([{"noisy": good, "clean": good}]))
    if given:                   # as they are on the command line, before there is a page
        studio.call("open_files", [[str(rec / name) for name in given]])
    where = """return [$("app").dataset.page, $("page-check").names.has("active"),
                       $("rail").querySelectorAll("button").filter((e) => e.names.has("active"))
                         .map((e) => e.dataset.tool)];"""
    expected = [shown, shown == "check", [tool]]
    assert begin().run(where) == expected
    # and again when the page is loaded again, however the one before was left
    assert studio.jobs.wait(30)
    again = begin()
    assert again.run(where) == expected
    again.run("""$("page-edit").dispatch("click");""")
    assert begin().run(where) == expected


def test_the_page_says_what_it_is_for(page):
    lead = re.search(r'<header class="start-lead">(.*?)</header>',
                     (STATIC / "index.html").read_text(encoding="utf-8"), re.S)[1]
    title, words = re.findall(r"<(?:h1|p) data-t>([^<]+)<", lead)
    assert title == "Check a lot of recordings" and words.endswith("The files are only read.")
    assert zh_TW.MESSAGES[title] == "檢查一批錄音"
    assert zh_TW.MESSAGES[words].endswith("只會讀取，不會改到任何錄音。")
    said = page.run("""return $("check-start").textContent;""")
    assert "No recordings chosen yet" in said and "Choose a folder…" in said
    assert {zh_TW.MESSAGES[name] for name in ("Check", "Inspect")} == {"檢測", "分析"}
    assert not [said for said in zh_TW.MESSAGES.values() if "整批檢查" in said]


def test_one_page_is_on_show_at_a_time(page, studio, called):
    here = """return [$("app").dataset.page, $("page-check").classList.contains("active"),
                      $("menubar").textContent];"""
    assert page.run(here) == ["check", True, "FileViewHelp"]
    assert called("stop")                       # what plays over there goes on unseen otherwise
    page.run("""$("page-edit").dispatch("click");""")
    shown, active, menus = page.run(here)
    assert (shown, active) == ("edit", False) and "Edit" in menus
    # a tool that a plugin or a menu asks for is over there
    page.run("""$("page-check").dispatch("click");""")
    studio.events.publish("tool", id="effects")
    page.catch_up(studio)
    assert page.run(here)[0] == "edit"
    # this one is not on the rail there. Whatever asks for it gets it, and the tool stays
    studio.events.publish("tool", id="survey")
    page.catch_up(studio)
    assert page.run(here)[0] == "check"
    assert page.run("""const tools = $("rail").querySelectorAll("button");
                       return [tools.filter((e) => e.names.has("active")), tools].map(
                         (all) => all.map((e) => e.dataset.tool));""") == [
        ["effects"], ["inspect", "metrics", "pitch", "effects", "enhance", "compare", "record",
                      "synthesize", "manifest", "batch", "claude"]]


def test_a_take_is_not_left_for_the_page_that_plays(page, studio):
    page.run("""$("page-edit").dispatch("click");""")
    studio.events.publish("monitor", on=True, sr=SR, span=10.0, call="")
    page.catch_up(studio)
    assert page.run("""$("page-check").dispatch("click");
                       await until(() => $("status").textContent.startsWith("Stop the rec"));
                       return $("app").dataset.page;""") == "edit"


def test_a_take_of_a_fixed_length_is_not_left_either(begin, studio):
    """That one has no live picture. A page that is loaded again while it runs has its
    button."""
    go = threading.Event()
    studio.panel("record").start_job("Recording…", go.wait, 20)
    page = begin()
    assert page.run("""const first = $("app").dataset.page;
                       $("page-check").dispatch("click");
                       await until(() => $("status").textContent.startsWith("Stop the rec"));
                       return [first, $("app").dataset.page];""") == ["edit", "edit"]
    go.set()
    assert studio.jobs.wait(20)
    page.catch_up(studio)
    assert page.run("""$("page-check").dispatch("click");
                       return $("app").dataset.page;""") == "check"


def test_a_take_that_begins_late_has_its_stop_in_view(page, studio):
    """A device can take a while to open, and the page is another one by then."""
    studio.events.publish("monitor", on=True, sr=SR, span=10.0, call="")
    page.catch_up(studio)
    assert page.run("""return $("app").dataset.page;""") == "edit"


def test_the_keys_are_those_of_the_page_on_show(page, studio, called, monkeypatch):
    """None of them reaches the clip on the other page, and the browser is kept from saving
    the page or finding in it. Copying what is marked is left to it."""
    opened = []
    monkeypatch.setattr("webbrowser.open", opened.append)
    kept = page.run("""
        const ctrl = { ctrlKey: true };
        const field = Object.assign(document.createElement("input"), { type: "text" });
        return [type(" "), type("Delete"), type("ArrowDown"), type("s", ctrl), type("f", ctrl),
                type("z", ctrl), type("c", ctrl), type("a", { target: field }),
                type("=", { ...ctrl, target: field }), type("s", { ...ctrl, target: field }),
                type("F1")];""")
    assert kept == [False, False, False, True, True, True, False, False, False, True, True]
    page.run("""await until(() => answered.includes("open_guide"));""")
    assert opened == ["https://recklight.github.io/KudioStudio/"]
    page.catch_up(studio)
    assert not any(called(name) for name in ("toggle_play", "delete", "undo", "save"))
    page.run("""type("o", { ctrlKey: true }); await until(() => document.body.children.length);
                await answer("");""")
    assert not called("survey.choose")          # nothing was typed


def test_what_is_not_saved_is_said_and_ctrl_s_saves_it(begun, studio, rec, called, tmp_path):
    page, there = begun, tmp_path / "mine.wav"
    studio.call("open_files", [[str(rec / "3_good.wav")]])
    shown = """return [$("file-unsaved").hidden, document.title];"""
    page.catch_up(studio)
    assert page.run(shown) == [True, "3_good.wav — KudioStudio"]
    studio.session.set_selection(1.0, 2.0)
    studio.call("delete")
    page.catch_up(studio)
    assert page.run(shown) == [False, "● 3_good.wav — KudioStudio"]
    page.run("""type("s", { ctrlKey: true }); await answer(path);
                await until(() => $("file-name").textContent === "mine.wav");""", path=str(there))
    assert page.run(shown) == [True, "mine.wav — KudioStudio"]
    studio.call("undo")
    page.run("""type("s", { ctrlKey: true });
                await until(() => answered.filter((a) => a === "save").length === 2);""")
    assert sf.info(str(there)).frames == 20 * SR and called("save_as") == [[str(there)]]
    # and to go back to the original is no question
    studio.call("delete")
    page.catch_up(studio)
    page.run("""$("revert").dispatch("click");
                await until(() => answered.includes("revert"));""")
    assert not page.run("""return document.body.children.length;""")


def test_the_reason_a_file_does_not_open_has_the_colour_of_an_error(begun, studio, rec):
    drop_one = """await until(() => $("status").textContent.includes(text));
                  return $("status").names.has("warn");"""
    studio.call("load", [str(rec / "4_words.wav")])
    assert begun.run(drop_one, text="4_words.wav was not opened") is True
    studio.call("load", [str(rec / "3_good.wav")])
    assert begun.run(drop_one, text="Loaded 3_good.wav") is False


@pytest.mark.parametrize("at, title, text, button", [
    ({"stage": "", "done": 2.4, "total": 5}, "Stop the check and quit?",
     "The check is at file 3 of 5. If you quit now it stops, and what it has found is lost.",
     "Stop and quit"),
    ({"stage": "Repeated passages", "done": 0, "total": 5}, "Stop the check and quit?",
     "The check is at Repeated passages, file 1 of 5. If", "Stop and quit"),
    ({"stage": "", "done": 0, "total": 0}, "Stop the check and quit?",
     "The check is still listing the files. If", "Stop and quit"),
    ({"saving": True}, "Stop saving and quit?",
     "The results are still being saved. If you quit now, none of these files is kept.",
     "Stop and quit"),
    ({"took": 725.0}, "Quit without saving the results?",
     "The check took 12 min, and its results are in no file. If", "Quit without saving")])
def test_the_question_on_closing_says_what_is_lost_of_a_check(begun, studio, at, title, text,
                                                              button):
    """From the other page as well, and with what is lost of the clip there after it."""
    shown = """await until(() => document.body.children.length === 1);
               const [h, p, row] = document.body.children[0].children[0].children;
               const said = [h, p, row.children[1]].map((e) => e.textContent);
               row.children[0].dispatch("click");
               await until(() => !document.body.children.length);
               return said;"""
    asked = {}
    for loses in (False, True):
        studio.events.publish("closing", recording=False, would_lose=loses, check=at)
        asked[loses] = begun.run(shown)
    (h, p, submit), (*_, both, _) = asked[False], asked[True]
    assert (h, submit) == (title, button) and p.startswith(text)
    assert "open clip" not in p and both.startswith(f"{p} If you quit now, whatever is not saved")


def test_the_question_on_closing_in_chinese(begin, studio):
    """No space after a full stop there."""
    studio.call("set_language", ["zh_TW"])
    page = begin()
    studio.events.publish("closing", recording=False, would_lose=True, check={"took": 725.0})
    said = page.run("""await until(() => document.body.children.length === 1);
                       return document.body.children[0].children[0].children[1].textContent;""")
    assert said.startswith("這次檢查花了 12 分鐘，結果還沒存成檔案，現在結束就沒了。現在結束，")


def test_the_menus_of_the_page(page, studio, rec):
    """Settings is where it is on the other page as well, and none of them edits a clip."""
    items = """
        const found = {};
        for (const wrap of [...$("menubar").children]) {
          wrap.children[0].dispatch("mousedown");
          const menu = wrap.children.at(-1);          // the stand-in does not take the old one away
          found[wrap.children[0].textContent] = named(menu, "menu-item").map((row) => (
            row.children[0].textContent + row.children[1].textContent + (row.disabled ? " -" : "")));
        }
        type("Escape");
        return found;"""
    assert page.run(items) == {
        "File": ["Choose a folder…", "Save the results… -", "Settings…", "Quit"],
        "View": ["✓Check", "Edit one file"], "Help": ["User guide", "About"]}
    check(page, studio, rec)
    assert page.run(items)["File"][1] == "Save the results…"
    page.run("""$("page-edit").dispatch("click");""")
    there = page.run(items)
    assert "Settings…" in there["File"] and "Settings…" not in there["Edit"]
    assert there["View"][-2:] == ["Check", "✓Edit one file"]
    tabs = re.findall('id="(page-[a-z]+)"', (STATIC / "index.html").read_text(encoding="utf-8"))
    assert tabs == ["page-check", "page-edit"]


def test_a_folder_that_is_dropped_is_checked_and_a_file_is_opened(page, studio, rec, called):
    page.run("""$("page-edit").dispatch("click");""")
    good = str(rec / "3_good.wav")
    drop(page, studio, rec, good)
    assert called("survey.choose") == [["folder", [str(rec), good]]] and not studio.files
    assert page.run("""return $("app").dataset.page;""") == "check"
    studio.events.publish("dropped", paths=[good], folders=[], unplaced=[])
    page.run("""await until(() => $("app").dataset.page === "edit");""")
    assert studio.files == [good]


def test_a_file_from_the_checks_says_so_until_another_is_opened(page, studio, rec):
    where = """return [$("from-check").hidden, $("from-check-said").textContent,
                       $("from-check-said").title];"""
    assert page.run(where)[0]
    studio.call("open_files", [[str(rec / "3_good.wav")]])
    page.catch_up(studio)
    page.run("""cameFrom({ at: 4, of: 30, label: "", start: 3, text: "Nothing in it" });""")
    assert page.run(where) == [False, "From the check, 4 of 30: Nothing in it", "Nothing in it"]
    page.run("""cameFrom({ at: 4, of: 30, label: "Empty", start: null, text: "Nothing in it" });""")
    said = "From the check, 4 of 30: Empty"
    assert page.run(where) == [False, said, "Nothing in it"]
    # an edit is still of the same file
    page.run("""$("page-edit").dispatch("click");""")
    studio.call("set_selection", [2.0, 3.0])
    studio.call("delete")
    page.catch_up(studio)
    assert page.run(where)[:2] == [False, said]
    # and so is what it was saved as
    studio.commands["choose_path"] = lambda *_, **__: {"path": str(rec / "mended.wav")}
    page.run("""$("save").dispatch("click");
                await until(() => $("file-name").textContent === "mended.wav");""")
    assert page.run(where)[:2] == [False, said]
    page.run("""$("back-to-check").dispatch("click");""")
    assert page.run("""return $("app").dataset.page;""") == "check"
    assert page.run(where)[0] is False
    studio.call("open_files", [[str(rec / "2_holes.wav")]])
    page.catch_up(studio)
    assert page.run(where)[0]
    # and it can be taken away
    page.run("""cameFrom({ at: 1, of: 2, label: "Empty", start: null, text: "Nothing in it" });""")
    assert page.run(where)[0] is False
    page.run("""cameFrom(null);""")
    assert page.run(where)[0]


# ----------------------------------------------------------------- before the run

def test_a_folder_that_is_dropped_before_the_page_is_there(begun, studio, rec, monkeypatch):
    go, call = threading.Event(), studio.call

    def slow(name, *a):
        assert name != "survey.describe" or go.wait(20)
        return call(name, *a)
    monkeypatch.setattr(studio, "call", slow)
    begun.run("""$("page-check").dispatch("click");""")
    studio.events.publish("dropped", paths=[str(rec)], folders=[str(rec)], unplaced=[])
    begun.catch_up(studio)
    go.set()
    begun.run("""await until(() => $("check-start").textContent.includes(name));""", name=str(rec))


def test_what_was_chosen_and_what_is_left_out_of_it(page, studio, rec, called):
    drop(page, studio, rec)
    words = page.run("""return $("check-start").textContent;""")
    for part in (str(rec), "5 recordings; 2 min of sound; with the folders inside",
                 "1 more will not be checked: .m4a", "Checks: 4 chosen"):
        assert part in words
    page.run("""click("Open the files without checking");
                await until(() => $("app").dataset.page === "edit");""")
    assert len(studio.files) == 5 and not called("survey.run")


def test_what_was_dropped_and_is_nowhere_to_be_found_is_said(page, studio, rec):
    said = """await until(() => !labelled("Stop") && answered.includes("survey.choose"));
              return named($("check-start"), "check-line").map((e) => e.textContent)
                .filter((text) => text.startsWith("Left out"));"""
    for unplaced, says in ((["lost.wav"], "Left out: lost.wav. The window could not tell"),
                           (["lost.wav", "b.wav", "c.wav"], "Left out: lost.wav and 2 more.")):
        studio.events.publish("dropped", paths=[str(rec)], folders=[str(rec)], unplaced=unplaced)
        page.catch_up(studio)
        (line,) = page.run(said)
        assert line.startswith(says)
    drop(page, studio, rec / "3_good.wav", rec)         # these are all there
    assert page.run(said) == []


def test_a_folder_that_could_not_be_placed_leaves_the_page_as_it_is(page, studio, rec, called):
    """One by the name of %41, which the window cannot tell the place of, dropped alone."""
    lines = """return [$("app").dataset.page, ...named($("check-start"), "check-line").map(
                 (e) => e.textContent).filter((text) => text.startsWith("Left out"))];"""
    says = ("Left out: %41. The window could not tell where it is on disk, so choose it with the "
            "button here.")
    for before in (False, True):
        if before:
            check(page, studio, rec)        # its results are on show then
        page.run("""$("start-main").scrollTop = 500;""")
        studio.events.publish("dropped", paths=[], folders=[], unplaced=["%41"])
        page.catch_up(studio)
        assert page.run(lines) == ["check", says]
        # at the top of the page, however far down that was
        assert page.run("""return $("start-main").scrollTop;""") == 0
    assert "5 recordings" in page.run("""return $("check-start").textContent;""")
    assert not called("open_dropped")


def test_the_other_things_that_can_be_checked(page, studio, rec, called):
    """The Files list and the open file, once there are any, and what is typed."""
    pick = """
        labelled("Something else…").dispatch("click", { clientX: 5, clientY: 5 });
        const menu = document.body.children[0];
        const items = [...menu.children].map((row) => row.children[1].textContent
                                                      + (row.disabled ? " -" : ""));
        menu.children[at].dispatch("click");
        return items;"""
    assert page.run(pick, at=3) == ["A folder…", "The Files list -", "The open file -",
                                    "Type a path or a pattern…"]
    page.run("""await answer(path);
                await until(() => $("check-start").textContent.includes("2 recordings"));""",
             path=str(rec / "[35]_*.wav"))
    studio.call("open_files", [[str(rec / "3_good.wav")]])
    page.catch_up(studio)
    pick = pick.replace("Something else…", "Choose another…")
    for at, kind, words in ((1, "list", "The Files list"), (2, "open", "3_good.wav")):
        assert not any(item.endswith("-") for item in page.run(pick, at=at))
        page.run("""await until(() => named($("check-start"), "source-name")[0].textContent === words
                                     && !labelled("Stop"));""", words=words)
        assert called("survey.choose")[-1] == [kind, []]
    assert "what has not been saved is not in it" in page.run(
        """return $("check-start").textContent;""")


def test_what_runs_is_what_is_ticked_as_it_is_set(page, studio, rec, called):
    drop(page, studio, rec)
    page.run("""
        const box = (title) => boxOf(title);
        box("Repeated passages").checked = false;
        box("Repeated passages").dispatch("change");
        unfold("level");
        const runs = [...$("check-start").within()].find((e) => e.tagName === "SELECT");
        runs.value = "2";
        runs.dispatch("change");
        click("Start checking");
        await until(() => !$("check-results").hidden);""")
    ((setup, *_),) = called("survey.run")
    assert list(setup["checks"]) == ["level", "dropouts", "tones"]
    assert setup["checks"]["level"]["settings"]["clip_run"] == "2"


def test_one_check_at_a_time_is_at_the_side(page, studio, rec, called):
    """What it finds and misses, all of it, and its settings. A click on its line shows it and
    ticks nothing."""
    side = """return $("start-side").children.map((e) => e.textContent);"""
    picked = """return named($("check-start"), "check-row").filter((e) => e.names.has("picked"))
                         .map((e) => e.dataset.check);"""
    assert page.run(side)[0].startswith("Click a check on the left.") and page.run(picked) == []
    page.run("""unfold("level");""")
    level = next(c for c in studio.call("survey.describe")["checks"] if c["code"] == "level")
    title, first, rest, *more = page.run(side)
    assert title == "Level and quality" and f"{first} {rest}" == level["about"]
    assert "Settings" in more and "What each of these makes of the file" in more
    row = page.run("""return named($("check-start"), "check-row").find(
                        (e) => e.dataset.check === "level").children[2].textContent;""")
    assert row == first == "Too quiet, clipped (flattened at full scale), clipped and then " \
                           "turned down, two channels that cancel, the high band missing, too " \
                           "few bits, mostly silence, a waveform off centre."
    page.run("""unfold("file");""")
    assert page.run(side)[0] == "The file itself" and page.run(picked) == ["file"]
    assert "Settings" not in page.run(side)
    drop(page, studio, rec)                     # it stays while the rest is drawn anew
    assert page.run(side)[0] == "The file itself" and page.run(picked) == ["file"]
    assert "Checks: 4 chosen" in page.run("""return $("check-start").textContent;""")
    # in another language as well
    page.run(CHINESE + """await until(() => $("start-side").textContent.startsWith("檔案本身"));""")


def test_results_that_took_a_while_are_not_replaced_unasked(page, studio, rec, called, tmp_path):
    """By the same rule as when the window is closed, and by the same setting."""
    check(page, studio, rec)
    panel = studio.panel("survey")
    start = """$("found-again").dispatch("click");
               click("Start checking");
               const box = document.body.children[0];
               return box ? box.textContent : null;"""

    def after(seconds):
        with studio.lock:
            panel._report.seconds = seconds
            panel._tell()
        page.catch_up(studio)
    after(90.0)
    said = page.run(start)
    assert said.startswith("Start without saving the last results?") and "took 2 min" in said
    # Enter is Cancel, and all of it is still there
    assert page.run("""return document.activeElement.textContent;""") == "Cancel"
    page.run("""document.activeElement.dispatch("click");
                await until(() => !document.body.children.length);""")
    assert page.run("""return $("check-start").hidden;""") is False
    assert len(called("survey.run")) == 1 and panel._report.seconds == 90.0
    page.run("""click("Start checking");
                await agree();
                await until(() => !$("check-results").hidden);""")
    page.catch_up(studio)
    assert len(called("survey.run")) == 2
    # nor is it asked about those that are in a file, or soon there again
    after(90.0)
    studio.call("survey.save", [str(tmp_path), ["csv"]])
    assert studio.jobs.wait(20)
    page.catch_up(studio)
    assert page.run(start) is None
    page.run("""await until(() => !$("check-results").hidden);""")
    page.catch_up(studio)
    after(59.0)
    assert page.run(start) is None
    page.run("""await until(() => !$("check-results").hidden);""")
    page.catch_up(studio)
    after(90.0)
    studio.call("options.set", ["ask_before_replacing", False])
    page.catch_up(studio)
    assert page.run(start) is None
    page.run("""await until(() => !$("check-results").hidden);""")
    page.catch_up(studio)
    assert len(called("survey.run")) == 5


@pytest.mark.parametrize("away, files", [
    (True, "1 not usable; 3 worth a look; 1 not checked"),
    (True, "1 not usable; 3 worth a look; 1 not clear; 1 not checked"),
    (True, "0 not usable; 0 worth a look"),
    (False, "1 not usable; 3 worth a look; 1 not checked")])
def test_the_end_of_a_run_is_told_on_the_other_page(page, studio, rec, monkeypatch, away, files):
    """With those that are neither good nor bad, or it would sound as if all were well."""
    if "not clear" in files:
        write(rec / "6_tiny.wav", noise(60 / SR, 1, 6))
    if files.startswith("0"):
        rec = rec.parent / "good"
        write(rec / "a.wav", noise(2))
    drop(page, studio, rec)
    began, go = slow(monkeypatch, "run_checks")
    page.run("""click("Start checking");""")
    assert began.wait(20)
    if away:
        page.run("""$("page-edit").dispatch("click");""")
    page.run("""globalThis.said = [];
                const show = $("status");
                Object.defineProperty(show, "textContent", {
                  get() { return this.own; }, set(text) { this.own = text; said.push(text); } });""")
    go.set()
    page.run("""await until(() => !$("check-results").hidden);""")
    page.catch_up(studio)
    assert (f"The check is done: {files}." in page.run("""return globalThis.said;""")) is away


@pytest.mark.parametrize("since", ["", "No such luck."])
def test_what_was_told_of_a_run_goes_when_the_next_begins(page, studio, rec, monkeypatch, since):
    """Or it stands under the results of another folder. What was said since then stays."""
    drop(page, studio, rec)
    began, go = slow(monkeypatch, "run_checks")
    page.run("""click("Start checking");""")
    assert began.wait(20)
    page.run("""$("page-edit").dispatch("click");""")
    go.set()
    page.run("""await until(() => $("status").textContent.startsWith("The check is done: 1 not")
                                  && !$("status-busy").textContent);""")
    if since:
        studio.events.publish("message", text=since, warn=True)
        page.run("""await until(() => $("status").textContent === since);""", since=since)
    began.clear()
    go.clear()
    says = """return [$("status").textContent, $("status").names.has("warn")];"""
    assert page.run("""$("page-check").dispatch("click"); $("found-again").dispatch("click");
                       click("Start checking");
                       await until(() => $("status-busy").textContent);""" + says) == [
        since, bool(since)]
    assert began.wait(20)
    go.set()
    assert page.run("""await until(() => !$("check-results").hidden
                                         && !$("status-busy").textContent);""" + says) == [
        since or "Ready.", bool(since)]


def test_a_check_that_lacks_something_waits_for_it(page, studio, rec):
    """It has no tick until then, and gets one when what it needs is filled in."""
    drop(page, studio, rec)
    got = page.run("""
        const row = () => named($("check-start"), "check-row").find(
          (e) => e.textContent.startsWith("Recording format"));
        const before = [row().textContent.includes("Fill in at least one"),
                        row().children[0].children[0].disabled];
        unfold("format");
        const number = [...$("check-start").within()].find((e) => e.type === "number");
        number.value = "44100";
        number.dispatch("input");
        await until(() => labelled("Start checking")
                          && $("check-start").textContent.includes("Checks: 5 chosen"));
        return [before, row().textContent.includes("Fill in"), row().children[0].children[0].checked,
                [...$("check-start").within()].includes(number)];""")
    # the box that is typed in is still the same one
    assert got == [[True, True], False, True, True]


def test_what_was_filled_in_just_before_the_start_is_checked_as_well(page, studio, rec, called):
    """What a check still needs is asked a moment after the last key. The page of the run has
    it as well."""
    drop(page, studio, rec)
    ran = page.run("""
        unfold("format");
        const number = [...$("check-start").within()].find((e) => e.type === "number");
        number.value = "2";
        number.dispatch("input");
        click("Start checking");
        await until(() => !$("check-results").hidden);
        return $("check-run").textContent;""")
    ((setup, *_),) = called("survey.run")
    assert setup["checks"]["format"]["settings"]["channels"] == 2
    assert "5 checks: " in ran and "Recording format" in ran
    assert list(setup["checks"]) == ["level", "dropouts", "format", "tones", "repeats"]


@pytest.mark.parametrize("instead", ["stop", "another"])
def test_a_start_that_was_taken_back_does_not_come_later(page, studio, rec, called, monkeypatch,
                                                         instead):
    """By Stop, or by choosing something else, while it is still asked whether a check has
    what it needs."""
    drop(page, studio, rec)
    began, go, ask = threading.Event(), threading.Event(), studio.commands["survey.missing"]

    def slow(*a):
        began.set()
        return studio.panel("survey")._unlocked(go.wait, 20) and ask(*a)
    monkeypatch.setitem(studio.commands, "survey.missing", slow)
    page.run("""
        const every = setInterval;
        globalThis.setInterval = (...a) => (globalThis.clock = every(...a));
        unfold("format");
        const number = [...$("check-start").within()].find((e) => e.type === "number");
        number.value = "2";
        number.dispatch("input");
        click("Start checking");""")
    assert began.wait(20)
    if instead == "stop":
        page.run("""click("Stop", $("check-run"));
                    await until(() => answered.includes("survey.stop"));""")
    else:
        studio.events.publish("dropped", paths=[str(rec / "1_hot.wav"), str(rec)], unplaced=[],
                              folders=[str(rec)])
        page.run("""await until(() => asked.filter((a) => a === "survey.choose").length === 2);""")
    go.set()
    page.run("""await until(() => !$("check-start").hidden
                                  && labelled("Start checking")?.disabled === false);""")
    assert not called("survey.run")
    assert page.run("""return globalThis.clock._destroyed;""")       # the times stand still


def test_two_files_are_not_missed_before_the_list_is_there(page, studio, rec, called,
                                                           monkeypatch):
    """The reason is of what was chosen before, which was one file."""
    drop(page, studio, rec)
    join = """const box = boxOf("Do neighbouring files join");
              box.checked = true; box.dispatch("change");"""
    page.run(join)
    alone = str(rec / "3_good.wav")
    page.run("""$("check-start"); answered.length = 0;""")
    studio.call("open_files", [[alone]])
    page.catch_up(studio)
    page.run("""[...$("check-start").within()].find((e) => e.textContent === "Choose another…")
                  .dispatch("click");
                const item = await until(() => [...document.body.within()].find(
                  (e) => e.tagName === "BUTTON" && e.textContent.startsWith("The Files list")));
                item.dispatch("click");
                await until(() => $("check-start").textContent.includes("Checks: 4 chosen"));""")
    began, go = slow_source(monkeypatch)
    studio.events.publish("dropped", paths=[str(rec)], folders=[str(rec)], unplaced=[])
    assert began.wait(20)
    page.run("""await until(() => $("check-start").textContent.includes("Checks: 5 chosen"));
                click("Start checking");""")
    go.set()
    page.run("""await until(() => !$("check-results").hidden);""")
    ((setup, *_),) = called("survey.run")
    assert "join" in setup["checks"]


def test_each_stop_is_of_what_it_stands_beside(page, studio, rec, called, monkeypatch):
    """One is of the run, and the other of the folder that is listed for the next."""
    drop(page, studio, rec)
    began, go = slow(monkeypatch, "run_checks")
    page.run("""click("Start checking");""")
    assert began.wait(20)
    listing, let = slow_source(monkeypatch)
    studio.events.publish("dropped", paths=[str(rec)], folders=[str(rec)], unplaced=[])
    assert listing.wait(20)
    page.run("""await until(() => [...$("check-start").within()].filter(
                  (e) => e.tagName === "BUTTON" && e.textContent === "Stop").length === 2);
                click("Stop", named($("check-start"), "source")[0]);
                await until(() => answered.includes("survey.stop"));""")
    let.set()
    go.set()
    page.run("""await until(() => !$("check-results").hidden);""")
    page.catch_up(studio)
    assert "stopped" not in page.run("""return $("found-run").textContent;""")
    assert called("survey.stop") == [["list"]]


def test_the_folder_to_save_in_is_missed_while_the_folder_is_listed(page, studio, rec,
                                                                      monkeypatch):
    """It can be started then, but not to save in no folder at all."""
    began, go = slow_source(monkeypatch)
    studio.events.publish("dropped", paths=[str(rec)], folders=[str(rec)], unplaced=[])
    assert began.wait(20)
    page.catch_up(studio)
    ready = """return !labelled("Start checking").disabled;"""
    assert page.run(ready)
    page.run("""unfold("outputs");
                const box = labelled("Figures of every file, and of each folder (CSV)").children[0];
                box.checked = true;
                box.dispatch("change");""")
    assert not page.run(ready)
    assert "Choose the folder to save in first." in page.run(
        """return $("check-start").textContent;""")
    go.set()


def test_a_folder_is_listed_during_the_run_of_another(page, studio, rec, monkeypatch):
    """How far each of the two is stands in its own place."""
    drop(page, studio, rec)
    began, go = slow(monkeypatch, "run_checks")
    page.run("""click("Start checking");""")
    assert began.wait(20)
    listing, let = slow_source(monkeypatch)
    studio.events.publish("dropped", paths=[str(rec)], folders=[str(rec)], unplaced=[])
    assert listing.wait(20)
    panel = studio.panel("survey")
    panel.publish(progress={"stage": "", "done": 2, "total": 5, "name": "3_good.wav"})
    panel.publish(progress={"stage": "", "done": 7, "total": 0, "name": ""})
    page.catch_up(studio)
    far = """return [named($("check-start"), "source")[0].textContent.includes(
                       "Listing the files: 7 so far"),
                     $("check-go").textContent.includes("File 3 of 5"),
                     named($("check-start"), "check-fill")[0].style.width];"""
    assert page.run(far) == [True, True, "40%"]
    let.set()
    go.set()


def test_the_newest_choice_is_the_one_on_show(page, studio, rec, monkeypatch):
    """A folder can take longer to list than the one after it. Until it is there, it can be
    stopped."""
    other = rec.parent / "other"
    write(other / "a.wav", noise(1))
    began, of = threading.Event(), survey_page.Source.of
    go = {str(rec): threading.Event(), str(other): threading.Event()}

    def slow(kind, asked, tell):
        tell(7)
        began.set()
        assert go[asked[0]].wait(20)
        return of(kind, asked, tell)
    monkeypatch.setattr(survey_page.Source, "of", slow)
    studio.events.publish("dropped", paths=[str(rec)], folders=[str(rec)], unplaced=[])
    assert began.wait(20)
    page.catch_up(studio)
    assert page.run("""return [Boolean(labelled("Stop")), $("check-start").textContent];""")[0]
    assert "Listing the files: 7 so far" in page.run("""return $("check-start").textContent;""")
    studio.events.publish("dropped", paths=[str(other)], folders=[str(other)], unplaced=[])
    page.run("""await until(() => $("check-start").textContent.includes(name));""", name=str(other))
    go[str(rec)].set()
    page.run("""await until(() => answered.includes("survey.choose"));""")
    page.catch_up(studio)
    # the one before is through, and the page still says that this one is being listed
    assert page.run("""return [Boolean(labelled("Stop")),
                               $("check-start").textContent.includes(name)];""",
                    name=str(other)) == [True, True]
    go[str(other)].set()
    page.run("""await until(() => $("check-start").textContent.includes("1 recording"));""")
    words = page.run("""return $("check-start").textContent;""")
    assert "1 recording" in words and str(rec) not in words


def test_a_run_shows_how_far_it_is_and_can_be_stopped(page, studio, rec, monkeypatch):
    drop(page, studio, rec)
    began, go, run = threading.Event(), threading.Event(), survey_page.run_checks

    def slow(files, checks, progress, stop, each, **more):
        class Of:
            verdict = staticmethod(lambda verdicts: "look")
        each(Of), each(Of)
        progress("", 2.4, 5, "3_good.wav")
        began.set()
        assert go.wait(20)
        return run(files, checks, progress=progress, stop=stop, each=each, **more)
    monkeypatch.setattr(survey_page, "run_checks", slow)
    page.run("""click("Start checking");""")
    assert began.wait(20)
    page.catch_up(studio)
    said = """const [box] = named($("check-run"), "run-found");
              return [$("check-start").hidden, named($("check-run"), "run-count")[0].textContent,
                      named($("check-run"), "run-now")[0].textContent,
                      named($("check-run"), "check-fill")[0].style.width, box.hidden,
                      ...box.children.map((e) => e.textContent)];"""
    # what there is by then, and that it is not all
    assert page.run(said) == [
        True, "File 3 of 5", "3_good.wav", "48%", False, "Found so far", "0 not usable",
        "2 worth a look", "Not the final count. The checks between files (Repeated passages) "
                          "run last, and can add to it."]
    words = page.run("""return $("check-run").textContent;""")
    assert f"Checking {rec}" in words and "4 checks: Level and quality; Dropouts and silent" in words
    page.run("""click("Stop", $("check-run")); await until(() => answered.includes("survey.stop"));""")
    go.set()
    page.run("""await until(() => !$("check-results").hidden);""")
    page.catch_up(studio)
    # nothing was looked at, and none of it says that it passed
    assert page.run("""return $("found-title").textContent;""") == "6 not checked"
    assert "stopped before the end" in page.run("""return $("found-run").textContent;""")


def test_how_long_a_run_will_take_is_not_said_too_soon(page, studio, rec, monkeypatch):
    """By the files that are done, once it has gone on for a while. Files that are listed, or
    compared with one another, tell nothing of that."""
    drop(page, studio, rec)
    began, go = slow(monkeypatch, "run_checks")
    page.run("""globalThis.now = 1000;
                globalThis.performance = { now: () => globalThis.now };
                click("Start checking");""")
    assert began.wait(20)
    times = """globalThis.now = 1000 + ms;
               return named($("check-run"), "run-time")[0].children.map((e) => e.textContent);"""

    def at(ms, **progress):
        page.run(times, ms=ms)
        studio.panel("survey").publish(progress={"stage": "", "total": 8, "name": "", **progress})
        page.catch_up(studio)
        return page.run(times, ms=ms)
    assert at(0, done=0) == ["", ""]
    assert at(4000, done=1) == ["So far 4 seconds", ""]
    assert at(20000, done=0) == ["So far 20 seconds", ""]
    assert at(20000, done=2) == ["So far 20 seconds", "About 1 min to go"]
    assert at(60000, done=3, stage="Repeated passages") == ["So far 1 min", ""]
    go.set()


def part_way(monkeypatch):
    """A run waits in its third file; gives (it has begun, let it go)."""
    began, go, run = threading.Event(), threading.Event(), survey_page.run_checks

    def wait(files, checks, progress, stop, each, **more):
        class Of:
            verdict = staticmethod(lambda verdicts: "look")
        each(Of), each(Of)
        progress("", 2.4, 5, "3_good.wav")
        began.set()
        assert go.wait(20)
        return run(files, checks, progress=progress, stop=stop, each=each, **more)
    monkeypatch.setattr(survey_page, "run_checks", wait)
    return began, go


def test_a_page_that_is_loaded_again_shows_the_run_that_is_on(begin, studio, rec, monkeypatch):
    """What it is of, how far it is, since when, and that it is saved at the end. Another folder
    has been chosen since."""
    out, other = rec.parent / "out", rec.parent / "next"
    out.mkdir()
    write(other / "a.wav", noise(1))
    page = begin()
    drop(page, studio, rec)
    began, go = part_way(monkeypatch)
    page.run("""
        unfold("outputs");
        const box = labelled("Figures of every file, and of each folder (CSV)").children[0];
        box.checked = true;
        box.dispatch("change");
        click("Browse…");
        await answer(out);
        click("Start checking");""", out=str(out))
    assert began.wait(20)
    studio.events.publish("dropped", paths=[str(other)], unplaced=[], folders=[str(other)])
    page.run("""await until(() => $("check-start").textContent.includes("1 recording"));""")
    studio.panel("survey")._since -= 90
    page.run("""unfold("dropouts");""" + COUNTS_AS + """
        await until(() => answered.includes("survey.judge"));""",
             label=KINDS["dropouts.gap"].label)
    page.close()
    page = begin()
    page.run("""await until(() => answered.includes("survey.describe"));""")
    page.catch_up(studio)
    shown = page.run("""const run = $("check-run");
        return [run.hidden, named(run, "run-count")[0].textContent, named(run, "run-now")[0].textContent,
                named(run, "check-fill")[0].style.width, named(run, "run-found")[0].hidden,
                named(run, "run-time")[0].children[0].textContent, run.textContent];""")
    assert shown[:5] == [False, "File 3 of 5", "3_good.wav", "48%", False]
    assert shown[5] == "So far 2 min"
    for words in (f"Checking {rec}", "4 checks: Level and quality; Dropouts and silent",
                  "2 worth a look", f"Saved in {out} at the end."):
        assert words in shown[6]
    go.set()
    page.run("""await until(() => !$("check-results").hidden && $("found-saved").textContent);""")
    assert saves(out) == 1
    # and the next one is set as this one was
    assert str(out) in page.run("""$("found-again").dispatch("click");
                                   return $("check-start").textContent;""")
    assert page.run("""
        unfold("dropouts");
        return [...$("check-start").within()].filter((e) => e.tagName === "SELECT")
          .some((e) => e.value === "unusable");""")


def test_a_page_that_is_loaded_again_hears_the_end_of_the_run(begin, studio, rec, monkeypatch):
    """Also where the page of the checks was not opened since: the window has a file open."""
    studio.call("open_files", [[str(rec / "3_good.wav")]])
    studio.call("survey.choose", ["folder", [str(rec)]])
    began, go = part_way(monkeypatch)
    studio.call("survey.run", [checkset.standard()])
    assert began.wait(20)
    page = begin()
    page.catch_up(studio)
    on = """return [$("app").dataset.page, $("status-busy").textContent,
                    $("status-dot").names.has("busy")];"""
    assert page.run(on) == ["edit", "Checking 5 files …", True]
    go.set()
    page.run("""await until(() => $("status").textContent.startsWith("The check is done: "));""")
    assert page.run(on) == ["edit", "", False]


def test_a_page_that_is_loaded_as_the_run_ends_shows_what_it_came_to(begin, studio, rec,
                                                                      monkeypatch):
    """The results are there then, and its job is still on."""
    studio.call("survey.choose", ["folder", [str(rec)]])
    panel, over, go = studio.panel("survey"), threading.Event(), threading.Event()
    start = panel.start_job

    def held(label, work, on_done, **more):
        def done(came_to):
            after = on_done(came_to)
            studio.lock.release()
            try:
                over.set()
                assert go.wait(20)
            finally:
                studio.lock.acquire()
            return after
        return start(label, work, on_done=done, **more)
    monkeypatch.setattr(panel, "start_job", held)
    studio.call("survey.run", [checkset.standard()])
    assert over.wait(20)
    page = begin()
    page.run("""await until(() => !$("check-run").hidden);""")
    go.set()
    page.run("""await until(() => !$("check-results").hidden && lines().length);""")


@pytest.mark.parametrize("name", ["state", "first_page"])
def test_a_run_that_ends_while_the_page_is_loaded_is_over(begin, studio, rec, monkeypatch, name):
    """The page hears that it has ended before it has the answer that it is on."""
    studio.call("survey.choose", ["folder", [str(rec)]])
    began, go = part_way(monkeypatch)
    studio.call("survey.run", [checkset.standard()])
    assert began.wait(20)
    ask = studio.commands[name]

    def late():
        answer = ask()
        go.set()
        studio.lock.release()
        try:
            assert studio.jobs.wait(20)
            time.sleep(0.5)                     # the page hears of it
        finally:
            studio.lock.acquire()
        return answer
    monkeypatch.setitem(studio.commands, name, late)
    page = begin()
    page.run("""await until(() => !$("check-results").hidden && lines().length);""")
    assert page.run("""return [$("status-busy").textContent,
                               $("status-dot").names.has("busy")];""") == ["", False]


@pytest.mark.parametrize("name, stopped", [
    ("edit", ""), ("check", ""), ("check", "listing"), ("edit", "listing"), ("check", "checking")])
def test_a_run_that_ends_with_no_page_there_is_told_to_the_next(begin, studio, rec, monkeypatch,
                                                                name, stopped):
    """And what became of the files that were to be saved then, of which there are none after
    Stop. One that came while the files were still listed leaves no results."""
    out = rec.parent / "out"
    out.mkdir()
    if name == "edit":
        studio.call("open_files", [[str(rec / "3_good.wav")]])
    studio.call("survey.choose", ["folder", [str(rec)]])
    setup = {**checkset.standard(), "outputs": ["csv"]}
    setup["checks"] = {**setup["checks"], "changed": {"settings": {}}}      # without a list
    if stopped:
        began, go = {"listing": slow_source, "checking": part_way}[stopped](monkeypatch)
    studio.call("survey.run", [setup, ["changed"], str(out)])
    if stopped:
        assert began.wait(20)
        studio.call("survey.stop")
        go.set()
    assert studio.jobs.wait(20)
    page = begin()
    if stopped:
        where, said = ("found-saved", NOT_SAVED) if stopped == "checking" else (
            "status" if name == "edit" else "check-start", "Stopped before the first file, so "
            "there are no results and nothing was saved.")
        page.run("""await until(() => $(where).textContent.includes(said));""", where=where,
                 said=said)
        page.catch_up(studio)
        assert not saves(out)
        assert page.run("""return [$("app").dataset.page, $("check-results").hidden];""") == [
            name, stopped == "listing"]
        return
    assert f"Saved in {out}" in page.run(SAVED) and saves(out) == 1
    if name == "edit":
        said = page.run("""return $("status").textContent;""")
        assert said.startswith("The check is done: ") and said.endswith("; 1 check not run.")
    # no file is in doubt for the check that had no list
    assert "1 passed" in page.run("""return $("found-title").textContent;""")
    page.close()
    page = begin()
    page.run("""await until(() => $("app").dataset.page && $("status").textContent);""")
    assert saves(out) == 1
    # it is said to every page, and that the check is done to the first
    page.run("""$("page-check").dispatch("click");""")
    assert f"Saved in {out}" in page.run(SAVED)
    assert "The check is done" not in page.run("""return $("status").textContent;""")


#: figures of every file are to be saved in *out*
TO_SAVE = """
        const csv = "Figures of every file, and of each folder (CSV)";
        if (!labelled(csv)) unfold("outputs");
        const box = labelled(csv).children[0];
        if (!box.checked) { box.checked = true; box.dispatch("change"); }
        click("Browse…");
        await answer(out);
"""
SAVED = """await until(() => $("found-saved").textContent); return $("found-saved").textContent;"""


def saves(folder):
    """How often the figures were saved in *folder*: each time the names get another number."""
    return len([*folder.glob("survey*.csv")]) / 2


def saved_as(folder, name):
    """The result of the file called *name* in the figures that were saved in *folder*."""
    with open(folder / "survey.csv", encoding="utf-8-sig", newline="") as f:
        return next(r["verdict"] for r in csv.DictReader(f) if Path(r["path"]).name == name)


@pytest.mark.parametrize("then", ["elsewhere", "nowhere"])
def test_what_is_ticked_during_the_run_is_for_the_next(page, studio, rec, monkeypatch, then):
    """The one that is on saves what was ticked when it was begun, in the folder of then."""
    out, other = rec.parent / "out", rec.parent / "next"
    out.mkdir(), other.mkdir()
    write(other / "a.wav", noise(1))
    drop(page, studio, rec)
    began, go = slow(monkeypatch, "run_checks")
    page.run(TO_SAVE + """click("Start checking");""", out=str(out))
    assert began.wait(20)
    studio.events.publish("dropped", paths=[str(other)], unplaced=[], folders=[str(other)])
    page.run("""await until(() => $("check-start").textContent.includes("1 recording"));""")
    page.run(TO_SAVE if then == "elsewhere" else """
        const box = labelled("Figures of every file, and of each folder (CSV)").children[0];
        box.checked = false;
        box.dispatch("change");""", out=str(other))
    go.set()
    assert f"Saved in {out}" in page.run(SAVED)
    assert saves(out) == 1 and len([*other.iterdir()]) == 1
    # and that is still what the next one will do
    assert page.run("""$("found-again").dispatch("click");
                       return labelled("Figures of every file, and of each folder (CSV)")
                         .children[0].checked;""") == (then == "elsewhere")


def test_a_run_that_is_begun_twice_over_a_reload_is_saved(begin, studio, rec, called, monkeypatch):
    """The first one waited until its folder was listed, and the new page could not know."""
    out = rec.parent / "out"
    out.mkdir()
    page = begin()
    drop(page, studio, rec)
    page.run(TO_SAVE, out=str(out))
    listing, listed = slow_source(monkeypatch)
    studio.events.publish("dropped", paths=[str(rec)], unplaced=[], folders=[str(rec)])
    assert listing.wait(20)
    began, go = part_way(monkeypatch)
    run = studio.commands["survey.run"]

    def in_order(setup, lacking, save_to):
        if not save_to:                         # the second one, that has nothing ticked
            studio.lock.release()
            try:
                assert began.wait(20)
            finally:
                studio.lock.acquire()
        return run(setup, lacking, save_to)
    monkeypatch.setitem(studio.commands, "survey.run", in_order)

    def start(page, n):
        page.run("""await until(() => labelled("Start checking")?.disabled === false);
                    click("Start checking");""")
        until_there = time.monotonic() + 20
        while len(called("survey.run")) < n:
            assert time.monotonic() < until_there
            time.sleep(0.01)
    start(page, 1)
    page.close()
    page = begin()
    studio.events.publish("dropped", paths=[str(rec)], unplaced=[], folders=[str(rec)])
    page.run("""await until(() => $("check-start").textContent.includes("Listing the files"));""")
    start(page, 2)
    listed.set()
    page.run("""await until(() => answered.includes("survey.run"));""")
    assert f"Saved in {out} at the end." in page.run("""return $("check-run").textContent;""")
    # what a finding counts as from now on goes for the one that is on
    other = rec.parent / "next"
    write(other / "a.wav", noise(1))
    studio.events.publish("dropped", paths=[str(other)], unplaced=[], folders=[str(other)])
    page.run("""await until(() => $("check-start").textContent.includes("1 recording"));
                unfold("dropouts");""" + COUNTS_AS + """
                await until(() => answered.includes("survey.judge"));""",
             label=KINDS["dropouts.gap"].label)
    go.set()
    assert f"Saved in {out}" in page.run(SAVED)
    assert saves(out) == 1
    assert saved_as(out, "2_holes.wav") == "unusable"


@pytest.mark.parametrize("meanwhile", [False, True])
def test_a_page_that_is_loaded_again_as_the_results_come_finds_them_saved(
        begin, studio, rec, monkeypatch, meanwhile):
    """Nothing of it is for the page to do, which is gone by then. The files are there before
    the next one is, or they are still being written."""
    out = rec.parent / "out"
    out.mkdir()
    began, go, save = threading.Event(), threading.Event(), Report.save

    def slow_save(*a, **k):
        began.set()
        assert go.wait(20)
        return save(*a, **k)
    monkeypatch.setattr(Report, "save", slow_save)
    page = begin()
    drop(page, studio, rec)
    page.run(TO_SAVE + """click("Start checking");
                          await until(() => !$("check-results").hidden);""", out=str(out))
    page.close()
    assert began.wait(20)
    if meanwhile:
        go.set()
        assert studio.jobs.wait(20)
    page = begin()
    page.run("""await until(() => !$("check-results").hidden && lines().length);""")
    if not meanwhile:
        assert page.run("""return [$("found-saved").textContent, $("found-busy").textContent];""")[
            0] == "" and "Saving the results" in page.run("""return $("found-busy").textContent;""")
        go.set()
    assert f"Saved in {out}" in page.run(SAVED) and saves(out) == 1


def test_a_stop_is_told_on_both_pages(begin, studio, rec, monkeypatch):
    """One began it and the other stops it: that nothing was saved is on both, and on one that
    is loaded after that."""
    out = rec.parent / "out"
    out.mkdir()
    one = begin()
    drop(one, studio, rec)
    two = begin()
    began, go = part_way(monkeypatch)
    one.run(TO_SAVE + """click("Start checking");""", out=str(out))
    assert began.wait(20)
    two.run("""await until(() => !$("check-run").hidden);
               click("Stop", $("check-run"));
               await until(() => answered.includes("survey.stop"));""")
    go.set()
    for page in (two, one):
        assert page.run(SAVED) == NOT_SAVED
    assert begin().run(SAVED) == NOT_SAVED and not saves(out)


def test_what_was_not_saved_is_told_where_the_results_are_not_in_view(begin, studio, rec,
                                                                      monkeypatch):
    """Also by a page that was not there when it was tried."""
    def full(*a, **k):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(Report, "save", full)
    studio.call("open_files", [[str(rec / "3_good.wav")]])
    studio.call("survey.choose", ["folder", [str(rec)]])
    studio.call("survey.run", [{**checkset.standard(), "outputs": ["csv"]}, [], str(rec)])
    until_there = time.monotonic() + 20
    while not studio.panel("survey").info()["saved"]:
        assert time.monotonic() < until_there
        time.sleep(0.01)
    begin().run("""await until(() => $("status").textContent
                                     === "It could not be saved in that folder.");""")


def test_with_two_pages_open_the_results_are_saved_once(begin, studio, rec, monkeypatch):
    """Both show them, and say what was saved. What a finding counts as was changed on the one
    that began it, and what the other one is set to save is left alone."""
    out, other = rec.parent / "out", rec.parent / "other"
    out.mkdir(), other.mkdir()
    one = begin()
    drop(one, studio, rec)
    two = begin()
    two.run("""$("page-check").dispatch("click");""" + TO_SAVE, out=str(other))
    began, go = slow(monkeypatch, "run_checks")
    one.run(TO_SAVE + """unfold("dropouts"); click("Start checking");""", out=str(out))
    assert began.wait(20)
    one.run(COUNTS_AS + """await until(() => answered.includes("survey.judge"));""",
            label=KINDS["dropouts.gap"].label)
    go.set()
    for page in (two, one):
        assert f"Saved in {out}" in page.run(SAVED)
        page.run("""await until(() => lines().length);""")
        assert "2 not usable" in page.run("""return $("found-title").textContent;""")
    assert sorted(p.name for p in out.iterdir()) == ["survey.csv", "survey_folders.csv"]
    assert saved_as(out, "2_holes.wav") == "unusable"
    assert str(other) in two.run("""$("found-again").dispatch("click");
                                    return $("check-start").textContent;""")


def test_the_end_of_a_run_is_told_once(begin, studio, rec, monkeypatch):
    """Its event can be on the way still to a page that has asked and was told."""
    out = rec.parent / "out"
    out.mkdir()
    studio.call("survey.choose", ["folder", [str(rec)]])
    panel, sent = studio.panel("survey"), []
    publish = studio.events.publish

    def keep(kind, **data):
        if "info" in data:
            sent.append(data)
        publish(kind, **data)
    monkeypatch.setattr(studio.events, "publish", keep)
    studio.call("survey.run", [{**checkset.standard(), "outputs": ["csv"]}, [], str(out)])
    until_there = time.monotonic() + 20
    while not panel.info()["saved"] or panel.busy:
        assert time.monotonic() < until_there
        time.sleep(0.01)
    page = begin()
    said = page.run(SAVED)
    begun, over, kept = sent
    publish("panel", **over)                        # its files were still to be saved then
    page.catch_up(studio)
    assert page.run("""return [$("found-saved").textContent, $("found-busy").textContent,
                               $("found-save").disabled];""") == [said, "", False]
    # one that was sent before it was known that a page has heard, and nobody goes back to the list
    page.run("""$("found-table").dispatch("click"); await until(() => figures().length === 5);""")
    panel.publish(info={**kept["info"], "run": over["info"]["run"]}, saved=kept["saved"])
    page.catch_up(studio)
    assert page.run("""return [$("found-saved").textContent, $("found-list").hidden];""") == [
        said, True]


def test_files_that_could_not_be_saved_are_told_on_the_other_page_too(page, studio, rec,
                                                                      monkeypatch):
    def full(*a, **k):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(Report, "save", full)
    drop(page, studio, rec)
    began, go = slow(monkeypatch, "run_checks")
    page.run(TO_SAVE + """click("Start checking");""", out=str(rec))
    assert began.wait(20)
    page.run("""$("page-edit").dispatch("click");""")
    go.set()
    page.run("""await until(() => $("status").textContent
                                  === "It could not be saved in that folder.");""")


@pytest.mark.parametrize("name", ["check", "edit"])
def test_a_page_that_is_loaded_before_the_run_is_on_hears_of_it(begin, studio, rec, called,
                                                                 monkeypatch, name):
    """The run waits until what was chosen is listed."""
    if name == "edit":
        studio.call("open_files", [[str(rec / "3_good.wav")]])
    page = begin()
    page.run("""$("page-check").dispatch("click");
                await until(() => answered.includes("survey.describe"));""")
    listing, listed = slow_source(monkeypatch)
    studio.events.publish("dropped", paths=[str(rec)], unplaced=[], folders=[str(rec)])
    assert listing.wait(20)
    page.run("""await until(() => labelled("Start checking")?.disabled === false);
                click("Start checking");
                await until(() => asked.includes("survey.run"));""")
    began, go = part_way(monkeypatch)
    until_there = time.monotonic() + 20
    while not called("survey.run"):
        assert time.monotonic() < until_there
        time.sleep(0.01)
    page.close()
    page = begin()
    page.run("""await until(() => $("app").dataset.page === name && $("status").textContent);""",
             name=name)
    listed.set()
    assert began.wait(20)
    page.catch_up(studio)
    if name == "check":
        page.run("""await until(() => !$("check-run").hidden);""")
        go.set()
        page.run("""await until(() => !$("check-results").hidden && lines().length);""")
    else:                           # and where it is over before the page of the checks is seen
        go.set()
        page.run("""await until(() => $("status").textContent.startsWith("The check is done: "));""")


def test_a_page_that_is_loaded_again_says_what_became_of_the_files(begin, studio, rec, monkeypatch,
                                                                   tmp_path):
    """They were being saved."""
    studio.call("open_files", [[str(rec / "3_good.wav")]])
    studio.call("survey.choose", ["folder", [str(rec)]])
    studio.call("survey.run", [checkset.standard()])
    assert studio.jobs.wait(20)
    began, go = threading.Event(), threading.Event()

    def full(*a, **k):
        began.set()
        assert go.wait(20)
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(Report, "save", full)
    studio.call("survey.save", [str(tmp_path), ["csv"]])
    assert began.wait(20)
    page = begin()
    page.run("""await until(() => answered.includes("survey.describe"));""")
    page.catch_up(studio)
    page.run("""$("page-check").dispatch("click");
                await until(() => $("found-busy").textContent.includes("Saving the results"));""")
    go.set()
    page.run("""await until(() => $("found-saved").textContent
                                  === "It could not be saved in that folder.");""")


def test_where_the_run_was_begun_from_is_free_for_the_next(page, studio, rec, monkeypatch):
    """Another folder can be chosen while it is on, and it can still be stopped from there."""
    drop(page, studio, rec)
    began, go = slow(monkeypatch, "run_checks")
    page.run("""click("Start checking");""")
    assert began.wait(20)
    shown = """return ["check-start", "check-run", "check-results"].map((id) => $(id).hidden);"""
    assert page.run(shown) == [True, False, True]
    write(rec.parent / "next" / "a.wav", noise(1))
    studio.events.publish("dropped", paths=[str(rec.parent / "next")], unplaced=[],
                          folders=[str(rec.parent / "next")])
    page.run("""await until(() => $("check-start").textContent.includes("1 recording"));""")
    assert page.run(shown) == [False, True, True]
    assert not page.run("""return Boolean(labelled("Start checking"));""")
    page.run("""click("Stop", $("check-go")); await until(() => answered.includes("survey.stop"));""")
    go.set()
    page.run("""await until(() => !$("check-results").hidden);""")
    assert "stopped before the end" in page.run("""return $("found-run").textContent;""")


def test_the_page_begins_as_it_was_set_the_last_time(begin, studio, rec, called):
    page = begin()
    page.run("""await until(() => labelled("Start checking"));""")
    drop(page, studio, rec)
    said = "Ticked and set as they were last time."
    assert said not in page.run("""return $("check-start").textContent;""")
    page.run("""const box = boxOf("Level and quality");
                box.checked = false;
                box.dispatch("change");""")
    page.run("""click("Start checking");
                await until(() => !$("check-results").hidden && lines().length);""")
    studio.panel("survey")._report = None                   # as when the window opens anew
    page = begin()
    page.run("""await until(() => answered.includes("survey.missing"));""")
    title = """return named($("check-start"), "start-h")[0].children[0].textContent;"""
    standard = checkset.standard()["checks"]
    assert page.run(title) == f"Checks: {len(standard) - 1} chosen"
    assert said in page.run("""return $("check-start").textContent;""")
    page.run("""click("Back to the defaults");""")
    assert page.run(title) == f"Checks: {len(standard)} chosen"
    assert said not in page.run("""return $("check-start").textContent;""")
    # what is kept changes with the next run, and not before
    assert "level" not in studio.prefs.get("checks")["checks"]


NOT_SAVED = "Stopped, so the files that were ticked were not saved."


@pytest.mark.parametrize("stopped", [False, True])
def test_what_was_ticked_is_saved_when_the_run_is_over(page, studio, rec, monkeypatch, stopped):
    """Not after Stop: half a list would look like all of it."""
    out = rec.parent / "out"
    out.mkdir()
    if stopped:
        run = survey_page.run_checks
        monkeypatch.setattr(survey_page, "run_checks",
                            lambda *a, **k: run(*a, **{**k, "stop": lambda: True}))
    drop(page, studio, rec)
    waits = page.run("""
        unfold("outputs");
        const box = labelled("Figures of every file, and of each folder (CSV)").children[0];
        box.checked = true;
        box.dispatch("change");
        const waits = [labelled("Start checking").disabled, $("check-start").textContent];
        click("Browse…");
        await answer(out);
        click("Start checking");
        await until(() => !$("check-results").hidden);
        return waits;""", out=str(out))
    assert waits[0] and "Choose the folder to save in first." in waits[1]
    if stopped:
        page.run("""await until(() => answered.includes("survey.rows"));""")
        page.catch_up(studio)
        assert not list(out.iterdir())
        assert page.run("""return $("found-saved").textContent;""") == NOT_SAVED
        # until they are saved by hand
        assert page.run("""$("found-save").dispatch("click");
                           await until(() => document.body.children.length === 1);
                           document.body.children[0].children[0].dispatch("submit");
                           await until(() => $("found-saved").textContent !== said);
                           return $("found-saved").textContent;""",
                        said=NOT_SAVED).startswith(f"Saved in {out}")
        return
    assert f"Saved in {out}" in page.run(SAVED) and saves(out) == 1


def test_a_verdict_that_changes_during_the_run_goes_for_its_results(page, studio, rec,
                                                                    monkeypatch):
    """On the page, and in the files that are saved when it is over."""
    out = rec.parent / "out"
    out.mkdir()
    drop(page, studio, rec)
    began, go = slow(monkeypatch, "run_checks")
    page.run("""
        unfold("outputs");
        const box = labelled("Figures of every file, and of each folder (CSV)").children[0];
        box.checked = true;
        box.dispatch("change");
        click("Browse…");
        await answer(out);
        unfold("dropouts");
        click("Start checking");""", out=str(out))
    assert began.wait(20)
    page.run(COUNTS_AS, label=KINDS["dropouts.gap"].label)
    go.set()
    page.run("""await until(() => $("found-saved").textContent);""")
    assert "2_holes.wav" in "".join(page.run(SHOWN)[:2])
    with open(out / "survey.csv", encoding="utf-8-sig", newline="") as f:
        said = {Path(row["path"]).name: row["verdict"] for row in csv.DictReader(f)}
    assert said["2_holes.wav"] == "unusable"


def test_files_that_are_saved_are_not_said_to_be_listed(page, studio, rec, monkeypatch,
                                                        tmp_path):
    """Only for a SHA256 list are they read again, and it can be said how far that is."""
    check(page, studio, rec)
    began, go, save = threading.Event(), threading.Event(), Report.save

    def slow_save(*a, **k):
        began.set()
        assert go.wait(20)
        return save(*a, **k)
    monkeypatch.setattr(Report, "save", slow_save)
    page.run("""type("S", { ctrlKey: true, shiftKey: true });
                const box = await until(() => document.body.children[0]);
                labelled("Browse…", box).dispatch("click");
                const ask = await until(() => document.body.children[1]);
                [...ask.within()].find((e) => e.tagName === "INPUT").value = folder;
                ask.children[0].dispatch("submit");
                await until(() => document.body.children.length === 1);
                box.children[0].dispatch("submit");
                await until(() => !document.body.children.length);
                $("found-again").dispatch("click");""", folder=str(tmp_path))
    assert began.wait(20)
    assert page.run("""return named($("check-go"), "check-line")[0].textContent;""") == (
        "Saving the results …")
    go.set()


def test_the_names_of_folders_are_not_translated(page, studio, tmp_path):
    """A part of one can be a sentence of the page: "{} recordings"."""
    here, out = tmp_path / "my recordings", tmp_path / "2 checks"
    write(here / "speech 01.wav", noise(1))
    (here / "notes.m4a").write_bytes(b"")
    out.mkdir()
    page.run(CHINESE + """
        // it opens again, in the language that was chosen
        const again = await until(() => document.body.children.find((e) => e !== box));
        type("Escape");
        await until(() => !document.body.children.includes(again)
                          && $("check-start").textContent.includes("還沒選錄音"));""")
    studio.events.publish("dropped", paths=[str(here)], folders=[str(here)], unplaced=[])
    page.run("""await until(() => $("check-start").textContent.includes("1 支錄音"));
                unfold("outputs");
                const box = labelled("每個檔和每個資料夾的數值（CSV）").children[0];
                box.checked = true;
                box.dispatch("change");
                click("瀏覽…");
                await answer(out);
                await until(() => labelled("開始檢查")?.disabled === false);""", out=str(out))
    to = zh_TW.MESSAGES["In {}, once all of it is checked"].format(out)
    assert to in page.run("""return $("check-start").textContent;""")
    page.run("""click("開始檢查"); await until(() => $("found-saved").textContent);""")
    title, run, saved = page.run("""return ["found-title", "found-run", "found-saved"].map(
                                      (id) => $(id).textContent);""")
    assert title == "1 個沒檢查1 支通過" and run.startswith(f"{here}檢查了 1 支")
    assert f"{out}：survey.csv" in saved


#: the check called *title* is ticked
TICK = """const box = boxOf(title);
          box.checked = true;
          box.dispatch("change");"""


def test_a_start_right_after_the_list_is_there_runs_all_that_is_ticked(page, studio, rec,
                                                                       monkeypatch):
    """The page has yet to hear that there are two files now, which one check needs."""
    page.run(TICK, title="Do neighbouring files join")
    asked, go, missing = threading.Event(), threading.Event(), recordings.Join.missing

    def slow(self, files):
        if files > 1:
            asked.set()
            assert go.wait(20)
        return missing(self, files)
    monkeypatch.setattr(recordings.Join, "missing", slow)
    studio.events.publish("dropped", paths=[str(rec)], unplaced=[], folders=[str(rec)])
    assert asked.wait(20)
    said = page.run("""await until(() => labelled("Start checking")?.disabled === false);
                       click("Start checking");
                       await until(() => !$("check-run").hidden);
                       return $("check-run").textContent;""")
    assert "5 checks: " in said and "Do neighbouring files join" in said
    go.set()
    page.run("""await until(() => !$("check-results").hidden && lines().length);""")
    assert "5 checks" in page.run("""return $("found-run").textContent;""")
    assert any("Nothing was compared: no two files" in line for line in page.run(SHOWN))


def test_what_was_ticked_and_did_not_run_is_in_the_results(page, studio, rec, tmp_path):
    """With one file there is nothing to join. It is no fault of the file, which has passed."""
    page.run(TICK, title="Do neighbouring files join")
    write(tmp_path / "one" / "a.wav", noise(20, 1, 3))
    check(page, studio, tmp_path / "one")
    assert page.run(SHOWN)[0].startswith(
        "Cannot tellNot run: Do neighbouring files joinNeeds at least two files.")
    assert page.run("""return $("found-title").textContent;""") == "1 passed"
    run = """return $("found-run").textContent;"""
    assert "1 file checked; 4 checks; 1 check not run;" in page.run(run)
    # nor is there a way to start with that alone
    assert page.run("""
        $("found-again").dispatch("click");
        for (const [code, title] of titles) {
          const box = boxOf(title);
          box.checked = false;
          box.dispatch("change");
        }
        const button = labelled("Start checking");
        return [boxOf("Do neighbouring files join").checked, button.disabled,
                $("check-go").textContent.includes("Needs at least two files.")];""", titles=[
            (c.code, c.title) for c in recordings.CHECKS if c.on]) == [True, True, True]
    # without the tick it is not missed any more
    page.run("""const joins = boxOf("Do neighbouring files join");
                const enabled = !joins.disabled;
                joins.checked = false;
                joins.dispatch("change");
                await until(() => joins.disabled && enabled);""" + TICK
             + """click("Start checking");
                  await until(() => !$("check-results").hidden);""", title="Steady tones and hum")
    page.catch_up(studio)
    assert "1 file checked; 1 check; took" in page.run(run)


def test_the_figures_of_files_that_were_not_checked(page, studio, rec, tmp_path):
    """There are none, and the page says of which files, and why: also where all of it does
    not fit on the line."""
    page.run("""for (const box of $("check-start").within()) {
                  if (box.type === "checkbox" && box.checked) { box.checked = false; box.dispatch("change"); }
                }""" + TICK, title="Do neighbouring files join")
    for name in "ab":                   # neither has another one beside it
        write(tmp_path / "two" / name / "1.wav", noise(2))
    drop(page, studio, tmp_path / "two")
    page.run("""click("Start checking");
                await until(() => !$("check-results").hidden && lines().length);
                $("found-table").dispatch("click");
                await until(() => figures().length);""")
    why = recordings.Join.kinds["single"].says
    assert page.run("""return figures().map((line) => line.textContent);""") == [
        f"a/1.wav{why}", f"b/1.wav{why}"]
    assert page.run("""return figures()[0].children[1].title;""") == why
    # the line above all of them has the name of the check
    assert page.run("""$("found-list").scrollTop = 0; $("found-lines").dispatch("click");
                       return lines()[0].textContent;""").startswith(
        "Cannot tellDo neighbouring files join" + recordings.Join.kinds["alone"].says)


def test_a_check_that_could_not_run_this_time_is_ticked_the_next(begin, studio, rec, called,
                                                                 tmp_path):
    """One file has no neighbours to join. That is not what was ticked, for the next start of
    the window or in a set that is saved."""
    def start():
        page = begin()
        page.run("""await until(() => answered.includes("survey.missing"));""")
        return page
    page = start()
    drop(page, studio, rec)
    page.run("""const box = boxOf("Do neighbouring files join");
                box.checked = true;
                box.dispatch("change");""")
    write(rec.parent / "one" / "a.wav", noise(2))
    drop(page, studio, rec.parent / "one")
    page.run("""await until(() => $("check-start").textContent.includes("Checks: 4 chosen"));
                click("Save the set…");
                await answer(path);
                await until(() => $("check-start").textContent.includes("Saved as mine.json."));
                click("Start checking");
                await until(() => !$("check-results").hidden);""", path=str(tmp_path / "mine"))
    ((ran, lacking, _),) = called("survey.run")
    assert "join" in ran["checks"] and lacking == ["join"]
    assert "join" in json.loads((tmp_path / "mine.json").read_text("utf-8"))["checks"]
    studio.panel("survey")._report = studio.panel("survey")._source = None
    page = start()
    assert "Checks: 5 chosen" in page.run("""return $("check-start").textContent;""")
    assert page.run("""return boxOf("Do neighbouring files join").checked;""")


def test_a_check_that_works_another_way_now_is_said_to(begin, studio, monkeypatch):
    """Also when what was ticked the last time is what is ticked at first."""
    last = checkset.standard()
    monkeypatch.setattr(recordings.Level, "version", recordings.Level.version + 1)
    note = "Level and quality works another way now than when this set was saved"
    shown = """await until(() => labelled("Start checking"));
               return $("check-start").textContent;"""
    studio.prefs.set("checks", last)
    assert note in begin().run(shown)
    del last["checks"]["tones"]
    studio.prefs.set("checks", last)
    page = begin()
    assert note in page.run(shown)
    page.run("""click("Back to the defaults");""")
    assert note not in page.run(shown)


def test_a_set_of_checks_is_saved_and_opened(page, studio, rec, called, tmp_path):
    """Opening one ticks and sets everything by it, judges what is there, and starts nothing."""
    check(page, studio, rec)
    there = tmp_path / "mine.json"
    there.write_text("mine")
    said = page.run("""
        $("found-again").dispatch("click");
        click("Save the set…");
        await answer(path);
        await until(() => document.body.children.length);
        const question = document.body.textContent;
        await agree();
        await until(() => $("check-start").textContent.includes("Saved as mine.json."));
        return question;""", path=str(tmp_path / "mine"))
    assert said.startswith("Replace mine.json?")
    saved = json.loads(there.read_text("utf-8"))
    assert list(saved["checks"]) == ["level", "dropouts", "tones", "repeats"]
    assert "source" not in saved

    # one is not here at all, and one has no list to go by
    saved.update(checks={"dropouts": {}, "changed": {}, "knocks": {}},
                 verdicts={"dropouts.gap": "unusable"})
    there.write_text(json.dumps(saved))
    words = page.run("""
        click("Open a set…");
        await answer(path);
        await until(() => $("check-start").textContent.includes("Checks: 1 chosen"));
        return $("check-start").textContent;""", path=str(there))
    assert "mine.json is open." in words and "There is no check called knocks here" in words
    page.run("""await until(() => answered.includes("survey.judge"));""")
    assert called("survey.judge") == [[{"dropouts.gap": "unusable"}]]
    assert len(called("survey.run")) == 1


def test_the_name_of_a_set_is_not_translated(page, studio, tmp_path):
    """"speech 01" would be number 1 of what `Find speech` finds."""
    page.run("""click("Save the set…");
                await answer(path);
                await until(() => $("check-start").textContent.includes("Saved as speech 01.json."));
                """ + CHINESE + """
                await until(() => $("check-start").textContent.includes("已存成 speech 01.json。"));
                // it opens again, in the language that was chosen
                const again = await until(() => document.body.children.find((e) => e !== box));
                again.children[0].dispatch("submit");
                await until(() => !document.body.children.length);
                click("載入組合…");
                await answer(path);
                await until(() => $("check-start").textContent.includes("已載入 speech 01.json。"));
                """, path=str(tmp_path / "speech 01.json"))


def test_what_a_finding_counts_as_goes_for_the_results_at_once(page, studio, rec, called):
    check(page, studio, rec)
    assert "2_holes.wav" not in page.run(SHOWN)[0]
    page.run("""
        $("found-again").dispatch("click");
        unfold("dropouts");
        """ + COUNTS_AS + """
        await until(() => answered.filter((a) => a === "survey.rows").length > 1);
        click("Back to the results");""", label=KINDS["dropouts.gap"].label)
    assert called("survey.judge")[-1] == [{"dropouts.gap": "unusable"}]
    page.run("""await until(() => lines().slice(0, 2).some((l) => l.textContent.includes("2_h")));""")
    assert len(called("survey.run")) == 1


# --------------------------------------------------------------------- the results

def test_what_was_not_looked_at_is_not_to_be_missed(page, studio, rec, monkeypatch):
    """It has a number of its own at the top. When it is something that was chosen, a folder
    that is gone by now, the lines are open as well."""
    check(page, studio, rec)
    assert page.run("""return $("found-title").children.map((e) => e.textContent);""") == [
        "1 not usable", "3 worth a look", "1 not checked", "1 passed"]
    closed = page.run(SHOWN)
    assert closed[4:] == ["1 not checked ▸", "1 passed ▸"]
    page.run("""lines()[4].dispatch("click"); await until(() => lines().length === 7);""")
    assert page.run(SHOWN)[4:6] == [
        "1 not checked ▾each with its reason",
        "Not checkednotes.m4a.m4a files are not looked at.Can't play"]
    stick = rec.parent / "stick"
    write(stick / "6_away.wav", noise(1))
    page.run("""$("found-again").dispatch("click");""")
    drop(page, studio, rec, stick)
    shutil.rmtree(stick)
    rows, go = Report.rows, threading.Event()
    monkeypatch.setattr(Report, "rows", lambda *a: go.wait(20) and rows(*a))
    page.run("""click("Start checking"); await until(() => !$("check-results").hidden);""")
    assert page.run(SHOWN) == []                # nor those of the run before, until these are here
    go.set()
    page.run("""await until(() => lines().some((line) => line.textContent.startsWith("Not ch")));""")
    assert any(line.startswith("Not checked") and "Not found: moved or renamed" in line
               and line.endswith("Can't play") for line in page.run(SHOWN))


def test_a_stop_says_which_check_was_not_done(page, studio, rec, monkeypatch):
    """At the top, and in the line of a file that nothing worse was found in. In the others it
    is no place more, and what the other checks have noted still is."""
    run = survey_page.run_checks

    def cut(files, checks, progress, **more):
        late = []

        def tell(stage, *at):
            late.append(stage)
            progress(stage, *at)
        return run(files, checks, **{**more, "progress": tell, "stop": lambda: any(late)})
    monkeypatch.setattr(survey_page, "run_checks", cut)
    check(page, studio, rec)
    assert page.run("""return $("found-run").textContent;""").endswith(
        "stopped before the end, not finished: Repeated passages")
    shown = page.run(SHOWN)
    (good,) = [line for line in shown if line.startswith("Cannot tell")]
    assert good.startswith("Cannot tell3_good.wav1 more place ▾Something found, but stopped "
                           "before this was done: Repeated passages.")
    assert [line for line in shown if "1_hot.wav1 more place ▾" in line]
    assert [line for line in shown if "2_holes.wav2 more places ▾" in line]


def test_a_line_says_which_channel_it_is_about(page, studio, rec):
    """Of a file with more than one, and where it is not about the whole of it."""
    broken = noise(2, 1, 7) / 32768
    broken[SR, 0] = np.nan
    sf.write(str(rec / "0_nan.wav"), broken, SR, subtype="FLOAT")   # in the only one it has
    sf.write(str(rec / "0_nans.wav"), broken.repeat(2, axis=1), SR, subtype="FLOAT")    # in both
    check(page, studio, rec)
    # the other places are open too: one in the file with two channels is about all of it
    said = page.run("""
        for (const name of ["1_hot", "2_holes"]) {
          const n = lines().length;
          named(lines().find((line) => line.textContent.includes(name)), "found-more")[0]
            .dispatch("click");
          await until(() => lines().length > n);
        }
        return lines().map((line) => named(line, "found-text")[0]?.textContent ?? "");""")
    (hot,) = [text for text in said if "flattened" in text]
    assert hot.startswith("Left channel · Samples flattened at full scale: ")
    assert len([text for text in said if "loud and the quiet" in text]) > 1
    assert sorted(text[-3:] for text in said if "not numbers" in text) == [" 1.", " 2."]
    assert [text for text in said if "channel" in text.lower()] == [hot]


def test_the_table_says_which_columns_are_of_the_average(page, studio, rec):
    """Only when one of the files in it has more than one channel."""
    said = """$("found-table").dispatch("click");
              await until(() => figures().length);
              return $("found-view").textContent.includes("these are of the average of the channels: "
                + "Peak, Full scale, Grid bits, Band limit, Lines, Comb. "
                + "Clipped and Flat tops count every channel.");"""
    check(page, studio, rec)
    assert page.run(said)
    write(rec.parent / "one" / "a.wav", noise(2))
    page.run("""$("found-again").dispatch("click");""")
    check(page, studio, rec.parent / "one")
    assert not page.run(said)
    each = """return Boolean(labelled("Each channel on a line of its own", $("found-view")));"""
    assert not page.run(each)
    # and with these two, which are of the average, there is no Clipped to speak of
    for i in (1, 2):
        write(rec.parent / "two" / f"take_{i}.wav", noise(2, 2, i))
    page.run("""$("found-again").dispatch("click");""")
    drop(page, studio, rec.parent / "two")
    page.run("""for (const name of ["Do neighbouring files join", "Possible speech"]) {
                  boxOf(name).checked = true;
                  boxOf(name).dispatch("change");
                }
                for (const name of ["Level and quality", "Dropouts and silent channels",
                                    "Steady tones and hum", "Repeated passages"]) {
                  boxOf(name).checked = false;
                  boxOf(name).dispatch("change");
                }
                await until(() => $("check-start").textContent.includes("Checks: 2 chosen"));""")
    check(page, studio, rec.parent / "two")
    words = page.run("""$("found-table").dispatch("click");
                        await until(() => figures().length);
                        return $("found-view").textContent;""")
    assert "measured on the average of the channels: Voice, Join." in words and "Clipped" not in words
    assert not page.run(each)           # neither of them looks at one channel


def test_the_table_has_each_channel_under_its_file(page, studio, rec):
    """When that is ticked. It is the files that are sorted, picked and gone through."""
    check(page, studio, rec)
    page.run("""$("found-table").dispatch("click"); await until(() => figures().length);""")
    tick = """const each = labelled("Each channel on a line of its own", $("found-view"));
              each.input.checked = on;
              each.input.dispatch("change");
              await until(() => figures().length === n);"""
    assert page.run("""return [figures().length, labelled("Each channel on a line of its own",
                                   $("found-view")).input.checked];""") == [5, False]
    page.run(tick, on=True, n=7)
    names, picked = page.run(FIRST)
    assert names == ["1_hot.wav", "Left channel", "Right channel", "2_holes.wav", "3_good.wav",
                     "4_words.wav", "5_copy.wav"] and not picked
    # it is the file that has a result
    assert page.run("""return figures().map((line) => named(line, "mark").length);""") == [
        1, 0, 0, 1, 1, 1, 1]
    heads = page.run(SORT, name="Peak")
    names, _ = page.run(FIRST)
    at = names.index("1_hot.wav")
    assert names[at:at + 3] == ["1_hot.wav", "Left channel", "Right channel"]
    both, left, right = (dict(zip(heads, cells)) for cells in page.run("""
        return figures().slice(at, at + 3).map((line) => line.children.map((e) => e.textContent));
        """, at=at))
    assert left["Clipped"] == both["Clipped"] != "0" == right["Clipped"]
    assert left["Peak ▼"] == "0.0" and float(right["Peak ▼"]) < -10
    assert [k for k, v in right.items() if v] == ["File", "Peak ▼", "Clipped", "Flat tops"]
    assert (both["Flat tops"], left["Flat tops"], right["Flat tops"]) == ("0", "—", "0")
    # a click on a channel is one on its file, and the arrows go from file to file
    page.run("""figures()[at].dispatch("click");
                await until(() => $("excerpt-name").textContent === "1_hot.wav");""", at=at + 2)
    assert page.run(FIRST)[1] == ["1_hot.wav", "Left channel", "Right channel"]
    assert page.run("""type("ArrowDown"); type("ArrowUp"); type("ArrowDown");
                       return figures().filter((line) => line.names.has("picked"))
                         .map((line) => line.children[0].textContent);""") == [names[at + 3]]
    assert page.run("""return $("found-files").textContent;""") == (
        "Put the 5 listed in the Files list")
    # it stays ticked while no file has two, and in the next run
    assert page.run("""
        const box = () => [...$("found-view").within()].find((e) => e.tagName === "SELECT");
        box().value = "dropouts";
        box().dispatch("change");
        await until(() => figures().length === 1);
        const gone = !labelled("Each channel on a line of its own", $("found-view"));
        box().value = "all";
        box().dispatch("change");
        await until(() => figures().length === 7);
        return gone;""")
    page.run("""$("found-again").dispatch("click");""")
    check(page, studio, rec)
    page.run("""$("found-table").dispatch("click"); await until(() => figures().length === 7);""")
    page.run(tick, on=False, n=5)


def test_the_channels_of_a_file_are_in_view_with_it(page, studio, rec, monkeypatch):
    """And the table stays where it was when they come and go."""
    rows = Report.rows

    def many(self, which="all", column="", descending=None, channels=False):
        got = rows(self, which, column, descending, channels)
        first, cells = got["rows"][0], got["rows"][0]["cells"][1:]
        got["rows"] = [{**first, "path": f"{i}", "name": f"{i}.wav", "channels": 2 + 10 * (i == 9),
                        "cells": [f"{i}.wav", *cells],
                        **({"each": [["", *cells]] * (2 + 10 * (i == 9))} if channels else {})}
                       for i in range(400)]
        return got
    monkeypatch.setattr(Report, "rows", many)
    check(page, studio, rec)
    page.run("""$("found-table").dispatch("click"); await until(() => figures().length);""")
    # 240 px are the head and seven lines and a half
    where = """const box = () => named($("found-view"), "figure-box")[0];
               const at = () => box().scrollTop / 28;
               const tick = async (on) => {
                 const { input } = labelled("Each channel on a line of its own", $("found-view"));
                 const before = box();
                 input.checked = on;
                 input.dispatch("change");
                 await until(() => box() !== before);
                 await until(() => figures().length);
                 return at();
               };"""
    seen = page.run(where + """
        const seen = [await tick(true)];
        for (let i = 0; i < 11; i += 1) { type("ArrowDown", { repeat: true }); seen.push(at()); }
        type("ArrowUp", { repeat: true });
        return [...seen, at()];""")
    rest = 240 / 28
    # three lines each: 0 and 1 are there from the start, and the 12 channels of 9 have no room
    assert seen == pytest.approx([0, 0, 0, *(3 * i + 4 - rest for i in range(2, 9)), 27,
                                  27 + 13 + 4 - rest, 27])
    # the one that is picked is where it was, and when it is out of view the one at the top is
    assert page.run(where + """
        await tick(false);
        box().scrollTop = 28 * 200;
        box().dispatch("scroll");
        figures().find((line) => line.textContent.startsWith("203.wav")).dispatch("click");
        const seen = [await tick(true), await tick(false)];
        box().scrollTop = 28 * 300 + 9;
        seen.push(await tick(true));
        box().scrollTop += 28;                  // the left channel of 300
        seen.push(await tick(false));
        box().scrollTop = 28 * 202.5;           // right under the head
        seen.push(await tick(true));
        box().scrollTop = 28 * 310;             // the one that is picked is far below 100
        return [...seen, await tick(false)];""") == [
        203 * 3 + 10 - 3, 200, 300 * 3 + 10, 300, 203 * 3 + 10 - 0.5, 100]


def test_a_file_without_samples_has_nothing_to_play(page, studio, tmp_path):
    write(tmp_path / "rec" / "none.wav", noise(0))
    check(page, studio, tmp_path / "rec")
    assert page.run(SHOWN)[0] == "Not usablenone.wavThere are no samples in the file.Can't play"
    page.run("""lines()[0].dispatch("click");""")
    assert page.run("""return [$("excerpt-edit").disabled, $("excerpt-plots").hidden,
                               $("excerpt-text").textContent];""") == [
        True, True, "There are no samples in the file."]


def test_a_number_at_the_top_leads_to_the_files_it_is_of(page, studio, rec):
    check(page, studio, rec)
    go = """$("found-title").children[n].dispatch("click");
            await until(() => $("found-list").scrollTop === 56 * line && lines().length > least);
            return lines().map((e) => named(e, "found-file").map((f) => f.textContent).join());"""
    first = [next(n for n in ("1_hot", "2_holes", "4_words", "5_copy", "") if n in text)
             for text in page.run(SHOWN)]
    page.run(go, n=0, line=first.index("4_words"), least=0)
    page.run(go, n=1, line=min(first.index(n) for n in ("1_hot", "2_holes", "5_copy")), least=0)
    # those that are folded away are unfolded, once, and from the table as well
    page.run("""$("found-table").dispatch("click"); await until(() => figures().length);""")
    assert page.run(go, n=2, line=4, least=6)[5] == "notes.m4a"
    assert page.run("""return $("found-list").hidden;""") is False
    assert page.run(go, n=2, line=4, least=6)[5] == "notes.m4a"
    assert page.run(go, n=3, line=6, least=7)[7] == "3_good.wav"


def test_which_of_the_files_with_something_found_is_picked(page, studio, rec):
    check(page, studio, rec)
    where = """return $("excerpt-where").textContent;"""
    assert not page.run(where)
    page.run("""type("ArrowDown", { repeat: true });""")
    assert page.run(where) == "File 1 of 4"
    page.run("""type("ArrowDown", { repeat: true }); type("ArrowDown", { repeat: true });""")
    assert page.run(where) == "File 3 of 4"
    # one that passed is none of them
    page.run("""lines().at(-1).dispatch("click"); await until(() => lines().length > 6);""")
    page.run(LOOK, text="Passed3_good", name="3_good.wav")
    assert page.run(where) == ""


def test_how_many_files_go_into_the_files_list(page, studio, rec, monkeypatch):
    """The button has the number of those on show, whichever way they are shown."""
    check(page, studio, rec)
    button = """return [$("found-files").textContent, $("found-files").disabled];"""
    assert page.run(button) == ["Put the 4 listed in the Files list", False]
    # what could not be opened there is not one of them
    page.run("""lines().at(-2).dispatch("click"); await until(() => lines().length > 6);""")
    assert ".m4a" in page.run("""return $("found-list").textContent;""")
    assert page.run(button) == ["Put the 4 listed in the Files list", False]
    page.run("""lines().at(-3).dispatch("click"); await until(() => lines().length === 6);""")
    page.run("""lines().at(-1).dispatch("click"); await until(() => lines().length > 6);""")
    assert page.run(button)[0] == "Put the 5 listed in the Files list"
    page.run("""$("found-table").dispatch("click"); await until(() => figures().length);
                const box = [...$("found-view").within()].find((e) => e.tagName === "SELECT");
                box.value = "dropouts";
                box.dispatch("change");
                await until(() => figures().length === 1);""")
    assert page.run(button)[0] == "Put the 1 listed in the Files list"
    # one name in here has a time to put it on the timeline by, and that is none of these
    page.run("""$("found-timeline").dispatch("click");
                await until(() => named($("found-view"), "chart").length);""")
    assert page.run(button) == ["Put the 0 on the chart in the Files list", True]
    pattern = """return [...$("found-view").within()].find(
        (e) => e.textContent === "name pattern").hidden ?? false;"""
    assert page.run(pattern) is False
    said = """return named($("found-view"), "readout-line").map(
        (e) => ["warn", "ok"].filter((name) => e.names.has(name)));"""
    assert page.run(said) == [["warn"]]
    page.run("""const box = [...$("found-view").within()].find((e) => e.value === "name"
                  && e.tagName === "SELECT");
                box.value = "modified";
                box.dispatch("change");
                await until(() => $("found-files").textContent.includes("the 4 on the chart"));""")
    assert page.run(said) == [["ok"]] and page.run(pattern)     # no name is read any more
    page.run("""$("found-lines").dispatch("click");""")
    assert page.run(button) == ["Put the 5 listed in the Files list", False]


def test_a_line_shows_where_in_the_file_it_is(page, studio, rec):
    check(page, studio, rec)
    ticks = page.run("""return Object.fromEntries(lines().slice(0, 4).map((line) => {
        const [strip] = named(line, "found-strip");
        return [named(line, "found-file")[0].textContent,
                [strip.names.has("none"), strip.children[0]?.style.left ?? ""]];
      }));""")
    assert ticks["4_words.wav"] == [True, ""] and ticks["2_holes.wav"] == [False, "25%"]
    left = float(ticks["1_hot.wav"][1].rstrip("%"))
    assert left == pytest.approx(100 * 40 / 70, abs=0.1)


def test_the_table_marks_what_is_unlike_the_other_files(page, studio, tmp_path):
    """The line above it has the median, and a click on the cell says how far off the file is."""
    page.run(TICK, title="Unlike the other files")
    for i in range(11):
        write(tmp_path / "day" / f"{i:02}.wav", noise(1, 1, i) * (4 if i == 6 else 1))
    check(page, studio, tmp_path / "day")
    top = page.run(SHOWN)[:2]
    assert [line.startswith("NoteUnlike the other files") for line in top] == [True, True]
    words, marked = page.run("""
        $("found-table").dispatch("click");
        await until(() => figures().length);
        return [$("found-view").textContent, figures().map((line) => line.children
          .filter((cell) => String(cell.className).includes("unlike")).map((cell) => cell.textContent))];
        """)
    assert "Loudness: the median of 11 files is" in words and "Unlike the others: 1." in words
    assert "Spectrum: 11 files compared. Unlike the others: 0." in words
    assert [len(cells) for cells in marked] == [int(i == 6) for i in range(11)]
    told = page.run("""
        figures()[6].children.find((cell) => String(cell.className).includes("unlike"))
          .dispatch("click");
        await until(() => $("excerpt-name").textContent === "06.wav"
                          && $("excerpt-text").textContent);
        return $("excerpt-text").textContent;""")
    assert "dB louder than the median of the files, at" in told
    assert page.run(FIRST)[1] == ["06.wav"]


def test_with_too_few_files_the_table_says_why_nothing_was_compared(page, studio, rec):
    page.run(TICK, title="Unlike the other files")
    check(page, studio, rec)
    assert "takes at least 10 files whose sound can be read, and there are 4 here." in page.run("""
        $("found-table").dispatch("click");
        await until(() => figures().length);
        return $("found-view").textContent;""")


def test_a_finding_about_no_file_does_not_look_as_if_it_played(page, studio, rec, called,
                                                               tmp_path):
    sums = tmp_path / "all.sha256"
    sums.write_text(f"{'0' * 64}  0_lost.wav\n")
    made = tmp_path / "set.json"
    checkset.save(str(made), {"checks": {"changed": {"settings": {"sums": str(sums)}}}}, (), True)
    os.replace(rec / "1_hot.wav", tmp_path / "gone.wav")
    drop(page, studio, rec)
    page.run("""click("Open a set…"); await answer(path);
                await until(() => $("check-start").textContent.includes("Checks: 1 chosen"));
                click("Start checking");
                await until(() => !$("check-results").hidden && lines().length);""", path=str(made))
    first = page.run("""
        const line = lines()[0];
        line.dispatch("click");
        type("ArrowDown");
        await until(() => $("excerpt-name").textContent);
        return [line.textContent, String(line.className), Boolean(line.listeners.click),
                named(line, "found-play").length, named(line, "found-mute")[0].title,
                $("excerpt-name").textContent];""")
    text, name, clickable, plays, why, looked = first
    assert "0_lost.wav" in text and "Not about any one file" in text and text.endswith("Can't play")
    assert "about" in name and not clickable and not plays
    assert why == "There is nothing to play here."
    # the arrow goes past it to the first line that is a file's
    assert looked == "4_words.wav"


def test_only_the_lines_in_view_are_on_the_page(page, studio, rec, monkeypatch):
    rows = Report.rows

    def thousands(self, which="all", *a):
        got = rows(self, which, *a)
        if which == "pass":
            got["rows"] = [{**got["rows"][0], "name": f"{i}.wav", "path": f"{i}"}
                           for i in range(5000)]
        return got
    monkeypatch.setattr(Report, "rows", thousands)
    check(page, studio, rec)
    shown = page.run("""
        const list = $("found-list");
        lines().at(-1).dispatch("click");
        await until(() => lines().length > 12);
        list.scrollTop = 56 * 2000;
        list.dispatch("scroll");
        const { children } = list;
        const px = (e) => parseFloat(e.style.height) / 56;
        return [px(children[0]), lines().length, px(children.at(-1)), lines()[0].textContent];""")
    above, there, below, first = shown
    # four that something was found in and the two folds are above them
    assert above == 1992 and there < 30 and above + there + below == 5006
    assert "1986.wav" in first


def test_the_other_places_in_a_file(page, studio, rec, called, monkeypatch):
    """A file has one line. The rest of what was found in it opens under that."""
    more = """named(lines().find((line) => line.textContent.includes("2_holes")), "found-more")[0]
        .dispatch("click");"""
    check(page, studio, rec)
    page.run(more + """
        await until(() => lines().some((line) => line.className.includes("place")));""")
    shown = page.run(SHOWN)
    at = next(i for i, line in enumerate(shown) if "2_holes" in line)
    assert "2 more places ▴" in shown[at]
    assert shown[at].endswith("0:05") and shown[at + 1].endswith("0:12")
    page.run(LOOK.replace("textContent.includes(text)", 'className.includes("place")'),
             name="2_holes.wav")
    ((path, finding, _),) = called("survey.look")
    assert studio.panel("survey")._report.finding(path, finding).start == 12
    page.run(more)
    assert len(page.run(SHOWN)) == len(shown) - 2

    # of a great many only the first ones are kept
    findings = Report.findings
    monkeypatch.setattr(Report, "findings", lambda self, path: {
        **findings(self, path), "findings": findings(self, path)["findings"][:1]})
    page.run(more + """
        await until(() => lines().some((line) => line.className.includes("rest")));""")
    assert "2 more in this file, which are only counted" in page.run(SHOWN)


def test_a_click_plays_the_place_a_second_before_it(page, studio, rec, called):
    check(page, studio, rec)
    page.run(LOOK, text="1_hot", name="1_hot.wav")
    got = page.run("""
        await until(() => !sounds[0].paused);
        await until(() => plots["excerpt-wave"].chunk && plots["excerpt-spec"].image);
        const wave = plots["excerpt-wave"];
        return { src: sounds[0].src, at: sounds[0].currentTime, clock: $("check-time").textContent,
                 of: $("check-total").textContent, span: $("check-span").textContent,
                 origin: wave.origin, mark: wave.selection, playing: named($("found-list"), "picked").length,
                 on: $("check-results").classList.contains("playing") };""")
    ((path, finding, n),) = called("survey.look")
    assert re.fullmatch(rf"/data/excerpt\?token=[^&]+&n={n}", got.pop("src"))
    assert got == {"at": 14, "clock": "0:39.0", "of": "/ 1:10", "span": "From 1 s before it",
                   "origin": 25, "mark": [15, 15], "playing": 1, "on": True}
    assert studio.panel("survey")._report.finding(path, finding).channel == 0
    # the line that plays stops, and the space bar has it go on
    page.run("""sounds[0].currentTime = 15.25;
                lines().find((line) => line.textContent.includes("1_hot")).dispatch("click");""")
    assert page.run("""return [sounds[0].paused, $("check-time").textContent];""") == [True,
                                                                                      "0:40.2"]
    assert page.run("""type(" "); await until(() => !sounds[0].paused);
                       return sounds[0].currentTime;""") == 15.25
    assert len(called("survey.look")) == 1
    # the ▶ of the line, which has the place on it, begins there again
    assert page.run("""type(" ");
                       lines().find((line) => line.textContent.includes("1_hot")).dispatch("click");
                       await until(() => !sounds[0].paused);
                       return sounds[0].currentTime;""") == 14
    assert len(called("survey.look")) == 1
    # at its end it is ready to begin again
    assert page.run("""sounds[0].paused = true; sounds[0].dispatch("ended");
                       return [sounds[0].currentTime,
                               $("check-results").classList.contains("playing")];
                    """) == [14, False]
    # a click on the plot, 5 s into it
    assert page.run("""plots["excerpt-wave"].hooks.onSeek(5);
                       return [sounds[0].currentTime, $("check-time").textContent];""") == [
        5, "0:30.0"]
    # one with an end is marked as far as that
    page.run(LOOK, text="2_holes", name="2_holes.wav")
    assert page.run("""return plots["excerpt-spec"].selection;""") == [5, 6]


def test_a_change_plays_from_three_seconds_before_it(page, studio, tmp_path):
    """One has to hear how it was before, and the page says where it begins."""
    page.run(TICK, title="Changes part of the way through")
    write(tmp_path / "day" / "fan.wav", np.concatenate((noise(30, 1, 1) // 4, noise(30, 1, 2))))
    check(page, studio, tmp_path / "day")
    page.run(LOOK, text="From 0:30 on, the background is 12 dB louder.", name="fan.wav")
    assert page.run("""
        await until(() => !sounds[0].paused);
        return [$("check-time").textContent, $("check-span").textContent];""") == [
        "0:27.0", "From 3 s before it"]


def test_only_the_last_click_plays(page, studio, rec, called, monkeypatch):
    """A long MP3 takes its time. What was clicked before the last, or before the page was
    left, does not begin to play once it is read."""
    began, go = slow(monkeypatch)
    check(page, studio, rec)
    page.run("""const line = (text) => lines().find((l) => l.textContent.includes(text));
                line("1_hot").dispatch("click");
                await until(() => $("excerpt-said").textContent === "Reading…");
                line("2_holes").dispatch("click");
                await until(() => !sounds[0].paused);""")
    assert began.wait(20)
    go.set()
    page.run("""await until(() => answered.filter((a) => a === "survey.look").length === 2);""")
    page.catch_up(studio)
    assert page.run("""return [$("excerpt-name").textContent, sounds[0].src.split("&n=")[1],
                               $("excerpt-said").textContent];""") == [
        "2_holes.wav", str(called("survey.look")[1][2]), ""]
    began, go = slow(monkeypatch)
    page.run("""lines().find((l) => l.textContent.includes("5_copy")).dispatch("click");
                await until(() => $("excerpt-said").textContent === "Reading…");""")
    assert began.wait(20)
    page.run("""$("page-edit").dispatch("click");""")
    go.set()
    page.run("""await until(() => answered.filter((a) => a === "survey.look").length === 3);""")
    page.catch_up(studio)
    assert page.run("""return [sounds[0].paused, $("excerpt-name").textContent,
                               $("excerpt-said").textContent];""") == [True, "5_copy.wav", ""]
    # nor does it say that it reads, of what was left before it would have said so
    began, go = slow(monkeypatch)
    page.run("""$("page-check").dispatch("click");
                lines().find((l) => l.textContent.includes("1_hot")).dispatch("click");
                $("page-edit").dispatch("click");
                await new Promise((done) => setTimeout(done, 500));""")
    assert page.run("""return $("excerpt-said").textContent;""") == ""
    go.set()


def test_nothing_plays_but_what_the_line_is_of(page, studio, rec, monkeypatch):
    """The picture of the line before stays until the next one is there. Its sound is over
    with the click."""
    check(page, studio, rec)
    page.run(LOOK, text="1_hot", name="1_hot.wav")
    page.run("""await until(() => !sounds[0].paused);""")
    began, go = slow(monkeypatch)
    before = page.run("""return sounds[0].src;""")
    assert page.run("""lines().find((l) => l.textContent.includes("2_holes")).dispatch("click");
                       type(" ");
                       sounds[0].dispatch("ended");       // it was on its last tenth, say
                       $("check-play").dispatch("click");
                       return [sounds[0].paused, $("excerpt-plots").hidden];""") == [True, False]
    assert began.wait(20)
    # left like this, there is one file on the page when it comes back, and not two
    page.run("""$("page-edit").dispatch("click");""")
    go.set()
    page.run("""await until(() => answered.filter((a) => a === "survey.look").length === 2);""")
    page.catch_up(studio)
    assert page.run("""$("page-check").dispatch("click");
                       const picked = lines().find((l) => l.names.has("picked"));
                       return [picked.textContent.includes("2_holes"), $("excerpt-name").textContent,
                               $("excerpt-plots").hidden, $("check-play").disabled];""") == [
        True, "2_holes.wav", True, True]
    page.run("""lines().find((l) => l.names.has("picked")).dispatch("click");
                await until(() => !sounds[0].paused);""")
    assert page.run("""return sounds[0].src;""") != before


HEARD = """return [lines().map((line) => named(line, "found-heard").map((e) => e.textContent).join()),
                   $("found-heard").textContent];"""


def test_the_lines_that_were_listened_to_have_a_mark(page, studio, rec, monkeypatch):
    check(page, studio, rec)
    names = [next(n for n in ("1_hot", "2_holes", "4_words", "3_good", "5_copy", "") if n in line)
             for line in page.run(SHOWN)]
    assert page.run(HEARD) == [[""] * len(names), ""]
    # the arrows go by, and none of them is heard until the one they rest on
    page.run("""type("ArrowDown", { repeat: true }); type("ArrowDown", { repeat: true });""")
    assert page.run(HEARD)[1] == ""
    page.run("""await until(() => !sounds[0].paused);""")
    marks, count = page.run(HEARD)
    assert marks.count("Heard") == 1 and marks[1] == "Heard" and count == "1 gone through, 3 to go"
    # one that does not open is seen, and it is not said that it was heard
    page.run("""lines().find((line) => line.textContent.includes("4_words")).dispatch("click");""")
    assert page.run(HEARD)[0][names.index("4_words")] == "Seen"
    # the other places in a file are lines of their own, and the file counts once
    page.run("""named(lines().find((line) => line.textContent.includes("2_holes")), "found-more")[0]
                  .dispatch("click");
                await until(() => lines().some((line) => line.className.includes("place")));""")
    of_the_file = """return lines().filter((line) => line.textContent.includes("2_holes")).map(
                       (line) => named(line, "found-heard").length);"""
    before, *places = page.run(of_the_file)
    assert not any(places)
    page.run("""lines().find((line) => line.className.includes("place")).dispatch("click");
                await until(() => $("excerpt-name").textContent === "2_holes.wav"
                                  && !sounds[0].paused);""")
    assert page.run(of_the_file) == [before, 1, *places[1:]]
    marks, count = page.run(HEARD)
    heard = 2 if names[1] == "2_holes" else 3
    assert count == f"{heard} gone through, {4 - heard} to go"
    for name in ("1_hot", "2_holes", "5_copy", "3_good"):
        page.run("""const line = lines().find((line) => line.textContent.includes(text));
                    if (named(line, "found-heard").length || !named(line, "found-verdict").length
                        || line.textContent.startsWith("Passed")) return;
                    line.dispatch("click");
                    await until(() => named(lines().find((l) => l.textContent.includes(text)),
                                            "found-heard").length);""", text=name)
    assert page.run(HEARD)[1] == "All 4 gone through"
    # they stay with other verdicts, and are gone with the next run
    page.run("""$("found-table").dispatch("click"); type("Escape");""")
    assert page.run(HEARD)[1] == "All 4 gone through"
    page.run("""$("found-again").dispatch("click"); click("Start checking");
                await until(() => !$("check-results").hidden && lines().length);""")
    assert page.run(HEARD) == [[""] * len(names), ""]


def test_the_sound_of_the_line_before_is_no_mark_for_this_one(page, studio, rec):
    check(page, studio, rec)
    assert page.run("""const line = (name) => lines().find((l) => l.textContent.includes(name));
                       line("1_hot").dispatch("click");
                       await until(() => !sounds[0].paused);
                       line("2_holes").dispatch("click");
                       sounds[0].dispatch("playing");         // it was on its way already
                       return ["1_hot", "2_holes"].map((n) => named(line(n), "found-heard").length);
                    """) == [1, 0]


def test_nothing_was_heard_with_nothing_to_play_through(page, studio, rec):
    """The browser runs its clock all the same."""
    check(page, studio, rec)
    page.run("""Object.defineProperty(globalThis, "navigator", { configurable: true, value: {
                  userAgent: "Chrome/130.0", mediaDevices: { enumerateDevices: async () => [] } } });
                lines().find((line) => line.textContent.includes("1_hot")).dispatch("click");
                await until(() => !sounds[0].paused);""")
    assert page.run(HEARD)[1] == ""


def test_a_double_click_plays(page, studio, rec):
    """Its second half would stop what the first began."""
    check(page, studio, rec)
    page.run(LOOK, text="1_hot", name="1_hot.wav")
    assert page.run("""await until(() => !sounds[0].paused);
                       const line = lines().find((l) => l.textContent.includes("1_hot"));
                       line.dispatch("click", { detail: 2 });
                       const twice = sounds[0].paused;
                       line.dispatch("click", { detail: 1 });
                       return [twice, sounds[0].paused];""") == [False, True]


def test_a_time_is_rounded_before_it_is_taken_apart():
    assert _node(f"""
globalThis.document = {{ querySelector: () => ({{ content: "" }}), documentElement: {{}} }};
const {{ placeTick }} = await import({_url("excerpt.js")});
console.log(JSON.stringify([placeTick(12.997, 0.01), placeTick(59.996, 0.01),
                            placeTick(12.34, 0.01), placeTick(3725.5, 0.05)]));
""") == ["0:13.00", "1:00.00", "0:12.34", "1:02:05.50"]


def test_another_channel_goes_on_from_the_same_second(page, studio, rec, called):
    check(page, studio, rec)
    page.run(LOOK, text="1_hot", name="1_hot.wav")
    choose = """
        const box = $("excerpt-channel");
        const names = box.children.map((o) => o.textContent);
        const before = sounds[0].src.split("&n=")[1];
        sounds[0].currentTime = 16.5;
        box.value = value;
        box.dispatch("change");
        await until(() => !sounds[0].src.endsWith(before) && sounds[0].paused === paused);
        return [names, sounds[0].currentTime];"""
    names, at = page.run(choose, value="1", paused=False)
    assert names == ["Left channel", "Right channel", "All channels averaged"] and at == 16.5
    page.run("""type(" ");""")
    page.run(choose, value="mean", paused=True)
    assert studio.panel("survey")._kept.excerpt.channel == "mean"
    # a file with one has nothing to choose from
    page.run(LOOK, text="2_holes", name="2_holes.wav")
    assert page.run("""return $("excerpt-channel").hidden;""")


def test_the_other_file_of_two_that_are_the_same(page, studio, rec, called):
    check(page, studio, rec)
    page.run(LOOK, text="5_copy", name="5_copy.wav")
    seen = page.run("""
        const button = $("excerpt-other");
        const said = [button.hidden, button.textContent];
        button.dispatch("click");
        await until(() => $("excerpt-name").textContent === "3_good.wav");
        said.push(button.textContent);
        button.dispatch("click");
        await until(() => $("excerpt-name").textContent === "5_copy.wav" && !sounds[0].paused);
        return said;""")
    assert seen == [False, "Hear the other file", "Back to the first file"]
    # the line is of the first one, whichever is on show
    page.run("""$("excerpt-other").dispatch("click");
                await until(() => $("excerpt-name").textContent === "3_good.wav" && !sounds[0].paused);
                """)
    looks = len(called("survey.look"))
    page.run("""lines().find((l) => l.names.has("picked")).dispatch("click");""")     # a ■ now
    page.catch_up(studio)
    assert page.run("""return [sounds[0].paused, $("excerpt-name").textContent];""") == [
        True, "3_good.wav"] and len(called("survey.look")) == looks
    page.run("""lines().find((l) => l.names.has("picked")).dispatch("click");
                await until(() => $("excerpt-name").textContent === "5_copy.wav" && !sounds[0].paused);
                $("excerpt-other").dispatch("click");
                await until(() => $("excerpt-name").textContent === "3_good.wav" && !sounds[0].paused);
                // and what is opened is what is on show
                $("excerpt-edit").dispatch("click");
                await until(() => $("app").dataset.page === "edit");""")
    assert studio.session.path.name == "3_good.wav"
    # what was found is said of 5_copy.wav, and names this one
    assert page.run("""return $("from-check").hidden;""")


def test_a_file_that_was_changed_since_says_so_and_plays(page, studio, rec):
    check(page, studio, rec)
    write(rec / "2_holes.wav", noise(20, 1, 9))
    page.run(LOOK, text="2_holes", name="2_holes.wav")
    said = page.run("""await until(() => !sounds[0].paused);
                       return ["excerpt-changed", "excerpt-said", "excerpt-plots"].map(
                         (id) => $(id).hidden);""")
    assert said == [False, True, False]
    page.run(LOOK, text="1_hot", name="1_hot.wav")
    assert page.run("""return $("excerpt-changed").hidden;""")


def test_the_place_has_its_time_on_the_waveform(page, studio, rec):
    check(page, studio, rec)
    flags = """return ["excerpt-wave", "excerpt-spec"].map((id) => plots[id].flag ?? null);"""
    page.run(LOOK, text="1_hot", name="1_hot.wav")
    page.run("""await until(() => plots["excerpt-wave"].chunk);""")
    assert page.run(flags) == ["0:40", None]
    # nor is there one where the finding is of the whole file
    page.run("""lines().at(-1).dispatch("click"); await until(() => lines().length > 6);""")
    page.run(LOOK, text="Passed3_good", name="3_good.wav")
    page.run("""await until(() => !$("excerpt-plots").hidden);""")
    assert page.run(flags) == ["", None]


def test_the_spectrogram_is_put_away_and_stays_away(page, studio, rec):
    check(page, studio, rec)
    page.run(LOOK, text="1_hot", name="1_hot.wav")
    lower = """return [$("excerpt-lower").hidden, $("excerpt-spectrogram").textContent];"""
    assert page.run(lower) == [False, "Spectrogram ▴"]
    page.run("""$("excerpt-spectrogram").dispatch("click");""")
    page.run(LOOK, text="2_holes", name="2_holes.wav")
    assert page.run(lower) == [True, "Spectrogram ▾"]
    page.run("""$("excerpt-spectrogram").dispatch("click");""")
    assert page.run(lower) == [False, "Spectrogram ▴"]


def test_a_place_that_cannot_be_heard_says_why(page, studio, rec):
    check(page, studio, rec)
    said = """await until(() => $("excerpt-said").textContent); return [$("excerpt-said").textContent,
              $("excerpt-plots").hidden, $("check-play").disabled, sounds[0].paused];"""
    for refuses, words in (("NotAllowedError", "Press ▶ to play."),
                           ("NotSupportedError", "It would not play. Check the speakers or "
                                                 "headphones and press ▶ again.")):
        page.run(f"sounds[0].refuses = '{refuses}';")
        page.run(LOOK, text="1_hot", name="1_hot.wav")
        assert page.run(said) == [words, False, False, True]
        page.run("""sounds[0].refuses = ""; type(" "); await until(() => !sounds[0].paused);""")
        assert page.run("""return $("excerpt-said").hidden;""")
        page.run(LOOK, text="2_holes", name="2_holes.wav")
    # or it breaks off in the middle
    assert page.run("""await until(() => !sounds[0].paused); sounds[0].dispatch("error");
                       return [$("excerpt-said").textContent, sounds[0].paused];""") == [words, True]
    os.remove(rec / "1_hot.wav")
    page.run(LOOK, text="1_hot", name="1_hot.wav")
    assert page.run(said) == ["The file is not there any more: moved or renamed, perhaps.",
                              True, True, True]
    # and the file that never opened, with the words of the error for whoever asks
    page.run("""lines()[0].dispatch("click");""")
    assert page.run("""return [$("excerpt-name").textContent, $("excerpt-more").hidden,
                               $("excerpt-detail").textContent !== "", $("excerpt-edit").disabled];
                    """) == ["4_words.wav", False, True, True]


@pytest.mark.parametrize("browser, tells", [
    ("Mozilla/5.0 Chrome/130.0 Safari/537.36 Edg/130.0", True),
    ("Mozilla/5.0 QtWebEngine/6.8 Chrome/122.0 Safari/537.36", False),
    ("Mozilla/5.0 Version/18.0 Safari/605.1", False)])
def test_a_computer_with_nothing_to_play_through(page, studio, rec, browser, tells):
    """The browser runs its clock all the same, and the file would be taken for a silent one.
    Two of the engines do not say what there is."""
    check(page, studio, rec)
    page.run("""Object.defineProperty(globalThis, "navigator", { configurable: true, value: {
        userAgent, mediaDevices: { enumerateDevices: async () => [{ kind: "audioinput" }] } } });""",
             userAgent=browser)
    page.run(LOOK, text="1_hot", name="1_hot.wav")
    page.run("""await until(() => !sounds[0].paused);""")
    said = page.run("""return $("excerpt-said").textContent;""")
    assert said.startswith("There is nothing to play through on this computer") is tells
    assert bool(said) is tells


def test_a_held_arrow_reads_only_the_line_it_ends_on(page, studio, rec, called):
    check(page, studio, rec)
    page.run("""type("ArrowDown", { repeat: true }); type("ArrowDown", { repeat: true });
                type("ArrowDown", { repeat: true });""")
    assert page.run("""return named($("found-list"), "picked")[0].textContent;""") == (
        page.run(SHOWN)[2])
    page.run("""await until(() => !sounds[0].paused);""")
    assert [Path(path).name for path, *_ in called("survey.look")] == [
        page.run("""return $("excerpt-name").textContent;""")]
    page.run("""$("excerpt-back").dispatch("click");
                await until(() => answered.filter((a) => a === "survey.look").length === 2);""")


def test_an_arrow_that_was_held_when_the_page_was_left(page, studio, rec, called):
    """The line it came to is the one that plays afterwards, and not the one before it."""
    check(page, studio, rec)
    page.run(LOOK, text="1_hot", name="1_hot.wav")
    page.run("""type("ArrowDown", { repeat: true }); type("ArrowDown", { repeat: true });
                $("page-edit").dispatch("click"); await until(() => $("app").dataset.page === "edit");
                $("page-check").dispatch("click");
                await until(() => $("app").dataset.page === "check");""")
    first, last = [Path(p).name for p, *_ in called("survey.look")], page.run(
        """const line = named($("found-list"), "picked")[0];
           return [named(line, "found-file")[0].textContent, $("excerpt-name").textContent];""")
    assert len(first) == 1 and first[0] != last[1] and last[1] in last[0]
    page.run("""named(named($("found-list"), "picked")[0], "found-play")[0].dispatch("click");
                named($("found-list"), "picked")[0].dispatch("click");
                await until(() => !sounds[0].paused);""")
    assert [Path(p).name for p, *_ in called("survey.look")][-1] == last[1]


def test_the_plots_are_moved_with_the_keys(page, studio, rec):
    """And with nothing on show they are left alone."""
    look = """const { view } = plots["excerpt-wave"]; return [view.t0, view.t1];"""
    check(page, studio, rec)
    empty = page.run(look)
    page.run("""type("ArrowRight"); type("+");""")
    assert page.run(look) == empty
    page.run(LOOK, text="1_hot", name="1_hot.wav")
    whole = page.run(look)
    page.run("""sounds[0].pause(); type("+");""")
    near = page.run(look)
    assert near[1] - near[0] == pytest.approx((whole[1] - whole[0]) / 2)
    page.run("""type("ArrowRight");""")
    assert page.run(look)[0] == pytest.approx(near[0] + 0.15 * (near[1] - near[0]))
    page.run("""plots["excerpt-wave"].hooks.onDoubleClick();""")
    assert page.run(look) == whole


def test_another_language_does_not_stop_the_sound(page, studio, rec):
    check(page, studio, rec)
    page.run(LOOK, text="1_hot", name="1_hot.wav")
    page.run("""await until(() => !sounds[0].paused); sounds[0].currentTime = 20; type("+");""")
    look = """const { selection, view } = plots["excerpt-wave"]; return [selection, view.span];"""
    before = page.run(look)
    page.run(CHINESE + """
                await until(() => $("found-title").textContent.includes("支通過"));""")
    page.catch_up(studio)
    assert page.run(look) == before
    assert page.run("""return [sounds.length, sounds[0].paused, sounds[0].currentTime,
                               $("excerpt-channel").value];""") == [1, False, 20, "0"]
    page.run("""$("found-again").dispatch("click");""")
    assert "檢測：已選 4 項" in page.run("""return $("check-start").textContent;""")


# ------------------------------------------------------------- in place of the list

#: the first column of the table, and what is in it of the line that is picked
FIRST = """return [figures().map((line) => line.children[0].textContent),
                   figures().filter((line) => line.names.has("picked"))
                            .map((line) => line.children[0].textContent)];"""
#: *name* is pressed at the head of the table, which is there again in another order
SORT = """const before = figures()[0];
          named($("found-view"), "figure-head")[0].children
            .find((e) => e.textContent.startsWith(name)).dispatch("click");
          await until(() => figures()[0] !== before);
          return named($("found-view"), "figure-head")[0].children.map((e) => e.textContent);"""


def test_the_table_is_sorted_and_keeps_the_line_that_was_clicked(page, studio, rec, called):
    check(page, studio, rec)
    # a second place in a file, which has one line in the table for all of them
    page.run("""named(lines().find((line) => line.textContent.includes("2_holes")), "found-more")[0]
                  .dispatch("click");
                await until(() => lines().some((line) => line.className.includes("place")));""")
    page.run(LOOK.replace("textContent.includes(text)", 'className.includes("place")'),
             name="2_holes.wav")
    page.run("""$("found-table").dispatch("click"); await until(() => figures().length);""")
    names, picked = page.run(FIRST)
    assert names == ["1_hot.wav", "2_holes.wav", "3_good.wav", "4_words.wav", "5_copy.wav"]
    assert picked == ["2_holes.wav"]
    assert page.run("""return [$("found-list").hidden, $("found-table").classList.contains("active")];
                    """) == [True, True]
    heads = page.run(SORT, name="File")
    assert heads[0] == "File ▲" and "Peak" in heads and "Voice" not in heads
    assert page.run(SORT, name="File")[0] == "File ▼"
    assert page.run(FIRST) == [names[::-1], ["2_holes.wav"]]
    assert "Peak ▼" in page.run(SORT, name="Peak")
    assert [args for args in called("survey.rows") if args[0] == "all"] == [
        ["all", "", None, False], ["all", "File", None, False], ["all", "File", True, False],
        ["all", "Peak", None, False]]
    # the arrows go down the table as it is now
    names, _ = page.run(FIRST)
    after = names[names.index("2_holes.wav") + 1]
    page.run("""type("ArrowDown"); await until(() => $("excerpt-name").textContent === name);""",
             name=after)
    assert page.run(FIRST) == [names, [after]]
    page.run("""figures()[0].dispatch("click");
                await until(() => $("excerpt-name").textContent === name);""", name=names[0])
    assert type_of(page, "Escape")
    assert page.run("""return [$("found-list").hidden, $("found-view").hidden, lines().length > 4];
                    """) == [False, True, True]


def test_the_table_is_narrowed_down_and_goes_into_the_files_list(page, studio, rec):
    check(page, studio, rec)
    kinds = page.run("""
        $("found-table").dispatch("click");
        await until(() => figures().length);
        const box = [...$("found-view").within()].find((e) => e.tagName === "SELECT");
        const kinds = box.children.map((o) => o.textContent);
        box.value = "dropouts";
        box.dispatch("change");
        await until(() => figures().length === 1);
        return kinds;""")
    assert kinds[0] == "All that were checked (5)" and "Not checked (1)" in kinds
    assert "\u2003Clipped (1)" in kinds
    page.run("""$("found-files").dispatch("click");
                await until(() => $("app").dataset.page === "edit");""")
    assert [Path(p).name for p in studio.files] == ["2_holes.wav"]
    # what it was narrowed to may be nothing in the next run, so that one has all of it again
    page.run("""$("page-check").dispatch("click"); $("found-again").dispatch("click");""")
    two = rec.parent / "two"
    write(two / "a.wav", noise(1))
    write(two / "b.wav", noise(1, 1, 9))
    drop(page, studio, two)
    page.run("""click("Start checking"); await until(() => !$("check-results").hidden);
                await until(() => lines().length);""")
    assert page.run("""return $("found-view").hidden;""")
    page.run("""$("found-table").dispatch("click"); await until(() => figures().length === 2);""")


def test_only_the_rows_in_view_are_in_the_table(page, studio, rec, monkeypatch):
    rows = Report.rows

    def thousands(self, which="all", *a):
        got = rows(self, which, *a)
        if which == "all":
            first = got["rows"][0]
            got["rows"] = [{**first, "path": f"{i}", "name": f"{i}.wav",
                            "cells": [f"{i}.wav", *first["cells"][1:]]} for i in range(5000)]
        return got
    monkeypatch.setattr(Report, "rows", thousands)
    check(page, studio, rec)
    there = page.run("""
        $("found-table").dispatch("click");
        await until(() => figures().length);
        const box = named($("found-view"), "figure-box")[0];
        box.scrollTop = 28 * 2000;
        box.dispatch("scroll");
        const px = (e) => parseFloat(e.style.height) / 28;
        return [px(box.children[1]), figures().length, px(box.children.at(-1)),
                figures()[0].children[0].textContent];""")
    above, shown, below, first = there
    assert above == 1992 and shown < 40 and above + shown + below == 5000 and first == "1992.wav"
    # an arrow to a line that is out of view brings it there, and not under the head
    assert page.run("""
        const box = named($("found-view"), "figure-box")[0];
        type("ArrowDown");
        const top = box.scrollTop;
        box.scrollTop = 0;
        for (let i = 0; i < 9; i += 1) type("ArrowDown", { repeat: true });
        return [top, box.scrollTop, box.clientHeight,
                figures().find((line) => line.names.has("picked")).children[0].textContent];
        """) == [0, 68, 240, "9.wav"]


def test_a_click_on_the_timeline_plays_and_opens_nothing(page, studio, rec, called):
    check(page, studio, rec)
    at = page.run("""
        $("found-timeline").dispatch("click");
        await until(() => named($("found-view"), "chart").length);
        const choose = async (from, to) => {
          const box = [...$("found-view").within()].find((e) => e.tagName === "SELECT"
            && e.value === from);
          box.value = to;
          box.dispatch("change");
          await until(() => answered.filter((a) => a === "survey.timeline").length > 1);
        };
        await choose("name", "modified");
        const circles = () => [...$("found-view").within()].filter(
          (e) => e.tagName === "CIRCLE" && e.attributes.fill);
        const dots = await until(() => circles().length && circles());
        const svg = named($("found-view"), "chart")[0].children[1];
        const { width, height } = svg.getBoundingClientRect();
        const over = ({ attributes: { cx, cy } }) => (
          { clientX: (cx / 900) * width, clientY: (cy / 400) * height, button: 0 });
        const mouse = over(dots[0]);
        for (const detail of [1, 2]) {          // a double click, which does not stop it again
          svg.dispatch("pointerdown", mouse);
          svg.dispatch("pointerup", mouse);
          svg.dispatch("click", { ...mouse, detail });
          await until(() => !sounds[0].paused);
        }
        svg.dispatch("pointerdown", { ...mouse, clientX: 0.2 * width });
        svg.dispatch("pointerup", mouse);       // nor is it a click where a drag ends, on a dot
        svg.dispatch("click", { ...over(circles()[0]), detail: 1 });
        if (sounds[0].paused) throw new Error("stopped");
        return [dots.length, $("excerpt-name").textContent];""")
    assert at[0] == 4                   # the one that is no recording has no place there
    ((path, finding, _),) = called("survey.look")
    assert Path(path).name == at[1] and not studio.session.path
    assert not called("survey.open_path") and page.run("""return $("app").dataset.page;""") == "check"
    # the values are those that were measured
    values = page.run("""return [...$("found-view").within()].find((e) => e.tagName === "SELECT")
                             .children.map((o) => o.value);""")
    assert values == ["RMS", "Peak", "Band level", "Lines", "Comb"]


def test_the_spectra_of_the_folders(page, studio, rec, called):
    """They come from the check of the level, and without it there are none to be had."""
    write(rec / "more" / "6_more.wav", noise(5, 1, 6))
    check(page, studio, rec)
    ready = """return ["found-table", "found-spectra", "found-timeline"].map((id) => $(id).disabled);"""
    assert page.run(ready) == [False, False, False]
    page.run("""
        $("found-spectra").dispatch("click");
        await until(() => named($("found-view"), "chart-key").length === 2);
        const less = [...$("found-view").within()].filter((e) => e.tagName === "SELECT")[1];
        less.value = less.children[2].value;
        less.dispatch("change");
        await until(() => named($("found-view"), "chart-key").length === 1);
        $("found-again").dispatch("click");
        for (const title of ["Level and quality", "Steady tones and hum"]) {
          const box = boxOf(title);
          box.checked = false;
          box.dispatch("change");
        }
        click("Start checking");
        await until(() => !$("check-results").hidden && $("found-spectra").disabled);""")
    assert called("survey.spectra")[-1][1]
    assert page.run(ready) == [False, True, True]
    assert page.run("""return $("found-spectra").title;""").startswith("This needs the check")


@pytest.mark.parametrize("view, first, late, waits", [
    ("spectra", "mean", "median", lambda statistic, *_: statistic == "median"),
    ("timeline", "RMS", "Peak", lambda metric, *_: metric == "Peak")])
def test_a_late_answer_does_not_take_the_place_of_the_last(page, studio, rec, monkeypatch, view,
                                                           first, late, waits):
    check(page, studio, rec)
    page.run("""$(`found-${view}`).dispatch("click");
                await until(() => $("found-view").children.length);""", view=view)
    began, go, ask = threading.Event(), threading.Event(), studio.commands[f"survey.{view}"]

    def slow(*a):
        if waits(*a):
            began.set()
            assert studio.panel("survey")._unlocked(go.wait, 20)
        return ask(*a)
    monkeypatch.setitem(studio.commands, f"survey.{view}", slow)
    choose = """const select = [...$("found-view").within()].find((e) => e.tagName === "SELECT");
                select.value = value; select.dispatch("change");"""
    page.run(choose, value=late)
    assert began.wait(20)
    n = page.run("""const page = $("found-view").children[0];
                    globalThis.shown = () => [...page.within()].find((e) => e.names.has("chart")
                      || e.className === "chart");
                    globalThis.old = shown();
                    return answered.length;""")
    page.run(choose + """await until(() => answered.length > n && shown() !== old);
                         old = shown();""", value=first, n=n)
    go.set()
    page.run("""await until(() => answered.length > n + 1);""", n=n)
    page.catch_up(studio)
    assert page.run("""return shown() === old;""")


def test_a_late_table_does_not_stand_in_for_the_one_on_show(page, studio, rec, monkeypatch):
    """What goes into the Files list, and what the arrows go down, is what can be seen."""
    check(page, studio, rec)
    page.run("""$("found-table").dispatch("click"); await until(() => figures().length === 5);""")
    began, go, ask = threading.Event(), threading.Event(), studio.commands["survey.rows"]

    def slow(which="all", column="", *a):
        got = ask(which, column, *a)
        if column:
            began.set()
            assert studio.panel("survey")._unlocked(go.wait, 20)
        return got
    monkeypatch.setitem(studio.commands, "survey.rows", slow)
    page.run("""[...$("found-view").within()].find((e) => e.textContent === "Peak"
                  && e.tagName === "BUTTON").dispatch("click");""")
    assert began.wait(20)
    # the click on the heading is not taken back, so the second question has it as well
    monkeypatch.setitem(studio.commands, "survey.rows", lambda which, *a: ask(which))
    n = page.run("""const box = [...$("found-view").within()].find((e) => e.tagName === "SELECT");
                    box.value = "dropouts";
                    box.dispatch("change");
                    await until(() => figures().length === 1);
                    return answered.length;""")
    go.set()
    page.run("""await until(() => answered.length > n);""", n=n)
    page.catch_up(studio)
    page.run("""$("found-files").dispatch("click");
                await until(() => $("app").dataset.page === "edit");""")
    assert [Path(p).name for p in studio.files] == ["2_holes.wav"]


def test_a_verdict_that_no_file_has_any_more_gives_the_whole_table(page, studio, rec):
    check(page, studio, rec)
    page.run("""$("found-table").dispatch("click"); await until(() => figures().length === 5);
                const box = [...$("found-view").within()].find((e) => e.tagName === "SELECT");
                box.value = "look"; box.dispatch("change");
                await until(() => figures().length < 5);""")
    studio.call("survey.judge", [{name: "unusable" for name, kind in KINDS.items()
                                  if kind.verdict in checkset.JUDGED}])
    info = studio.panel("survey").info()
    assert not info["result"]["verdicts"]["look"]
    studio.panel("survey").publish(info=info)
    page.catch_up(studio)
    # that is no run that ends, for which the page would go back to the list
    assert page.run("""return [$("found-list").hidden,
                               asked.filter((a) => a === "survey.heard").length];""") == [True, 1]
    page.run("""$("found-table").dispatch("click"); $("found-table").dispatch("click");
                await until(() => figures().length === 5);""")
    assert page.run("""return [...$("found-view").within()].find((e) => e.tagName === "SELECT")
                          .value;""") == "all"


@pytest.mark.parametrize("view, names", [
    ("timeline", ["take_20261111_143111.wav"]),
    ("spectra", ["1_hot.wav", "2_holes.wav", "3_good.wav", "5_copy.wav"])])
def test_the_files_of_a_chart_go_into_the_files_list(page, studio, rec, view, names):
    """All that are in it, and not those of the list behind it, where 3_good is folded away.
    One file has a time in its name, and is too short for a spectrum."""
    write(rec / "take_20261111_143111.wav", noise(0.1))
    check(page, studio, rec)
    page.run("""$(`found-${view}`).dispatch("click");
                await until(() => $("found-view").children.length);""", view=view)
    page.run("""$("found-files").dispatch("click");
                await until(() => $("app").dataset.page === "edit");""")
    assert sorted(Path(p).name for p in studio.files) == names


def test_what_was_not_looked_at_is_not_put_in_the_list(page, studio, rec):
    """It would not open on the other page either."""
    check(page, studio, rec)
    page.run("""$("found-table").dispatch("click"); await until(() => figures().length === 5);
                const box = [...$("found-view").within()].find((e) => e.tagName === "SELECT");
                box.value = "not checked"; box.dispatch("change");
                await until(() => figures().length === 1);""")
    assert page.run("""return [$("found-files").textContent, $("found-files").disabled];""") == [
        "Put the 0 listed in the Files list", True]


def test_a_place_is_taken_to_the_other_page(page, studio, rec):
    """What is unsaved over there is asked about first."""
    studio.call("load", [str(rec / "3_good.wav")])
    studio.call("set_selection", [1.0, 2.0])
    studio.call("delete")
    page.catch_up(studio)
    check(page, studio, rec)
    page.run(LOOK, text="2_holes", name="2_holes.wav")
    page.run("""$("excerpt-edit").dispatch("click");
                await until(() => document.body.children.length);
                if ($("app").dataset.page !== "check") throw new Error("it did not wait");
                await agree();
                await until(() => $("app").dataset.page === "edit");""")
    assert Path(studio.session.path).name == "2_holes.wav"
    assert studio.session.selection() == pytest.approx((5.0, 6.0), abs=0.01)
    assert page.run("""return sounds[0].paused;""")
    # and over there it says which of them it is, and what was found
    found = page.run("""return named(lines()[2], "found-text")[0].textContent;""")
    label = KINDS["dropouts.gap"].label
    assert found and page.run("""return [$("from-check-said").textContent,
                                         $("from-check-said").title];""") == [
        f"From the check, 3 of 4: {label} 0:05", found]
    page.run("""$("back-to-check").dispatch("click");
                lines().at(-1).dispatch("click"); await until(() => lines().length > 6);""")
    page.run(LOOK, text="Passed3_good", name="3_good.wav")
    page.run("""$("excerpt-edit").dispatch("click");
                await until(() => $("app").dataset.page === "edit");""")
    page.catch_up(studio)
    assert page.run("""return $("from-check").hidden;""")


@pytest.mark.parametrize("button, there", [
    ("found-files", ["4_words.wav", "1_hot.wav", "2_holes.wav", "5_copy.wav"]),
    ("Open the files without checking", None)])
def test_the_files_go_into_the_files_list(page, studio, rec, button, there):
    """Those on show, in their order, or the whole folder before anything was checked. It
    opens the first, so what is unsaved is asked about."""
    studio.call("load", [str(rec / "3_good.wav")])
    studio.call("set_selection", [1.0, 2.0])
    studio.call("delete")
    page.catch_up(studio)
    (check if there else drop)(page, studio, rec)
    page.run("""(button.startsWith("found") ? $(button) : labelled(button)).dispatch("click");
                await until(() => document.body.children.length);
                if ($("app").dataset.page !== "check") throw new Error("it did not wait");
                await agree();
                await until(() => $("app").dataset.page === "edit");""", button=button)
    names = [Path(p).name for p in studio.files]
    assert names == there if there else sorted(names) == sorted(p.name for p in rec.glob("*.wav"))


def test_the_results_are_saved_from_their_page(page, studio, rec, called, tmp_path):
    check(page, studio, rec)
    page.run("""type("S", { ctrlKey: true, shiftKey: true });
                await until(() => document.body.children.length === 1);
                const box = document.body.children[0];
                const submit = [...box.within()].find((e) => e.type === "submit");
                if (!submit.disabled) throw new Error("there is no folder yet");
                labelled("Browse…", box).dispatch("click");
                await until(() => document.body.children.length === 2);
                const ask = document.body.children[1];
                [...ask.within()].find((e) => e.tagName === "INPUT").value = folder;
                ask.children[0].dispatch("submit");
                await until(() => !submit.disabled);
                box.children[0].dispatch("submit");
                await until(() => $("found-saved").textContent);""", folder=str(tmp_path / "none"))
    assert called("survey.save") == [[str(tmp_path / "none"), ["csv", "findings"]]]
    # it says so when nothing could be saved, and the button is there for another try
    page.catch_up(studio)
    assert page.run("""return [$("found-saved").textContent, $("found-save").disabled];""") == [
        "It could not be saved in that folder.", False]


def test_what_changed_since_is_said_once_the_results_are_saved(page, studio, rec, tmp_path):
    """And which of them. What is saved is still what was found."""
    check(page, studio, rec)
    out = tmp_path / "out"
    out.mkdir()
    save = """const n = answered.filter((a) => a === "survey.save").length;
              $("found-save").dispatch("click");
              const box = await until(() => document.body.children[0]);
              labelled("Browse…", box).dispatch("click");
              const ask = await until(() => document.body.children[1]);
              [...ask.within()].find((e) => e.tagName === "INPUT").value = folder;
              ask.children[0].dispatch("submit");
              await until(() => document.body.children.length === 1);
              box.children[0].dispatch("submit");
              await until(() => answered.filter((a) => a === "survey.save").length > n);
              await until(() => !$("found-save").disabled);
              return $("found-saved").children.map((e) => [e.textContent, e.className]);"""
    (line, _), = page.run(save, folder=str(out))
    assert line == (f"Saved in {out}: survey.csv, survey_folders.csv, survey_findings.csv."
                    f"The names in it start from {rec}.")
    for name in ("1_hot", "2_holes", "3_good", "4_words"):
        os.utime(rec / f"{name}.wav", (1, 1))
    os.remove(rec / "5_copy.wav")
    _, changed, gone = page.run(save, folder=str(out))
    assert changed == ["4 files have changed since they were checked: 1_hot.wav, 2_holes.wav, "
                       "3_good.wav and 1 more.", "caution"]
    # what that means for what was saved is in the same line, a little apart
    assert gone == ["1 file is not where it was any more: 5_copy.wav."
                    "What is saved is what was found when they were checked.", "caution"]


def test_what_could_not_be_read_is_one_line_however_many_there_are(page, studio, rec, monkeypatch):
    """A stick that came loose in the middle of the run, and is still out."""
    check(page, studio, rec)
    saved = {"folder": "D:\\out", "written": ["survey.csv"], "base": "", "notes": [],
             "changed": (0, []), "gone": (0, []), "unread": (1, ["a.wav"]),
             "unseen": (700, ["b.wav", "c.wav", "d.wav"])}
    survey = studio.panel("survey")
    survey.publish(saved=saved, info=survey.info())
    page.catch_up(studio)
    said = page.run("""return $("found-saved").children.map((e) => e.textContent);""")
    assert said[1:] == [
        "700 files could not be read when they were checked, so they are not in the SHA256 list: "
        "b.wav, c.wav, d.wav and 697 more.",
        "1 file could not be read just now, so it is not in the SHA256 list: a.wav."]
    page.run(CHINESE)
    page.run("""await until(() => $("found-saved").textContent.includes("讀不到"));""")
