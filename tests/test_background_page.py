# -*- coding: utf-8 -*-
"""The checks that go by the background, in the table, in the files that are saved, and where
the page plays from."""
import csv

import numpy as np
import pytest

import kudio
from kudiostudio import i18n
from kudiostudio.locales import zh_TW
from kudiostudio.tools import survey
from kudiostudio.tools.background import WHY, Changes, Noise
from kudiostudio.tools.checks import run_checks
from kudiostudio.tools.recordings import Level, Unlike
from kudiostudio.tools.report import Report
from test_background import SR, noise, talk, write
from test_survey_page import checked, number, studio  # noqa: F401 - a fixture

PASS_OR_NOISE = ("pass", *(f"noise{kind}" for kind in ("", *(f".{k}" for k in Noise.kinds))))


@pytest.fixture
def folder(tmp_path):
    root, y = tmp_path / "rec", talk()
    root.mkdir()
    return [write(root / name, y) for name, y in (
        ("1_clean.wav", y + noise(len(y), -60)), ("2_noisy.wav", y + noise(len(y), -30)),
        ("3_steady.wav", noise(5 * SR, -30)),
        ("4_fan.wav", np.r_[noise(70 * SR, -50), noise(60 * SR, -41, seed=2)]))]


def report(paths, *made):
    return Report("", paths, [], made, run_checks(paths, [c() for c in made]), 1.0)


def test_the_table_has_a_number_only_where_it_is_one(folder):
    got = report(folder, Noise, Changes).rows("all")
    at = [got["columns"].index(name) for name in ("Noise", "SNR")]
    shown = [[row["cells"][i] for i in at] for row in got["rows"]]
    same = [kudio.background_noise(kudio.file_load(p)[0], SR) for p in folder]
    assert [noise for noise, _ in shown] == [f"{n.floor_dbfs:.1f}" for n in same]
    assert [snr for _, snr in shown] == ["> 20", f"{same[1].snr_db:.0f}", "—", "—"]
    row = survey.SurveyRow("a.wav", "", snr_db=4.9)
    assert survey.cells(row, "a.wav")[survey.COLUMNS.index("SNR")] == "< 5"
    # sorted by the number, and what has none comes last
    order = [r["name"] for r in report(folder, Noise).rows("all", "SNR")["rows"]]
    assert [name[-11:] for name in order[:2]] == ["1_clean.wav", "2_noisy.wav"]
    assert "Noise" not in report(folder, Changes).columns()


def test_the_csv_has_the_figures_and_why_there_are_none(folder, tmp_path):
    (tmp_path / "out").mkdir()
    report(folder, Noise, Changes).save(str(tmp_path / "out"), ["csv"])
    with open(tmp_path / "out" / "survey.csv", newline="", encoding="utf-8-sig") as f:
        clean, noisy, steady, fan = csv.DictReader(f)
    assert float(noisy["noise_dbfs"]) == pytest.approx(-30, abs=1)
    assert float(noisy["snr_db"]) == pytest.approx(10, abs=2) and noisy["noise_reason"] == ""
    assert all(noisy[f"noise_{band}_dbfs"] for band in ("low", "mid", "high"))
    assert steady["noise_reason"] == "no clear speech" and steady["verdict"] == "unsure"
    short = f"changes: {Changes.kinds['short'].says}"
    assert clean["not_run"] == noisy["not_run"] == short and clean["verdict"] == "pass"
    assert steady["not_run"].startswith("noise: No clear voice") and short in steady["not_run"]
    assert (clean["changes"], fan["changes"], fan["change_at"]) == ("", "1", "70.0")
    assert (fan["noise_before"], fan["noise_after"]) == (" -50.0", " -41.0")


def test_a_file_that_was_too_short_has_not_changed(folder):
    """With nothing but short files in a folder, all of them would stand under the check."""
    rep = report(folder, Level, Changes)
    assert {f["which"]: f["files"] for f in rep.filters() if f["which"].startswith("changes")} == {
        "changes": 1, "changes.louder": 1, "changes.short": 3}
    assert [row["name"][-9:] for row in rep.rows("changes")["rows"]] == ["4_fan.wav"]
    assert len(rep.rows("changes.short")["rows"]) == 3
    got = {f["which"]: f["files"] for f in report(folder[:3], Changes, Noise).filters()}
    assert (got["changes"], got["changes.short"]) == (0, 3)
    # of this one it cannot tell, and that stands under its check
    assert (got["noise"], got["noise.noisy"], got["noise.unclear"]) == (2, 1, 1)


def test_a_pass_without_a_figure_is_a_note_with_the_reason(tmp_path):
    """Clean sentences have it by the dozen, so it stands under its own name alone."""
    y = talk()
    paths = [write(tmp_path / "1_zeros.wav", y), write(tmp_path / "2_clean.wav",
                                                       y + noise(len(y), -60))]
    rep = report(paths, Noise)
    assert {f["which"]: f["files"] for f in rep.filters() if f["which"] in PASS_OR_NOISE} == {
        "pass": 2, "noise": 0, "noise.unmeasured": 1}
    assert [row["name"][-11:] for row in rep.rows("noise.unmeasured")["rows"]] == ["1_zeros.wav"]
    (tmp_path / "out").mkdir()
    rep.save(str(tmp_path / "out"), ["csv"])
    with open(tmp_path / "out" / "survey.csv", newline="", encoding="utf-8-sig") as f:
        zeros, clean = csv.DictReader(f)
    assert zeros["verdict"] == clean["verdict"] == "pass" and clean["not_run"] == ""
    assert zeros["not_run"].startswith("noise: How far the voice is over the background was not "
                                       "measured: the pauses are all zeros.")
    # the reason is in the language of the window too
    said = i18n.translate(rep.rows("all")["rows"][0]["text"], "zh_TW")
    assert "：停頓全是 0。" in said
    for why in WHY.values():
        assert why in zh_TW.MESSAGES


def test_the_noise_of_a_file_is_held_against_that_of_the_others(tmp_path):
    """The one check measures it and the other compares it."""
    paths = []
    for i in range(12):
        y = talk(seed=i)
        y = y + noise(len(y), -35 if i == 7 else -50, seed=i)
        paths.append(write(tmp_path / f"{i:02}.wav", y))
    rep = report(paths, Noise, Unlike)
    got = rep.rows("all")
    told = {row["name"][-6:]: {got["columns"][place]: rep.finding(row["path"], f["finding"]).kind
                               for place, f in row["unlike"].items()}
            for row in got["rows"] if row["unlike"]}
    assert told == {"07.wav": {"Noise": "noisier", "SNR": "snr-low"}}


def test_the_other_pages_go_on_to_call_it_snr():
    """A word has one translation for all of the window, and Metrics has a row SNR too."""
    assert zh_TW.MESSAGES.get("SNR", "SNR") == "SNR"


def test_a_change_is_played_from_three_seconds_before_it(studio, folder):  # noqa: F811
    paths = checked(studio, *folder, setup={"checks": {
        "changes": {"settings": {}}, "noise": {"settings": {}}}})
    fan = paths["4_fan.wav"]
    got = studio.call("survey.look", [fan, number(studio, fan, "louder"), 1])
    assert got["mark"][0] == pytest.approx(70, abs=0.1)
    assert got["from"] == pytest.approx(got["mark"][0] - 3)
    # and the file as a whole from its beginning, also one that was too short to look at
    for n, (path, kind) in enumerate([(fan, "unclear"), (paths["1_clean.wav"], "short")], 2):
        got = studio.call("survey.look", [path, number(studio, path, kind), n])
        assert (got["mark"], got["from"]) == (None, 0) and got["seconds"] > 5
