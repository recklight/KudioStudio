# -*- coding: utf-8 -*-
"""The commands of the page of the checks, the sound it plays, and what they leave alone."""
from __future__ import annotations

import csv
import io
import json
import os
import threading
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

import kudio
from kudiostudio import i18n
from kudiostudio.locales import zh_TW
from kudiostudio.tools import checkset
from kudiostudio.tools.excerpt import WHY
from kudiostudio.tools.recordings import read_sums
from kudiostudio.tools.report import UNSEEN
from kudiostudio.web import app as web_app
from kudiostudio.web.panels import survey as survey_page
from kudiostudio.web.panels.survey import NOT_SAVED, Source
from kudiostudio.web.server import LocalServer
from kudiostudio.web.studio import Prefs, Studio
from test_web import _events, _get

SR = 8000
FORMAT = {"checks": {"format": {"settings": {"rate": 44100}}}}      # finds something in each
LEVEL = {"checks": {"level": {"settings": {}}, "dropouts": {"settings": {}}}}


def noise(seconds, channels=1, seed=0):
    return np.round(0.05 * np.random.default_rng(seed).standard_normal(
        (int(seconds * SR), channels)) * 32768).astype(np.int16)


def write(path, y, sr=SR):
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), y, sr)
    return str(path)


@pytest.fixture
def studio(tmp_path, monkeypatch):
    monkeypatch.setattr(kudio, "play_audio", lambda *a, **k: None)
    s = Studio(prefs=Prefs(tmp_path / "window.json"), language="en")
    yield s
    s.shutdown()
    i18n.load(i18n.DEFAULT)


@pytest.fixture
def server(studio):
    srv = LocalServer(studio, 0)
    srv.start()
    yield srv
    srv.close()


