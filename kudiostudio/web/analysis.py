# -*- coding: utf-8 -*-
"""What the plots draw, computed in Python and sent as compact binary.

The page never receives the audio itself. For the waveform it gets, per
pixel column, the lowest and the highest sample in it; for the spectrogram,
the visible stretch of the image already scaled to bytes. Both are a few
kilobytes whatever the length of the clip, which is what keeps a ten-minute
file as quick to zoom as a ten-second one.

The spectrogram is computed by the `kudio` calls that `Settings.call` writes
out for the window, so what is drawn is exactly what a training script would
consume.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Callable, Iterator, Optional, Tuple

import numpy as np

import kudio

#: Analysis views, as the window offers them. The names are what the client
#: sends back.
MODES = ("stft", "mel", "mfcc")

#: The colour range is chosen from the image: a floor near the median keeps
#: the noise bed dark instead of washing everything out to mid-colour.
LEVEL_PERCENTILES = (40.0, 99.8)

#: The largest STFT computed, frames times bins. Every view starts from the
#: full STFT, mel and MFCC included, so this counts n_fft // 2 + 1 bins
#: whatever the view keeps. An STFT view holds a byte for each value: 256 MB
#: here, which is two hours and a quarter at 32 kHz with the usual frame.
#: Ten minutes at 192 kHz with n_fft 65536 and a hop of 8192 is 14,063 frames
#: of 32,769 bins, 461 million, and is refused with what to change.
MAX_IMAGE_VALUES = 256_000_000

#: Up to so many it is worked out in one go: five and a half minutes at 48 kHz with the
#: usual frame, which takes some 300 MB for the moment. In parts it is gone through three
#: or four times, as the colour scale is of all of it.
WHOLE_VALUES = 16_000_000

#: How many are worked out at once of a longer one, about half a minute at 32 kHz. The
#: complex64 STFT, the frames it is taken of and the power are some 30 MB together
#: then, and an hour of it at once would be 3.4 GB.
PART_VALUES = 1_000_000

#: A frame that is long for its hop makes a part larger, as what it reaches over on
#: either side is worked out with it. This is half a gigabyte of complex64.
MAX_PART_VALUES = 64_000_000


def mel_bands_hz(sr: int, n_mels: int) -> Tuple[float, ...]:
    """Where the mel bands from 0 Hz to Nyquist are centred, lowest first: the
    axis of the mel view, from kudio.mel_band_hz, so it is worked out where the
    filters of kudio.melspectrogram are."""
    return tuple(kudio.mel_band_hz(n_mels, sr).tolist())


def mono(y: np.ndarray) -> np.ndarray:
    """*y* as one channel, float32. A session holds mono already; a 2-D
    array is ``(frames, channels)``, as `kudio.file_load` gives it, and is
    mixed down across the channels."""
    y = np.asarray(y, dtype=np.float32)
    if y.ndim == 1:
        return y
    return y.mean(axis=1).astype(np.float32)


@dataclass(frozen=True)
class Peaks:
    """The waveform between *t0* and *t1* as the plot draws it.

    ``kind`` is ``"peaks"`` when there are more samples than columns -- then
    *values* holds a (min, max) pair per column -- and ``"samples"`` when
    zoomed in far enough to draw every sample, which *values* then holds.
    *start* is the time of the first column or sample, *step* the time
    between neighbouring ones.
    """

    kind: str
    start: float
    step: float
    values: np.ndarray


def peaks(y: np.ndarray, sr: int, t0: float, t1: float, columns: int) -> Peaks:
    y = mono(y)
    columns = max(1, int(columns))
    i0 = max(0, int(np.floor(t0 * sr)))
    i1 = min(len(y), int(np.ceil(t1 * sr)) + 1)
    if i1 <= i0:
        return Peaks("samples", i0 / sr, 1.0 / sr, np.zeros(0, np.float32))
    span = y[i0:i1]
    # two samples per column at least, or a column could be one sample and
    # a line drawn between neighbours says more
    if len(span) < 2 * columns:
        return Peaks("samples", i0 / sr, 1.0 / sr, span.astype(np.float32))
    edges = np.linspace(0, len(span), columns + 1).astype(np.int64)
    starts = edges[:-1]
    lows = np.minimum.reduceat(span, starts)
    highs = np.maximum.reduceat(span, starts)
    values = np.empty((columns, 2), np.float32)
    values[:, 0], values[:, 1] = lows, highs
    return Peaks("peaks", i0 / sr, (len(span) / sr) / columns, values)


@dataclass(frozen=True)
class Settings:
    """The analysis parameters, under kudio's own keyword names."""

    mode: str = "stft"
    n_fft: int = 512
    hop_length: int = 256
    n_mels: int = 64
    n_mfcc: int = 40
    #: the STFT's frequency axis on a log scale. How it is drawn, not what is
    #: computed, so the kudio call is the same either way
    log_freq: bool = False

    def checked(self) -> "Settings":
        if self.mode not in MODES:
            raise ValueError(f"unknown view {self.mode!r}")
        # 65536 points is 2.9 Hz a bin at 192 kHz, fine enough to part the
        # lines of a 50 Hz hum
        for name, low, high in (("n_fft", 64, 65536), ("hop_length", 16, 16384),
                                ("n_mels", 8, 256), ("n_mfcc", 4, 128)):
            value = getattr(self, name)
            if not low <= value <= high:
                raise ValueError(f"{name} has to be between {low} and {high}")
        return self

    def call(self) -> str:
        """The kudio call behind the image, as the window shows it."""
        if self.mode == "stft":
            return (f"kudio.STFT(sr, n_fft={self.n_fft}, "
                    f"hop_length={self.hop_length}).forward(y)")
        if self.mode == "mel":
            return (f"kudio.melspectrogram(y, sr=sr, n_frames=1, "
                    f"n_mels={self.n_mels}, n_fft={self.n_fft}, "
                    f"hop_length={self.hop_length})")
        return (f"kudio.mfcc(y, sr, n_mfcc={self.n_mfcc}, n_fft={self.n_fft}, "
                f"hop_length={self.hop_length})")


