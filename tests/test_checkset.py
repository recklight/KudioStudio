# -*- coding: utf-8 -*-
"""A set of checks: what the page sends to run, and what it saves for the next folder."""
from __future__ import annotations

import json
import tracemalloc

import pytest

from kudiostudio.locales import zh_TW
from kudiostudio.tools import checkset
from kudiostudio.tools.checkset import NOTES, WHY, NotASet

SETUP = {"kudiostudio_checks": 1,
         "checks": {"level": {"version": 1, "settings": {"clip_run": "2", "every_channel": True}},
                    "dropouts": {"version": 1, "settings": {"least": 0.05, "quieter": 30.0}},
                    "changed": {"version": 1, "settings": {"sums": "C:/Users/Someone/list.txt"}}},
         "verdicts": {"level.clipped": "unusable", "file.short": "note"},
         "outputs": ["csv", "sha256"]}


def without_paths(setup):
    return {**setup, "checks": {**setup["checks"], "changed": {"version": 1, "settings": {}}}}


def written(tmp_path, content):
    path = tmp_path / "set.json"
    path.write_text(content if isinstance(content, str) else json.dumps(content), "utf-8")
    return str(path)


def test_what_is_ticked_when_the_page_opens():
    setup = checkset.standard()
    assert list(setup["checks"]) == ["level", "dropouts", "tones", "repeats"]
    assert setup["checks"]["dropouts"] == {"version": 1,
                                           "settings": {"least": 0.02, "quieter": 40.0}}
    assert (setup["kudiostudio_checks"], setup["verdicts"], setup["outputs"]) == (1, {}, [])
    assert [c.code for c in checkset.made(setup)] == list(setup["checks"])


def test_the_checks_of_a_set_are_set_as_it_says():
    level, dropouts, changed = checkset.made(SETUP)
    assert level.settings == {"clip_run": "2", "every_channel": True}
    assert (dropouts.settings["least"], changed.settings["sums"]) == (
        0.05, "C:/Users/Someone/list.txt")
    with pytest.raises(ValueError, match="no check called knocks"):
        checkset.made({"checks": {"knocks": {}, "level": {}}})
    with pytest.raises(ValueError, match="no setting called loud"):
        checkset.made({"checks": {"level": {"settings": {"loud": 1}}}})


def test_a_saved_set_comes_back_as_it_was(tmp_path):
    path = str(tmp_path / "mine.json")
    checkset.save(path, SETUP, ["C:/Users/Someone/rec"])
    # with no folder in it, which has the user's own name in it more often than not
    assert "Someone" not in (tmp_path / "mine.json").read_text("utf-8")
    assert checkset.load(path) == ({**without_paths(SETUP), "checks": {
        **SETUP["checks"], "changed": {"version": 1, "settings": {"sums": ""}}}}, [])
    checkset.save(path, SETUP, ["C:/Users/Someone/rec"], paths=True)
    assert checkset.load(path) == ({**SETUP, "source": ["C:/Users/Someone/rec"]}, [])