@pytest.fixture
def rec(tmp_path):
    """A stereo file with a clipped left channel from 40 to 41 s, one with a hole at 5 s,
    a good one, and one that is no recording."""
    root = tmp_path / "rec"
    hot = noise(90, 2, 1)
    hot[40 * SR:41 * SR, 0] = np.tile([32767] * 4 + [-32768] * 4, SR // 8)
    hole = noise(20, 1, 2)
    hole[5 * SR:6 * SR] = 0
    write(root / "day1" / "1_hot.wav", hot)
    write(root / "day1" / "2_hole.wav", hole)
    write(root / "day2" / "3_good.wav", noise(20, 1, 3))
    (root / "day2" / "4_words.wav").write_text("not a recording")
    (root / "day2" / "notes.m4a").write_bytes(b"")
    return root


def finished(studio):
    # it tells the page once the job is over, and a run is followed by the one that saves it
    while threads := [t for t in threading.enumerate() if t.name == "job-survey"]:
        threads[0].join(60)
        assert not threads[0].is_alive()
    assert not studio.jobs.running()
    with studio.lock:
        return studio.panel("survey").info()


def checked(studio, *paths, setup=LEVEL):
    """The run is over, and gives the paths by their names."""
    studio.call("survey.choose", ["folder", [str(p) for p in paths]])
    assert studio.call("survey.run", [setup])["busy"]
    finished(studio)
    rows = [*studio.call("survey.rows")["rows"],
            *studio.call("survey.rows", ["not checked"])["rows"]]
    return {Path(r["path"]).name: r["path"] for r in rows}


def number(studio, path, kind):
    """The number of the finding *kind* of *path*."""
    return next(f["index"] for f in studio.call("survey.findings", [path])["findings"]
                if f["kind"] == kind)


def slow(monkeypatch, name="read_excerpt"):
    """*name* of the page waits until it is let go; gives (it has begun, let it go)."""
    began, go, real = threading.Event(), threading.Event(), getattr(survey_page, name)

    def wait(*a, **k):
        if not began.is_set():
            began.set()
            assert go.wait(20)
        return real(*a, **k)
    monkeypatch.setattr(survey_page, name, wait)
    return began, go


# ------------------------------------------------------------------ before

def test_what_the_page_opens_with(studio):
    got = studio.call("survey.describe")
    assert [c["code"] for c in got["checks"]] == [
        "level", "noise", "dropouts", "changes", "format", "tones",
        "speech", "join", "repeats", "unlike", "changed"]
    assert (got["busy"], got["source"], got["result"], got["n"]) == (False, None, None, 0)
    assert got["setup"] == got["standard"] == checkset.standard() and got["notes"] == []
    assert list(got["outputs"]) == ["csv", "findings", "sha256"]
    assert got["verdicts"]["unusable"] == "Not usable"
    assert got["file_kinds"]["unreadable"] == {"label": "Will not open", "verdict": "unusable"}
    json.dumps(got, allow_nan=False)
    # the page has the columns and the rows of a run from `rows`, and only when it asks
    assert set(got) == {"id", "serial", "busy", "n", "source", "result", "unsaved", "saved",
                        "run", "setup", "standard", "notes", "outputs", "checks", "verdicts", "file_kinds", "metrics",
                        "time_pattern"}
    assert got["metrics"][:2] == ["RMS", "Peak"]


def test_the_next_window_opens_with_the_checks_of_the_last_run(studio, rec, tmp_path):
    """And with nothing of where: the paths have the user's own name in them."""
    sums = tmp_path / "all.sha256"
    sums.write_text(f"{'0' * 64}  1_hot.wav\n")
    studio.call("survey.choose", ["folder", [str(rec)]])
    ran = {"checks": {"level": {"settings": {"clip_run": "1"}},
                      "changed": {"settings": {"sums": str(sums)}}},
           "verdicts": {"level.clipped": "note"}, "outputs": ["csv"]}
    assert studio.call("survey.run", [{"checks": {}}])["started"] is False
    assert not studio.prefs.get("checks")
    assert studio.call("survey.run", [ran])["started"]
    finished(studio)
    kept = (tmp_path / "window.json").read_text(encoding="utf-8")
    assert "sha256" not in kept and str(rec.name) + "\\" not in kept

    def described():
        later = Studio(prefs=Prefs(tmp_path / "window.json"), language="en")
        got = later.call("survey.describe")
        later.shutdown()
        return got
    got = described()
    assert list(got["setup"]["checks"]) == ["level", "changed"]
    assert got["setup"]["checks"]["level"]["settings"]["clip_run"] == "1"
    assert got["setup"]["checks"]["changed"]["settings"]["sums"] == ""
    assert (got["setup"]["verdicts"], got["setup"]["outputs"]) == ({"level.clipped": "note"}, [])
    assert got["standard"] == checkset.standard() and got["notes"] == []

    # one from another version, and one that is nothing of the kind
    studio.prefs.set("checks", {**got["setup"], "checks": {"knocks": {}, "level": {
        "version": 1, "settings": {}}}})
    assert described()["notes"] == [
        "There is no check called knocks here, so it was left out.",
        "Level and quality works another way now than when this set was saved, so it can find "
        "other things."]
    studio.prefs.set("checks", ["level"])
    assert described()["setup"] == checkset.standard()


def test_a_run_says_how_many_files_it_has_found_something_in(studio, rec, monkeypatch):
    """By what each finding counts as."""
    monkeypatch.setattr(survey_page, "EVERY", 0.0)
    drain = _events(studio)
    checked(studio, rec, setup={**LEVEL, "verdicts": {"dropouts.gap": "unusable"}})
    told = [e["progress"] for e in drain() if "progress" in e]
    found = [p["found"] for p in told if "found" in p]
    assert found[0] == {"unusable": 0, "look": 0} and found[-1] == {"unusable": 1, "look": 1}
    # the third file is being read, and the two before it had something each
    at = next(p for p in told if p["name"] == "3_good.wav")
    assert at["done"] == 2 and at["found"] == {"unusable": 1, "look": 1}
    # there is nothing found yet while the folder is listed, or when files are saved
    assert "found" not in told[0]


def test_a_folder_is_chosen(studio, rec):
    source = studio.call("survey.choose", ["folder", [str(rec)]])["source"]
    assert source == {"kind": "folder", "name": str(rec), "base": str(rec), "files": 4,
                      "asked": [str(rec)], "seconds": 130.0, "left_out": {".m4a": 1},
                      "lost": {}}
    # the paths of a list are not needed on the page, and there can be thousands
    studio.files[:] = [str(rec / "day2" / "3_good.wav")]
    assert studio.call("survey.choose", ["list"])["source"]["asked"] == []


def slow_walk(monkeypatch):
    """Folders are listed as far as the second one, and then wait until they are let go;
    gives (it is there, let it go, the folders it was in)."""
    from kudiostudio.web import studio as window
    walk, began, go, seen = os.walk, threading.Event(), threading.Event(), []

    class Slow:
        walk = staticmethod(lambda *a, **k: steps(*a, **k))

        def __getattr__(self, name):
            return getattr(os, name)

    def steps(folder, **more):
        for step in walk(folder, **more):
            seen.append(step[0])
            if len(seen) == 2:
                began.set()
                assert go.wait(20)
            yield step
    monkeypatch.setattr(window, "os", Slow())
    return began, go, seen


def beside(studio, name, args):
    """A call in a thread of its own; gives (the thread, its answer once it is there)."""
    got = []
    thread = threading.Thread(target=lambda: got.append(studio.call(name, args)), daemon=True)
    thread.start()
    return thread, got


@pytest.mark.parametrize("how", [("survey.stop", []), ("survey.stop", ["list"]),
                                 ("survey.choose", ["list"])])
def test_the_listing_of_a_folder_can_be_stopped(studio, rec, monkeypatch, how):
    """By Stop, and by choosing something else. A run that waits for the list then does not
    begin with what was there before."""
    good = str(rec / "day2" / "3_good.wav")
    studio.call("survey.choose", ["folder", [good]])
    began, go, seen = slow_walk(monkeypatch)
    monkeypatch.setattr(survey_page, "EVERY", 0.0)
    drain = _events(studio)
    listing, _ = beside(studio, "survey.choose", ["folder", [str(rec)]])
    assert began.wait(20)
    panel, waits_for_it = studio.panel("survey"), threading.Event()
    unlocked = panel._unlocked
    monkeypatch.setattr(panel, "_unlocked", lambda *a: (waits_for_it.set(), unlocked(*a))[1])
    run, answer = beside(studio, "survey.run", [LEVEL])
    assert waits_for_it.wait(20)
    stopped = how[0] == "survey.stop"
    if not stopped:
        studio.files[:] = [good, good]
    studio.call(*how)
    run.join(5)
    waits = run.is_alive()                      # a drive that does not answer holds nobody up
    go.set()
    listing.join(20)
    assert not waits and not listing.is_alive()
    assert len(seen) == 2                       # and not the third
    assert answer[0]["started"] is not stopped
    info = finished(studio)
    assert info["source"]["kind"] == ("folder" if stopped else "list")
    assert info["source"]["files"] == 1
    assert (info["result"] is None) is stopped
    assert {"stage": "", "done": 0, "total": 0, "name": ""} in [
        e["progress"] for e in drain() if "progress" in e]


def test_a_run_is_stopped_while_it_lists_the_folder_again(studio, rec, monkeypatch):
    studio.call("survey.choose", ["folder", [str(rec)]])
    began, go, seen = slow_walk(monkeypatch)
    assert studio.call("survey.run", [LEVEL])["started"]
    assert began.wait(20)
    studio.call("survey.stop")
    go.set()
    info = finished(studio)
    assert len(seen) == 2 and info["result"] is None and info["source"]["files"] == 4


def test_the_run_and_the_next_list_are_stopped_apart(studio, rec, monkeypatch):
    studio.call("survey.choose", ["folder", [str(rec / "day1")]])
    began, go = slow(monkeypatch, "run_checks")
    studio.call("survey.run", [LEVEL])
    assert began.wait(20)
    walked, let, seen = slow_walk(monkeypatch)
    listing, _ = beside(studio, "survey.choose", ["folder", [str(rec)]])
    assert walked.wait(20)
    studio.call("survey.stop", ["list"])
    let.set()
    listing.join(20)
    assert len(seen) == 2 and not listing.is_alive()
    go.set()
    info = finished(studio)
    assert not info["result"]["stopped"] and info["source"]["files"] == 2

    # and the other way round
    began, go = slow(monkeypatch, "run_checks")
    studio.call("survey.run", [LEVEL])
    assert began.wait(20)
    listing, answer = beside(studio, "survey.choose", ["folder", [str(rec)]])
    studio.call("survey.stop", ["job"])
    go.set()
    listing.join(20)
    info = finished(studio)
    assert info["result"]["stopped"] and answer[0]["source"]["files"] == 4


def test_the_names_start_from_the_folder_that_all_have(rec, tmp_path):
    day1, day2 = rec / "day1", rec / "day2"
    for asked, base in (([rec], rec), ([day1, day2], rec), ([rec, day2], rec), ([day1], day1),
                        ([rec.parent], rec.parent),     # with one folder in it, and no file
                        ([rec / "*" / "*o*.wav"], rec), ([day1 / "1_hot.wav"], day1),
                        ([day1 / "1_hot.wav", day2 / "3_good.wav"], rec),
                        # one that is not there does not change the names of the others
                        ([day1, day2, rec / "day3"], rec), ([day1, rec / "day3"], rec),
                        ([day1, day1 / "gone.wav"], day1), ([tmp_path / "gone"], tmp_path)):
        assert Source.of("folder", [str(p) for p in asked]).base == str(base), asked


def test_what_was_chosen_and_is_not_there_is_said(studio, rec, tmp_path, monkeypatch):
    """The stick with the second day came loose. 80 files that pass and no word of the
    others would be the worst thing this page can say."""
    asked = [str(rec / "day1"), str(rec / "day2")]
    source = studio.call("survey.choose", ["folder", asked])["source"]
    assert (source["files"], source["lost"]) == (4, {})
    (rec / "day2").rename(tmp_path / "elsewhere")
    studio.call("survey.run", [LEVEL])
    info = finished(studio)
    assert (info["result"]["files"], info["result"]["verdicts"]["not checked"]) == (2, 1)
    assert info["source"]["lost"] == {"gone": 1} and info["source"]["base"] == str(rec)
    (row,) = studio.call("survey.rows", ["not checked"])["rows"]
    assert (row["name"], row["path"], row["text"]) == ("day2", asked[1], UNSEEN["gone"])
    saved(studio, str(tmp_path), ["findings"])
    with open(tmp_path / "survey_findings.csv", encoding="utf-8-sig", newline="") as f:
        assert [r["verdict"] for r in csv.DictReader(f) if r["file"] == "day2"] == ["not checked"]
    # there is nothing in it to put in the list
    paths = [r["path"] for r in studio.call("survey.rows")["rows"]]
    state = studio.call("survey.to_files", [[asked[1], *paths]])
    assert [f["path"] for f in state["files"]] == paths


def test_each_kind_of_nothing_has_its_reason(studio, rec, monkeypatch):
    shut, bare = rec / "day2", rec / "day3"
    (bare / ".trash").mkdir(parents=True)
    write(bare / ".trash" / "old.wav", noise(1))
    (rec / "day4").mkdir()
    (rec / "day4" / "a.m4a").write_bytes(b"")
    scandir = os.scandir

    def locked(path):
        if Path(path) == shut:
            raise PermissionError(13, "Access is denied", str(path))
        return scandir(path)
    monkeypatch.setattr(os, "scandir", locked)
    got = Source.of("folder", [str(p) for p in (
        rec / "day1", shut, bare, rec / "day4", rec / "*" / "x*.wav", rec / "gone.wav")])
    assert got.lost == {str(shut): "shut", str(bare): "bare", str(rec / "*" / "x*.wav"): "bare",
                        str(rec / "gone.wav"): "gone"}
    assert [Path(p).name for p in got.files] == ["1_hot.wav", "2_hole.wav"]
    assert got.as_dict()["lost"] == {"shut": 1, "bare": 2, "gone": 1}
    # the folders under the one that was chosen, too
    assert Source.of("folder", [str(rec)]).lost == {str(shut): "shut"}


def test_a_file_of_the_list_that_is_gone_is_said(studio, rec):
    hot, hole = str(rec / "day1" / "1_hot.wav"), str(rec / "day1" / "2_hole.wav")
    studio.call("open_files", [[hot, hole]])
    os.remove(hole)
    source = studio.call("survey.choose", ["list"])["source"]
    assert (source["files"], source["lost"]) == (1, {"gone": 1})
    studio.call("survey.run", [LEVEL])
    assert finished(studio)["result"]["verdicts"]["not checked"] == 1
    assert [r["name"] for r in studio.call("survey.rows", ["not checked"])["rows"]] == [
        "2_hole.wav"]
    # and the one that is open, by its name
    os.remove(hot)
    source = studio.call("survey.choose", ["open"])["source"]
    assert (source["name"], source["files"], source["lost"]) == ("1_hot.wav", 0, {"gone": 1})


def test_a_file_that_is_chosen_twice_is_checked_once(studio, rec):
    """Or it would be a copy of itself."""
    one = str(rec / "day1" / "1_hot.wav")
    ways = [str(rec), str(rec / "day1"), str(rec / "day2"), one, one.replace(os.sep, "/"),
            str(rec / "day2" / ".." / "day1" / "1_hot.wav")]
    if os.name == "nt":
        ways.append(one.upper())
    source = studio.call("survey.choose", ["folder", ways])["source"]
    assert (source["files"], source["left_out"]) == (4, {".m4a": 1})
    paths = checked(studio, *ways, setup={"checks": {"repeats": {"settings": {}}}})
    assert studio.call("survey.rows", ["found"])["rows"][0]["name"] == "day2/4_words.wav"
    assert len(studio.call("survey.rows", ["found"])["rows"]) == 1 and len(paths) == 5


def test_the_files_list_and_the_file_that_is_open(studio, rec):
    hot, good = str(rec / "day1" / "1_hot.wav"), str(rec / "day2" / "3_good.wav")
    assert studio.call("survey.choose", ["open"])["source"]["files"] == 0
    studio.call("open_files", [[good, hot]])
    source = studio.call("survey.choose", ["list"])["source"]
    assert (source["kind"], source["name"], source["files"], source["base"]) == (
        "list", "", 2, str(rec))
    source = studio.call("survey.choose", ["open"])["source"]
    assert (source["name"], source["files"], source["base"], source["seconds"]) == (
        "3_good.wav", 1, str(rec / "day2"), 20.0)
    with pytest.raises(ValueError, match="no source"):
        studio.call("survey.choose", ["drive"])


def test_the_length_is_left_out_when_it_takes_too_long(rec, monkeypatch):
    monkeypatch.setattr(survey_page, "COUNT_FOR", -1.0)
    assert Source.of("folder", [str(rec)]).seconds is None


def test_the_last_that_was_chosen_stays(studio, rec, monkeypatch):
    """The first folder is on a slow drive. The window answers in the meantime."""
    began, go = slow(monkeypatch, "in_order")
    first = threading.Thread(target=studio.call, args=("survey.choose", [
        "folder", [str(rec)]]))
    first.start()
    assert began.wait(20)
    second = studio.call("survey.choose", ["folder", [str(rec / "day1")]])
    assert first.is_alive()
    go.set()
    first.join(20)
    assert second["source"]["files"] == 2
    assert studio.call("survey.describe")["source"] == second["source"]


def test_a_run_waits_for_the_list_of_what_was_chosen(studio, rec, monkeypatch):
    """And does not take the folder from before for it."""
    studio.call("survey.choose", ["folder", [str(rec / "day1")]])
    began, go = slow(monkeypatch, "in_order")
    first, second = (threading.Thread(target=studio.call, args=args, daemon=True) for args in (
        ("survey.choose", ["folder", [str(rec)]]), ("survey.run", [LEVEL])))
    first.start()
    assert began.wait(20)
    second.start()
    second.join(0.3)
    # the window answers in the meantime
    assert studio.lock.acquire(timeout=10)
    studio.lock.release()
    assert not studio.call("survey.describe")["busy"] and second.is_alive()
    go.set()
    first.join(20)
    second.join(20)
    info = finished(studio)
    assert (info["result"]["files"], info["result"]["source"]["name"]) == (4, str(rec))


@pytest.mark.parametrize("ending", ["the window", "Ctrl+C"])
def test_a_run_is_stopped_when_the_program_ends(studio, rec, monkeypatch, ending):
    """It would go on for hours with thousands of files. What cannot be stopped half-way is
    waited for as before. The window has asked by then."""
    studio.quit_anyway = True
    began, go = slow(monkeypatch, "run_checks")
    studio.call("survey.choose", ["folder", [str(rec)]])
    studio.call("survey.run", [LEVEL])
    assert began.wait(20)
    drain, over = _events(studio), threading.Event()

    def end():
        if ending == "Ctrl+C":
            web_app.stop_when_idle(studio)
            over.set()
        else:
            assert not web_app.close_when_idle(studio, SimpleNamespace(destroy=over.set))
    threading.Thread(target=end, daemon=True).start()
    assert studio.panel("survey")._stop.wait(20) and not over.wait(0.1)
    go.set()
    assert over.wait(20) and finished(studio)["result"]["stopped"]
    said = [e["text"] for e in drain() if e["type"] == "message"]
    assert "Stopping what is running, then quitting." in said
    assert said[0] in zh_TW.MESSAGES

    release = threading.Event()
    studio.jobs.run("batch", "converting", release.wait, 20)
    over.clear()
    threading.Thread(target=end, daemon=True).start()
    assert not over.wait(0.3)
    release.set()
    assert over.wait(20)
    assert any("when Batch finishes" in e["text"] for e in drain() if e["type"] == "message")


def closing(studio):
    """The window's X is pressed, with no clip open: what the page is to ask about the checks,
    None for nothing; and whether the window is closed then, or once what is going on is
    stopped."""
    drain, closed, window = _events(studio), threading.Event(), SimpleNamespace()
    # what closes itself once a job is over sends the same event as the X
    window.destroy = lambda: web_app.close_when_idle(studio, window) and closed.set()
    window.destroy()
    asked = [e for e in drain() if e["type"] == "closing"]
    assert not any(e["recording"] or e["would_lose"] for e in asked)
    return (asked[0]["check"] if asked else None), closed


def test_closing_the_window_asks_before_a_run_is_stopped(studio, rec, monkeypatch):
    """Hours of it could go with one click. A page that does not answer keeps nothing open."""
    began, go, run = threading.Event(), threading.Event(), survey_page.run_checks

    def slow(files, checks, progress, stop, each, **more):
        progress("", 1.4, 4, "3_good.wav")
        began.set()
        assert go.wait(20)
        return run(files, checks, progress=progress, stop=stop, each=each, **more)
    monkeypatch.setattr(survey_page, "run_checks", slow)
    studio.call("survey.choose", ["folder", [str(rec)]])
    studio.call("survey.run", [LEVEL])
    assert began.wait(20)
    # what is listed for the next one is not how far this one is
    studio.call("survey.choose", ["folder", [str(rec / "day1")]])
    asked, closed = closing(studio)
    assert asked == {"stage": "", "done": 1.4, "total": 4}
    assert not studio.panel("survey")._stop.is_set()
    studio.call("stay")
    assert closing(studio)[0] == asked and not closed.is_set()

    studio.quit_asked -= 2 * web_app.DOUBLE_CLICK_S
    asked, closed = closing(studio)
    assert asked is None and studio.panel("survey")._stop.is_set() and not closed.is_set()
    go.set()
    assert closed.wait(20) and finished(studio)["result"]["stopped"]


def test_a_run_is_stopped_unasked_by_whoever_wants_no_questions(studio, rec, monkeypatch):
    began, go = slow(monkeypatch, "run_checks")
    studio.call("survey.choose", ["folder", [str(rec)]])
    studio.call("survey.run", [LEVEL])
    assert began.wait(20)
    studio.call("options.set", ["ask_before_replacing", False])
    asked, closed = closing(studio)
    assert asked is None and studio.panel("survey")._stop.is_set()
    go.set()
    assert closed.wait(20)


def test_results_that_took_a_while_are_asked_about_until_they_are_saved(studio, rec, tmp_path):
    """The sums are no results, and a run of a few seconds is soon done again."""
    checked(studio, rec)
    asked, closed = closing(studio)
    assert asked is None and closed.is_set()
    studio.panel("survey")._report.seconds = 61.0
    for outputs in ([], ["sha256"]):
        if outputs:
            studio.call("survey.save", [str(tmp_path), outputs])
            finished(studio)
        asked, closed = closing(studio)
        assert asked == {"took": 61.0} and not closed.is_set()
        studio.call("stay")
    studio.call("survey.save", [str(tmp_path), ["csv"]])
    finished(studio)
    asked, closed = closing(studio)
    assert asked is None and closed.is_set()
    checked(studio, rec)                                # the next one is in no file again
    studio.panel("survey")._report.seconds = 61.0
    assert closing(studio)[0] == {"took": 61.0}
    release = threading.Event()                         # and once is enough, while Batch goes on
    studio.jobs.run("batch", "converting", release.wait, 20)
    studio.quit_anyway = True
    asked, closed = closing(studio)
    assert asked is None and not closed.is_set()
    release.set()
    assert closed.wait(20)


def test_closing_the_window_asks_before_saving_is_stopped(studio, rec, tmp_path, monkeypatch):
    """Not a file of it would be there, and the sums of a large folder take long. That
    something was saved before makes no difference."""
    checked(studio, rec)
    studio.call("survey.save", [str(tmp_path), ["csv"]])
    finished(studio)
    there = sorted(tmp_path.rglob("*"))
    began, go, save = threading.Event(), threading.Event(), survey_page.Report.save

    def slow_save(*a, **k):
        began.set()
        assert go.wait(20)
        return save(*a, **k)
    monkeypatch.setattr(survey_page.Report, "save", slow_save)
    studio.call("survey.save", [str(tmp_path), ["findings", "sha256"]])
    assert began.wait(20)
    asked, closed = closing(studio)
    assert asked == {"saving": True} and not studio.panel("survey")._stop.is_set()
    studio.quit_anyway = True                           # the answer
    asked, closed = closing(studio)
    assert asked is None and not closed.is_set()
    go.set()
    assert closed.wait(20) and sorted(tmp_path.rglob("*")) == there


def test_a_yes_to_losing_a_check_is_none_to_losing_a_clip(studio, rec, monkeypatch):
    """An edit is still going on when the window is closed, and what it leaves is asked about
    when it is there. What was found by then has been given up, and is not."""
    monkeypatch.setattr(survey_page, "WORTH_ASKING", -1.0)      # the clock may not have moved
    began, go = slow(monkeypatch, "run_checks")
    studio.call("survey.choose", ["folder", [str(rec)]])
    studio.call("survey.run", [LEVEL])
    assert began.wait(20)
    release = threading.Event()
    studio.jobs.run("batch", "converting", lambda: release.wait(20) and studio.session.set_audio(
        noise(1), SR, name="take"))
    drain, closed = _events(studio), threading.Event()
    window = SimpleNamespace(
        destroy=lambda: web_app.close_when_idle(studio, window) and closed.set())

    def questions(n):
        for _ in range(400):
            asked = [e for e in drain() if e["type"] == "closing"]
            if len(asked) >= n or closed.wait(0.05):
                break
        return [(e["would_lose"], bool(e["check"])) for e in asked]
    window.destroy()
    assert questions(1) == [(False, True)]
    studio.quit_anyway = True                           # "Stop and quit"
    window.destroy()
    go.set()
    release.set()
    assert questions(2) == [(False, True), (True, False)] and not closed.is_set()
    studio.quit_anyway = True
    window.destroy()
    assert closed.is_set()


def test_what_a_check_still_needs(studio, rec, tmp_path):
    ask = lambda *a: studio.call("survey.missing", a)["missing"]       # noqa: E731
    assert ask("level", {}) == ""
    assert ask("changed", {}) != "" and ask("changed", {}) in zh_TW.MESSAGES
    (tmp_path / "list.txt").write_text("nothing")
    assert ask("changed", {"sums": str(tmp_path / "list.txt")}) == (
        "There is no SHA256 sum in that list.")
    studio.call("survey.choose", ["folder", [str(rec / "day1" / "1_hot.wav")]])
    alone = ask("join", {})
    studio.call("survey.choose", ["folder", [str(rec)]])
    assert alone == "Needs at least two files." and ask("join", {}) == ""


def test_the_list_of_sums_is_not_read_to_draw_the_page(studio, rec, tmp_path, monkeypatch):
    from kudiostudio.tools import recordings
    monkeypatch.setattr(recordings, "read_sums", None)
    studio.call("survey.describe")
    studio.call("survey.choose", ["folder", [str(rec)]])


def test_a_set_of_checks_is_saved_and_opened(studio, rec, tmp_path):
    studio.call("survey.choose", ["folder", [str(rec)]])
    setup = {**checkset.standard(), "outputs": ["csv"], "verdicts": {"level.clipped": "unusable"}}
    for with_paths, source in ((False, {}), (True, {"source": [str(rec)]})):
        got = studio.call("survey.save_setup", [str(tmp_path / f"mine{with_paths}"), setup,
                                                with_paths])
        assert got == {"path": str(tmp_path / f"mine{with_paths}.json")}
        assert studio.call("survey.load_setup", [got["path"]]) == {
            "setup": {**setup, **source}, "notes": []}
    # nothing starts by that
    assert not studio.call("survey.describe")["busy"]
    assert studio.call("survey.save_setup", [str(tmp_path / "none" / "a"), setup]) == {
        "why": checkset.WHY["not saved"]}
    assert studio.call("survey.load_setup", [str(tmp_path / "none.json")]) == {
        "why": checkset.WHY["not opened"]}
    assert studio.call("survey.load_setup", [str(rec / "day2" / "4_words.wav")]) == {
        "why": checkset.WHY["not one"]}


def test_a_set_is_not_written_over_another_unasked(studio, tmp_path, monkeypatch):
    """The dialog of the window has asked about the name as it was typed. Without the ending
    there was nothing to ask about."""
    there = tmp_path / "mine.json"
    there.write_text("mine")
    question = {"confirm_replace": str(there)}
    save = lambda path, *more: studio.call(  # noqa: E731
        "survey.save_setup", [str(path), checkset.standard(), False, *more])
    assert save(tmp_path / "mine") == save(there) == question
    monkeypatch.setattr(studio, "dialogs", object())
    assert save(tmp_path / "mine") == question and there.read_text() == "mine"
    assert save(there) == {"path": str(there)}
    there.write_text("mine")
    assert save(tmp_path / "mine", True) == {"path": str(there)}
    assert there.read_text() != "mine"


# --------------------------------------------------------------------- run

def test_a_run_ends_with_its_results(studio, rec):
    studio.call("survey.choose", ["folder", [str(rec)]])
    write(rec / "day2" / "5_late.wav", noise(2, 1, 5))      # put there since
    drain = _events(studio)
    assert studio.call("survey.run", [LEVEL])["busy"]
    finished(studio)
    events = [e for e in drain() if e["type"] == "panel"]
    first, last = [e["info"] for e in events if "info" in e]
    assert first["busy"] and first["run"]["checks"] == ["level", "dropouts"]
    assert not last["busy"] and last["source"]["files"] == 5
    assert last["result"]["verdicts"] == {"pass": 2, "look": 2, "unusable": 1, "unsure": 0,
                                          "not checked": 1}
    assert (last["result"]["files"], last["result"]["checks"], last["result"]["stopped"]) == (
        5, 2, False)
    rows = studio.call("survey.rows", ["found"])["rows"]
    assert [(r["name"], r["verdict"]) for r in rows] == [
        ("day2/4_words.wav", "unusable"), ("day1/1_hot.wav", "look"), ("day1/2_hole.wav", "look")]
    json.dumps([events, rows, [studio.call("survey.findings", [r["path"]]) for r in rows]],
               allow_nan=False)


def test_how_far_it_is_comes_in_parts_of_a_file_and_not_too_often(studio, rec, monkeypatch):
    told = [("", i / 100, 4, "a.wav") for i in range(100)]
    clock = iter(np.arange(0, 100, 0.05))
    monkeypatch.setattr(survey_page.time, "monotonic", lambda: float(next(clock)))
    drain = _events(studio)
    tell = studio.panel("survey")._telling()
    for at in told:
        tell(*at)
    got = [e["progress"] for e in drain() if e["type"] == "panel"]
    assert got[0] == {"stage": "", "done": 0.0, "total": 4, "name": "a.wav"}
    # the clock is read twice for one that is sent: 0.05 s are between two looks at it
    assert 15 <= len(got) <= 35
    assert any(0 < g["done"] < 1 for g in got)


def test_a_run_that_is_stopped_keeps_what_was_done(studio, rec, tmp_path):
    studio.call("survey.choose", ["folder", [str(rec)]])
    panel = studio.panel("survey")
    asked = []

    class After(threading.Event):
        """Pressed while the second file is read."""

        def is_set(self):
            asked.append(1)
            return len(self.panel_files()) >= 1

        def panel_files(self):
            return [a for a in told if a["total"] and a["done"] >= 1]
    told = []
    publish = panel.publish
    panel.publish = lambda **d: told.append(d["progress"]) if "progress" in d else publish(**d)
    survey_every, survey_page.EVERY = survey_page.EVERY, 0.0
    panel._stop = After()
    try:
        studio.call("survey.run", [LEVEL])
        info = finished(studio)
    finally:
        survey_page.EVERY = survey_every
    assert info["result"]["stopped"] and info["result"]["files"] == 1
    rows = studio.call("survey.rows", ["not checked"])["rows"]
    assert [(r["name"], r["text"]) for r in rows] == [
        *((n, "Stopped before this file's turn.")
          for n in ("day1/2_hole.wav", "day2/3_good.wav", "day2/4_words.wav")),
        ("day2/notes.m4a", ".m4a files are not looked at.")]
    panel._stop = threading.Event()
    (tmp_path / "out").mkdir()
    studio.call("survey.save", [str(tmp_path / "out"), ["findings"]])
    finished(studio)
    with open(tmp_path / "out" / "survey_findings.csv", encoding="utf-8-sig", newline="") as f:
        left = [(r["file"], r["text"]) for r in csv.DictReader(f)
                if r["verdict"] == "not checked"]
    assert left == [(r["name"], r["text"]) for r in rows]


def test_what_cannot_start_says_why(studio, rec):
    drain = _events(studio)
    assert not studio.call("survey.run", [LEVEL])["busy"]
    studio.call("survey.choose", ["folder", [str(rec)]])
    assert not studio.call("survey.run", [{"checks": {}}])["busy"]
    said = [e["text"] for e in drain() if e["type"] == "message"]
    assert said == ["Choose the recordings first.", "Tick at least one check first."]
    assert set(said) <= set(zh_TW.MESSAGES)
    for wrong in ({"checks": {"knocks": {}}}, {**LEVEL, "verdicts": {"level.clipped": "pass"}}):
        with pytest.raises(ValueError):
            studio.call("survey.run", [wrong])


def test_a_second_run_does_not_undo_a_stop(studio, rec, monkeypatch):
    studio.call("survey.choose", ["folder", [str(rec)]])
    began, go = slow(monkeypatch, "run_checks")
    studio.call("survey.run", [LEVEL])
    assert began.wait(20)
    studio.call("survey.stop")
    drain = _events(studio)
    assert studio.call("survey.run", [LEVEL])["busy"]
    assert [e["text"] for e in drain() if e["type"] == "message"] == [
        "Another job is already running."]
    go.set()
    assert finished(studio)["result"]["stopped"]


def test_a_run_that_breaks_is_said_and_over(studio, rec, monkeypatch):
    studio.call("survey.choose", ["folder", [str(rec)]])

    def breaks(*a, **k):
        raise RuntimeError("no more room")
    monkeypatch.setattr(survey_page, "run_checks", breaks)
    drain = _events(studio)
    studio.call("survey.run", [LEVEL])
    info = finished(studio)
    events = drain()
    assert "The check failed — RuntimeError: no more room" in [
        e["text"] for e in events if e["type"] == "message"]
    _, last = [e["info"] for e in events if e["type"] == "panel" and "info" in e]
    assert last["busy"] is False and last["result"] is None and not info["busy"]
    assert closing(studio)[0] is None                   # there is nothing left to stop
    with pytest.raises(ValueError, match="nothing was checked"):
        studio.call("survey.rows")


def test_what_was_chosen_in_the_meantime_stays_chosen(studio, rec, monkeypatch):
    studio.call("survey.choose", ["folder", [str(rec)]])
    began, go = slow(monkeypatch, "run_checks")
    studio.call("survey.run", [LEVEL])
    assert began.wait(20)
    studio.call("survey.choose", ["folder", [str(rec / "day1")]])
    go.set()
    info = finished(studio)
    assert (info["source"]["files"], info["result"]["files"]) == (2, 4)
    # and the results say what they are of
    assert (info["source"]["name"], info["source"]["base"]) == (str(rec / "day1"),) * 2
    of = info["result"]["source"]
    assert (of["name"], of["base"], of["files"], of["kind"]) == (str(rec), str(rec), 4, "folder")


def test_the_verdicts_of_the_findings_are_the_users(studio, rec):
    checked(studio, rec, setup={**LEVEL, "verdicts": {"level.clipped": "unusable"}})
    assert studio.call("survey.describe")["result"]["verdicts"]["unusable"] == 2
    got = studio.call("survey.judge", [{"dropouts.gap": "note"}])["result"]["verdicts"]
    assert (got["unusable"], got["look"], got["pass"]) == (1, 1, 2)
    with pytest.raises(ValueError, match="cannot be"):
        studio.call("survey.judge", [{"level.clipped": "unsure"}])


# ----------------------------------------------------------- look and listen

def sound(server, n, token=True, **headers):
    if token:
        headers["X-Kudio-Token"] = server.token
    return _get(server, f"/data/excerpt?n={n}", headers)


def test_the_clipped_channel_is_the_one_that_is_heard(server, studio, rec):
    hot = checked(studio, rec)["1_hot.wav"]
    got = studio.call("survey.look", [hot, number(studio, hot, "clipped"), 1])
    assert (got["n"], got["path"], got["name"], got["channel"], got["channels"]) == (
        1, hot, "day1/1_hot.wav", 0, 2)
    assert got["mark"][0] == pytest.approx(40, abs=0.01)
    assert (round(got["t0"]), round(got["t1"]), round(got["from"]), got["seconds"]) == (
        25, 55, 39, 90.0)
    assert got["peak"] == pytest.approx(1.0, abs=1e-4) and "why" not in got
    response, body = sound(server, 1)
    assert response.status == 200 and response.getheader("Content-Type") == "audio/wav"
    y, sr = sf.read(io.BytesIO(body), dtype="float32")
    left = sf.read(hot, dtype="float32")[0][:, 0]
    first = round(got["t0"] * SR)
    assert sr == SR and np.array_equal(y, left[first:first + len(y)])
    assert len(y) == round((got["t1"] - got["t0"]) * SR)
    json.dumps([got, studio.call("survey.findings", [hot])], allow_nan=False)
    # the other channel, and both
    other = studio.call("survey.look", [hot, number(studio, hot, "clipped"), 2],
                        {"channel": 1})
    assert other["channel"] == 1 and other["peak"] < 0.5 and other["t0"] == got["t0"]
    assert studio.call("survey.look", [hot, None, 3])["channel"] == "mean"
    assert studio.call("survey.look", [hot, None, 4])["mark"] is None


def test_a_player_can_ask_for_a_part_of_the_sound(server, studio, rec):
    good = checked(studio, rec)["3_good.wav"]
    studio.call("survey.look", [good, None, 1])
    response, whole = sound(server, 1)
    assert response.getheader("Accept-Ranges") == "bytes"
    size = len(whole)
    for asked, first, last in (("bytes=0-", 0, size - 1), ("bytes=100-199", 100, 199),
                               (f"bytes={size - 10}-{size + 10}", size - 10, size - 1)):
        response, part = sound(server, 1, Range=asked)
        assert response.status == 206 and part == whole[first:last + 1], asked
        assert response.getheader("Content-Range") == f"bytes {first}-{last}/{size}"
    response, part = sound(server, 1, Range=f"bytes={size}-")
    assert (response.status, part) == (416, b"")
    # one of a sort that is not understood is as good as none
    assert sound(server, 1, Range="bytes=0-1,5-9")[1] == whole


def test_the_sound_needs_the_token_and_the_number(server, studio, rec):
    good = checked(studio, rec)["3_good.wav"]
    assert sound(server, 0)[0].status == 404
    studio.call("survey.look", [good, None, 7])
    assert sound(server, 7)[0].status == 200
    assert sound(server, 7, token=False)[0].status == 403
    assert _get(server, "/data/excerpt?n=7&token=wrong")[0].status == 403
    for n in (6, 8, "", "x"):
        assert sound(server, n)[0].status == 404


def test_the_newest_click_wins(server, studio, rec, monkeypatch):
    paths = checked(studio, rec)
    began, go = slow(monkeypatch)
    answers = []
    first = threading.Thread(target=lambda: answers.append(
        studio.call("survey.look", [paths["1_hot.wav"], None, 1])))
    first.start()
    assert began.wait(20)
    second = studio.call("survey.look", [paths["3_good.wav"], None, 2])
    assert first.is_alive()                 # the second was not held up by it
    go.set()
    first.join(20)
    assert second["n"] == 2 and second["seconds"] == 20.0
    assert answers[0]["n"] == 1 and "seconds" not in answers[0]
    # and one that comes in late altogether
    late = studio.call("survey.look", [paths["1_hot.wav"], None, 1])
    assert late["n"] == 1 and "seconds" not in late
    assert sound(server, 1)[0].status == 404 and sound(server, 2)[0].status == 200
    assert studio.panel("survey")._kept.excerpt.seconds == 20.0


def test_a_sound_of_the_last_run_does_not_come_into_the_next(server, studio, rec, monkeypatch):
    good = checked(studio, rec)["3_good.wav"]
    began, go = slow(monkeypatch)
    click = threading.Thread(target=studio.call, args=("survey.look", [good, None, 1]))
    click.start()
    assert began.wait(20)
    studio.call("survey.run", [LEVEL])
    go.set()
    click.join(20)
    finished(studio)
    assert studio.panel("survey")._kept is None
    assert sound(server, 1)[0].status == 404


def test_the_other_file_of_a_finding(studio, tmp_path):
    whole = noise(40, 1, 6)
    root = tmp_path / "again"
    write(root / "a.wav", whole[:30 * SR])
    write(root / "b.wav", np.concatenate([noise(8, 1, 7), whole[5 * SR:25 * SR]]))
    paths = checked(studio, root, setup={"checks": {"repeats": {"settings": {}}}})
    row = next(r for r in studio.call("survey.rows", ["found"])["rows"])
    (found,) = [f for f in studio.call("survey.findings", [row["path"]])["findings"]
                if f["index"] == row["finding"]]
    here = studio.call("survey.look", [row["path"], row["finding"], 1])
    there = studio.call("survey.look", [row["path"], row["finding"], 2], {"other": True})
    assert there["path"] == found["other"] != here["path"]
    # the page offers the other file, by its name
    assert here["other"] == there["name"] and there["name"] != here["name"]
    assert set(paths.values()) == {here["path"], there["path"]}
    assert there["mark"][0] == pytest.approx(found["other_start"])
    assert there["mark"][1] - there["mark"][0] == pytest.approx(found["end"] - found["start"])
    # the same sound in both
    panel = studio.panel("survey")
    y = panel._kept.excerpt.y[round((there["mark"][0] - there["t0"]) * SR):][:SR]
    studio.call("survey.look", [row["path"], row["finding"], 3])
    x = panel._kept.excerpt.y[round((here["mark"][0] - here["t0"]) * SR):][:SR]
    assert np.abs(np.correlate(x - x.mean(), y - y.mean())[0]) > 0.99 * np.sum((x - x.mean()) ** 2)
    # and each is opened with its own place marked
    for other, look in ((False, here), (True, there)):
        state = studio.call("survey.open_path", [row["path"], row["finding"], other])
        assert state["opened"] and state["name"] == look["name"]
        assert studio.session.selection() == pytest.approx(look["mark"], abs=0.01)
    with pytest.raises(ValueError, match="no other file"):
        studio.call("survey.look", [here["path"], None, 4], {"other": True})


@pytest.mark.parametrize("kind", ["gone", "locked", "shorter", "memory", "other"])
@pytest.mark.parametrize("language", ["en", "zh_TW"])
def test_what_cannot_be_heard_says_why(server, studio, rec, monkeypatch, kind, language):
    studio.call("set_language", [language])
    paths = checked(studio, rec)
    path = paths["1_hot.wav"]
    finding = number(studio, path, "clipped")
    said = WHY[kind]
    if kind == "gone":
        os.remove(path)
    elif kind == "shorter":
        write(Path(path), noise(3, 2))
        said = said.format("3.0")
    elif kind == "other":
        path, finding = paths["4_words.wav"], None
    else:
        def refuse(*a, **k):
            raise {"locked": PermissionError(13, "denied", path), "memory": MemoryError()}[kind]
        monkeypatch.setattr(survey_page, "read_excerpt", refuse)
    got = studio.call("survey.look", [path, finding, 1])
    assert got["why"] == said and "t0" not in got and got["path"] == path
    assert sound(server, 1)[0].status == 404
    shown = i18n.translate(got["why"], language)
    assert (shown == said) == (language == "en")
    for never in ("Error", "rec", ".wav", "\\", "/"):
        assert never not in shown


def test_only_a_file_of_the_run_is_played(studio, rec, tmp_path):
    secret = write(tmp_path / "mine.wav", noise(1))
    checked(studio, rec)
    for name in ("look", "findings", "open_path"):
        with pytest.raises(ValueError, match="not a file of this run"):
            studio.call(f"survey.{name}", [secret])
    with pytest.raises(ValueError, match="not a file of this run"):
        studio.call("survey.to_files", [[secret]])


# ------------------------------------------------------------ the two plots

def plots(server, of=None, **at):
    out = []
    at = {"t0": 0, "t1": 2, "columns": 50, "rows": 32, **({} if of is None else {"of": of}), **at}
    for name in ("peaks", "image"):
        query = "&".join(f"{k}={v}" for k, v in at.items())
        response, body = _get(server, f"/data/{name}?{query}", {"X-Kudio-Token": server.token})
        out.append((response.status, {k: v for k, v in response.getheaders()
                                      if k.startswith("X-")}, body))
    return out


def test_the_plots_of_the_window_know_nothing_of_the_page(server, studio, rec):
    paths = checked(studio, rec)
    assert [kind[1]["X-Kudio-Kind"] for kind in plots(server, "survey")] == ["empty"] * 2
    studio.call("open_files", [[paths["3_good.wav"]]])
    before = plots(server)
    studio.call("survey.look", [paths["1_hot.wav"], number(studio, paths["1_hot.wav"],
                                                           "clipped"), 5])
    assert plots(server) == before == plots(server, "")
    assert [status for status, _, _ in plots(server, "manifest")] == [400, 400]
    assert [status for status, _, _ in plots(server, "x")] == [400, 400]


def test_the_plots_of_the_page_are_of_the_stretch(server, studio, rec):
    hot = checked(studio, rec)["1_hot.wav"]
    got = studio.call("survey.look", [hot, number(studio, hot, "clipped"), 5])
    at = got["mark"][0] - got["t0"]
    waves, picture = plots(server, "survey", t0=at + 0.1, t1=at + 0.9)
    assert waves[1]["X-Kudio-Version"] == picture[1]["X-Kudio-Version"] == "5"
    y = np.frombuffer(waves[2], "<f4").reshape(-1, 2)
    assert y[:, 1].min() > 0.99 and y[:, 0].max() < -0.99       # nothing but the clipped
    assert picture[0] == 200 and len(picture[2]) > 0
    studio.call("survey.look", [hot, None, 6])
    assert plots(server, "survey")[1][1]["X-Kudio-Version"] == "6"


def test_the_picture_is_made_once_for_each_setting(studio, rec, monkeypatch):
    checked(studio, rec)
    panel, made = studio.panel("survey"), []
    image = survey_page.analysis.image
    monkeypatch.setattr(survey_page.analysis, "image",
                        lambda y, sr, settings: made.append(settings) or image(y, sr, settings))
    studio.call("survey.look", [str(rec / "day2" / "3_good.wav"), None, 1])
    studio.call("set_analysis", [], {"log_freq": True})
    first = panel.image()[0]
    assert panel.image()[0] is first and len(made) == 1
    # the frequencies go up evenly here whatever the window has
    assert made[0].log_freq is False
    studio.call("set_analysis", [], {"n_fft": 1024})
    assert panel.image()[0] is not first and made[1].n_fft == 1024


# ------------------------------------------------ what is open for editing

def edited(studio, path):
    """*path* is open with an edit that is not saved, and the playhead is at 2 s."""
    studio.call("open_files", [[path]])
    studio.call("set_selection", [1.0, 1.5])
    studio.call("copy")
    studio.call("set_selection", [3.0, 4.0])
    studio.call("cut")
    studio.call("set_selection", [0.5, 0.75])
    studio.call("seek", [2.0])


def of_the_edit(studio):
    s = studio.session
    state = studio.call("state")
    return (id(s._y), s._sr, len(s._undo), len(s._redo), s.selection(), studio.playhead,
            studio.segment, studio.gain_db, studio.selection_only, str(s.path), state["files"],
            state["unsaved"], studio.version)


def test_looking_at_results_leaves_the_edit_alone(studio, rec):
    paths = checked(studio, rec)
    edited(studio, paths["3_good.wav"])
    before = of_the_edit(studio)
    hot = paths["1_hot.wav"]
    clipped = number(studio, hot, "clipped")
    os.remove(paths["2_hole.wav"])
    for n, (path, finding, more) in enumerate((
            (hot, clipped, {}), (paths["3_good.wav"], None, {}), (hot, clipped, {"channel": 1}),
            (hot, clipped, {"channel": "mean"}), (paths["2_hole.wav"], None, {}),
            (paths["4_words.wav"], None, {})), 1):
        got = studio.call("survey.look", [path, finding, n], more)
        assert ("why" in got) == (n > 4)
        assert of_the_edit(studio) == before, n
    studio.call("stop")
    assert of_the_edit(studio) == before
    # and what is pasted with no place marked goes to where the playhead was
    studio.call("clear_selection")
    y = studio.session._y.copy()
    clip = kudio.file_load(paths["3_good.wav"], sr=None)[0][3 * SR:4 * SR]
    studio.call("paste")
    now = studio.session._y
    assert len(now) > len(y)
    at = 2 * SR + len(clip) // 2 - round(studio.session.crossfade_ms * SR / 1000)
    assert now[at] == pytest.approx(clip[len(clip) // 2], abs=1e-6)
    assert np.array_equal(now[:2 * SR - SR // 10], y[:2 * SR - SR // 10])


def test_what_plays_in_the_editor_stops_and_the_page_hears_of_it(studio, rec):
    paths = checked(studio, rec)
    edited(studio, paths["3_good.wav"])
    studio.call("clear_selection")
    studio.call("play")
    assert studio.player.playing
    drain = _events(studio)
    studio.call("survey.look", [paths["1_hot.wav"], None, 1])
    assert not studio.player.playing
    (stopped,) = [e for e in drain() if e["type"] == "playback"]
    assert stopped["playing"] is False and 2.0 <= stopped["position"] < 10
    assert studio.playhead == stopped["position"]


# ------------------------------------------------------------------ onward

def test_a_finding_is_opened_for_editing_with_its_place_marked(studio, rec):
    hole = checked(studio, rec)["2_hole.wav"]
    first = studio.call("survey.rows", ["dropouts"])["rows"][0]
    assert first["path"] == hole
    state = studio.call("survey.open_path", [hole, first["finding"]])
    assert state["name"] == "2_hole.wav" and hole in [f["path"] for f in state["files"]]
    assert studio.session.selection() == pytest.approx((5.0, 6.0), abs=0.05)
    # as it is, without one
    studio.call("survey.open_path", [hole])
    assert studio.session.selection() is None


def test_a_file_that_does_not_open_is_not_said_to_be(studio, rec):
    hole = checked(studio, rec)["2_hole.wav"]
    os.remove(hole)
    assert studio.call("survey.open_path", [hole])["opened"] is False


def test_a_moment_is_where_the_playhead_goes(studio, rec):
    paths = checked(studio, rec)
    hot = paths["1_hot.wav"]
    studio.call("survey.open_path", [hot, number(studio, hot, "clipped")])
    assert studio.playhead == pytest.approx(40, abs=0.01)
    assert studio.session.selection() is None


def test_the_files_go_into_the_list_in_the_order_they_are_shown_in(studio, rec):
    paths = checked(studio, rec)
    shown = [paths["3_good.wav"], paths["1_hot.wav"]]
    state = studio.call("survey.to_files", [shown])
    assert [f["path"] for f in state["files"]] == shown and state["name"] == "3_good.wav"
    assert state["put"]
    state = studio.call("survey.to_files", [[]])
    assert [f["path"] for f in state["files"]] == shown and not state["put"]
    # one that is only mentioned, because its kind is not looked at, would not open either
    (left,) = [r["path"] for r in studio.call("survey.rows", ["not checked"])["rows"]]
    assert left.endswith(".m4a")
    state = studio.call("survey.to_files", [[left, *shown]])
    assert [f["path"] for f in state["files"]] == shown


def test_the_timeline_marks_what_was_found(studio, rec):
    checked(studio, rec)
    line = studio.call("survey.timeline", ["Peak", "modified"])
    flags = {Path(p).name: f for s in line["series"] for p, f in zip(s["paths"], s["flags"])}
    assert flags == {"1_hot.wav": True, "2_hole.wav": True, "3_good.wav": False}
    assert len(studio.call("survey.spectra")["series"]) == 2


# -------------------------------------------------------------------- save

def saved(studio, *what):
    drain = _events(studio)
    assert studio.call("survey.save", what)["busy"]
    finished(studio)
    (event,) = [e for e in drain() if e["type"] == "panel" and "saved" in e]
    assert event["info"]["busy"] is False
    return event["saved"]


def test_the_results_are_saved(studio, rec, tmp_path):
    paths = checked(studio, rec)
    out = tmp_path / "out"
    out.mkdir()
    got = saved(studio, str(out), ["csv", "findings", "sha256"])
    assert got["written"] == ["survey.csv", "survey_folders.csv", "survey_findings.csv",
                              "survey.sha256"]
    assert (got["folder"], got["base"], got["sums_base"]) == (str(out), str(rec), str(rec))
    page = [r["name"] for r in studio.call("survey.rows")["rows"]]
    sums = read_sums(str(out / "survey.sha256"))[0]
    assert [n for _, n in sums] == page and len(paths) == 5
    with open(out / "survey_findings.csv", encoding="utf-8-sig", newline="") as f:
        assert {r["file"] for r in csv.DictReader(f)} <= {*page, "day2/notes.m4a"}
    assert "sums_base" not in saved(studio, str(out), ["csv"])
    with pytest.raises(ValueError, match="cannot save pdf"):
        studio.call("survey.save", [str(out), ["pdf"]])


def to_save(studio, rec, out, *outputs):
    """A run that is to save *outputs* in *out*, and what it came to."""
    studio.call("survey.choose", ["folder", [str(rec)]])
    assert studio.call("survey.run", [{**LEVEL, "outputs": outputs}, [], str(out)])["started"]
    return finished(studio)


def test_what_was_ticked_is_saved_by_the_window(studio, rec, tmp_path):
    """With no page there. The one that comes next hears what the run came to, and is told of
    the files however late it is."""
    out, drain = tmp_path / "out", _events(studio)
    out.mkdir()
    info = to_save(studio, rec, out, "csv")
    assert (info["saved"]["folder"], info["saved"]["written"]) == (
        str(out), ["survey.csv", "survey_folders.csv"])
    assert sorted(os.listdir(out)) == info["saved"]["written"]
    assert info["run"]["over"] and studio.call("first_page")["check"]
    begun, over, kept = [e for e in drain() if e["type"] == "panel" and "info" in e]
    assert not begun["info"]["run"]["over"]
    # no moment in between, in which a page would say that nothing is to be saved
    assert over["info"]["busy"] and over["info"]["run"]["over"] and over["info"]["result"]
    assert over["info"]["saved"] is None and kept["saved"] == info["saved"]
    studio.call("survey.heard", [info["run"]["number"] - 1])
    assert studio.panel("survey").info()["run"]
    studio.call("survey.heard", [info["run"]["number"]])
    last = studio.call("survey.describe")
    assert last["run"] is None and last["saved"] == info["saved"]
    assert not studio.call("first_page")["check"]
    # the next one has nothing ticked, and what is said is not of the one before
    checked(studio, rec)
    assert finished(studio)["saved"] is None and len(os.listdir(out)) == 2


def test_a_stop_as_the_run_ends_goes_for_its_files_too(studio, rec, tmp_path, monkeypatch):
    out, run = tmp_path / "out", survey_page.run_checks
    out.mkdir()

    def ends(*a, **k):
        results = run(*a, **k)
        studio.panel("survey").stop("job")
        return results
    monkeypatch.setattr(survey_page, "run_checks", ends)
    info = to_save(studio, rec, out, "csv")
    assert not info["result"]["stopped"] and not info["busy"]
    assert info["saved"] == {"why": NOT_SAVED["stopped"]} and not os.listdir(out)


def test_a_run_that_was_stopped_says_that_its_files_were_not_saved(studio, rec, tmp_path,
                                                                   monkeypatch):
    """To each page, also one that is loaded later; and not with nothing ticked."""
    run, out = survey_page.run_checks, tmp_path / "out"
    out.mkdir()
    monkeypatch.setattr(survey_page, "run_checks",
                        lambda *a, **k: run(*a, **{**k, "stop": lambda: True}))
    info = to_save(studio, rec, out, "csv")
    assert info["result"]["stopped"] and info["saved"] == {"why": NOT_SAVED["no end"]}
    assert not os.listdir(out)
    assert to_save(studio, rec, out)["saved"] is None


def test_outputs_that_there_are_not_are_known_before_the_run(studio, rec, tmp_path):
    studio.call("survey.choose", ["folder", [str(rec)]])
    with pytest.raises(ValueError, match="cannot save pdf"):
        studio.call("survey.run", [{**LEVEL, "outputs": ["pdf"]}, [], str(tmp_path)])
    assert not studio.panel("survey").busy


def test_a_recorder_without_a_clock_does_not_stop_the_tables(studio, rec, tmp_path):
    os.utime(rec / "day1" / "1_hot.wav", (-1e6, -1e6))
    checked(studio, rec)
    assert saved(studio, str(tmp_path), ["csv"])["written"] == ["survey.csv", "survey_folders.csv"]
    with open(tmp_path / "survey.csv", encoding="utf-8-sig", newline="") as f:
        times = {Path(r["path"]).name: r["modified"] for r in csv.DictReader(f)}
    # the last is what is not looked at, of which only that is known
    assert len(times) == 5 and times["2_hole.wav"] and times["notes.m4a"] == ""
    line = studio.call("survey.timeline", ["Peak", "modified"])
    if os.name == "nt":             # there is no date before 1970 there
        assert times["1_hot.wav"] == "" and "1 without a time" in line["summary"]


def test_the_sentences_that_are_saved_are_in_the_language_of_the_window(studio, rec, tmp_path):
    checked(studio, rec)
    studio.call("set_language", ["zh_TW"])
    saved(studio, str(tmp_path), ["findings"])
    with open(tmp_path / "survey_findings.csv", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows and all(any("\u4e00" <= c <= "\u9fff" for c in r["text"]) for r in rows)
    assert {r["verdict"] for r in rows} == {"unusable", "look", "note", "not checked"}


def test_what_is_not_saved_says_why(studio, rec, tmp_path, monkeypatch):
    checked(studio, rec)
    assert saved(studio, str(tmp_path / "none"), ["csv"]) == {"why": NOT_SAVED["other"]}
    drain = _events(studio)
    for error, why in ((PermissionError(13, "denied", str(tmp_path)), "locked"),
                       (ValueError("no such thing"), "other")):
        def refuse(*a, **k):
            raise error
        monkeypatch.setattr(survey_page.Report, "save", refuse)
        assert saved(studio, str(tmp_path), ["csv"]) == {"why": NOT_SAVED[why]}
    # and no check has failed
    assert not [e for e in drain() if e["type"] == "message" and "failed" in e["text"]]
    for text in NOT_SAVED.values():
        assert text in zh_TW.MESSAGES


def test_the_saving_can_be_stopped_and_leaves_nothing(studio, rec, tmp_path, monkeypatch):
    checked(studio, rec)
    out = tmp_path / "out"
    out.mkdir()
    real = survey_page.Report.save
    began, go = threading.Event(), threading.Event()

    def save(self, folder, outputs, say, tick, halt):
        def waits(done, total, name):
            if done == 1:
                began.set()
                assert go.wait(20)
            tick(done, total, name)
        return real(self, folder, outputs, say, waits, halt)
    monkeypatch.setattr(survey_page.Report, "save", save)
    drain = _events(studio)
    studio.call("survey.save", [str(out), ["csv", "sha256"]])
    assert began.wait(20)
    studio.call("survey.stop")
    go.set()
    finished(studio)
    assert [e["saved"] for e in drain() if e["type"] == "panel" and "saved" in e] == [
        {"why": NOT_SAVED["stopped"]}]
    assert os.listdir(out) == []
