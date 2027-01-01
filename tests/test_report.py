# -*- coding: utf-8 -*-
"""What a run of the checks came to: its lines, its table, and the files it is saved as."""
from __future__ import annotations

import csv
import math
import os
import re
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

import kudio
from kudiostudio import i18n, session
from kudiostudio.locales import zh_TW
from kudiostudio.tools import report as reports
from kudiostudio.tools import survey
from kudiostudio.tools.checks import (Checked, Finding, Outcome, Results, Stopped, Take,
                                      run_checks)
from kudiostudio.tools.recordings import (Changed, Dropouts, Format, Join, Level, Speech, Tones,
                                          Unlike, read_sums)
from kudiostudio.tools.report import Report
from plain_survey import run_survey, write_csv

SR = 8000
BASE = os.path.abspath(os.sep + "rec")


def at(name):
    return os.path.join(BASE, *name.split("/"))


def one(name, *findings, values=None, seconds=10.0, problems=(), done=True, totals=None,
        codes=("level", "dropouts")):
    """A file as `run_checks` leaves it. *findings* are (name, verdict) and more."""
    found = [Finding(*n.split("."), verdict, f"{n} of {name}", **more)
             for n, verdict, more in (f if len(f) == 3 else (*f, {}) for f in findings)]
    outcomes = {code: Outcome(tuple(f for f in found if f.check == code), dict(
        (values or {}).get(code, {})), dict((totals or {}).get(code, {})), done)
        for code in codes}
    for code, o in outcomes.items():
        for f in o.findings:
            o.totals.setdefault(f.kind, sum(g.kind == f.kind for g in o.findings))
    info = seconds and kudio.AudioInfo(SR, 1, int(seconds * SR), seconds, None)
    return Checked(Take(0, at(name), info or None, 1e9, 100),
                   [Finding("file", kind, verdict, f"{kind} of {name}")
                    for kind, verdict in problems], outcomes)


def report(*files, late=(), others=(), checks=(Level, Dropouts), about=None, verdicts=None,
           stopped=False):
    paths = [c.take.path for c in files] + [at(n) for n in late]
    return Report(BASE, paths, [at(n) for n in others], [c() for c in checks],
                  Results(list(files), about or {}, stopped), 12.34, verdicts)


def listed(rep, *how):
    return [(r["name"], r["verdict"]) for r in rep.rows(*how)["rows"]]


def cells(rep, column, *how):
    got = rep.rows(*how)
    return [r["cells"][got["columns"].index(column)] for r in got["rows"]]


# -------------------------------------------------------------------- the lines

def several():
    return report(one("1.wav"), one("2.wav", ("level.quiet", "look")),
                  one("day/3.wav", ("level.pauses", "look", {"start": 3.0}),
                      ("dropouts.gap", "look", {"start": 1.5})),
                  one("4.wav", seconds=None, problems=[("unreadable", "unusable")]),
                  one("5.wav", ("level.short", "unsure")), one("6.wav", ("level.lossy", "note")),
                  late=["7.wav"], others=["b.M4A"], stopped=True)


def test_the_worst_comes_first_and_then_the_order_of_the_files():
    rep = several()
    assert listed(rep, "found") == [("4.wav", "unusable"), ("2.wav", "look"),
                                    ("day/3.wav", "look"), ("5.wav", "unsure")]
    assert listed(rep, "pass") == [("1.wav", "pass"), ("6.wav", "pass")]
    assert [name for name, _ in listed(rep, "all")] == [
        "1.wav", "2.wav", "day/3.wav", "4.wav", "5.wav", "6.wav"]


def test_the_lines_do_not_go_through_all_that_was_found(monkeypatch):
    """With a hundred findings in each of 2,000 files the window stood still for it."""
    whole = [r for which in ("all", "found") for r in several().rows(which)["rows"]]
    monkeypatch.setattr(Report, "_said", None)
    assert [r for which in ("all", "found") for r in several().rows(which)["rows"]] == whole


def test_a_line_has_the_finding_that_its_verdict_goes_by():
    rows = {r["name"]: r for r in several().rows("all")["rows"]}
    third = rows["day/3.wav"]
    # the second that was found, and the first in the file of those that count as much
    assert (third["text"], third["finding"], third["start"], third["more"]) == (
        "dropouts.gap of day/3.wav", 1, 1.5, 1)
    assert third["path"] == at("day/3.wav") and third["seconds"] == 10.0
    # nothing to play in one that did not open
    assert (rows["4.wav"]["text"], rows["4.wav"]["seconds"]) == ("unreadable of 4.wav", None)
    assert [rows["1.wav"][k] for k in ("text", "finding", "start", "more")] == ["", None, None, 0]
    # a note does not make it fail, and is there to read
    assert rows["6.wav"]["text"] == "level.lossy of 6.wav"


def test_every_file_that_was_not_checked_says_why():
    rep = report(one("1.wav"), one("2.wav", done=False), late=["3.wav"], others=["b.M4A"],
                 stopped=True)
    got = rep.rows("not checked")["rows"]
    assert [(r["name"], r["text"]) for r in got] == [
        ("2.wav", "None of the chosen checks applies to this file."),
        ("3.wav", "Stopped before this file's turn."), ("b.M4A", ".m4a files are not looked at.")]
    assert {r["seconds"] for r in got} == {None}
    assert listed(rep, "all") == [("1.wav", "pass")]
    assert rep.summary()["verdicts"]["not checked"] == 3


def test_what_was_not_checked_is_sorted_by_its_name_only():
    """It has no figures, and an arrow at a heading would say that it is in their order."""
    rep = report(one("1.wav"), others=["a.m4a", "b.m4a"])
    for asked, column, names in ((("Peak",), "", ["a.m4a", "b.m4a"]),
                                 (("File",), "File", ["a.m4a", "b.m4a"]),
                                 (("File", True), "File", ["b.m4a", "a.m4a"])):
        assert rep.rows("not checked", *asked)["column"] == column
        assert [name for name, _ in listed(rep, "not checked", *asked)] == names
    assert rep.rows("all", "Peak")["column"] == "Peak"


def test_what_was_chosen_and_is_not_there_is_among_the_unchecked():
    lost = {at("day 2"): "gone", at("day 3/in"): "shut", at("day 4"): "bare"}
    rep = Report(BASE, [at("1.wav")], [at("b.m4a")], [Level()],
                 Results([one("1.wav")], {}, False), 1.0, None, lost)
    got = rep.rows("not checked")["rows"]
    assert [(r["name"], r["text"]) for r in got] == [
        ("day 2", reports.UNSEEN["gone"]), ("day 3/in", reports.UNSEEN["shut"]),
        ("day 4", reports.UNSEEN["bare"]), ("b.m4a", ".m4a files are not looked at.")]
    assert rep.summary()["verdicts"]["not checked"] == 4 and rep.summary()["files"] == 1
    assert {f["which"]: f["files"] for f in rep.filters()}["not checked"] == 4


