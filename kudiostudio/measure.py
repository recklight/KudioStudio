# -*- coding: utf-8 -*-
"""Level, loudness and "is this recording usable" -- `kudio.audio_report`.

The measuring half of the Levels readout, apart from any window;
`Studio.levels` turns it into what the page shows.

kudio measures a clip whole, in float64 and with several arrays of its length:
some 55 bytes for a sample, 3.6 GB for half an hour at 32 kHz. So a long one is
measured in parts here and the parts are put together, and it comes out as it does
of the whole clip.
"""
from __future__ import annotations

import logging
import math
from dataclasses import replace
from typing import Any, Dict, Iterator, NamedTuple, Optional

import numpy as np

import kudio
from kudiostudio.tools.recordings import until_the_run_ends, whole_report

log = logging.getLogger(__name__)

#: Above this, a converter or a lossy encoder is likely to clip on the
#: waveform between the samples even though no sample is at full scale. -1 dBTP
#: is the usual delivery ceiling; the warning fires at the ceiling itself.
TRUE_PEAK_WARN_DBTP = -1.0

#: A clip of up to so many samples is measured whole, three minutes at 32 kHz, and a
#: longer one in parts of so many.
WHOLE_SAMPLES, PART_SAMPLES = 6_000_000, 500_000
#: Seconds between two values of a loudness curve, and the window that BS.1770 gates.
HOP, GATED = 0.1, 0.4
#: What kudio.audio_report goes by: the level of 30 ms every 15 ms, with what is 40 dB under
#: the loud ones as silence; for the bandwidth the average spectrum of so many samples, down
#: to 50 dB under its highest, and that of so many for where the content stops; and the
#: samples as 24 bits, but for those at full scale.
FRAME, STEP, SILENT_UNDER = 0.030, 0.015, 40.0
SPECTRUM, BAND_UNDER, EDGES = 1024, 50.0, 8192
TOP = 1 << 23
#: How many samples of its neighbours a part has faded at each end for the true peak, and
#: as many again as they are. The filter of kudio.true_peak reaches over ten.
EDGE = 1000


class Measurement(NamedTuple):
    """Everything the readout shows, measured together from one array.

    Three kudio calls, made one after the other on the same samples and
    kept together per version of the audio, so the Levels box never shows
    figures from two different moments of an edit. The range is read off
    the curve rather than measured again.
    """

    report: object                       # kudio.AudioReport
    true_peak_db: float
    curve: Optional[object]              # kudio.LoudnessCurve, or None
    range_lu: float


def measure(y, sr) -> Measurement:
    """Everything the Levels box reports. Half an hour of sound takes
    half a minute, so `Studio.levels` calls this with its lock released."""
    if len(y) > WHOLE_SAMPLES:
        return _measure_long(y, sr)
    report = kudio.audio_report(y, sr)
    peak = kudio.true_peak(y, sr)
    try:
        curve = kudio.loudness_over_time(y, sr)
    except Exception as e:               # clip shorter than the 3 s window
        log.debug("no loudness curve: %s", e)
        return Measurement(report, peak, None, float("nan"))
    return Measurement(report, peak, curve, curve.range_lu)


