# -*- coding: utf-8 -*-
"""The checks that go by the background: `Noise` and `Changes`. What kudio measures is kudio's
to test; here it is what is made of it, and that a file is read once and in parts."""
import gc
import json
import math
import threading

import numpy as np
import pytest
import soundfile as sf

import kudio
from kudiostudio.tools import background, checks
from kudiostudio.tools.background import Changes, Noise
from kudiostudio.tools.checks import (LOOK, NOT_CHECKED, PASS, UNSURE, UNUSABLE, Check, Outcome,
                                      run_checks)

SR = 16000


def talk(words=8, pause=0.5, seed=0):
    """Words of four syllables, a hiss and then a gliding vowel each, with pauses between
    them. The RMS while somebody talks is 0.1, which is -20 dBFS."""
    rng = np.random.default_rng(seed)
    parts, n = [], round(0.2 * SR)
    t = np.arange(n) / SR
    for _ in range(words):
        for _ in range(4):
            hiss = np.diff(rng.standard_normal(n + 3), 3) * np.exp(-((t - 0.03) / 0.015) ** 2) / 20
            turns = np.cumsum(np.linspace(*rng.uniform(100, 200, 2), n)) / SR
            vowel = sum(np.sin(2 * np.pi * k * turns) / k for k in range(1, 25))
            parts.append(hiss + vowel * np.clip(np.sin(np.pi * (t - 0.05) / 0.15), 0, None))
        parts.append(np.zeros(round(pause * SR)))
    y = np.concatenate(parts)
    return 0.1 * y / np.sqrt(np.mean(y[y != 0] ** 2))


def noise(n, dbfs, seed=1):
    return 10 ** (dbfs / 20) * np.random.default_rng(seed).standard_normal(n)


def rumble(n, dbfs):
    y = kudio.lowpass(noise(n, 0), SR, cutoff=200)
    return y * 10 ** (dbfs / 20) / np.sqrt(np.mean(y ** 2))


def write(path, y, subtype="FLOAT", sr=SR):
    sf.write(str(path), y, sr, subtype=subtype)
    return str(path)


def in_parts(monkeypatch, seconds):
    monkeypatch.setattr(checks, "WHOLE_FRAMES", int(seconds * SR))
    monkeypatch.setattr(checks, "PART_SECONDS", seconds)


def look(path, *made):
    """What the checks say of one file: the findings, the figures and the verdict."""
    (c,) = run_checks([path], made).files
    return c.findings, {k: v for o in c.outcomes.values() for k, v in o.values.items()}, c.verdict()


# ------------------------------------------------------------------- Noise

@pytest.mark.parametrize("snr, told", [(5, True), (10, True), (15, False), (25, False)])
def test_a_recording_is_noisy_when_the_voice_is_not_far_over_it(tmp_path, snr, told):
    y = talk()
    y = y + noise(len(y), -20 - snr)
    findings, values, verdict = look(write(tmp_path / "a.wav", y), Noise())
    same = kudio.background_noise(y.astype(np.float32), SR)
    assert values == {"noise_dbfs": same.floor_dbfs, "noise_low_dbfs": same.low_dbfs,
                      "noise_mid_dbfs": same.mid_dbfs, "noise_high_dbfs": same.high_dbfs,
                      "snr_db": same.snr_db, "noise_reason": ""}
    assert ([f.kind for f in findings], verdict) == ((["noisy"], LOOK) if told else ([], PASS))
    for f in findings:
        assert (f.value, f.unit, f.threshold, f.start) == (same.snr_db, "dB", 12, None)
        assert f.text == (f"Noisy: the voice is about {same.snr_db:.0f} dB over the background, "
                          "or less.")