def test_what_this_version_does_not_know_is_said_and_the_rest_is_used(tmp_path):
    setup = json.loads(json.dumps(SETUP))
    setup["checks"]["knocks"] = {"version": 1, "settings": {}}
    setup["checks"]["tones"] = "yes"
    setup["checks"]["level"]["version"] = 7
    setup["checks"]["level"]["settings"].update(clip_run="9", loud=1)
    setup["checks"]["dropouts"]["settings"].update(least=99, quieter="a lot")
    setup["verdicts"].update({"level.loud": "look", "level.quiet": "fine",
                              "speech.short": "unusable"})
    setup["outputs"].append("pdf")
    got, notes = checkset.load(written(tmp_path, setup))
    assert list(got["checks"]) == ["level", "dropouts", "changed"]
    assert got["checks"]["level"] == {"version": 1, "settings": {"clip_run": "3",
                                                                "every_channel": True}}
    assert got["checks"]["dropouts"]["settings"] == {"least": 10.0, "quieter": 40.0}
    assert (got["verdicts"], got["outputs"]) == (SETUP["verdicts"], SETUP["outputs"])
    assert notes == [
        NOTES["version"].format("Level and quality"),
        NOTES["value"].format("Level and quality", "Samples in a row that clip", 9, 3),
        NOTES["setting"].format("Level and quality", "loud"),
        NOTES["value"].format("Dropouts and silent channels", "Shortest gap", 99, 10.0),
        NOTES["value"].format("Dropouts and silent channels", "Quieter than the rest by",
                              "a lot", 40.0),
        NOTES["check"].format("knocks"), NOTES["check"].format("tones"),
        *(NOTES["verdict"].format(n) for n in ("level.loud", "level.quiet", "speech.short")),
        NOTES["output"].format("pdf")]
    # a number written by hand, where the page has a choice of words
    setup = {**SETUP, "checks": {"level": {"version": 1, "settings": {"clip_run": 2}}}}
    got, notes = checkset.load(written(tmp_path, setup))
    assert (got["checks"]["level"]["settings"]["clip_run"], notes) == ("2", [])


@pytest.mark.parametrize("content, said", [
    ("", "not one"), ("{", "not one"), ("[1, 2]", "not one"), ('{"checks": {}}', "not one"),
    ('{"kudiostudio_checks": "1"}', "not one"), ("[" * 100_000, "not one"),
    ('{"kudiostudio_checks": 2, "checks": []}', "newer"),
    ('{"kudiostudio_checks": 1, "x": "' + "x" * checkset.MOST_BYTES + '"}', "not one")],
    ids=["empty", "half", "a list", "no mark", "a word", "deep", "newer", "large"])
def test_a_file_that_is_something_else(tmp_path, content, said):
    with pytest.raises(NotASet) as caught:
        checkset.load(written(tmp_path, content))
    assert str(caught.value) == WHY[said]


def test_a_recording_that_was_chosen_by_mistake(tmp_path):
    """It is not read to its end to find that out."""
    with open(tmp_path / "a.wav", "wb") as f:
        f.write(b"RIFF\xff\xfe\x00\x80WAVE")
        f.truncate(64 << 20)
    tracemalloc.start()
    try:
        with pytest.raises(NotASet, match="no saved set"):
            checkset.load(str(tmp_path / "a.wav"))
        assert tracemalloc.get_traced_memory()[1] < 8 << 20
    finally:
        tracemalloc.stop()


def test_a_set_with_nothing_right_in_it_is_an_empty_one(tmp_path):
    got, notes = checkset.load(written(tmp_path, {
        "kudiostudio_checks": 1, "checks": [1], "verdicts": 3, "outputs": "csv", "source": "C:/"}))
    assert got == {"kudiostudio_checks": 1, "checks": {}, "verdicts": {}, "outputs": []}
    assert notes == []


def test_what_has_no_answer_cannot_be_made_to_have_one():
    good = {"level.clipped": "unusable", "level.ceiling": "look", "file.unreadable": "note"}
    assert checkset.judged(good) == good
    for bad in ({"speech.short": "unusable"}, {"level.clipped": "unsure"},
                {"level.clipped": "pass"}, {"level.nothing": "look"}):
        with pytest.raises(ValueError, match="cannot be"):
            checkset.judged(bad)


def test_a_name_without_an_ending_gets_one():
    assert checkset.with_ending("C:/a.b/mine", ".json") == "C:/a.b/mine.json"
    assert checkset.with_ending("C:/a/day 1.5", ".json") == "C:/a/day 1.5.json"
    assert checkset.with_ending("C:/a/MINE.JSON", ".json") == "C:/a/MINE.JSON"


def test_what_is_said_of_a_set_is_translated():
    for text in (*WHY.values(), *NOTES.values(), *checkset.OUTPUTS.values()):
        assert zh_TW.MESSAGES[text].count("{}") == text.count("{}"), text
