# -*- coding: utf-8 -*-
"""Which recordings of a folder are unlike the rest of it.

Loudness, noise floor, signal-to-noise ratio and the shape of the spectrum, each held
against the median of the folder. Nothing here reads a file: the figures have been
measured by then, and :func:`compare` takes one of each per file.

A file is told when it is away from the median by more than a number of dB and also by
more than a number of spreads. Without the second, a folder that varies a lot would have
half its files told; without the first, one where every take is alike would have a file
told for 1 dB. The spread is the median absolute deviation, which a few odd files do not
move, times 1.4826, which makes it the standard deviation where the figures are normally
distributed.

The limits come from 26 talkers of VoiceBank-DEMAND, each taken as a folder of 40 clean
sentences. Of those 1,040 files 8 were told, by the four figures together. One file changed
among 40 was told when it was 10 dB louder or quieter (98% of the time; at 6 dB 54%),
low-passed at 3.4 kHz or under (all), or in noise at an SNR of 10 dB (98%; at 15 dB 75%).

What it does not do:

* Hear a room. A file with a reverberation time of 0.6 s among dry ones was told 3% of
  the time.
* Say which half is wrong. With 30% of a folder 12 dB louder it told 87% of those, with
  40% a quarter.
* Vouch for other material. The limits were set on short English sentences read in a
  studio, and a folder of anything else can vary more or less than that.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Dict, Optional, Sequence, Tuple

import numpy as np

#: the least dB from the median that is told, and the least number of spreads
LIMITS = {"loudness": (6.0, 3.0), "floor": (8.0, 3.5), "snr": (8.0, 3.0), "spectrum": (7.0, 4.0)}
#: a folder is compared from this many files up, and a figure from this many that have it:
#: a take without a pause has no floor, and among ten there often is one
FEWEST_FILES, FEWEST_FIGURES = 10, 8
#: kudio gives minus infinity for a file with nothing over this, in LUFS. That is quieter
#: than can be measured and not a figure that is missing, so it is compared as this
QUIETEST = -70.0
#: third octaves from 100 Hz, under which it is the room and the handling, to 16 kHz. At
#: 96 kHz and up the bins are so wide that a hum at 50 or 60 Hz gets into the lowest band
CENTRES = 1000.0 * 2.0 ** (np.arange(-10, 13) / 3)
#: a band counts as no more than this many dB under the strongest one. Above the edge of
#: an MP3 there can be nothing at all, and that is no number of dB
DEEPEST = 100.0

#: why a whole figure has no answer, and why one file is not compared by it
FEW_FILES, FEW_FIGURES = "few files", "few figures"
NO_FIGURE, OTHER_RATE = "no figure", "other rate"


@dataclass(frozen=True)
class Against:
    """One figure of every file, held against the folder."""

    #: dB from the median, one per file, and nan for a file that is not compared. Louder,
    #: noisier and a higher SNR are positive. For the spectrum it is how far the shape is
    #: from the median shape (RMS over the bands), and that has no sign
    away: Tuple[float, ...]
    #: why a file is not compared, one per file: NO_FIGURE, OTHER_RATE for a spectrum that
    #: ends under those of most files, or the `reason` of them all; "" for one that is
    left_out: Tuple[str, ...]
    #: which files are told, as places in what was given. Empty as well when there is a
    #: `reason`, and then it does not mean that the files are alike
    told: Tuple[int, ...] = ()
    #: the median of the folder: LUFS, dBFS or dB, and for the spectrum the median of `away`
    median: float = float("nan")
    #: a file is told when `away` is past this, in either direction. Go by `told` all the
    #: same: a floor that moved with the loudness is past it and not told
    limit: float = float("nan")
    #: how many files can be compared
    have: int = 0
    #: why there is no answer: FEW_FILES, FEW_FIGURES, or "" when there is one
    reason: str = ""
    #: for the spectrum the band that differs most in each file, in Hz, and by how many dB
    #: once the two are at one level; None for a file that is not compared. Empty for the
    #: other figures, and when there is no answer
    bands: Tuple[Optional[Tuple[float, float]], ...] = ()


def compare(loudness: Sequence[Optional[float]], floor: Sequence[Optional[float]],
            snr: Sequence[Optional[float]], spectra: Sequence[Optional[np.ndarray]],
            rates: Sequence[int]) -> Dict[str, Against]:
    """The four figures of a folder's files against their medians, under the names of
    `LIMITS`.

    Everything has one entry per file, in the same order: the loudness in LUFS, the noise
    floor in dBFS, the SNR in dB, the spectrum as `survey.take_spectrum` gives it, and the
    sampling rate. None, nan and an infinite value are a file without that figure; it is
    left out there and compared by the others. Only a loudness of minus infinity is one:
    the file is compared as if it were at QUIETEST, and is at least that far away.

    A floor that moved with the loudness is not told on its own: turning a file up by
    12 dB turns its noise up by 12 dB, and that is one thing.
    """
    lengths = {len(x) for x in (loudness, floor, snr, spectra, rates)}
    if len(lengths) != 1:
        raise ValueError("every figure has to have one entry per file")
    loudness = np.maximum(np.array(loudness, dtype=np.float64), QUIETEST)
    out = {"loudness": _against("loudness", loudness), "floor": _against("floor", floor),
           "snr": _against("snr", snr), "spectrum": _against("spectrum", *_shapes(spectra, rates))}
    loud, noise = out["loudness"], out["floor"]
    alone = tuple(i for i in noise.told if i not in loud.told
                  or abs(noise.away[i] - loud.away[i]) > noise.limit)
    out["floor"] = replace(noise, told=alone)
    return out


def _against(name: str, figures: Sequence[Optional[float]], bands: tuple = (),
             missing: Optional[Sequence[str]] = None) -> Against:
    x = np.array(figures, dtype=np.float64)
    x[~np.isfinite(x)] = np.nan
    known = x[~np.isnan(x)]
    reason = (FEW_FILES if len(x) < FEWEST_FILES else
              FEW_FIGURES if len(known) < FEWEST_FIGURES else "")
    left_out = tuple(why if gone else reason for why, gone in zip(
        missing or [NO_FIGURE] * len(x), np.isnan(x)))
    if reason:
        return Against((float("nan"),) * len(x), left_out, have=len(known), reason=reason)
    median = float(np.median(known))
    least, times = LIMITS[name]
    limit = times * 1.4826 * float(np.median(np.abs(known - median)))
    if name == "spectrum":                  # a distance already, and only a long one is odd
        limit += median
    else:
        x = x - median
    limit = max(limit, least)
    return Against(tuple(x.tolist()), left_out,
                   tuple(np.flatnonzero(np.abs(x) > limit).tolist()),
                   median, limit, len(known), "", bands)


def _shapes(spectra: Sequence[Optional[np.ndarray]], rates: Sequence[int]):
    """How far the shape of each spectrum is from the median shape, the band where it is
    furthest, and why a file without the one and the other has none.

    In dB, with the mean over the bands taken off, so that a file turned up is as it was.
    Only the bands that more than half of the files have: one file at 8 kHz does not take
    the top of all the others away, and is itself left out. And that enough files have, or
    7 of 12 at 48 kHz would leave too few to compare where all 12 can be."""
    level = np.array([_third_octaves(p, sr) for p, sr in zip(spectra, rates)])
    level = level.reshape(-1, len(CENTRES))
    had = np.isfinite(level)
    files = had.any(1).sum()
    used = had.sum(0) >= max(files // 2 + 1, min(files, FEWEST_FIGURES))
    missing = [OTHER_RATE if some else NO_FIGURE for some in had.any(1)]
    whole = had[:, used].all(1) & used.any()
    if not whole.any():
        return np.full(len(level), np.nan), (), missing
    shape = level[:, used] - level[:, used].mean(1, keepdims=True)
    off = shape - np.median(shape[whole], axis=0)
    most = np.abs(off).argmax(1)            # of a row of nan the first, and not looked at
    return np.sqrt(np.mean(off ** 2, axis=1)), tuple(
        (float(CENTRES[used][k]), float(row[k])) if ok else None
        for row, k, ok in zip(off, most, whole)), missing


def _third_octaves(power: Optional[np.ndarray], sr: int) -> np.ndarray:
    """The mean power in each band in dB, and nan in the bands that the rate does not reach."""
    out = np.full(len(CENTRES), np.nan)
    if power is None:
        return out
    power = np.asarray(power, dtype=np.float64)
    hz = np.linspace(0.0, sr / 2, len(power))
    first, last = np.searchsorted(hz, (CENTRES * 2 ** (-1 / 6), CENTRES * 2 ** (1 / 6)))
    for i in np.flatnonzero(CENTRES * 2 ** (1 / 6) <= sr / 2):
        # at 192 kHz a bin is 47 Hz, more than the lowest bands are wide
        out[i] = power[first[i]:max(last[i], first[i] + 1)].mean()
    strongest = np.nanmax(out, initial=0.0)
    if not 0.0 < strongest < np.inf:        # silence, or samples that were no numbers
        return np.full(len(CENTRES), np.nan)
    return 10.0 * np.log10(np.maximum(out, strongest * 10.0 ** (-DEEPEST / 10.0)))