def test_how_many_db_are_asked_for_is_a_setting(tmp_path):
    y = talk()
    path = write(tmp_path / "a.wav", y + noise(len(y), -35))
    assert look(path, Noise())[2] == PASS
    assert [f.threshold for f in look(path, Noise({"under": 20}))[0]] == [20]
    path = write(tmp_path / "b.wav", y + noise(len(y), -30))
    assert look(path, Noise())[2] == LOOK and look(path, Noise({"under": 5}))[2] == PASS
    # over 20 the table has no number either
    assert Noise({"under": 30}).settings == {"under": 20}


def given(monkeypatch, snr=math.nan, floor=-40.0, low=-60.0, reason="", floor_reason=""):
    """Has kudio say so of any file."""
    found = kudio.BackgroundNoise(floor, low, -41.0, -50.0, snr, floor_reason, reason)

    def from_blocks(blocks):
        for _ in blocks:
            pass
        return found
    monkeypatch.setattr(kudio.BackgroundNoise, "from_blocks", from_blocks)


@pytest.mark.parametrize("snr, text", [(11.9, 12), (7.4, 7), (4.6, 5), (1.0, 5), (-3.0, 5)])
def test_under_five_db_it_does_not_say_how_many(tmp_path, monkeypatch, snr, text):
    given(monkeypatch, snr)
    (f,), values, _ = look(write(tmp_path / "a.wav", talk(2)), Noise())
    assert f" {text} dB over" in f.text and f.value == values["snr_db"] == snr


@pytest.mark.parametrize("low, kind", [(-43.1, "noisy"), (-42.9, "low"), (-40.0, "low")])
def test_noise_is_mostly_low_from_half_of_it_up(tmp_path, monkeypatch, low, kind):
    given(monkeypatch, 7.0, low=low)
    (f,), *_ = look(write(tmp_path / "a.wav", talk(2)), Noise())
    assert f.kind == kind and ("under 300 Hz" in f.text) == (kind == "low")


def test_a_rumble_is_told_as_one(tmp_path):
    y = talk()
    (f,), values, _ = look(write(tmp_path / "a.wav", y + rumble(len(y), -28)), Noise())
    assert f.kind == "low" and values["noise_low_dbfs"] == pytest.approx(-28, abs=1)


def test_a_steady_sound_is_neither_noisy_nor_passed(tmp_path):
    (f,), values, verdict = look(write(tmp_path / "a.wav", noise(5 * SR, -30)), Noise())
    assert (f.kind, verdict) == ("unclear", UNSURE) and "at -30 dBFS" in f.text
    # the floor is given all the same
    assert values["noise_dbfs"] == pytest.approx(-30, abs=0.2)
    assert math.isnan(values["snr_db"]) and values["noise_reason"] == "no clear speech"


@pytest.mark.parametrize("over, told", [(8.8, True), (9.2, False)])
def test_what_stands_out_is_not_in_noise_whatever_it_is(tmp_path, monkeypatch, over, told):
    # without the loudest twentieth, half of it is sound and half is the background, and kudio
    # makes out no speech. That is *over* dB over the background, and 9 are enough
    n = 12 * SR
    y = noise(n, -40)
    y[:round(0.525 * n)] *= np.sqrt(2 * (10 ** (over / 10) + 1) - 1)
    given(monkeypatch, floor=-40.0, reason="no clear speech")
    (f,), values, verdict = look(write(tmp_path / "a.wav", y), Noise())
    assert (f.kind, verdict) == (("unclear", UNSURE) if told else ("unmeasured", PASS))
    assert values["noise_reason"] == "no clear speech"
    if not told:
        assert f.text == (
            "How far the voice is over the background was not measured: no clear voice was made "
            "out. All of it together is 9 dB over its quiet moments, so it does not count as "
            "noisy.")
        assert (f.value, f.threshold) == (pytest.approx(over, abs=0.2), 9)
    # the setting goes for this as well, less the 3 dB
    assert look(write(tmp_path / "a.wav", y), Noise({"under": 14}))[2] == UNSURE