def test_the_top_of_the_page():
    missing = Finding("changed", "gone", "look", "c.wav is in the list and not here.")
    top = report(one("1.wav"), one("2.wav", ("level.quiet", "look")), late=["3.wav"],
                 about={"changed": Outcome((missing,))}, stopped=True).summary()
    assert (top["files"], top["checks"], top["seconds"], top["stopped"]) == (2, 2, 12.3, True)
    assert top["verdicts"] == {"pass": 1, "look": 1, "unusable": 0, "unsure": 0, "not checked": 1}
    assert [(f["check"], f["verdict"], f["text"]) for f in top["about"]] == [
        ("changed", "look", "c.wav is in the list and not here.")]


def test_what_stop_left_undone_is_no_other_place_in_a_file(tmp_path):
    """The top of the page says it once for all of them. What is saved has it for each."""
    left = ("dropouts.stopped", "unsure")
    rep = report(one("1.wav", ("level.quiet", "look", {"channel": 1}), left),
                 one("2.wav", ("level.lossy", "note"), left), one("3.wav", left), stopped=True)
    rep.results.undone = ["Dropouts and silent channels"]
    assert rep.summary()["undone"] == ["Dropouts and silent channels"]
    rows = rep.rows("all")["rows"]
    assert [(r["text"], r["more"]) for r in rows] == [
        ("level.quiet of 1.wav", 0), ("dropouts.stopped of 2.wav", 1),
        ("dropouts.stopped of 3.wav", 0)]
    assert [[f["kind"] for f in rep.findings(r["path"])["findings"]] for r in rows] == [
        ["quiet"], ["stopped", "lossy"], ["stopped"]]
    # which channel it is of, and of how many
    assert [(r["channel"], r["channels"]) for r in rows] == [(1, 1), (None, 1), (None, 1)]
    rep.save(str(tmp_path), ["findings"])
    with open(tmp_path / "survey_findings.csv", encoding="utf-8-sig", newline="") as f:
        assert [r["file"] for r in csv.DictReader(f) if r["kind"] == "stopped"] == [
            "1.wav", "2.wav", "3.wav"]


def test_what_the_user_makes_of_a_finding_moves_the_file():
    rep = several()
    rep.verdicts = {"dropouts.gap": "note", "level.quiet": "unusable", "level.short": "unusable"}
    assert listed(rep, "found") == [("2.wav", "unusable"), ("4.wav", "unusable"),
                                    ("day/3.wav", "look"), ("5.wav", "unsure")]
    third = rep.rows("found")["rows"][2]
    assert (third["text"], third["finding"]) == ("level.pauses of day/3.wav", 0)
    assert rep.summary()["verdicts"]["unusable"] == 2


def test_all_that_was_found_in_a_file():
    c = one("1.wav", ("level.quiet", "look"), ("level.clipped", "look", {
        "start": 2.0, "channel": 1, "value": -math.inf}), totals={"level": {"clipped": 1234}},
        problems=[("short", "look")])
    rep = report(c, one("2.wav"), verdicts={"level.clipped": "unusable"})
    got = rep.findings(at("1.wav"))
    assert [(f["kind"], f["verdict"], f["index"]) for f in got["findings"]] == [
        ("clipped", "unusable", 2), ("short", "look", 0), ("quiet", "look", 1)]
    # the number leads back to it whatever the order
    assert [rep.finding(at("1.wav"), f["index"]).kind for f in got["findings"]] == [
        "clipped", "short", "quiet"]
    assert got["totals"] == {"file.short": 1, "level.quiet": 1, "level.clipped": 1234}
    assert (got["findings"][0]["channel"], got["findings"][0]["value"]) == (1, None)
    assert "detail" in got["findings"][0]
    # what each is called, for where there is no room for all that it says
    assert [f["label"] for f in got["findings"]] == [
        "Clipped", "Shorter than it says", "Very quiet"]
    assert [rep.rows("all")["rows"][0][k] for k in ("more", "label")] == [1235, "Clipped"]
    assert rep.findings(at("2.wav")) == {"findings": [], "totals": {}}
    for index in (3, -1):
        with pytest.raises(ValueError, match="no finding"):
            rep.finding(at("1.wav"), index)


def test_a_file_that_would_not_open_is_one_finding_and_not_one_for_each_check(tmp_path):
    (tmp_path / "words.wav").write_text("not a recording")
    rep = ran(tmp_path, [str(tmp_path / "words.wav")], Level, Dropouts, Tones)
    (row,) = rep.rows("found")["rows"]
    assert (row["more"], row["cells"][-1], row["finding"]) == (0, "1", 0)
    got = rep.findings(row["path"])
    assert [f["kind"] for f in got["findings"]] == ["unreadable"]
    assert row["detail"] == got["findings"][0]["detail"] != ""
    assert got["totals"] == {"file.unreadable": 1}
    assert {f["which"] for f in rep.filters()} == {
        "all", "found", "unusable", "file", "file.unreadable"}


def test_a_check_that_came_to_nothing_is_counted_and_saved(tmp_path):
    y = noise(3)
    y[SR] = np.nan
    sf.write(str(tmp_path / "a.wav"), y, SR, subtype="FLOAT")
    with pytest.warns(UserWarning, match="not finite"):
        rep = ran(tmp_path, [str(tmp_path / "a.wav")], Level, Tones)
    (row,) = rep.rows("found")["rows"]
    assert (row["verdict"], row["more"], row["cells"][-1]) == ("unusable", 2, "3")
    assert rep.findings(row["path"])["totals"] == {
        "file.not-finite": 1, "level.damaged": 1, "tones.damaged": 1}
    rep.save(str(tmp_path), ["findings"])
    assert [(r["check"], r["kind"], r["verdict"]) for r in table(
        tmp_path / "survey_findings.csv")] == [
        ("file", "not-finite", "unusable"), ("level", "damaged", "unsure"),
        ("tones", "damaged", "unsure")]


# -------------------------------------------------------------------- the table

def test_the_columns_are_those_of_the_checks_that_ran():
    assert several().rows()["columns"] == ["File", "Rate", "Seconds", "Peak", "Clipped",
                                           "Full scale", "Flat tops", "Grid bits",
                                           "Band limit", "Findings"]
    assert report(one("1.wav"), checks=[Format]).rows()["columns"] == [
        "File", "Rate", "Seconds", "Findings"]
    assert report(checks=[Join, Tones, Speech]).rows()["columns"] == [
        "File", "Rate", "Seconds", "Lines", "Comb", "Voice", "Join", "Findings"]


