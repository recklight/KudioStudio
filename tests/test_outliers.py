# -*- coding: utf-8 -*-
"""Which files of a folder are unlike the rest. The figures are made up here, so that what
has to come out can be worked out by hand."""
import math

import numpy as np
import pytest

import kudio
from kudiostudio.tools import outliers, survey
from kudiostudio.tools.outliers import (
    CENTRES, FEW_FIGURES, FEW_FILES, NO_FIGURE, OTHER_RATE, compare)

# a folder has files without a figure, and that is no reason for numpy to warn
pytestmark = pytest.mark.filterwarnings("error")

SR, FILES = 16000, 20
#: the band around 5040 Hz
ONE = (4489, 5657)
FLAT = np.ones(survey.SPECTRUM_SIZE // 2 + 1, np.float32)
#: the third octaves that 16 kHz reaches, from 99 Hz to 6.3 kHz
BANDS = 19
USUAL = {"loudness": -23.0, "floor": -60.0, "snr": 35.0}


def folder(files=FILES, **given):
    """*files* that are alike in everything but what is given."""
    figures = {name: [usual] * files for name, usual in USUAL.items()}
    return compare(**{**figures, "spectra": [FLAT] * files, "rates": [SR] * files, **given})


def odd(name, away, files=FILES, at=3):
    """The figures of a folder with the file *at* that many dB away."""
    figures = [USUAL[name]] * files
    figures[at] += away
    return {name: figures}


def loose(name, spread, away):
    """Ten files whose figures vary, and an eleventh that is *away*. Wherever that is above
    the median, the median and the median deviation from it, *spread*, stay what they are."""
    return [USUAL[name] + x * spread for x in (-2, -1, -1, -1, 0, 0, 1, 1, 1, 2)] + [
        USUAL[name] + away]


def shaped(low, high, db, sr=SR, power=FLAT):
    """*power* with the band from *low* to *high* Hz turned by that many dB."""
    hz = np.linspace(0, sr / 2, len(power))
    return np.where((hz >= low) & (hz < high), power * 10 ** (db / 10), power)


# ------------------------------------------------------------- what is told

@pytest.mark.parametrize("name, least", [("loudness", 6), ("floor", 8), ("snr", 8)])
@pytest.mark.parametrize("sign", [1, -1])
def test_a_file_is_told_from_so_many_db_up_and_on_which_side(name, least, sign):
    got = folder(**odd(name, sign * (least + 0.1)))
    assert got[name].told == (3,)
    assert got[name].away[3] == pytest.approx(sign * (least + 0.1))
    assert got[name].away[:3] == (0, 0, 0)
    assert (got[name].median, got[name].limit) == (USUAL[name], least)
    # the other figures have nothing to do with it
    assert [n for n in got if n != name and got[n].told] == []
    # a folder where every file is alike tells none for less
    assert folder(**odd(name, sign * (least - 0.1)))[name].told == ()
    assert folder(**odd(name, sign * least))[name].told == ()


@pytest.mark.parametrize("name, times", [("loudness", 3), ("floor", 3.5), ("snr", 3)])
def test_a_folder_that_varies_has_to_be_left_by_more(name, times):
    limit = times * 1.4826 * 4.0
    for away, told in ((limit - 0.1, ()), (limit + 0.1, (10,))):
        got = folder(11, **{name: loose(name, 4.0, away)})[name]
        assert got.limit == pytest.approx(limit) and got.told == told


def test_several_odd_files_are_all_told_and_none_of_the_rest():
    figures = [-11.0] * 5 + [-23.0] * 15
    assert folder(loudness=figures)["loudness"].told == (0, 1, 2, 3, 4)


def test_the_order_of_the_files_makes_no_difference():
    rng = np.random.default_rng(0)
    figures = rng.normal(-23, 1, FILES)
    figures[[2, 11]] += (9, -12)
    spectra = [shaped(100 * 2 ** (i % 6), 8000, i % 3) for i in range(FILES)]
    spectra[7] = shaped(2000, 8000, -40)
    order = rng.permutation(FILES)
    got = folder(loudness=figures, spectra=spectra)
    again = folder(loudness=figures[order], spectra=[spectra[i] for i in order])
    assert got["loudness"].told == (2, 11) and got["spectrum"].told == (7,)
    for name in got:
        assert sorted(order[list(again[name].told)]) == list(got[name].told)
        assert again[name].away == pytest.approx([got[name].away[i] for i in order])


# ------------------------------------------------------ too little to go by

def test_under_ten_files_there_is_no_answer():
    for got in folder(9, **odd("loudness", 30, 9)).values():
        assert (got.reason, got.told, got.have) == (FEW_FILES, (), 9)
        assert len(got.away) == 9 and np.isnan(got.away).all()
        assert got.left_out == (FEW_FILES,) * 9
    assert folder(10, **odd("loudness", 30, 10))["loudness"].told == (3,)
    assert all(got.reason == FEW_FILES for got in compare([], [], [], [], []).values())


@pytest.mark.parametrize("name, none", [
    (name, none) for name in USUAL for none in (None, math.nan, math.inf, -math.inf)
    if (name, none) != ("loudness", -math.inf)])        # that one is a figure, see below
def test_a_figure_is_compared_when_eight_files_have_it(name, none):
    given = odd(name, 20, 10)
    given[name][:2] = [none, none]
    got = folder(10, **given)
    assert (got[name].told, got[name].have, got[name].reason) == ((3,), 8, "")
    assert np.isnan(got[name].away).tolist() == [True, True] + [False] * 8
    assert got[name].left_out == (NO_FIGURE, NO_FIGURE) + ("",) * 8
    given[name][9] = none
    got = folder(10, **given)
    assert (got[name].told, got[name].have, got[name].reason) == ((), 7, FEW_FIGURES)
    assert np.isnan(got[name].away).all()
    assert got[name].left_out == (NO_FIGURE,) * 2 + (FEW_FIGURES,) * 7 + (NO_FIGURE,)
    # the others are compared as before
    assert all(got[n].reason == "" and got[n].have == 10 for n in got if n != name)


def test_a_file_too_quiet_to_measure_is_the_furthest_and_not_left_out():
    # what kudio gives for silence, and for a file that never comes over -70 LUFS
    silent = kudio.loudness(np.zeros(SR), SR)
    assert silent == -math.inf
    for loudness in (-69.0, silent):
        got = folder(loudness=[loudness] + [-23.0] * 19)["loudness"]
        assert (got.told, got.have, got.left_out) == ((0,), 20, ("",) * 20)
    assert got.away[0] == -47 and got.median == -23


def test_a_list_that_is_a_file_short_is_refused():
    for name in (*USUAL, "spectra", "rates"):
        with pytest.raises(ValueError, match="one entry per file"):
            folder(**{name: [None] * (FILES - 1)})


# ------------------------------------------------- loudness and floor at once

@pytest.mark.parametrize("sign", [1, -1])
def test_a_file_turned_up_is_told_once(sign):
    got = folder(**odd("loudness", sign * 12), **odd("floor", sign * 12))
    assert (got["loudness"].told, got["floor"].told) == ((3,), ())
    # the table still has how far away the floor is
    assert got["floor"].away[3] == sign * 12


@pytest.mark.parametrize("loudness, floor, told", [
    (7, 14.9, ()), (7, 15.1, (3,)),             # 8 dB more than the sound came up by
    (9, -9, (3,)),                              # the other way
    (5, 12, (3,))])                             # the loudness is not told, so the floor is
def test_a_floor_that_did_more_than_follow_is_told(loudness, floor, told):
    got = folder(**odd("loudness", loudness), **odd("floor", floor))
    assert got["floor"].told == told


@pytest.mark.parametrize("own, told", [(9, ()), (15, ()), (16, (10,))])
def test_a_floor_that_was_high_before_it_was_turned_up_is_told_once(own, told):
    # the floors of the folder vary, and one that is 15 dB higher is nothing odd there. The
    # file turned up by 12 dB has it 27 dB higher, and it is still one thing that was done
    loudness = [-23.0] * 10 + [-11.0]
    got = folder(11, loudness=loudness, floor=loose("floor", 3.0, own + 12))
    assert got["floor"].limit == pytest.approx(3.5 * 1.4826 * 3)
    assert got["floor"].away[10] == own + 12 > got["floor"].limit
    assert (got["loudness"].told, got["floor"].told) == ((10,), told)


def test_a_floor_is_told_when_the_loudness_is_not_known():
    given = odd("floor", 12)
    figures = [USUAL["loudness"]] * FILES
    figures[3] = None
    assert folder(loudness=figures, **given)["floor"].told == (3,)


# --------------------------------------------------- the shape of the spectrum

def test_the_level_of_a_file_is_not_its_shape():
    spectra = [shaped(1000, 2000, i % 4) for i in range(FILES)]
    was = folder(spectra=spectra)["spectrum"]
    spectra[5] = spectra[5] * 1e-6
    got = folder(spectra=spectra)["spectrum"]
    assert got.told == () and got.away == pytest.approx(was.away)


def test_how_far_a_shape_is_away_and_in_which_band():
    # one band of the 19 turned by x: x less its own share of the mean there, and minus
    # that share in the others
    x = -40.0
    spectra = [FLAT] * FILES
    spectra[4] = shaped(*ONE, x)
    got = folder(spectra=spectra)["spectrum"]
    assert got.told == (4,)
    assert got.away[4] == pytest.approx(abs(x) * math.sqrt(BANDS - 1) / BANDS, abs=0.01)
    hz, db = got.bands[4]
    assert hz == pytest.approx(5040, abs=1) and db == pytest.approx(x * 18 / 19, abs=0.01)
    assert (got.median, got.limit, got.have) == (0, 7, FILES)


@pytest.mark.parametrize("away, told", [(6.9, ()), (7.1, (4,))])
def test_a_shape_is_told_from_seven_db_up(away, told):
    spectra = [FLAT] * FILES
    spectra[4] = shaped(*ONE, away * BANDS / math.sqrt(BANDS - 1))
    got = folder(spectra=spectra)["spectrum"]
    assert got.away[4] == pytest.approx(away, abs=0.01) and got.told == told


def test_shapes_that_vary_have_to_be_left_by_more():
    # a file away by 0, 4 or 8 dB and the median at 4, so the median deviation is 4 too
    turned = [0] * 3 + [4, -4] * 2 + [8, -8, 8]
    made = BANDS / math.sqrt(BANDS - 1)
    spectra = [shaped(*ONE, x * made) for x in turned]
    got = folder(len(turned), spectra=spectra)["spectrum"]
    assert got.away == pytest.approx(np.abs(turned), abs=0.01)
    assert got.median == pytest.approx(4, abs=0.01) and got.told == ()
    assert got.limit == pytest.approx(4 + 4 * 1.4826 * 4, abs=0.02)


def test_a_band_with_nothing_in_it_is_a_number_of_db():
    spectra = [FLAT] * FILES
    spectra[4] = np.where(np.linspace(0, SR / 2, len(FLAT)) < 2828, FLAT, 0)
    got = folder(spectra=spectra)["spectrum"]
    assert got.told == (4,) and math.isfinite(got.away[4])
    # four bands are empty, and count as 100 dB under the rest
    assert got.bands[4][1] == pytest.approx(-100 * (1 - 4 / BANDS), abs=0.5)


def test_what_is_under_100_hz_does_not_count():
    spectra = [FLAT] * FILES
    spectra[4] = shaped(0, 85, 60)
    assert folder(spectra=spectra)["spectrum"].away[4] == pytest.approx(0, abs=0.01)


@pytest.mark.parametrize("none", [None, np.zeros_like(FLAT), np.full_like(FLAT, np.nan),
                                  np.full_like(FLAT, np.inf)])
def test_a_file_without_a_spectrum_is_left_out(none):
    spectra = [none, none, shaped(3000, 8000, -50)] + [FLAT] * 7
    got = folder(10, spectra=spectra)["spectrum"]
    assert (got.told, got.have) == ((2,), 8)
    assert np.isnan(got.away[:2]).all() and got.bands[:2] == (None, None)
    assert got.left_out == (NO_FIGURE, NO_FIGURE) + ("",) * 8
    got = folder(10, spectra=[none] * 10)["spectrum"]
    assert (got.reason, got.have, got.told) == (FEW_FIGURES, 0, ())
    assert got.left_out == (NO_FIGURE,) * 10


# ------------------------------------------------- several rates in one folder

def test_one_file_at_a_low_rate_does_not_take_the_top_off_the_others():
    rates = [8000] + [48000] * 19
    spectra = [FLAT] * 20
    spectra[6] = shaped(9000, 24000, -40, sr=48000)
    spectra[9] = None
    got = folder(rates=rates, spectra=spectra)["spectrum"]
    assert got.told == (6,) and got.bands[6][0] > 9000
    # it has nothing up there to be compared by, and that is not the same as no spectrum
    assert got.have == 18 and math.isnan(got.away[0]) and got.bands[0] is None
    assert got.left_out == (OTHER_RATE,) + ("",) * 8 + (NO_FIGURE,) + ("",) * 10


@pytest.mark.parametrize("high", [1, 10])
def test_files_at_a_higher_rate_are_compared_by_what_all_have(high):
    rates = [48000] * high + [16000] * (20 - high)
    # what is above 8 kHz only some have, and it is not held against them
    spectra = [shaped(8000, 24000, -60, sr=48000)] * high + [FLAT] * (20 - high)
    got = folder(rates=rates, spectra=spectra)["spectrum"]
    assert (got.have, got.told) == (20, ())
    spectra[0] = shaped(2000, 24000, -60, sr=48000)
    assert folder(rates=rates, spectra=spectra)["spectrum"].told == (0,)


@pytest.mark.parametrize("files, high, have, top", [
    (12, 6, 12, 6350), (12, 7, 12, 6350),       # seven are too few to go by on their own
    (12, 8, 8, 16000), (16, 9, 9, 16000)])
def test_no_folder_is_left_without_an_answer_for_the_rates_in_it(files, high, have, top):
    rates = [48000] * high + [16000] * (files - high)
    spectra = [FLAT] * files
    spectra[0] = shaped(top * 0.88, 24000, -60, sr=48000)
    got = folder(files, rates=rates, spectra=spectra)["spectrum"]
    assert (got.reason, got.have, got.told) == ("", have, (0,))
    assert got.bands[0][0] == pytest.approx(top, rel=0.01)
    assert got.left_out == ("",) * have + (OTHER_RATE,) * (files - have)


def test_at_192_khz_the_lowest_bands_are_there_as_well():
    got = folder(rates=[192000] + [48000] * 19)["spectrum"]
    assert got.have == 20 and got.away == pytest.approx([0] * 20)


def test_a_rate_too_low_for_any_band_is_no_figure():
    got = folder(rates=[100] * FILES)["spectrum"]
    assert got.reason == FEW_FIGURES and got.left_out == (NO_FIGURE,) * FILES


# ---------------------------------------------------------------- with sound

def test_a_low_passed_recording_among_others():
    rng = np.random.default_rng(0)
    takes = [kudio.lowpass(0.05 * rng.standard_normal(2 * SR), SR, cutoff=7000, order=1)
             for _ in range(10)]
    takes[2] = kudio.lowpass(takes[2], SR, cutoff=3400)
    takes[7] = 4 * takes[7]
    got = compare([kudio.loudness(y, SR) for y in takes], [None] * 10, [None] * 10,
                  [survey.take_spectrum(y, SR) for y in takes], [SR] * 10)
    assert got["spectrum"].told == (2,) and got["spectrum"].bands[2][0] == CENTRES[BANDS - 1]
    assert got["loudness"].told == (7,)
    assert got["loudness"].away[7] == pytest.approx(12, abs=0.3)
    assert got["floor"].reason == got["snr"].reason == FEW_FIGURES


def test_the_names_are_those_of_the_limits():
    assert list(folder()) == list(outliers.LIMITS)