def test_a_knock_is_not_what_stands_out(tmp_path):
    y = noise(10 * SR, -40)
    y[5 * SR:5 * SR + 3 * SR // 10] += noise(3 * SR // 10, -10, seed=2)
    (f,), values, verdict = look(write(tmp_path / "a.wav", y), Noise())
    assert (f.kind, verdict) == ("unclear", UNSURE)
    assert values["noise_dbfs"] == pytest.approx(-40, abs=0.5)


def test_pauses_that_are_all_zeros_are_no_background(tmp_path):
    y = np.tile(np.r_[noise(2 * SR, -30), np.zeros(3 * SR)], 12)
    (f,), values, verdict = look(write(tmp_path / "a.wav", y), Noise())
    assert (f.kind, verdict) == ("no-pause", UNSURE) and "pauses that are all zeros" in f.text
    assert values["noise_reason"] == "digital silence"


@pytest.mark.parametrize("down, told", [(-5, True), (-20, False)])
def test_without_a_floor_it_goes_by_the_quietest_moments(tmp_path, monkeypatch, down, told):
    # a fifth of it is so many dB under the rest, and a moment of it is next to nothing
    y = noise(5 * SR, -20)
    y[:SR] *= 10 ** (down / 20)
    y[:SR // 5] *= 0.01
    given(monkeypatch, floor=math.nan, reason="no pauses", floor_reason="no pauses")
    (f,), values, verdict = look(write(tmp_path / "a.wav", y), Noise())
    assert (f.kind, verdict) == (("no-pause", UNSURE) if told else ("unmeasured", PASS))
    assert ("there is no pause in it" in f.text) is not told
    assert values["noise_reason"] == "no pauses"


@pytest.mark.parametrize("words, pause, noisy, why", [
    (20, 0.5, None, "the pauses are all zeros"), (1, 0.5, -60, "the recording is too short"),
    (20, 0.0, -60, "there is no pause in it")])
def test_a_pass_without_a_figure_says_why_there_is_none(tmp_path, words, pause, noisy, why):
    y = talk(words, pause)
    y = y if noisy is None else y + noise(len(y), noisy)
    (f,), values, verdict = look(write(tmp_path / "a.wav", y), Noise())
    # all of it was looked at, so with this check alone it is a pass, and not "not checked"
    assert (f.kind, verdict) == ("unmeasured", PASS) and f": {why}. All of it" in f.text
    assert math.isnan(values["snr_db"]) and background.WHY[values["noise_reason"]] == why


def test_a_reason_that_is_new_to_it_is_given_as_it_is(tmp_path, monkeypatch):
    given(monkeypatch, floor=-60.0, reason="beyond me")
    (f,), *_ = look(write(tmp_path / "a.wav", talk(4)), Noise())
    assert f.kind == "unmeasured" and "measured: beyond me. All" in f.text


def test_too_short_is_no_pass_and_silence_is_told_once(tmp_path):
    for n in (100, SR // 2):
        findings, values, verdict = look(write(tmp_path / "a.wav", noise(n, -30)), Noise())
        assert ([f.kind for f in findings], verdict) == (["no-pause"], UNSURE)
        assert values["noise_reason"] == "too short"
    for n in (SR // 2, 5 * SR):
        (c,) = run_checks([write(tmp_path / "a.wav", np.zeros(n))], [Noise()]).files
        assert ([f.name for f in c.findings], c.verdict()) == (["file.silent"], UNUSABLE)
        assert not c.outcomes["noise"].done


# ----------------------------------------------------------------- Changes

def test_a_fan_that_comes_on_is_told_when_and_by_how_much(tmp_path):
    y = np.r_[noise(70 * SR, -50), noise(60 * SR, -41, seed=2)]
    (f,), values, verdict = look(write(tmp_path / "a.wav", y), Changes())
    assert (f.kind, verdict) == ("louder", LOOK)
    assert f.text == "From 1:10 on, the background is 9 dB louder."
    # the page puts its mark there
    assert f.start == pytest.approx(70, abs=0.1) and f.end is None
    assert (f.value, f.unit) == (pytest.approx(9, abs=0.2), "dB")
    assert values == {"changes": 1, "change_at": "70.0", "noise_before": " -50.0",
                      "noise_after": " -41.0", "voice_before": "nan", "voice_after": "nan"}
    (f,), *_ = look(write(tmp_path / "b.wav", y[::-1]), Changes())
    assert f.text == "From 1:00 on, the background is 9 dB quieter."
    assert f.value == pytest.approx(-9, abs=0.2)


def test_no_change_is_a_pass_and_has_a_number(tmp_path):
    findings, values, verdict = look(write(tmp_path / "a.wav", noise(50 * SR, -40)), Changes())
    assert (findings, values, verdict) == ([], {"changes": 0}, PASS)


def test_what_is_said_where_there_is_no_floor(tmp_path, monkeypatch):
    nan = math.nan
    found = kudio.Changes((kudio.Change(61.26, (nan, nan), (-20.0, -31.4)),
                           kudio.Change(3700.0, (nan, -60.0), (-25.0, nan)),
                           kudio.Change(3800.0, (-60.0, -50.4), (-25.0, -40.0))), "")
    monkeypatch.setattr(kudio.Changes, "from_blocks", lambda blocks: list(blocks) and found)
    findings, values, _ = look(write(tmp_path / "a.wav", talk(2)), Changes())
    assert [(f.kind, f.text, f.start) for f in findings] == [
        ("voice", "From 1:01 on, the voice is at -31 dBFS. Before that it is at -20 dBFS.", 61.26),
        ("other", "From 1:01:40 on, the quiet moments are at another level.", 3700),
        ("louder", "From 1:03:20 on, the background is 10 dB louder.", 3800)]
    assert [f.value for f in findings] == [pytest.approx(-11.4), None, pytest.approx(9.6)]
    assert values == {"changes": 3, "change_at": "61.3 3700.0 3800.0",
                      "noise_before": "nan nan -60.0", "noise_after": "nan -60.0 -50.4",
                      "voice_before": " -20.0 -25.0 -25.0", "voice_after": " -31.4 nan -40.0"}


@pytest.mark.parametrize("floor, speech, kind", [
    # a gate that was switched on leaves zeros in the pauses, and the voice as it was
    ((-60.0, math.nan), (-20.0, -20.3), "other"), ((-60.0, math.nan), (-20.0, -21.0), "voice"),
    # of a noise that comes and goes only the quiet moments may have changed
    ((-44.3, -44.0), (math.nan, math.nan), "other"), ((-44.3, -44.0), (-20.0, -26.0), "voice"),
    ((-44.3, -43.3), (-20.0, -26.0), "louder"), ((-44.3, -45.3), (-20.0, -20.0), "quieter")])
def test_what_is_as_it_was_is_not_said_to_have_changed(tmp_path, monkeypatch, floor, speech, kind):
    found = kudio.Changes((kudio.Change(61.0, floor, speech),), "")
    monkeypatch.setattr(kudio.Changes, "from_blocks", lambda blocks: list(blocks) and found)
    (f,), values, _ = look(write(tmp_path / "a.wav", talk(2)), Changes())
    assert f.kind == kind and " 0 dB" not in f.text
    # the levels are there to look at, whatever is said
    assert values["noise_before"] == f" {floor[0]}"


def test_a_short_file_was_not_checked_and_is_no_worse_for_it(tmp_path):
    class Other(Check):
        code, title = "other", "Another check"

        def measure(self, part):
            pass

        def conclude(self, take, measured):
            return Outcome()
    y = noise(39 * SR, -40)
    for y in (y, np.r_[y, np.zeros(20 * SR)]):          # digital silence does not count
        path = write(tmp_path / "a.wav", y)
        (f,), values, verdict = look(path, Changes())
        assert (f.kind, values, verdict) == ("short", {}, NOT_CHECKED)
        assert look(path, Changes(), Other())[2] == PASS


# ---------------------------------------------------- read once, in parts

@pytest.mark.parametrize("seconds", [7.0, 30.0])
def test_a_long_file_comes_to_the_same_and_is_read_once(tmp_path, monkeypatch, seconds):
    y = talk(40)
    y = y + np.r_[noise(len(y) // 2, -34), noise(len(y) - len(y) // 2, -28, seed=2)]
    path = write(tmp_path / "a.wav", y)
    whole = look(path, Noise(), Changes())
    assert [f.name for f in whole[0]] == ["noise.noisy", "changes.louder"]
    in_parts(monkeypatch, seconds)
    opened, file_blocks = [], kudio.file_blocks
    monkeypatch.setattr(kudio, "file_blocks",
                        lambda *a, **k: opened.append(a) or file_blocks(*a, **k))
    assert look(path, Noise(), Changes()) == whole
    assert len(opened) == 1


def test_one_channel_is_kept_to_when_the_average_has_lost_it(tmp_path, monkeypatch):
    y = talk(20)
    y = y + noise(len(y), -30)
    alone = look(write(tmp_path / "a.wav", y), Noise())
    opposed = write(tmp_path / "b.wav", np.stack([0.5 * y, y, -1.5 * y], 1))
    for seconds in (1000.0, 7.0):
        in_parts(monkeypatch, seconds)
        findings, values, _ = look(opposed, Noise())
        assert [(f.kind, f.channel) for f in findings] == [("noisy", 2)]
        assert values["snr_db"] == pytest.approx(alone[1]["snr_db"], abs=1e-3)
    # every file of a run has a channel of its own
    done = run_checks([write(tmp_path / "a.wav", y), opposed, str(tmp_path / "a.wav")], [Noise()])
    assert [f.channel for c in done.files for f in c.findings] == [None, 2, None]
    # which of two is the louder can change, and the first part has settled it
    lean = np.where(np.arange(len(y)) < len(y) // 2, 0.02, -0.02)
    path = write(tmp_path / "d.wav", np.stack([(1 + lean) * y, (lean - 1) * y], 1))
    findings, *_ = look(path, Noise())
    assert [(f.kind, f.channel) for f in findings] == [("noisy", 0)]
    fan = np.r_[noise(30 * SR, -50), noise(30 * SR, -40)]
    findings, *_ = look(write(tmp_path / "e.wav", np.stack([fan, -1.1 * fan], 1)), Changes())
    assert [(f.kind, f.channel) for f in findings] == [("louder", 1)]
    # two that say the same are averaged
    findings, *_ = look(write(tmp_path / "c.wav", np.stack([y, y], 1)), Noise())
    assert [(f.kind, f.channel) for f in findings] == [("noisy", None)]


def test_a_part_without_any_sound_does_not_settle_the_channel(tmp_path, monkeypatch):
    in_parts(monkeypatch, 7.0)
    y = np.r_[np.zeros(20 * SR), noise(30 * SR, -50), noise(30 * SR, -40)]
    findings, *_ = look(write(tmp_path / "a.wav", np.stack([y, -1.1 * y], 1)), Noise(), Changes())
    assert [(f.name, f.channel) for f in findings] == [("noise.unclear", 1), ("changes.louder", 1)]


@pytest.mark.parametrize("taken", [0, 1, 3])
def test_kudio_may_know_before_the_end_of_a_file(tmp_path, monkeypatch, taken):
    in_parts(monkeypatch, 2.0)
    found = kudio.Changes((), "too short")

    def from_blocks(blocks):
        for _ in range(taken):
            next(iter(blocks))
        return found
    monkeypatch.setattr(kudio.Changes, "from_blocks", from_blocks)
    path, out = write(tmp_path / "a.wav", noise(20 * SR, -40)), []
    # in a thread, or a check that waits for ever would keep the suite with it
    run = threading.Thread(target=lambda: out.append(look(path, Changes())), daemon=True)
    run.start()
    run.join(20)
    assert out and [f.kind for f in out[0][0]] == ["short"]


def test_kudio_may_refuse_before_it_asks_for_anything(monkeypatch):
    def refusing(blocks):
        raise kudio.FeatureError("no")
    monkeypatch.setattr(kudio.Changes, "from_blocks", refusing)
    y, out = noise(SR, -40).astype(np.float32), []
    part = checks.Part(y, SR, 0, len(y), 0, len(y), lambda: None)

    def measure():
        with pytest.raises(kudio.FeatureError):
            Changes().measure(part)
        out.append("told")
    run = threading.Thread(target=measure, daemon=True)
    run.start()
    run.join(20)
    assert out == ["told"]


def waiting():
    """How many threads are there once those that were let go of are gone."""
    gc.collect()
    for t in threading.enumerate():
        if t.daemon and t is not threading.current_thread():
            t.join(5)
    return threading.active_count()


def test_nothing_waits_for_a_file_that_was_left_in_the_middle(tmp_path, monkeypatch):
    in_parts(monkeypatch, 2.0)
    before = waiting()
    y = noise(20 * SR, -40)
    good = write(tmp_path / "good.wav", y)
    y[11 * SR] = np.nan
    bad = write(tmp_path / "bad.wav", y)
    made = [Noise(), Changes()]
    with pytest.warns(UserWarning, match="not finite"):
        done = run_checks([bad, good, bad], made)
    assert [[f.kind for f in c.findings] for c in done.files] == [
        ["not-finite", "damaged", "damaged"], ["unclear", "short"],
        ["not-finite", "damaged", "damaged"]]
    del made
    assert waiting() == before
    # and after a stop in the middle of a file, which kudio is not to take for the end of it
    calls, ended = [], []
    monkeypatch.setattr(kudio.Changes, "from_blocks",
                        lambda blocks: ended.append(len(list(blocks))))
    done = run_checks([good], [Noise(), Changes()], stop=lambda: calls.append(0) or len(calls) > 9)
    assert done.stopped and not done.files
    assert waiting() == before
    assert ended == []


@pytest.mark.parametrize("error, text", [
    (kudio.FeatureError("no"), checks.NO_ANSWER["failed"]),
    (MemoryError(), checks.NO_ANSWER["memory"])])
@pytest.mark.parametrize("after", [0, 1, 99])
def test_an_error_in_kudio_is_a_line_and_the_next_file_goes_on(tmp_path, monkeypatch, error, text,
                                                              after):
    in_parts(monkeypatch, 2.0)
    path, from_blocks = write(tmp_path / "a.wav", noise(8 * SR, -40)), kudio.Changes.from_blocks
    left = [1]

    def failing(blocks):
        if not left:
            return from_blocks(blocks)
        left.pop()
        for i, _ in enumerate(blocks):
            if i == after:
                raise error
        raise error
    monkeypatch.setattr(kudio.Changes, "from_blocks", failing)
    done = run_checks([path, path], [Changes()])
    assert [[(f.kind, f.text) for f in c.findings] for c in done.files] == [
        [("failed", text)], [("short", Changes.kinds["short"].says)]]


def test_no_samples_are_kept_of_a_file():
    y = noise(10 * SR, -40).astype(np.float32)
    part = checks.Part(y, SR, 0, len(y), 0, len(y), lambda: None)
    assert Changes().measure(part) is None
    assert Noise().measure(part).nbytes < y.nbytes / 400


def test_the_page_can_describe_them():
    for check in (Noise, Changes):
        assert json.loads(json.dumps(check.describe()))["code"] == check.code
        assert all(k.label and k.says for k in check.kinds.values())
    # that there is no answer is no verdict to choose
    assert set(Changes.kinds) - set(Changes.describe()["kinds"]) == {"short"}
    assert set(Noise.kinds) - set(Noise.describe()["kinds"]) == {"unmeasured"}