def test_a_cell_that_nobody_measured_is_blank():
    """A 0 would read as measured."""
    rep = report(one("1.wav", values={"level": {"peak_dbfs": -3.0, "clipped": 0}}),
                 one("2.wav"), one("3.wav", seconds=None, problems=[("unreadable", "unusable")]))
    first, second, third = (r["cells"] for r in rep.rows()["rows"])
    assert first == ["1.wav", "8000", "10.00", "-3.0", "0", "", "", "", "", "0"]
    assert second == ["2.wav", "8000", "10.00", "", "", "", "", "", "", "0"]
    assert third == ["3.wav", "", "", "", "", "", "", "", "", "1"]


def test_the_table_goes_by_what_was_judged():
    """The clipped samples of each channel, and not of their average, which has none of
    them; and the seam that `Join` goes by."""
    found = one("2.wav", ("level.clipped", "look"), ("join.seam", "look"), values={
        "level": {"clipped": 0, "clipped_by_channel": (0, 3120)},
        "join": {"join_ratio": 7.0, "repeats": False, "seam_ratio": 14.0}},
        codes=("level", "join"))
    again = one("3.wav", ("join.again", "look"), values={
        "join": {"join_ratio": 1.0, "repeats": True, "seam_ratio": 1.0}}, codes=("level", "join"))
    # a repeat to the survey, which is none to the check
    not_again = one("4.wav", values={
        "join": {"join_ratio": 1.0, "repeats": True, "seam_ratio": 1.5}}, codes=("level", "join"))
    # the first of another recording has the figures, and was not judged
    another = one("5.wav", values={"level": {"clipped": 2}}, codes=("level",))
    another.outcomes["join"] = Outcome(values={"seam_ratio": 40.0, "join_ratio": 9.0}, done=False)
    rep = report(found, again, not_again, another, checks=[Level, Join])
    assert cells(rep, "Clipped") == ["3120", "", "", "2"]
    assert cells(rep, "Join") == ["×14.0", "repeat", "×1.5", "—"]
    assert cells(rep, "File", "all", "Clipped") == ["2.wav", "5.wav", "3.wav", "4.wav"]
    assert cells(rep, "File", "all", "Join") == ["3.wav", "2.wav", "4.wav", "5.wav"]
    assert cells(rep, "File", "level.clipped") == ["2.wav"]


def test_a_column_goes_both_ways_and_what_is_blank_stays_last():
    rep = report(*(one(f"{i}.wav", values={"level": {"peak_dbfs": v} if v else {}}, seconds=s)
                   for i, v, s in ((1, -9.0, 5.0), (2, None, 7.0), (3, -3.0, None),
                                   (10, -6.0, 6.0))))
    assert cells(rep, "File", "all", "Peak") == ["3.wav", "10.wav", "1.wav", "2.wav"]
    assert cells(rep, "File", "all", "Peak", False) == ["1.wav", "10.wav", "3.wav", "2.wav"]
    assert cells(rep, "File", "all", "Seconds") == ["2.wav", "10.wav", "1.wav", "3.wav"]
    # the names by their numbers, as the files are
    assert cells(rep, "File", "all", "File") == ["1.wav", "2.wav", "3.wav", "10.wav"]
    assert cells(rep, "File", "all", "File", True) == ["10.wav", "3.wav", "2.wav", "1.wav"]
    for column, down in (("Peak", True), ("File", False), ("", False)):
        got = rep.rows("all", column)
        assert (got["column"], got["descending"]) == (column, down)
    with pytest.raises(ValueError, match="no column 'Voice'"):
        rep.rows("all", "Voice")


def test_the_filters_are_what_there_is():
    rep = several()
    assert [(f["which"], f["files"]) for f in rep.rows()["filters"]] == [
        ("all", 6), ("found", 4), ("unusable", 1), ("look", 2), ("unsure", 1), ("pass", 2),
        ("not checked", 2), ("file", 1), ("file.unreadable", 1), ("level", 4),
        ("level.quiet", 1), ("level.lossy", 1), ("level.pauses", 1), ("level.short", 1),
        ("dropouts", 1), ("dropouts.gap", 1)]
    for f in rep.filters():
        assert len(listed(rep, f["which"])) == f["files"], f
        assert f["label"] in zh_TW.MESSAGES, f
    # one of another run finds nothing, and one that never was is a mistake
    assert listed(rep, "speech.speech") == []
    with pytest.raises(ValueError, match="no filter 'loud'"):
        rep.rows("loud")


# -------------------------------------------------------------------- to files

def noise(seconds, channels=1, seed=0):
    y = 0.05 * np.random.default_rng(seed).standard_normal((round(seconds * SR), channels))
    return np.round(y * 32768) / 32768


def recorded(root, **files):
    paths = []
    for i, (name, y) in enumerate(files.items()):
        path = root / f"{name.replace('__', '/')}.wav"
        path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(path), y, SR, subtype="PCM_16")
        paths.append(str(path))
    return paths


def ran(root, paths, *checks, others=(), lost=None, **more):
    made = [c if isinstance(c, (Level, Changed, Format)) else c() for c in checks]
    return Report(str(root), paths, others, made, run_checks(paths, made, **more), 1.0, lost=lost)