@dataclass(frozen=True)
class Image:
    """A whole clip's time-frequency image, ``(frames, bins)``."""

    #: float32 as kudio gives it, or for a long clip uint8, scaled to `levels` as
    #: `image_slice` scales it: that is a quarter of the size and draws the same
    data: np.ndarray
    duration: float
    #: the top of the vertical axis: Hz for the STFT, a band or coefficient
    #: count otherwise
    y_max: float
    y_label: str
    y_units: Optional[str]
    levels: Tuple[float, float]
    #: for a mel image, the centre frequency of each band, bottom first, so
    #: the axis can be labelled in Hz where the bands are
    bands_hz: Optional[Tuple[float, ...]] = None


def image(y: np.ndarray, sr: int, settings: Settings,
          levels: Optional[Tuple[float, float]] = None) -> Image:
    """The view *settings* describes, for the whole of *y*, on the colour scale
    *levels* or one of its own."""
    y = mono(y)
    s = settings.checked()
    frames, bins = 1 + len(y) // s.hop_length, s.n_fft // 2 + 1
    if frames * bins > MAX_IMAGE_VALUES or (
            min(frames, _part(s) + 2 * _lead(s)) * bins > MAX_PART_VALUES):
        raise ValueError(f"{frames} frames of {bins} STFT bins is too large to hold; "
                         f"raise hop_length or lower n_fft, or open a shorter clip")
    if frames * bins > WHOLE_VALUES:
        data, levels = _long_image(y, sr, s, levels)
    else:
        data = _whole_image(y, sr, s)
        finite = data[np.isfinite(data)]
        levels = levels or _apart(*(np.percentile(finite, LEVEL_PERCENTILES) if finite.size
                                    else (0.0, 1.0)))
    bands = None
    if s.mode == "stft":
        y_max, label, units = sr / 2.0, "Frequency", "Hz"
    elif s.mode == "mel":
        y_max, label, units = float(s.n_mels), "Mel band", None
        bands = mel_bands_hz(sr, s.n_mels)
    else:
        y_max, label, units = float(s.n_mfcc), "MFCC coefficient", None
    return Image(data, len(y) / sr, y_max, label, units, levels, bands)


def _whole_image(y: np.ndarray, sr: int, s: Settings) -> np.ndarray:
    """``(frames, values)`` of *y* by one call of kudio, float32."""
    if s.mode == "stft":
        data = kudio.STFT(sr=sr, n_fft=s.n_fft, hop_length=s.hop_length).forward(y)
    elif s.mode == "mel":
        # n_frames=1 asks for one vector per frame, i.e. the plain
        # (frames, n_mels) log-mel image rather than stacked context
        data = kudio.melspectrogram(y, sr=sr, n_frames=1, n_mels=s.n_mels,
                                    n_fft=s.n_fft, hop_length=s.hop_length)
    else:
        # (1, frames, n_mfcc), as kudio documents it. Not told apart by which
        # side is longer: a clip of fewer frames than coefficients would be
        # turned on its side
        data = np.reshape(kudio.mfcc(y, sr, n_mfcc=s.n_mfcc, n_fft=s.n_fft,
                                     hop_length=s.hop_length), (-1, s.n_mfcc))
    return np.asarray(data, dtype=np.float32)