def _measure_long(y: np.ndarray, sr: int) -> Measurement:
    count = math.ceil(len(y) / PART_SAMPLES)
    # two can be at the end of the same run
    cuts = sorted({until_the_run_ends(y, len(y) * i // count, sr) for i in range(count + 1)})
    reports = [kudio.audio_report(y[first:last], sr) for first, last in zip(cuts, cuts[1:])]
    broken = [r for r in reports if r.non_finite_samples]
    if broken:
        # one sample that is no number leaves none of the figures of the whole clip
        return Measurement(replace(
            broken[0], duration=len(y) / sr,
            clipped_samples=sum(r.clipped_samples for r in reports),
            non_finite_samples=sum(r.non_finite_samples for r in reports)),
            math.nan, None, math.nan)
    report = whole_report(reports)
    report = replace(report, lufs=_gated(_curve(y, sr, GATED).lufs), **_grid(y), **_band(y, sr),
                     **_floor(y, sr))
    curve = _curve(y, sr, kudio.SHORT_TERM)
    return Measurement(report, _true_peak(y, sr), curve, curve.range_lu)


def _frames(y: np.ndarray, size: int, hop: int) -> Iterator[np.ndarray]:
    """The frames of a long clip as kudio cuts them, ``(frames, size)`` for a part at a time."""
    count, each = 1 + (len(y) - size) // hop, PART_SAMPLES // hop
    for first in range(0, count, each):
        part = y[first * hop:(min(first + each, count) - 1) * hop + size].astype(np.float64)
        yield np.lib.stride_tricks.sliding_window_view(part, size)[::hop]


def _floor(y: np.ndarray, sr: int) -> Dict[str, float]:
    """The noise floor, the SNR and the silence. The level of every frame is kept for them,
    which is 140,000 numbers for 35 minutes."""
    size, hop = max(16, round(FRAME * sr)), max(1, round(STEP * sr))
    # of the samples and not of the parts: an offset alone has to leave nothing at all
    mean = np.mean(y, dtype=np.float64)
    of = [(np.mean((frames - mean) ** 2, axis=1), ~frames.any(axis=1))
          for frames in _frames(y, size, hop)]
    power, zero = (np.concatenate(each) for each in zip(*of))
    with np.errstate(divide="ignore"):
        db = 10.0 * np.log10(power)
    there = db[np.isfinite(db)]
    if not there.size:
        return dict(silence_ratio=1.0, noise_floor_dbfs=-math.inf, estimated_snr_db=-math.inf)
    floor, loud = np.percentile(there, [10, 95]).tolist()
    if zero.mean() >= 0.1:              # the pauses are of zeros, and so is the floor
        floor = -math.inf
    return dict(silence_ratio=float(np.mean((db < loud - SILENT_UNDER) | zero)),
                noise_floor_dbfs=floor, estimated_snr_db=loud - floor)


def _band(y: np.ndarray, sr: int) -> Dict[str, Any]:
    """How far up the content goes, and whether it stops there. For that kudio goes by the
    average spectrum alone, so it is asked about a click that has the one of all of it."""
    def spectrum(window: np.ndarray) -> np.ndarray:
        size = len(window)
        return sum(np.sum(np.abs(np.fft.rfft(frames * window)) ** 2, axis=0)
                   for frames in _frames(y, size, size // 2))
    power, window = spectrum(np.hanning(SPECTRUM)), np.hanning(EDGES + 1)[:-1]
    there = np.flatnonzero(power > power.max() * 10 ** (-BAND_UNDER / 10))
    click = np.roll(np.fft.irfft(np.sqrt(spectrum(window))), EDGES // 2)
    # kudio puts the window over it again, so it is taken out here. Where that is 0 the click
    # has to be 0 too, and what it is moved by for that is in the bin of 0 Hz alone
    click -= click[0]
    click[1:] /= window[1:]
    report = kudio.audio_report(click, sr)
    return dict(bandwidth_hz=float(there[-1] * sr / SPECTRUM) if there.size else 0.0,
                **{name: getattr(report, name) for name in (
                    "band_limited", "source_rates", "mirrored", "band_edge_hz")})


def _grid(y: np.ndarray) -> Dict[str, float]:
    """The step that all the samples are on, and the bits that makes: none when there are
    fewer than 16 levels to tell by."""
    step, base, levels = 0, None, np.empty(0, np.int64)
    for first in range(0, len(y), PART_SAMPLES):
        part = y[first:first + PART_SAMPLES].astype(np.float64) * TOP
        whole = part.astype(np.int64)
        if not np.array_equal(part, whole):
            break
        whole = whole[np.abs(whole) < 0.999 * TOP]
        if len(levels) < 16:
            levels = np.unique(np.append(levels, whole))[:16]
        if len(whole):
            base = whole[0] if base is None else base
            step = int(np.gcd.reduce(np.append(whole - base, step)))
    else:
        if len(levels) == 16:
            return dict(sample_step=step / TOP, grid_bits=24.0 - math.log2(step))
    return dict(sample_step=0.0, grid_bits=math.nan)


def _curve(y: np.ndarray, sr: int, window: float) -> kudio.LoudnessCurve:
    """`kudio.loudness_over_time` of a long clip. Each part begins a second early, and by
    then the filter in front of the measurement has settled."""
    hop, size, early = round(HOP * sr), round(window * sr), round(1 / HOP)
    windows, each = 1 + (len(y) - size) // hop, PART_SAMPLES // hop
    lufs = []
    for first in range(0, windows, each):
        start, last = max(first - early, 0), min(first + each, windows)
        part = kudio.loudness_over_time(y[start * hop:(last - 1) * hop + size], sr,
                                        window=window, hop=HOP)
        lufs.append(part.lufs[first - start:])
    times = (np.arange(windows) * hop + size / 2) / sr
    return kudio.LoudnessCurve(np.concatenate(lufs), times, sr, window, HOP)


def _gated(lufs: np.ndarray) -> float:
    """`kudio.loudness` from the loudness of each of its blocks: the mean of the power of
    those over -70 LUFS and no more than 10 LU under the mean of these."""
    def mean(kept: np.ndarray) -> float:
        power = float(np.mean(10.0 ** (lufs[kept] / 10.0))) if kept.any() else 0.0
        return 10.0 * math.log10(power) if power > 0 else -math.inf
    loud = lufs > -70.0
    return mean(loud & (lufs > mean(loud) - 10.0))


def _true_peak(y: np.ndarray, sr: int) -> float:
    """`kudio.true_peak` of a long clip, the highest of its parts. A part that begins in the
    middle of a wave would have a peak there that the clip has not, so it is faded in and
    out over what it has of its neighbours."""
    fade = np.sin(np.linspace(0, np.pi / 2, EDGE, dtype=np.float32)) ** 2
    peaks = []
    for first in range(0, len(y), PART_SAMPLES):
        start, end = max(first - 2 * EDGE, 0), first + PART_SAMPLES + 2 * EDGE
        part = np.array(y[start:end])
        if start:
            part[:EDGE] *= fade
        if end < len(y):
            part[-EDGE:] *= fade[::-1]
        peaks.append(kudio.true_peak(part, sr))
    return max(peaks)


__all__ = ["Measurement", "measure", "TRUE_PEAK_WARN_DBTP"]