def table(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def test_the_old_columns_are_what_they_were(tmp_path):
    """A program that reads the CSV of 2.4 finds in it what it found."""
    clipped = np.clip(20 * noise(3, 2, 1), -1, 1)
    clipped[:, 1] = noise(3, 1, 2)[:, 0]
    whole = noise(4, 1, 3)
    paths = recorded(tmp_path, a_1=whole[:2 * SR], a_2=whole[2 * SR:], b=clipped)
    (tmp_path / "out").mkdir()
    write_csv(run_survey(paths, voice=True, seams=True), str(tmp_path / "old.csv"))
    ran(tmp_path, paths, Level, Tones, Speech, Join).save(str(tmp_path / "out"), ["csv"])
    old, new = table(tmp_path / "old.csv"), table(tmp_path / "out" / "survey.csv")
    assert [*old[0]] == list(survey.CSV_FIELDS) and [*new[0]] == [
        *survey.CSV_FIELDS, "seam_ratio", "verdict", "clipped_by_channel", "not_run",
        "channels", "peak_dbfs_by_channel", "rms_dbfs_by_channel", "full_scale_by_channel",
        "grid_bits_by_channel", "band_edge_hz_by_channel", "flat_tops", "first_flat_top",
        "flat_tops_by_channel", "same_channels", "same_gain_db", "same_delay", "same_inverted",
        "lufs", "unlike", "loudness_off", "floor_off", "snr_off", "spectrum_off",
        "spectrum_off_hz", "spectrum_off_db",
        "noise_dbfs", "snr_db", "noise_low_dbfs", "noise_mid_dbfs", "noise_high_dbfs",
        "noise_reason", "changes", "change_at", "noise_before", "noise_after", "voice_before",
        "voice_after"]
    for was, row in zip(old, new):
        # the first of a folder is joined to nothing: 2.4 said nan and False of it
        skip = {"join_ratio", "repeats"} if row["join_ratio"] == "" else set()
        assert {k: v for k, v in was.items() if k not in skip} == {
            k: row[k] for k in was if k not in skip}
    assert len(old) == len(new) == 3
    stereo = new[2]
    assert (stereo["clipped"], stereo["verdict"]) == (old[2]["clipped"], "look")
    left, right = map(int, stereo["clipped_by_channel"].split())
    assert left > 1000 and right == 0
    # what was found is no reason for having no answer
    assert stereo["not_run"].startswith("join: ") and "; " not in stereo["not_run"]
    assert float(new[1]["seam_ratio"]) < 2


def test_the_rate_that_the_average_points_to_is_not_said_of_a_channel():
    (row,) = report(one("1.wav", values={"level": {
        "band_limited": True, "band_edge_hz": 1990.0, "source_rates": (4000,),
        "band_edge_hz_by_channel": (1990.0, math.nan)}})).rows("all", "", None, True)["rows"]
    assert row["cells"][8] == "1990 Hz (4000 Hz)"
    assert [cells[8] for cells in row["each"]] == ["1990 Hz", "none"]


@pytest.mark.parametrize("full", [True, False])
def test_each_channel_has_a_line_as_its_own_file_would_have(tmp_path, full):
    """In the columns that it has a figure for, and only when it is asked for."""
    y = noise(3, 2, 1)
    y[:, 0] = np.clip(40 * y[:, 0], -1, 1)
    y[:, 1] = np.fft.irfft(np.fft.rfft(y[:, 1]) * (np.arange(len(y) // 2 + 1) < 1.1 * len(y) / 8))
    paths = recorded(tmp_path, both=y, left=y[:, :1], right=y[:, 1:])
    rep = ran(tmp_path, paths, Level({"every_channel": full}))
    asked = ("all", "Clipped", None, True)
    both, left, right = sorted(rep.rows(*asked)["rows"], key=lambda row: row["name"])
    assert left["each"] == right["each"] == []
    columns = rep.columns()
    there = ["Peak", "Clipped", "Flat tops",
             *(["Full scale", "Grid bits", "Band limit"] if full else [])]
    assert both["each"] == [[cell if column in there else "" for column, cell in
                             zip(columns, row["cells"])] for row in (left, right)]
    stops = columns.index("Band limit")
    assert left["cells"][stops] == "none" and re.fullmatch(r"1[01]\d\d Hz", right["cells"][stops])
    assert not any("each" in row for row in rep.rows("all", "Clipped")["rows"])
    # 80 000 lines take half a second to make, and a click on a heading is no reason to
    again = next(row for row in rep.rows("all", "File", None, True)["rows"]
                 if row["name"] == both["name"])
    assert again["each"] is both["each"]
    # one of the other checks has no figures of a channel, and what was not read has none
    (tmp_path / "shut.wav").write_bytes(b"not a recording at all")
    for got in (ran(tmp_path, paths[:1], Tones),
                ran(tmp_path, [str(tmp_path / "shut.wav")], Level())):
        assert [row["each"] for row in got.rows(*("all", "", None, True))["rows"]] == [[]]


def test_the_figures_of_each_channel_are_in_their_order(tmp_path):
    """One that has no figure keeps its place."""
    y = noise(3, 2, 1)
    y[:, 0] = np.clip(40 * y[:, 0], -1, 1)
    low = np.fft.irfft(np.fft.rfft(y[:, 1]) * (np.arange(len(y) // 2 + 1) < 1.5 * len(y) / 8))
    y[:, 1] = low
    paths = recorded(tmp_path, a=y, b=y[:, :1])
    (tmp_path / "c.wav").write_bytes(b"not a recording at all")
    for full, name in ((True, "full"), (False, "fast")):
        (tmp_path / name).mkdir()
        ran(tmp_path, [*paths, str(tmp_path / "c.wav")], Level({"every_channel": full})).save(
            str(tmp_path / name), ["csv"])
    two, one, shut = table(tmp_path / "full" / "survey.csv")
    assert [row["channels"] for row in (two, one, shut)] == ["2", "1", ""]
    each = {k: v.split() for k, v in two.items() if k.endswith("_by_channel")}
    assert len(each) == 7 and {len(v) for v in each.values()} == {2}
    assert each["peak_dbfs_by_channel"][0] == "0.0" and each["full_scale_by_channel"][1] == "0"
    edge = each["band_edge_hz_by_channel"]
    assert edge[0] == "nan" and float(edge[1]) == pytest.approx(1500, abs=60)
    assert not [k for row in (one, shut) for k, v in row.items() if v and "_by_channel" in k]
    two = table(tmp_path / "fast" / "survey.csv")[0]
    assert [k for k, v in two.items() if v and "_by_channel" in k] == [
        "clipped_by_channel", "peak_dbfs_by_channel", "rms_dbfs_by_channel",
        "flat_tops_by_channel"]


def test_what_was_turned_down_and_what_is_there_twice_are_in_the_table_and_the_files(tmp_path):
    down = 0.5 * np.clip(40 * noise(3, 1, 1), -1, 1)
    hiss = noise(3, 1, 2)
    paths = recorded(tmp_path, a=np.hstack([hiss, down]), b=np.hstack([hiss, -hiss / 2]),
                     c=down, d=hiss / 100)
    rep = ran(tmp_path, paths, Level)
    counts = cells(rep, "Flat tops")
    assert int(counts[0]) == int(counts[2]) > 500 and (counts[1], counts[3]) == ("0", "—")
    assert cells(rep, "File", "all", "Flat tops")[2:] == ["b.wav", "d.wav"]
    assert cells(rep, "File", "level.flat") == ["a.wav", "c.wav"]
    each = rep.rows("all", "", None, True)["rows"][0]["each"]
    assert [line[rep.columns().index("Flat tops")] for line in each] == ["0", counts[0]]
    rep.save(str(tmp_path), ["csv", "findings"])
    a, b, c, d = table(tmp_path / "survey.csv")
    assert [row["flat_tops"] for row in (a, b, c, d)] == [counts[0], "0", counts[2], "nan"]
    assert a["flat_tops_by_channel"] == f"0 {counts[0]}" and c["flat_tops_by_channel"] == ""
    assert 0 <= float(a["first_flat_top"]) < 0.1 and b["first_flat_top"] == ""
    assert [row["same_channels"] for row in (a, b, c, d)] == ["False", "True", "", ""]
    assert (b["same_delay"], b["same_inverted"], a["same_delay"]) == ("0", "True", "")
    assert float(b["same_gain_db"]) == pytest.approx(-6.02, abs=0.05)
    found = [(r["file"], r["kind"], r["channel"], r["value"]) for r in table(
        tmp_path / "survey_findings.csv") if r["kind"].startswith(("flat", "same"))]
    assert found[0] == ("a.wav", "flat", "2", counts[0])
    assert [f[:3] for f in found[1:]] == [
        ("b.wav", "same-inverted", ""), ("c.wav", "flat", ""), ("d.wav", "flat-quiet", "")]


def test_the_figures_of_the_channels_are_no_formula_to_excel(tmp_path):
    """-3.0 -15.4 would be -18.4 in it, and -3.0 -inf no number at all."""
    y, nothing = noise(1, 2, 1), np.zeros((SR, 1))
    top = np.clip(y[:, :1], -1, 0.1)
    top[10] = 32767 / 32768                         # -0.0003 dB
    paths = recorded(tmp_path, a=y, b=np.hstack([y[:, :1], nothing]), c=np.hstack([top, y[:, 1:]]),
                     d=np.hstack([nothing, y[:, :1]]), e=np.hstack([nothing, nothing]))
    rep = ran(tmp_path, paths, Level({"every_channel": True}))
    rep.save(str(tmp_path), ["csv"])
    rows = table(tmp_path / "survey.csv")
    each = [{k: v for k, v in row.items() if k.endswith("_by_channel")} for row in rows]
    assert not [cell for row in each for cell in row.values() if cell[:1] in ("=", "+", "-", "@")]
    both, right, full, left, silent = ([float(v) for v in row["peak_dbfs_by_channel"].split()]
                                       for row in each)
    assert -30 < both[0] < -5 > both[1] > -30
    assert right == [both[0], -math.inf] and left == [-math.inf, both[0]]
    assert silent == [-math.inf, -math.inf]
    assert full == [0.0, both[1]] and each[2]["peak_dbfs_by_channel"].startswith("0.0 -")
    assert {row["clipped_by_channel"] for row in each} == {"0 0"}       # no 0.0: they are counted
    # and the table has a line for one without a sound too
    peak = rep.columns().index("Peak")
    assert [[cells[peak] for cells in row["each"]] for row in rep.rows("all", "", None, True)["rows"]
            if row["name"] in ("b.wav", "e.wav")] == [[f"{both[0]:.1f}", "—"], ["—"] * 2]


def test_what_was_not_ticked_is_blank_in_both_tables(tmp_path):
    paths = recorded(tmp_path, a__1=noise(1), a__2=np.zeros((SR, 1)), b__1=noise(1, 1, 4))
    late = str(tmp_path / "b" / "2.wav")
    results = run_checks(paths, [Format({"rate": SR}), Tones()])
    rep = Report(str(tmp_path), [*paths, late], [], [Format({"rate": SR}), Tones()], results, 1.0)
    rep.save(str(tmp_path), ["csv"])
    rows = table(tmp_path / "survey.csv")
    *rows, last = rows
    assert [Path(r["path"]).name for r in rows] == ["1.wav", "2.wav", "1.wav"]
    for row in rows:
        blank = {k for k, v in row.items() if v == ""}
        assert blank >= {"peak_dbfs", "clipped", "band_limited", "voice", "repeats", "problems",
                         "seam_ratio", "error"}
        assert not blank & {"path", "folder", "sr", "seconds", "modified", "lines", "verdict"}
        assert row["not_run"] == ""
    # nothing is known of the one whose turn did not come, and that is said
    assert {k: v for k, v in last.items() if v} == {
        "path": late, "folder": str(tmp_path / "b"), "verdict": "not checked",
        "not_run": "Stopped before this file's turn."}
    folders = table(tmp_path / "survey_folders.csv")
    assert [*folders[0]] == ["folder", "files", "failed", *survey.FILTERS, "Not usable",
                             "Worth a look", "Cannot tell", "Passed", "Not checked"]
    assert [(Path(f["folder"]).name, f["files"], f["clipped"], f["seam"], f["any finding"],
             f["narrowband lines"], f["Not usable"], f["Passed"], f["Not checked"])
            for f in folders] == [("a", "2", "", "", "", "0", "1", "1", "0"),
                                  ("b", "1", "", "", "", "0", "0", "1", "1")]


def test_a_row_says_which_check_has_no_answer_and_why(tmp_path, chinese):
    """Whether it could not run at all, or not on that file."""
    paths = recorded(tmp_path, a__1=noise(2), b__1=noise(2, 1, 2))
    recorded(tmp_path, b__3=noise(2, 1, 3))
    broken = tmp_path / "b" / "2.wav"
    broken.write_bytes(b"not a recording at all")

    def saved(*of, checks=(Tones, Join), say=str):
        out = tmp_path / f"out {len(list(tmp_path.iterdir()))}"
        out.mkdir()
        ran(tmp_path, list(of), *checks).save(str(out), ["csv"], say)
        return table(out / "survey.csv"), table(out / "survey_folders.csv")

    def reasons(*of, **more):
        return [(row["verdict"], row["not_run"]) for row in saved(*of, **more)[0]]
    assert reasons(paths[0]) == [("pass", "join: Needs at least two files.")]
    assert "Join" not in ran(tmp_path, paths[:1], Tones, Join).columns()
    assert reasons(paths[0], say=chinese) == [("pass", "join: 至少要有兩個檔案。")]
    unread = "Not run, because no sound could be read from the file."
    alone = ("Nothing to compare it with: no file before or after it in the same folder has a "
             "name that differs only by the last number or a time.")
    assert reasons(*paths, str(broken)) == [
        ("unsure", f"join: {alone}"), ("pass", ""),
        ("unusable", f"tones: {unread}; join: {unread}")]
    (_, (verdict, why)) = reasons(str(broken), str(broken.with_name("3.wav")), say=chinese)
    assert verdict == "unsure" and why.startswith("join: 前一個檔 2.wav 有問題")
    # with nothing else ticked, no file was checked, and there is a row for each all the same
    rows, folders = saved(*paths, checks=[Join])
    assert [row["path"] for row in rows] == paths and {
        (row["verdict"], row["not_run"], row["sr"]) for row in rows} == {
        ("not checked", f"join: {alone}", "")}
    assert [(f["files"], f["clipped"], f["Not checked"]) for f in folders] == [("0", "", "1")] * 2
    # and the same reason once on the page and in the list of findings
    rep = ran(tmp_path, paths, Join)
    assert [row["text"] for row in rep.rows("not checked")["rows"]] == [alone] * 2
    rep.save(str(tmp_path), ["findings"])
    assert [(r["file"], r["verdict"], r["text"]) for r in table(
        tmp_path / "survey_findings.csv") if r["file"]] == [
            ("a/1.wav", "not checked", alone), ("b/1.wav", "not checked", alone)]


def test_a_file_too_short_to_answer_says_so_where_that_is_all_there_is_to_say(tmp_path):
    """Too short for one figure of several is no check without an answer."""
    paths = recorded(tmp_path, a__1=noise(0.05), a__2=0 * noise(2), a__3=0 * noise(2))
    ran(tmp_path, paths, Level, Speech, Join).save(str(tmp_path), ["csv"])
    kinds = [[part.split(": ")[0] for part in row["not_run"].split("; ") if part]
             for row in table(tmp_path / "survey.csv")]
    assert kinds == [["speech"], ["join"], ["join"]]


def test_what_is_unlike_the_other_files_is_in_the_table_and_the_csv(tmp_path):
    takes = {f"a__{i}": noise(1, 1, i) for i in range(8)}
    paths = recorded(tmp_path, **takes, b__1=3.7 * noise(1, 1, 8), b__2=noise(0.45, 1, 9))
    rep = ran(tmp_path, paths, Level, Unlike)
    got = rep.rows("all", "Loudness")
    assert got["columns"][3:6] == ["Peak", "Loudness", "Spectrum diff"]
    (place, told), = got["rows"][0]["unlike"].items()
    assert got["rows"][0]["name"] == "b/1.wav" and got["columns"][place] == "Loudness"
    f = rep.finding(paths[8], told["finding"])
    assert (f.kind, f.text, told["label"]) == ("louder", told["text"], "Louder than the others")
    assert got["rows"][0]["cells"][place] == f.text.split("at ")[1].split()[0]
    assert not any(row["unlike"] for row in got["rows"][1:])
    # by how far it is, whichever way it is from the median
    by_shape = rep.rows("all", "Spectrum diff")["rows"]
    assert by_shape[-1]["name"] == "b/2.wav" and by_shape[-1]["cells"][5] == "—"
    # one that was not compared is not unlike them
    assert [row["name"] for row in rep.rows("unlike")["rows"]] == ["b/1.wav"]
    assert [(f["which"], f["files"]) for f in rep.filters() if "unlike" in f["which"]] == [
        ("unlike", 1), ("unlike.louder", 1), ("unlike.no-spectrum", 1)]
    assert [row["name"] for row in rep.rows("unlike.no-spectrum")["rows"]] == ["b/2.wav"]
    assert [f["check"] for f in rep.summary()["about"]] == ["unlike"] * 2
    rep.save(str(tmp_path), ["csv", "findings"])
    *rows, loud, short = table(tmp_path / "survey.csv")
    assert loud["unlike"] == "loudness" and float(loud["loudness_off"]) == f.value
    assert loud["verdict"] == rows[0]["verdict"] == "pass" and loud["not_run"] == ""
    assert short["not_run"].startswith("unlike: The spectrum was not compared")
    assert (loud["floor_off"], short["spectrum_off_hz"], rows[0]["unlike"]) == ("", "", "")
    found = [r for r in table(tmp_path / "survey_findings.csv") if r["check"] == "unlike"]
    assert [(r["file"], r["kind"]) for r in found] == [
        ("b/1.wav", "louder"), ("b/2.wav", "no-spectrum"), ("", "all-loudness"),
        ("", "all-spectrum")]


def test_a_figure_that_was_compared_for_none_of_the_files_has_its_reason_on_each_row(tmp_path):
    paths = recorded(tmp_path, **{f"a__{i}": noise(1 if i < 4 else 0.45, 1, i) for i in range(10)})
    rep = ran(tmp_path, paths, Level, Unlike)
    rep.save(str(tmp_path), ["csv"])
    assert {row["not_run"] for row in table(tmp_path / "survey.csv")} == {
        "unlike: The spectrum was not compared: that takes 8 files that have one, and there are "
        "4 here."}
    # and where nothing was compared, that
    ran(tmp_path, paths[:3], Level, Unlike).save(str(tmp_path / "a"), ["csv"])
    assert {row["not_run"] for row in table(tmp_path / "a" / "survey.csv")} == {
        "unlike: Nothing was compared: that takes at least 10 files whose sound can be read, and "
        "there are 3 here."}
    # a file with a reason of its own has both
    paths += recorded(tmp_path, b__1=noise(0.3))
    (tmp_path / "c.wav").write_text("not a recording")
    rep = ran(tmp_path, [*paths, str(tmp_path / "c.wav")], Level, Unlike)
    rep.save(str(tmp_path / "b"), ["csv"])
    *_, short, unread = table(tmp_path / "b" / "survey.csv")
    assert short["not_run"] == (
        "unlike: The loudness was not compared: this file has none, as when it is very short.; "
        "unlike: The spectrum was not compared: that takes 8 files that have one, and there are 4 "
        "here.")
    assert unread["not_run"].count("unlike: ") == 1
    # and its check stands over its line in the list, though no file was unlike the others
    assert [(f["which"], f["files"]) for f in rep.filters() if "unlike" in f["which"]] == [
        ("unlike", 0), ("unlike.no-loudness", 1)]


def test_a_file_without_a_sound_was_not_compared_for_that_reason(tmp_path):
    takes = {f"a__{i}": noise(1, 1, i) for i in range(10)}
    paths = recorded(tmp_path, **takes, b__1=0 * noise(1), b__2=0 * noise(1))
    for folder, of in (("a", paths), ("b", paths[5:])):         # enough to compare, and not
        rep = ran(tmp_path, of, Level, Join, Unlike)
        rep.save(str(tmp_path / folder), ["csv"])
        *_, first, second = table(tmp_path / folder / "survey.csv")
        # the first of the two waits for the one after it, and that is as it was
        assert first["not_run"] == "unlike: No sound at all: every sample is zero."
        assert second["not_run"].split("; ")[1:] == [first["not_run"]]
        assert first["loudness_off"] == first["spectrum_off"] == "nan" and not first["unlike"]
        assert not [f["which"] for f in rep.filters() if "unlike" in f["which"]]


def test_a_folder_that_would_not_open_is_on_a_row_of_its_own(tmp_path):
    """It is not one file in the folder that it is in."""
    (path,) = recorded(tmp_path, a__1=noise(1))
    lost = {str(tmp_path / "a" / "in"): "shut", str(tmp_path / "a" / "9.wav"): "gone"}
    ran(tmp_path, [path], Level, lost=lost).save(str(tmp_path), ["csv"])
    assert [(f["folder"], f["files"], f["Not checked"]) for f in table(
        tmp_path / "survey_folders.csv")] == [(str(tmp_path / "a"), "1", "1"),
                                              (str(tmp_path / "a" / "in"), "0", "1")]
    assert {f["path"]: f["folder"] for f in table(tmp_path / "survey.csv")} == {
        path: str(tmp_path / "a"), **{p: p if why == "shut" else str(tmp_path / "a")
                                      for p, why in lost.items()}}


def test_a_file_that_would_not_open_has_its_reason_and_no_figures(tmp_path):
    (tmp_path / "a.wav").write_bytes(b"not a recording at all")
    ran(tmp_path, [str(tmp_path / "a.wav")], Level).save(str(tmp_path), ["csv"])
    (row,) = table(tmp_path / "survey.csv")
    assert row["error"].startswith("Would not open") and row["verdict"] == "unusable"
    assert (row["sr"], row["seconds"], row["clipped"]) == ("", "", "")
    assert table(tmp_path / "survey_folders.csv")[0]["failed"] == "1"


@pytest.fixture
def chinese():
    i18n.load("zh_TW")
    yield i18n.tr
    i18n.load("en")


def test_every_finding_and_every_file_left_out_is_a_line(tmp_path, chinese):
    c = one("day/1.wav", ("level.clipped", "look", {
        "start": 1.25, "end": 1.5, "channel": 0, "value": 12.0, "unit": "×", "threshold": 2.0,
        "other": at("2.wav")}), totals={"level": {"clipped": 150}})
    gone = Finding("changed", "gone", "look", "9.wav is in the list and not here.", other="9.wav")
    rep = report(c, one("2.wav"), late=["3.wav"], others=["x.m4a"], stopped=True,
                 about={"changed": Outcome((gone,))}, verdicts={"level.clipped": "unusable"})
    assert rep.save(str(tmp_path), ["findings"], chinese)["written"] == ["survey_findings.csv"]
    rows = table(tmp_path / "survey_findings.csv")
    assert rows[0] == {
        "file": "day/1.wav", "verdict": "unusable", "check": "level", "kind": "clipped",
        # the first channel is 1, as the page has it
        "channel": "1", "start": "1.25", "end": "1.5", "value": "12.0", "unit": "×",
        "threshold": "2.0", "other": "2.wav", "text": "level.clipped of day/1.wav"}
    assert [(r["file"], r["verdict"], r["kind"], r["other"], r["text"]) for r in rows[1:]] == [
        ("day/1.wav", "unusable", "clipped", "", "還有 149 個一樣的，沒有一個一個列出來。"),
        ("", "look", "gone", "9.wav", "清單裡有 9.wav，這裡找不到。"),
        ("3.wav", "not checked", "", "", "停止的時候還沒輪到這個檔。"),
        ("x.m4a", "not checked", "", "", "不檢查 .m4a 檔。")]


def test_a_name_is_no_formula_to_excel(tmp_path):
    names = ["=1+1.wav", "+a.wav", "-b.wav", "@c.wav", "d=1.wav"]
    gone = Finding("changed", "gone", "look", "=9.wav is in the list and not here.",
                   other="=9.wav")
    rep = report(*(one(n, ("level.clipped", "look", {"other": at("-b.wav")}),
                       totals={"level": {"clipped": 3}}) for n in names),
                 others=["=e.m4a"], about={"changed": Outcome((gone,))})
    assert [r["name"] for r in rep.rows()["rows"]] == names
    rep.save(str(tmp_path), ["findings"])
    rows = table(tmp_path / "survey_findings.csv")
    assert not [cell for r in rows for cell in r.values() if cell[:1] in ("=", "+", "-", "@")]
    shown = ["./=1+1.wav", "./+a.wav", "./-b.wav", "./@c.wav", "d=1.wav"]
    assert [r["file"] for r in rows] == [n for n in shown for _ in range(2)] + ["", "./=e.m4a"]
    assert [r["other"] for r in rows] == ["./-b.wav", ""] * 5 + ["./=9.wav", ""]
    assert rows[-2]["text"] == "./=9.wav is in the list and not here."


def test_when_all_is_well_there_is_nothing_in_the_list_of_findings(tmp_path):
    report(one("1.wav"), one("2.wav")).save(str(tmp_path), ["findings"])
    assert (tmp_path / "survey_findings.csv").read_bytes() == (
        "\ufeff" + ",".join(reports.LISTED) + "\r\n").encode()


def test_every_table_opens_in_excel_with_its_chinese(tmp_path):
    report(one("歌.wav", ("level.quiet", "look"))).save(str(tmp_path), ["csv", "findings"])
    for name in ("survey.csv", "survey_folders.csv", "survey_findings.csv"):
        assert (tmp_path / name).read_bytes().startswith("\ufeff".encode()), name


def test_the_names_are_the_same_everywhere(tmp_path):
    root = tmp_path / "rec"
    paths = recorded(root, day1__a=noise(1), day1__歌=noise(1, 1, 5))
    rep = ran(root, paths, Format({"rate": 44100}))
    page = [r["name"] for r in rep.rows()["rows"]]
    assert page == ["day1/a.wav", "day1/歌.wav"]
    desk = tmp_path / "desk"
    desk.mkdir()
    for folder, base in ((root, root), (desk, root), (root / "day1", root / "day1"),
                         (tmp_path, tmp_path)):
        got = rep.save(str(folder), ["findings", "sha256"])
        assert got["written"] == ["survey_findings.csv", "survey.sha256"] and not got["notes"]
        assert [r["file"] for r in table(folder / "survey_findings.csv")] == page
        raw = (folder / "survey.sha256").read_bytes()
        assert b"\r" not in raw and not raw.startswith("\ufeff".encode())
        # where sha256sum -c finds them: from the folder of the list, if they are under it
        assert [name for _, name in read_sums(str(folder / "survey.sha256"))[0]] == [
            Path(p).relative_to(base).as_posix() for p in paths]
        assert (got["base"], got["sums_base"]) == (str(root), str(base))


def test_a_file_that_changed_since_is_not_in_the_list_and_said(tmp_path):
    paths = recorded(tmp_path, a=noise(1), b=noise(1))
    rep = ran(tmp_path, paths, Format({"rate": SR}))
    os.utime(paths[0], (1, 1))
    got = rep.save(str(tmp_path), ["sha256"])
    assert (got["changed"], got["gone"], got["notes"]) == ((1, ["a.wav"]), (0, []), [])
    assert "a.wav" not in (tmp_path / "survey.sha256").read_text()
    os.utime(paths[1], (1, 1))
    got = rep.save(str(tmp_path / "."), ["findings", "sha256"])
    assert got["written"] == ["survey_findings_2.csv"] and got["changed"] == (2, ["a.wav", "b.wav"])


def test_what_has_become_of_the_files_is_told_whatever_is_saved(tmp_path):
    """Every one is looked at, and none is read. One that was not there even then is no news."""
    paths = recorded(tmp_path, **{n: noise(1) for n in "abcdef"})
    os.remove(paths[5])
    rep = ran(tmp_path, paths, Format({"rate": SR}))
    got = rep.save(str(tmp_path), ["csv"])
    assert (got["changed"], got["gone"]) == ((0, []), (0, []))
    for path in paths[:4]:
        os.utime(path, (1, 1))
    os.remove(paths[4])
    got = rep.save(str(tmp_path), ["csv"])
    assert got["changed"] == (4, ["a.wav", "b.wav", "c.wav"]) and got["gone"] == (1, ["e.wav"])
    assert got["notes"] == [] and "sums_base" not in got


def test_a_file_that_was_away_during_the_check_has_not_changed(tmp_path, monkeypatch):
    """A stick that came loose, and is in again. Nobody knows whether those are as they were."""
    paths = recorded(tmp_path, a=noise(1), b=noise(1, 1, 2), c=noise(1, 1, 3))
    os.rename(paths[0], tmp_path / "away")
    rep = ran(tmp_path, paths, Format({"rate": SR}))
    os.rename(tmp_path / "away", paths[0])
    got = rep.save(str(tmp_path), ["csv"])
    assert [got[k] for k in ("changed", "gone", "unread", "unseen")] == [(0, [])] * 4
    digest = session.file_digest

    def refused(path, halt):
        if path == paths[1]:
            raise PermissionError
        return digest(path, halt)
    monkeypatch.setattr("kudiostudio.tools.recordings.file_digest", refused)
    got = rep.save(str(tmp_path), ["sha256"])
    assert [got[k] for k in ("changed", "gone", "unread", "unseen", "notes")] == [
        (0, []), (0, []), (1, ["b.wav"]), (1, ["a.wav"]), []]
    assert (tmp_path / "survey.sha256").read_text().endswith("  c.wav\n")
    assert len((tmp_path / "survey.sha256").read_text().splitlines()) == 1


def test_a_list_after_a_stop_says_how_many_are_missing(tmp_path):
    paths = recorded(tmp_path, a=noise(1), b=noise(1, 1, 2), c=noise(1, 1, 3))
    check = Format({"rate": SR})
    rep = Report(str(tmp_path), paths, [], [check], run_checks(paths[:1], [check]), 1.0)
    assert rep.save(str(tmp_path), ["sha256"])["notes"] == [reports.NOT_LISTED.format(2)]
    assert rep.save(str(tmp_path), ["csv", "findings"])["notes"] == []
    os.utime(paths[0], (1, 1))
    got = rep.save(str(tmp_path), ["sha256"])
    assert len(got["notes"]) == 1 and got["changed"][0] == 1


def test_the_sums_of_the_check_are_used_again(tmp_path, monkeypatch):
    paths = recorded(tmp_path, a=noise(1))
    (tmp_path / "old.txt").write_text(f"{'0' * 64}  a.wav\n")
    rep = ran(tmp_path, paths, Changed({"sums": str(tmp_path / "old.txt")}))
    digest = rep.findings(paths[0]) and rep._values[paths[0]]["sha256"]
    monkeypatch.setattr("kudiostudio.tools.recordings.file_digest", None)
    rep.save(str(tmp_path), ["sha256"])
    assert (tmp_path / "survey.sha256").read_text() == f"{digest}  a.wav\n"


def test_nothing_is_written_over_and_the_files_of_one_run_have_one_number(tmp_path):
    rep = report(one("1.wav"))
    assert rep.save(str(tmp_path), ["csv"])["written"] == ["survey.csv", "survey_folders.csv"]
    (tmp_path / "survey_folders.csv").write_text("mine")
    (tmp_path / "survey.csv").unlink()
    (tmp_path / "survey_findings_2.csv").write_text("mine")
    assert rep.save(str(tmp_path), ["findings", "csv"])["written"] == [
        "survey_3.csv", "survey_folders_3.csv", "survey_findings_3.csv"]
    assert (tmp_path / "survey_folders.csv").read_text() == "mine"


def test_a_file_that_came_in_the_meantime_is_not_written_over(tmp_path):
    """The sums of a long run take minutes."""
    paths = recorded(tmp_path / "rec", a=noise(1))
    rep = ran(tmp_path, paths, Format({"rate": SR}))
    got = rep.save(str(tmp_path), ["findings", "sha256"],
                   tick=lambda *at: (tmp_path / "survey_findings.csv").write_text("mine"))
    assert got["written"] == ["survey_findings_2.csv", "survey_2.sha256"]
    assert (tmp_path / "survey_findings.csv").read_text() == "mine"
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "rec", "survey_2.sha256", "survey_findings.csv", "survey_findings_2.csv"]


def test_the_list_of_findings_can_be_stopped_part_way(tmp_path):
    asked = []

    def halt():
        asked.append(1)
        if len(asked) == 3:         # before the list, and before each of its files
            raise Stopped
    with pytest.raises(Stopped):
        report(one("1.wav"), one("2.wav"), one("3.wav")).save(
            str(tmp_path), ["findings"], halt=halt)
    assert os.listdir(tmp_path) == []


@pytest.mark.parametrize("ends", [Stopped, OSError])
def test_what_was_not_finished_leaves_nothing(tmp_path, monkeypatch, ends):
    paths = recorded(tmp_path / "rec", a=noise(1), b=noise(1))
    rep = ran(tmp_path, paths, Format({"rate": SR}))
    (tmp_path / "out").mkdir()

    def tick(done, total, name):
        assert os.listdir(tmp_path / "out") != []      # the tables are under way
        if done:
            raise ends
    with pytest.raises(ends):
        rep.save(str(tmp_path / "out"), ["csv", "findings", "sha256"], tick=tick)
    assert os.listdir(tmp_path / "out") == []

    # and one that cannot get its name takes the others along
    asked, replace = [], os.replace

    def once(a, b):
        asked.append(b)
        if len(asked) == 2:
            raise ends
        replace(a, b)
    monkeypatch.setattr(os, "replace", once)
    with pytest.raises(ends):
        rep.save(str(tmp_path / "out"), ["csv"])
    assert os.listdir(tmp_path / "out") == []


def test_what_is_said_here_is_translated():
    for text in (*reports.UNSEEN.values(), *reports.FILTERS.values(), reports.MORE,
                 reports.NOT_LISTED):
        assert zh_TW.MESSAGES[text].count("{}") == text.count("{}"), text