def _lead(s: Settings) -> int:
    """How many frames reach past the edge of a part."""
    return math.ceil(s.n_fft // 2 / s.hop_length)


def _part(s: Settings) -> int:
    """How many frames are worked out at once."""
    return max(PART_VALUES // (s.n_fft // 2 + 1), 2 * _lead(s))


def _long_image(y: np.ndarray, sr: int, s: Settings, levels: Optional[Tuple[float, float]]
                ) -> Tuple[np.ndarray, Tuple[float, float]]:
    """What `_whole_image` gives for a long clip, worked out in parts and kept in bytes, and
    its colour scale. A frame is the same whatever is in the call beside it, but for the
    last bit of a mel band; the scale and the top of an MFCC go over the whole clip, so
    they are looked for first."""
    if not math.isfinite(np.sum(y)):
        return _whole_image(y, sr, s), (0.0, 1.0)       # kudio says how many samples are no number
    hop, lead = s.hop_length, _lead(s)
    frames = kudio.STFT(sr=sr, n_fft=s.n_fft, hop_length=hop).n_frames(len(y))
    count = math.ceil(frames / _part(s))
    edges = [frames * i // count for i in range(count + 1)]

    def parts(work: Callable[[np.ndarray, int, Settings], np.ndarray]) -> Iterator[np.ndarray]:
        for first, last in zip(edges, edges[1:]):
            start = max(first - lead, 0)
            end = (last - 1) * hop + s.n_fft - s.n_fft // 2
            yield work(y[start * hop:end], sr, s)[first - start:last - start]
    work = _whole_image
    if s.mode == "mfcc":
        work = _mfcc_under(float(np.max([part.max() for part in parts(_mfcc_bands)])))
    levels = levels or _long_levels(lambda: parts(work))
    data, at = None, 0
    for part in parts(work):
        if data is None:
            data = np.empty((frames, part.shape[1]), np.uint8)
        data[at:at + len(part)] = _scaled(part, levels)
        at += len(part)
    return data, levels


def _mfcc_bands(y: np.ndarray, sr: int, s: Settings) -> np.ndarray:
    """The mel bands `kudio.mfcc` starts from, in dB."""
    return np.maximum(_whole_image(y, sr, replace(s, mode="mel", n_mels=128)), -100.0)


def _mfcc_under(top: float) -> Callable[[np.ndarray, int, Settings], np.ndarray]:
    """`kudio.mfcc` for a stretch of a clip whose loudest band has *top* dB: nothing counts
    as further than 80 dB under that, and in the stretch it may not be."""
    from scipy.fft import dct
    return lambda y, sr, s: dct(np.maximum(_mfcc_bands(y, sr, s), top - 80.0), axis=1,
                                norm="ortho")[:, :s.n_mfcc]


def _long_levels(parts: Callable[[], Iterator[np.ndarray]]) -> Tuple[float, float]:
    """`LEVEL_PERCENTILES` of all the values in *parts*, as numpy has them, without holding
    them together. They are counted by the hundredth, and then only those are looked at that
    are in the same hundredth as the ones it goes by."""
    def hundredths(part: np.ndarray) -> np.ndarray:
        return np.clip(100 * part.ravel() + 200_000, 0, 400_000).astype(np.intp)
    ends = np.cumsum(sum(np.bincount(hundredths(part), minlength=400_001) for part in parts()))
    at = [q / 100 * (ends[-1] - 1) for q in LEVEL_PERCENTILES]
    pairs = [(math.floor(i), math.ceil(i)) for i in at]
    spans = [np.searchsorted(ends, pair, side="right") for pair in pairs]
    kept = [[] for _ in spans]
    for part in parts():
        there = hundredths(part)
        for (first, last), of in zip(spans, kept):
            # silence is one value a million times
            of.append(np.unique(part.ravel()[(there >= first) & (there <= last)],
                                return_counts=True))
    found = []
    for i, pair, (first, _), of in zip(at, pairs, spans, kept):
        values, counts = (np.concatenate(x) for x in zip(*of))
        order = np.argsort(values)
        under = ends[first - 1] if first else 0
        two = np.searchsorted(under + np.cumsum(counts[order]), pair, side="right")
        found.append(np.percentile(values[order[two]], 100 * (i % 1)))
    return _apart(*found)


def _apart(lo: float, hi: float) -> Tuple[float, float]:
    """The two ends of a colour scale, which cannot be one."""
    return float(lo), float(hi if hi > lo else lo + 1.0)


@dataclass(frozen=True)
class Slice:
    """Part of an `Image`, scaled to bytes for the client to colour.

    *pixels* is ``(rows, columns)`` uint8, row 0 at the top of the plot. The
    columns cover *t0* to *t1* and the rows *y0* to *y1* on the vertical
    axis; both can be a little wider than what was asked for, since frames
    and bins are whole.
    """

    pixels: np.ndarray
    t0: float
    t1: float
    y0: float = 0.0
    y1: float = 0.0
    #: the rows are spaced evenly in log frequency rather than in Hz
    log: bool = False


def lowest_log_hz(img: Image) -> float:
    """Where a log axis starts: the first bin above DC."""
    if img.data.ndim == 2 and img.data.shape[1] > 1:
        return img.y_max / (img.data.shape[1] - 1)
    return 1.0


def image_slice(img: Image, t0: float, t1: float, columns: int, rows: int,
                y0: float = 0.0, y1: Optional[float] = None, log: bool = False) -> Slice:
    """The stretch *t0*..*t1* of *img*, and of its vertical axis *y0*..*y1*
    (all of it when *y1* is None). Cut before it is pooled, so a zoom into
    the bottom of the axis gets the bins there at full resolution rather
    than the few rows they would have been at full range.

    With *log*, which only an axis in Hz takes, the rows are spaced evenly
    in log frequency from *y0*, or the first bin above DC, to *y1*. A row
    narrower than a bin repeats that bin; a wider one takes the largest of
    the bins it covers, as the linear rows do."""
    frames, bins = img.data.shape
    y1 = img.y_max if y1 is None else y1
    if log and img.y_units == "Hz":
        return _log_slice(img, t0, t1, columns, rows, y0, y1)
    if frames == 0 or img.duration <= 0 or img.y_max <= 0:
        return Slice(np.zeros((0, 0), np.uint8), t0, t1, y0, y1)
    per_frame = img.duration / frames
    f0 = max(0, int(np.floor(t0 / per_frame)))
    f1 = min(frames, int(np.ceil(t1 / per_frame)))
    per_bin = img.y_max / bins
    b0 = max(0, int(np.floor(max(0.0, y0) / per_bin)))
    b1 = min(bins, int(np.ceil(min(y1, img.y_max) / per_bin)))
    if f1 <= f0 or b1 <= b0:
        return Slice(np.zeros((0, 0), np.uint8), t0, t1, y0, y1)
    part = img.data[f0:f1, b0:b1]
    part = _pool(part, max(1, int(columns)), axis=0)
    part = _pool(part, max(1, int(rows)), axis=1)
    # frames run along x and bins up y; the client wants rows from the top
    pixels = np.ascontiguousarray(_scaled(part, img.levels).T[::-1])
    return Slice(pixels, f0 * per_frame, f1 * per_frame, b0 * per_bin, b1 * per_bin)


def _log_slice(img: Image, t0: float, t1: float, columns: int, rows: int,
               y0: float, y1: float) -> Slice:
    frames, bins = img.data.shape
    per_bin = img.y_max / bins
    lo = max(float(y0), lowest_log_hz(img))
    hi = min(float(y1), img.y_max)
    empty = Slice(np.zeros((0, 0), np.uint8), t0, t1, lo, hi, True)
    if frames == 0 or img.duration <= 0 or not hi > lo:
        return empty
    per_frame = img.duration / frames
    f0 = max(0, int(np.floor(t0 / per_frame)))
    f1 = min(frames, int(np.ceil(t1 / per_frame)))
    if f1 <= f0:
        return empty
    edges = np.geomspace(lo, hi, max(1, int(rows)) + 1)
    starts = np.minimum(np.floor(edges[:-1] / per_bin).astype(np.int64), bins - 1)
    stop = max(int(starts[-1]) + 1, min(bins, int(np.ceil(hi / per_bin))))
    part = _pool(img.data[f0:f1, :stop], max(1, int(columns)), axis=0)
    # reduceat takes the largest from one start to the next, and repeats the
    # bin where two rows start on the same one
    part = np.maximum.reduceat(part, starts, axis=1)
    pixels = np.ascontiguousarray(_scaled(part, img.levels).T[::-1])
    return Slice(pixels, f0 * per_frame, f1 * per_frame, lo, hi, True)


def _scaled(part: np.ndarray, levels: Tuple[float, float]) -> np.ndarray:
    """*part* of an image in bytes, 0 at the lower of *levels* and 255 at the upper. The
    largest of several values has the largest byte, so it can be done before `_pool` as
    well as after."""
    if part.dtype == np.uint8:
        return part
    lo, hi = levels
    scaled = np.nan_to_num(np.clip((part - lo) / (hi - lo), 0.0, 1.0), nan=0.0)
    return np.round(scaled * 255).astype(np.uint8)


def _pool(data: np.ndarray, size: int, axis: int) -> np.ndarray:
    """At most *size* entries along *axis*, each the largest of the ones it
    stands for -- a short click stays visible however far out the view is."""
    n = data.shape[axis]
    if n <= size:
        return data
    edges = np.linspace(0, n, size + 1).astype(np.int64)[:-1]
    return np.maximum.reduceat(data, edges, axis=axis)


__all__ = ["MODES", "MAX_IMAGE_VALUES", "Peaks", "Settings", "Image", "Slice", "mono",
           "peaks", "image", "image_slice", "lowest_log_hz", "mel_bands_hz"]
