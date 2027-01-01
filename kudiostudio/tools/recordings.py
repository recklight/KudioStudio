# -*- coding: utf-8 -*-
"""The checks on a folder of recordings, one class each: `CHECKS`.

What a check is, and how a long file comes to it in parts, is in
`kudiostudio.tools.checks`. The figures are kudio's; what is decided here is
how the parts of a file go together, which of them is worth a sentence, and
how much it matters.

A clipped left channel does not show in the average of the two, and two that
are turned against each other leave nothing of it. So what can go wrong in one
channel is looked for in each, and the rest in the loudest, while the table and
the CSV have the figures of the average, with those of each channel beside them.
"""
from __future__ import annotations

import codecs
import contextlib
import hashlib
import math
import os
import re
from bisect import bisect
from collections import Counter, defaultdict
from dataclasses import replace
from itertools import groupby
from pathlib import Path
from typing import (Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple,
                    Union)

import numpy as np
import soundfile as sf
from numpy.lib.stride_tricks import sliding_window_view

import kudio
from kudio.core.inspection import Gap
from kudiostudio.session import file_digest
from kudiostudio.tools import outliers, survey
from kudiostudio.tools.background import Changes, Noise
from kudiostudio.tools.checks import (BETWEEN, HEADER, LATER, LENGTH, LISTED, LOOK, LOST,
                                      MOST_CHUNKS, NOTE, SAMPLES, TWO_FILES, UNSURE, UNUSABLE,
                                      Check, Finding, Kind, Outcome, Part, Take, stamp)
from kudiostudio.tools.params import Param

#: a sample at or over this is at full scale, as `kudio.audio_report` has it
FULL_SCALE = 0.999
#: and what is this many dB under the loud moments of a file is silence
SILENT_UNDER = 40.0
#: under this many samples it does not look for a missing high band
BAND_FRAMES = 2048
#: where the scale of a format ends that does not come up to 1: the largest value
#: of G.711 in 16 bits, and the positive side of 8
TOP = {"ULAW": 32124 / 32768, "ALAW": 32256 / 32768, "PCM_U8": 127 / 128, "PCM_S8": 127 / 128}
#: the formats that can hold every step of 16 bits, None being what ffmpeg gives;
#: in any other the steps are the format's, and not of the recording
FINE_STEPS = ("PCM_16", "PCM_24", "PCM_32", "FLOAT", "DOUBLE", None)
#: what is in a file that only ffmpeg reads, which does not say. An .m4a can hold ALAC
#: too, which leaves nothing out: `_lossless` tells
BY_ENDING = {".m4a": "AAC", ".mp4": "AAC", ".aac": "AAC", ".3gp": "AAC", ".wma": "WMA",
             ".amr": "AMR", ".webm": "OPUS"}
#: the formats that leave the highest band out to save space
LOSSY = ("MPEG_LAYER_I", "MPEG_LAYER_II", "MPEG_LAYER_III", "VORBIS", "OPUS", "AAC", "WMA",
         "AMR")
#: and what they leave in at the usual bit rates: this much of the band, or all up to
#: so many Hz. An MP3 of 64 kbps in stereo ends at 11.1 kHz. Where it ends lower, the
#: sound came without, or the bit rate was too low for it
LEFT_IN = 0.6, 10_900.0
#: loud moments under this, in dBFS, are not heard at a normal volume. The peak of
#: speech is up to 16 dB over them, so in one that peaks over -30 they are over -46
UNHEARD = -50.0
#: the level is taken in frames of this many seconds, as kudio takes it
FRAME = 0.03
#: how far a part looks past its end for the end of a clipped run, in seconds
RUN_ON = 1.0
#: and for that of a flat top, as `kudio.FlatTops.join` asks for it
TOP_ON = 0.01
#: how many samples of each channel at a time when a file is read again to compare its two
#: channels, which takes several times the room that the samples do
READ_AGAIN = 2 ** 20


def until_the_run_ends(y: np.ndarray, at: int, sr: int, top: float = 1.0) -> int:
    """*at*, or where the run at full scale that lies across it ends. A run cut
    in two is counted by neither half, or by both."""
    if not 0 < at < len(y) or abs(y[at - 1]) < FULL_SCALE * top:
        return at
    pinned = np.abs(y[at:at + math.ceil(RUN_ON * sr)]) >= FULL_SCALE * top
    return at + (len(pinned) if pinned.all() else int(np.argmin(pinned)))


def _clipping(y: np.ndarray, sr: int, clip_run: int,
              top: float = 1.0) -> Tuple[int, Optional[int]]:
    """The clipped samples `kudio.audio_report` counts in *y*, and where the
    first run of them begins. *top* is where the scale of the format ends."""
    pinned = np.abs(y) >= FULL_SCALE * top
    if not pinned.any():
        return 0, None
    # the runs are all it goes by, so it is given those, a zero after each
    near = pinned.copy()
    near[1:] |= pinned[:-1]
    at = np.flatnonzero(near)
    # 8 bits reach -1 on the other side, which is no higher than their 127
    runs = np.where(pinned[at], np.clip(y[at] / top, -1, 1) if top < 1 else y[at], 0)

    def count(start: int, end: int) -> int:
        return int(kudio.audio_report(runs[start:end], sr, clip_run=clip_run).clipped_samples)
    total = count(0, len(runs))
    if not total:
        return 0, None
    # by halves of what is left, each counted once: kudio goes run by run
    ends = np.append(np.flatnonzero(~pinned[at]), len(runs))
    start, low, high = 0, 0, len(ends) - 1
    while low < high:
        middle = (low + high) // 2
        if count(start, ends[middle]):
            high = middle
        else:
            start, low = ends[middle] + 1, middle + 1
    return total, int(at[start])


def _flat_tops(y: np.ndarray, sr: int, at: int, first: int, last: int
               ) -> Tuple[kudio.Block, kudio.FlatTops]:
    """What `kudio.FlatTops.join` takes for the samples *first* to *last* of *y*, which
    begins at sample *at* of a channel. It goes by how many there are and not by what they
    are, so they are not kept."""
    beside = math.ceil(TOP_ON * sr)
    start, stop = max(first - beside, 0), min(last + beside, len(y))
    return (kudio.Block(np.broadcast_to(np.float32(0), stop - start), sr, at + start,
                        first - start, stop - last),
            kudio.find_flat_tops(y[start:stop], sr))


def _signed(figure: float, form: str) -> str:
    """*figure* with its sign, and a zero without."""
    text = format(figure, form)
    return text if float(text) else text[1:]


def _db(ratio: float) -> float:
    return 20.0 * math.log10(ratio) if ratio > 0 else -math.inf


def _levels(y: np.ndarray, sr: int) -> np.ndarray:
    """The level of each frame of *y* that moves at all, in dBFS and without its
    offset. The others are blank, and have none."""
    size = max(round(FRAME * sr), 1)
    power = np.var(y[:len(y) // size * size].reshape(-1, size), axis=1, dtype=np.float64)
    return _power_db(power[power > 0]).astype(np.float32)


def _loud_moments(levels: Sequence[np.ndarray]) -> float:
    """What the loudest twentieth of a channel is over, from `_levels` of its parts;
    nan when nothing in it moves."""
    together = np.concatenate(levels)
    return float(np.percentile(together, 95)) if len(together) else math.nan


def _by_seconds(y: np.ndarray, at: int, sr: int) -> Dict[str, Any]:
    """The sums that `_seconds` needs of *y*, the samples of a channel from *at* on,
    for each second of the file."""
    y, second = y.astype(np.float64), at // sr
    cuts = np.arange(second + 1, math.ceil((at + len(y)) / sr)) * sr - at
    cuts = np.append(0, cuts)[:len(y)]
    return {"second": second, "sums": np.add.reduceat(y, cuts),
            "powers": np.add.reduceat(np.square(y), cuts)}


def _seconds(parts: Sequence[Mapping[str, Any]], lengths: np.ndarray) -> Tuple[float, np.ndarray]:
    """The level of a channel and that of each of its seconds, which are *lengths*
    samples long, from `_by_seconds` of its parts."""
    sums, powers = np.zeros((2, len(lengths)))
    for p in parts:
        at = slice(p["second"], p["second"] + len(p["sums"]))
        sums[at] += p["sums"]
        powers[at] += p["powers"]
    # without its offset, which nobody hears
    frames = lengths.sum()
    return (_power_db(powers.sum() / frames - (sums.sum() / frames) ** 2),
            _power_db(powers / lengths - (sums / lengths) ** 2))


def _lengths(frames: int, sr: int) -> np.ndarray:
    """How many samples each second of a file has: the last is short."""
    lengths = np.full(math.ceil(frames / sr), sr)
    lengths[-1] = frames - (len(lengths) - 1) * sr
    return lengths


#: loud is what a channel holds for this many seconds on end: a word or two does,
#: and a knock does not
LOUD_FOR = 3


def _held(seconds: np.ndarray) -> float:
    """The highest level that none of `LOUD_FOR` *seconds* on end is under."""
    if len(seconds) < LOUD_FOR:
        return -math.inf
    return float(sliding_window_view(seconds, LOUD_FOR).min(axis=1).max())


def _loud(r: kudio.AudioReport) -> float:
    """The level of the loud moments of *r*, in dBFS."""
    if math.isfinite(r.noise_floor_dbfs):
        return r.noise_floor_dbfs + r.estimated_snr_db
    # zeros in it leave no floor to count from: the level, without the offset
    return _db(math.sqrt(max(10.0 ** (r.rms_dbfs / 10.0) - r.dc_offset ** 2, 0.0)))


def whole_report(reports: Sequence[kudio.AudioReport]) -> kudio.AudioReport:
    """One report for a file out of those of its parts. The peak, the clipped
    samples and those at full scale are what one report on the whole file gives.
    The loudness is nan: `gated_loudness` has that, from every block of the file.
    The rest is close to it, and not the same:

    * the level is the power averaged;
    * the loud moments and the floor are those of the loudest twentieth of the
      parts and the quietest tenth, as kudio has it of the 30 ms frames of one;
      the SNR is what is between them;
    * a part far under the loud moments is silence, all of it; in the others it
      is the share that is far under their own;
    * the bandwidth and where the content stops are the loudest part's, which
      make most of the spectrum of the whole.
    """
    if len(reports) == 1:
        return reports[0]
    seconds = np.array([r.duration for r in reports])

    def mean(name: str) -> float:
        return float(np.average([getattr(r, name) for r in reports], weights=seconds))

    last = len(reports) - 1
    louds = np.array([_loud(r) for r in reports])
    loud = float(np.sort(louds)[math.ceil(0.95 * last)])
    floor = sorted(r.noise_floor_dbfs for r in reports)[int(0.1 * last)]
    silence = np.where(louds < loud - SILENT_UNDER, 1.0, [r.silence_ratio for r in reports])
    loudest = max(reports, key=lambda r: r.rms_dbfs)
    steps = [round(r.sample_step * 2 ** 23) for r in reports if r.sample_step]
    # no grid in the loudest part is none in the file; a part with none may
    # only be too quiet to tell
    step = math.gcd(*steps) / 2 ** 23 if steps and loudest.sample_step else 0.0
    clipped = sum(r.clipped_samples for r in reports)
    power = float(np.average([10.0 ** (r.rms_dbfs / 10.0) for r in reports], weights=seconds))
    return replace(
        loudest, duration=float(seconds.sum()), peak_dbfs=max(r.peak_dbfs for r in reports),
        rms_dbfs=_db(math.sqrt(power)), lufs=math.nan, clipped_samples=clipped,
        clipped_ratio=clipped / (seconds.sum() * loudest.sr),
        full_scale_samples=sum(r.full_scale_samples for r in reports),
        dc_offset=mean("dc_offset"), silence_ratio=float(np.average(silence, weights=seconds)),
        noise_floor_dbfs=floor, estimated_snr_db=loud - floor, sample_step=step,
        grid_bits=1.0 - math.log2(step) if step else math.nan)


def gated_loudness(blocks: np.ndarray) -> float:
    """`kudio.loudness` of a file from that of each of its *blocks*: the mean of the power of
    those over -70 LUFS and no more than 10 LU under the mean of these."""
    def mean(kept: np.ndarray) -> float:
        power = float(np.mean(10.0 ** (blocks[kept] / 10.0))) if kept.any() else 0.0
        return 10.0 * math.log10(power) if power > 0 else -math.inf
    loud = blocks > -70.0
    return mean(loud & (blocks > mean(loud) - 10.0)) if len(blocks) else math.nan


def _blocks(y: np.ndarray, offset: int, part: Part) -> np.ndarray:
    """The loudness of every 0.4 s that begins in *part*, 0.1 s from one to the next, by *y*,
    which begins at frame *offset* of the file. What is before the part is there for the filter
    in front of the measurement to settle on."""
    if len(y) < round(kudio.MOMENTARY * part.sr):
        return np.empty(0)
    hop = round(0.1 * part.sr)
    lufs = kudio.loudness_over_time(y, part.sr, window=kudio.MOMENTARY, hop=0.1).lufs
    return lufs[math.ceil((part.first - offset) / hop):math.ceil((part.last - offset) / hop)]


class Level(Check):
    code = "level"
    version = 2
    title = "Level and quality"
    about = ("Too quiet, clipped (flattened at full scale), clipped and then turned down, two "
             "channels that cancel, the high band missing, too few bits, mostly silence, a "
             "waveform off centre. One that was clipped, turned down and then resampled or saved "
             "as an MP3 is not found. One recording in both channels is only a note.")
    on = True
    params = (
        Param("clip_run", "Samples in a row that clip", "choice", "3", choices=("3", "2", "1"),
              tip="Samples in a row at full scale that count as clipping: three is kudio's "
                  "own; two or one match tools that count shorter runs."),
        Param("every_channel", "", "bool", False, text="Every channel in full (slower)",
              tip="The band, the bits, the pauses and the noise of each channel too, and not "
                  "of the loudest alone."))
    kinds = {
        "clipped": Kind("Clipped", LOOK, "Samples flattened at full scale: {}, {}% of all."),
        "flat": Kind("Clipped, then turned down", LOOK,
                     "Tops cut off flat under full scale: {}, at {} dBFS, as when a clipped "
                     "recording is turned down."),
        "over": Kind("Over full scale", LOOK,
                     "Goes {} dB over full scale, and clips once it is saved in 16 or 24 bits."),
        "ceiling": Kind("Right under full scale", NOTE,
                        "The loudest sample is at {} dBFS, right under full scale."),
        "quiet": Kind("Very quiet", LOOK, "Very quiet: the loudest sample is at {} dBFS."),
        "sparse": Kind("Quiet but for a few moments", LOOK,
                       "Very quiet but for a few moments: the rest is at {} dBFS or less."),
        "offset": Kind("Off centre", LOOK, "The waveform is off centre by {}% of full scale."),
        "opposed": Kind("The two channels cancel", LOOK,
                        "The two channels are each other upside down: mixed to one, hardly "
                        "anything is left."),
        "same": Kind("One recording in both channels", NOTE,
                     "One recording in both channels. The second against the first: {} dB, {} "
                     "samples (+ is later)."),
        "same-inverted": Kind("One recording in both channels, one upside down", NOTE,
                              "One recording in both channels, the second upside down. Against "
                              "the first: {} dB, {} samples (+ is later)."),
        "band": Kind("High band missing", LOOK, "Nothing above {} Hz, where {} Hz would fit."),
        "lossy": Kind("High band left out by the format", NOTE,
                      "Nothing above {} Hz, as an MP3, OGG or M4A leaves it out to save space."),
        "mirror": Kind("High band made up", LOOK,
                       "Above {} Hz there is only a mirror image of what is under it."),
        "bits": Kind("Too few bits", LOOK, "The samples use only {} bits."),
        "pauses": Kind("Mostly silence", LOOK, "{}% of it is silence."),
        "even": Kind("Loud and quiet alike", NOTE,
                     "The loud and the quiet moments are only {} dB apart: a lot of noise, or a "
                     "steady sound."),
        "short": Kind("Too short to tell", UNSURE,
                      "Only {} samples, too few to tell whether the high band is there."),
        # notes, or nothing stored in 8 bits would pass
        "flat-quiet": Kind("Too quiet to tell whether it was turned down", NOTE,
                           "Too quiet to tell whether it was clipped and then turned down."),
        "flat-coarse": Kind("Too few levels to tell whether it was turned down", NOTE,
                            "The samples have too few levels, as in 8 bits, to tell whether it "
                            "was clipped and then turned down."),
        "same-quiet": Kind("Too quiet to compare the two channels", NOTE,
                           "Too quiet to tell whether both channels have one recording."),
        "same-short": Kind("Too short to compare the two channels", NOTE,
                           "Too short to tell whether both channels have one recording."),
        "same-unread": Kind("The two channels were not compared", NOTE,
                            "The two channels were not compared: the file could not be read a "
                            "second time."),
    }
    #: the kind for each reason kudio has for no answer
    NO_TELLING = {"too quiet": "quiet", "few levels": "coarse", "too short": "short"}
    columns = ("Peak", "Clipped", "Full scale", "Flat tops", "Grid bits", "Band limit")
    #: what is told of each channel in any case; the rest needs the full report
    EACH_CHANNEL = ("clipped", "over", "ceiling", "quiet", "sparse", "offset")

    def margin(self) -> float:
        return RUN_ON

    def _report(self, y: np.ndarray, sr: int) -> kudio.AudioReport:
        return kudio.audio_report(y, sr, clip_run=int(self.settings["clip_run"]))

    def measure(self, part: Part) -> Optional[Dict[str, Any]]:
        average, start = part.mean(RUN_ON)
        offset, top = round(start * part.sr), TOP.get(part.subtype, 1.0)
        first, last = (at - offset for at in (part.first, part.last))

        def own(y: np.ndarray) -> slice:
            return slice(*(until_the_run_ends(y, at, part.sr, top) for at in (first, last)))
        cut = own(average)
        if cut.start == cut.stop:
            return None                             # inside one long clipped run
        y, begin = average[cut], offset + cut.start

        def sound(y: np.ndarray, beside: np.ndarray, report: kudio.AudioReport) -> Tuple[Any, Any]:
            """The loudness, which the report has of a file read whole, and the spectrum."""
            return (report.lufs if part.whole else _blocks(beside, offset, part),
                    survey.take_spectrum(y, part.sr))
        report, heard, lost = self._report(y, part.sr), part.heard()[0], None
        both = part.together()[0]
        every, alone = self.settings["every_channel"], both.shape[1] == 1
        channels = []
        for i, x, _ in part.channels(RUN_ON):
            cut, beside = own(x), x
            x = x[cut]
            clipped, at = _clipping(x, part.sr, int(self.settings["clip_run"]), top)
            low, high = float(x.min(initial=math.inf)), float(x.max(initial=-math.inf))
            over = int(np.abs(x).argmax()) if max(-low, high) > 1.0 else None
            at, over = (None if k is None else (offset + cut.start + k) / part.sr
                        for k in (at, over))
            channels.append({
                "low": low, "high": high, "clipped": clipped, "at": at, "over": over,
                # one that clips is told already, and has them by the thousand
                "flat": None if clipped else _flat_tops(beside, part.sr, offset, first, last),
                "sum": float(x.sum(dtype=np.float64)), "frames": len(x),
                "levels": _levels(x, part.sr), **_by_seconds(x, offset + cut.start, part.sr),
                "report": self._report(x, part.sr)
                if len(x) and not alone and (every or i == part.loudest()) else None})
            if i == heard and len(x):
                lost = sound(x, beside, channels[-1]["report"])
        return {"report": report, "channels": channels, "frames": len(y),
                "sound": sound(y, average, report), "lost": lost, "heard": heard,
                "average": _by_seconds(y, begin, part.sr), "loudest": part.loudest(),
                "same": kudio.same_channels(*both.T) if both.shape[1] == 2 and part.whole else None}

    def conclude(self, take: Take, measured: Sequence[Any]) -> Outcome:
        parts_read, measured = len(measured), [m for m in measured if m]
        mean = whole_report([m["report"] for m in measured])
        #: of each channel its parts, the lowest and the highest sample, and the report
        each, full = list(zip(*(m["channels"] for m in measured))), self.settings["every_channel"]
        lengths = _lengths(take.info.frames, take.info.sr)
        # the limit of `Part.heard`, and by all of the file: by most of its parts, a long one
        # with pauses would come out otherwise than the same read whole
        moves = [_seconds(parts, lengths)[0] for parts in (*each, [m["average"] for m in measured])]
        lost = moves[-1] < max(moves) - LOST
        sounds = [lost and m["lost"] or m["sound"] for m in measured]
        loudness = [loud for loud, _ in sounds]
        spectra = [(s, m["frames"]) for (_, s), m in zip(sounds, measured) if s is not None]
        values = {
            "peak_dbfs": mean.peak_dbfs, "rms_dbfs": mean.rms_dbfs,
            "lufs": gated_loudness(np.concatenate(loudness)) if np.ndim(loudness[0])
            else loudness[0],
            "clipped": int(mean.clipped_samples), "full_scale": int(mean.full_scale_samples),
            "grid_bits": float(mean.grid_bits), "band_limited": bool(mean.band_limited),
            "band_edge_hz": float(mean.band_edge_hz), "source_rates": tuple(mean.source_rates),
            "problems": list(mean.problems()),
            "spectrum": _averaged(spectra)}
        ends = [(min(p["low"] for p in parts), max(p["high"] for p in parts)) for parts in each]
        own = [[p["report"] for p in parts if p["report"]] for parts in each]
        own = [whole_report(reports) if full and reports else mean for reports in own]
        if len(each) > 1:
            values["clipped_by_channel"] = tuple(sum(p["clipped"] for p in parts) for parts in each)
            values["peak_dbfs_by_channel"] = tuple(_db(max(-low, high)) for low, high in ends)
            values["rms_dbfs_by_channel"] = tuple(
                _db(math.sqrt(sum(p["powers"].sum() for p in parts) / take.info.frames))
                for parts in each)
            if full:
                for name, figure in (("full_scale", "full_scale_samples"),
                                     ("grid_bits", "grid_bits"), ("band_edge_hz", "band_edge_hz")):
                    values[f"{name}_by_channel"] = tuple(getattr(r, figure) for r in own)
        # a part with no figures lies in a clipped run, and then there is no saying
        found = self._turned_down(each, ends, values) if len(measured) == parts_read else []
        if all(low == high for low, high in ends):
            return Outcome(values=values)           # the loop says so of the file
        if len(each) == 2:
            found += self._one_twice(take, measured[0]["same"], values)
        if take.info.frames < BAND_FRAMES:
            found.append(self.found("short", take.info.frames, value=take.info.frames,
                                    threshold=BAND_FRAMES))

        def weighed(r: kudio.AudioReport, parts: Sequence[Mapping[str, Any]]
                    ) -> Tuple[kudio.AudioReport, float]:
            """*r* and the level of the loud moments. One who speaks for less than a
            twentieth of the time has some too, on end as no knock is, and then
            silence is what is far under those."""
            levels, seconds = [p["levels"] for p in parts], _seconds(parts, lengths)[1]
            loud, held = _loud_moments(levels), _held(seconds)
            # three seconds of the file can have two of sound in them, and `Dropouts`
            # can miss a microphone that went after those
            if not loud < UNHEARD <= held or np.sum(seconds >= UNHEARD) <= LOUD_FOR:
                return r, loud
            sounds = sum(np.count_nonzero(v >= held - SILENT_UNDER) for v in levels)
            return replace(r, silence_ratio=1 - FRAME * sounds / take.info.duration), held
        channels = []
        for (low, high), parts, report in zip(ends, each, own):
            frames = sum(p["frames"] for p in parts)
            clipped = sum(p["clipped"] for p in parts)
            # where the first clipped run begins, or the sample that is the most over
            loudest = max(parts, key=lambda p: max(-p["low"], p["high"]))
            at = next((p["at"] for p in parts if p["at"] is not None), loudest["over"])
            channels.append((*weighed(replace(
                report, peak_dbfs=_db(max(-low, high)), clipped_samples=clipped,
                clipped_ratio=clipped / max(frames, 1),
                dc_offset=sum(p["sum"] for p in parts) / max(frames, 1)), parts), at))
        subtype = take.info.subtype or BY_ENDING.get(Path(take.path).suffix.lower())
        if subtype == "AAC" and _lossless(take.path):
            subtype = None
        if len(channels) == 1:
            report, loud, at = channels[0]
            return Outcome((*self._told(report, loud, None, at, subtype), *found), values)
        for i, (report, loud, at) in enumerate(channels):
            found += [f for f in self._told(report, loud, i, at, subtype)
                      if full or f.kind in self.EACH_CHANNEL]
        heard = _mostly([m["heard"] for m in measured])
        if not full:
            # averaged, channels out of step cancel, and six of 8 bits have the
            # steps between; so the loudest channel of each part speaks for all
            loudest = whole_report([p["report"] for m in measured for p in m["channels"] if p["report"]])
            if heard is None:
                # but one who listens is no silence while another talks
                loudest = replace(loudest, silence_ratio=min(loudest.silence_ratio,
                                                             mean.silence_ratio))
            loudest = weighed(loudest, [m["channels"][m["loudest"]] for m in measured])
            found += [f for f in self._told(*loudest, heard, 0.0, subtype)
                      if f.kind not in self.EACH_CHANNEL]
        if len(channels) == 2 and heard is not None:
            # the average of two is 20 dB down only where one is most of the
            # other upside down; beside a silent one it is 6
            found.append(self.found("opposed"))
        return Outcome(tuple(found), values)

    def _turned_down(self, each: Sequence[Sequence[Mapping[str, Any]]],
                     ends: Sequence[Tuple[float, float]], values: Dict[str, Any]) -> List[Finding]:
        """The tops of each channel that are cut off under full scale, with their figures
        added to *values*. Of a channel that clips at full scale, or one that stands still,
        there are none and nothing is said: another line has it."""
        found, counts = [], []
        for i, (parts, (low, high)) in enumerate(zip(each, ends)):
            where = {"channel": i if len(each) > 1 else None}
            counts.append(math.nan)
            if low == high or any(p["clipped"] for p in parts):
                continue
            tops = kudio.FlatTops.join(p["flat"] for p in parts)
            if tops.reason:
                found.append(self.found(f"flat-{self.NO_TELLING[tops.reason]}", **where))
                continue
            counts[i] = len(tops)
            if tops:
                found.append(self.found("flat", len(tops), f"{round(tops.level_dbfs, 1) + 0.0:.1f}",
                                        start=tops.times[0], value=len(tops), **where))
        if len(each) > 1:
            values["flat_tops_by_channel"] = tuple(counts)
        told = [n for n in counts if not math.isnan(n)]
        # none in one channel and no telling in another is not none
        unsure = any(f.kind != "flat" for f in found)
        values["flat_tops"] = sum(told) if any(told) or told and not unsure else math.nan
        if any(told):
            values["first_flat_top"] = min(f.start for f in found if f.kind == "flat")
        return found

    def _one_twice(self, take: Take, same: Optional[kudio.SameChannels],
                   values: Dict[str, Any]) -> List[Finding]:
        """Whether the two channels of *take* are one recording, with the figures added to
        *values*. *same* is None for a file that was read in parts, which is read again:
        kudio has no way to put the answers for them together."""
        if same is None:
            try:
                with contextlib.closing(kudio.file_blocks(
                        take.path, seconds=READ_AGAIN / take.info.sr)) as blocks:
                    same = kudio.SameChannels.from_blocks(self.halt() or b for b in blocks)
            except kudio.AudioIOError:          # what the first reading found is still so
                return [self.found("same-unread")]
        if same.reason:
            return [self.found(f"same-{self.NO_TELLING[same.reason]}")]
        values["same_channels"] = same.same
        if not same.same:
            return []
        values.update(same_gain_db=same.gain_db, same_delay=same.delay,
                      same_inverted=same.inverted)
        return [self.found("same-inverted" if same.inverted else "same",
                           _signed(same.gain_db, "+.1f"), _signed(same.delay, "+d"),
                           value=same.gain_db, unit="dB")]

    def _told(self, r: kudio.AudioReport, loud: float, channel: Optional[int],
              at: Optional[float], subtype: Optional[str]) -> Iterable[Finding]:
        """What `AudioReport.problems` finds, by the same limits, one kind each,
        and what it has no line for. *loud* is the level of the loud moments, *at*
        the place to listen to, and *subtype* how the file is stored."""
        if r.peak_dbfs == -math.inf:
            return              # the loop says it of a file, Dropouts of a channel
        if r.clipped_samples:
            share = 100 * r.clipped_ratio
            yield self.found("clipped", r.clipped_samples,
                             f"{share:.2f}" if share >= 0.01 else "<0.01",
                             channel=channel, start=at,
                             value=r.clipped_samples)
        elif r.peak_dbfs > 0.0:
            yield self.found("over", f"{r.peak_dbfs:.1f}" if r.peak_dbfs >= 0.05 else "<0.1",
                             channel=channel, start=at, value=r.peak_dbfs, unit="dBFS",
                             threshold=0.0)
        elif r.peak_dbfs > -0.5:
            yield self.found("ceiling", f"{round(r.peak_dbfs, 1) + 0.0:.1f}", channel=channel,
                             value=r.peak_dbfs, unit="dBFS", threshold=-0.5)
        # one click is enough to lift the peak, so what is held against it is the
        # twentieth of the file that is loudest, or three seconds on end
        sparse = loud < UNHEARD and r.peak_dbfs >= -30.0
        if r.peak_dbfs < -30.0:
            yield self.found("quiet", f"{r.peak_dbfs:.1f}", channel=channel, value=r.peak_dbfs,
                             unit="dBFS", threshold=-30.0)
        elif sparse:
            yield self.found("sparse", f"{loud:.0f}", channel=channel, value=loud, unit="dBFS",
                             threshold=UNHEARD)
        if abs(r.dc_offset) > 0.01:
            yield self.found("offset", f"{100 * r.dc_offset:+.1f}", channel=channel,
                             value=r.dc_offset, threshold=0.01)
        if r.band_limited:
            edge = r.band_edge_hz if math.isfinite(r.band_edge_hz) else r.bandwidth_hz
            left_in = min(LEFT_IN[0] * r.sr / 2, LEFT_IN[1])
            kind, figures = (("mirror", (f"{edge:.0f}",)) if r.mirrored else
                             ("lossy", (f"{edge:.0f}",))
                             if subtype in LOSSY and edge >= left_in else
                             ("band", (f"{edge:.0f}", f"{r.sr / 2:g}")))
            yield self.found(kind, *figures, channel=channel, value=edge, unit="Hz")
        if 0.0 < r.sample_step and r.grid_bits < 15.95 and subtype in FINE_STEPS:
            yield self.found("bits", f"{r.grid_bits:.1f}", channel=channel, value=r.grid_bits,
                             unit="bits", threshold=15.95)
        if r.silence_ratio > 0.6 and not sparse:
            yield self.found("pauses", f"{100 * r.silence_ratio:.0f}", channel=channel,
                             value=r.silence_ratio, threshold=0.6)
        if math.isfinite(r.estimated_snr_db) and r.estimated_snr_db < 10.0 and not sparse:
            yield self.found("even", f"{r.estimated_snr_db:.0f}", channel=channel,
                             value=r.estimated_snr_db, unit="dB", threshold=10.0)


def _lossless(path: str) -> bool:
    """Whether the MP4 at *path* holds ALAC, as a phone can be set to record. Its `moov`
    box, before the sound or after it, names what the samples are stored as."""
    at = 0
    with contextlib.suppress(OSError), open(path, "rb") as f:
        for _ in range(MOST_CHUNKS):
            f.seek(at)
            head = f.read(16)
            if head[4:8] == b"moov":
                return bool(re.search(rb"stsd.{12}alac", f.read(1 << 24), re.DOTALL))
            length = int.from_bytes(head[:4], "big")
            if length == 1:             # it takes 64 bits
                length = int.from_bytes(head[8:], "big")
            if not 8 <= length < 1 << 62:
                break                   # the last box, or no box
            at += length
    return False


def _mostly(heard: Sequence[Optional[int]]) -> Optional[int]:
    """What `Part.heard` gave for most parts of a file: one knock in one channel
    does not make the file a matter of that channel."""
    return Counter(heard).most_common(1)[0][0]


def _averaged(spectra: Sequence[Tuple[np.ndarray, int]]) -> Optional[np.ndarray]:
    if len(spectra) < 2:
        return spectra[0][0] if spectra else None
    power, frames = zip(*spectra)
    return np.average(np.array(power, np.float64), axis=0, weights=frames).astype(np.float32)


#: a value that a file is held at this close to 0 is its silence: A-law has no 0,
#: and 8 bits often rest a step beside it
NEAR_ZERO = 1 / 64
#: how long either side of a blank is looked at, in seconds, and how many dB under
#: its channel it is where the sound had died away before the blank came
BESIDE, DIED_AWAY = 0.02, 20.0
#: a blank where a file begins or ends is meant up to this many seconds, and a
#: pause can be blank for so many
MEANT, PAUSE = 2.0, 10.0
#: of what is as quiet as the sound beside a blank pause, at least this much is
#: blank. Speech after noise reduction comes to 0.4 and more; a steady noise with a
#: tenth of it lost, to 0.1
BLANK = 0.25
#: blanks in two channels are at one place when they have this much of the longer in
#: common: next to one, a quiet sound can have a few zeros of its own
IN_COMMON = 0.9
#: a channel has gone when it stays this many dB under what it held for `LOUD_FOR`
#: seconds to the end of the file, for this many seconds
GONE, GONE_FOR = 40.0, 10


class Dropouts(Check):
    code = "dropouts"
    title = "Dropouts and silent channels"
    about = ("A stretch where every sample is the same (silence left on purpose counts too), or a "
             "channel that is dead, far too quiet or gone before the end. Gaps shorter than the "
             "setting are not listed: a recorder can lose as little as 10 ms, so set it lower to "
             "find those. Up to 2 s of blank where the file begins or ends is only a note. Pauses "
             "that are nothing but zeros, as after noise reduction, are one note, and a gap that "
             "falls into such a pause is counted with them. An MP3 or OGG lets the sound run into "
             "a gap, so a short one is missed there. A hole filled with a copy of the sound before "
             "it is not found, nor one in a file that was saved with dither afterwards.")
    on = True
    params = (
        Param("least", "Shortest gap", "float", 0.02, min=0.01, max=10.0, step=0.01, decimals=3,
              suffix=" s", tip="A microphone always hisses, so a value that stays put this long "
                               "usually means that no samples arrived."),
        Param("quieter", "Quieter than the rest by", "float", 40.0, min=6.0, max=120.0,
              step=1.0, decimals=0, suffix=" dB",
              tip="How far under the median of the other channels a channel has to be. There is "
                  "no standard to go by; 40 dB is where I started."))
    kinds = {
        "gap": Kind("Gap", LOOK, "Nothing for {} s: every sample there is zero."),
        "stuck": Kind("Stuck", LOOK, "Stuck for {} s: the value never changes there."),
        "edge": Kind("Short blank at the start or end", NOTE,
                     "Blank for {} s, where the file begins or ends."),
        "long-edge": Kind("Long blank at the start or end", LOOK,
                          "Blank for {} s, where the file begins or ends."),
        "gated": Kind("Blank pauses", NOTE,
                      "Pauses that are blank, as after noise reduction or in 8 bits: {}. "
                      "The longest is {} s long, at {}."),
        "dead": Kind("Dead channel", LOOK, "Nothing in this channel: the value never changes."),
        "weak": Kind("Channel far too quiet", LOOK,
                     "This channel is {} dB quieter than the rest."),
        "falls-silent": Kind("Goes quiet before the end", LOOK,
                             "From {} on there is hardly anything: {} dB under what was before."),
        "faint": Kind("Too quiet to tell", UNSURE,
                      "Too quiet to tell whether anything dropped out. Places: {}."),
    }

    def margin(self) -> float:
        # what `find_gaps` asks for of a file read in pieces
        return self.settings["least"] + 0.1

    def measure(self, part: Part) -> List[Dict[str, Any]]:
        out, least = [], min(self.settings["least"], part.reach(self.margin()))
        for _, y, start in part.channels(self.margin()):
            gaps = kudio.find_gaps(y, part.sr, min_seconds=least)
            at, side = round(start * part.sr), max(round(BESIDE * part.sr), 1)
            found = []
            for g in gaps.found:
                first, last = round(g.start * part.sr), round(g.end * part.sr)
                found.append((at + first, at + last, g.value, g.around_std,
                              _away(y[max(first - side, 0):first][::-1], g.value, side),
                              _away(y[last:last + side], g.value, side)))
            own = y[part.first - at:part.last - at]
            out.append({
                "found": found, "step": gaps.step, "low": float(own.min()),
                "high": float(own.max()), "levels": _levels(own, part.sr),
                **_by_seconds(own, part.first, part.sr)})
        return out

    def conclude(self, take: Take, measured: Sequence[Any]) -> Outcome:
        sr, frames = take.info.sr, take.info.frames
        channels = list(zip(*measured))
        dead = [min(p["low"] for p in c) == max(p["high"] for p in c) for c in channels]
        if all(dead):
            return Outcome()                        # the loop says so of the file
        lengths = _lengths(frames, sr)
        levels, seconds = zip(*(_seconds(c, lengths) for c in channels))
        found: List[Finding] = []
        pauses: List[List[Gap]] = []
        side = max(round(BESIDE * sr), 1)
        for i, parts in enumerate(channels):
            where = {"channel": i if len(channels) > 1 else None}
            if dead[i]:
                found.append(self.found("dead", **where))
                continue
            others = [v for j, v in enumerate(levels) if j != i and not dead[j]]
            under = float(np.median(others)) - levels[i] if others else 0.0
            if under > self.settings["quieter"]:
                found.append(self.found("weak", f"{under:.0f}", value=under, unit="dB",
                                        threshold=self.settings["quieter"], **where))
            step = min(p["step"] for p in parts)
            quiet = 10.0 ** ((levels[i] - DIED_AWAY) / 20.0)
            loud = 10.0 ** (_loud_moments([p["levels"] for p in parts]) / 20.0)

            def rests(rms: float, jump: float) -> bool:
                """Whether the sound had died away on this side of a blank, or goes
                into it by one step, as it does by itself in 8 bits."""
                return loud > 3 * step and (rms <= quiet or jump <= step)
            rest, paused, beside, blank_from = [], [], [], math.inf
            for a, b, value, around, before, after in _joined(parts):
                gap, length = Gap(a / sr, b / sr, value, around), round((b - a) / sr, 6)
                if length < self.settings["least"]:
                    continue                        # a piece, and there was no more of it
                blank_from = gap.start if frames - b < side else blank_from
                if abs(value) > NEAR_ZERO:
                    rest.append(gap)
                elif a < side or frames - b < side:
                    # to a hundredth: the sound can begin with a zero of its own
                    found.append(self.found("edge" if round(length, 2) <= MEANT else "long-edge",
                                            f"{length:.2f}", start=gap.start, end=gap.end,
                                            value=length, unit="s", threshold=MEANT, **where))
                elif length <= PAUSE and rests(*before) and rests(*after):
                    paused.append(gap)
                    beside.append(min(before[0], after[0]))
                else:
                    rest.append(gap)
            if paused:
                # where the sound goes on as quietly in other pauses, these are holes in it.
                # Under three steps is as blank as the format can have it
                sound = 10.0 ** (np.concatenate([p["levels"] for p in parts]) / 20.0)
                goes_on = FRAME * np.count_nonzero(
                    (3 * step < sound) & (sound <= math.sqrt(2) * np.median(beside)))
                blank = sum(gap.end - gap.start for gap in paused)
                if blank < BLANK * (blank + goes_on):
                    rest, paused = sorted(rest + paused, key=lambda gap: gap.start), []
            pauses.append(paused)
            gaps = kudio.Gaps(tuple(rest), step)
            for gap in gaps.spans:
                length = gap.end - gap.start
                found.append(self.found("stuck" if gap.value else "gap", f"{length:.2f}",
                                        start=gap.start, end=gap.end, value=length, unit="s",
                                        threshold=self.settings["least"], **where))
            if gaps.unsure:
                first = gaps.unsure[0]
                found.append(self.found("faint", len(gaps.unsure), start=first.start,
                                        end=first.end, value=len(gaps.unsure), **where))
            if len(lengths) <= GONE_FOR:
                continue
            loud = _held(seconds[i])
            gone = int(np.flatnonzero(seconds[i] >= loud - GONE)[-1]) + 1
            if frames / sr - gone >= GONE_FOR and blank_from > gone + 1:
                under = loud - _power_db(np.average(10.0 ** (seconds[i][gone:] / 10.0),
                                                    weights=lengths[gone:]))
                found.append(self.found("falls-silent", stamp(gone), f"{under:.0f}", start=gone,
                                        end=frames / sr, value=round(under, 1), unit="dB",
                                        threshold=GONE, **where))
        found = _once(found, len(channels) - sum(dead))
        paused = max(pauses, key=len, default=[])
        if paused:
            longest = max(paused, key=lambda gap: gap.end - gap.start)
            found.append(self.found("gated", len(paused),
                                    f"{longest.end - longest.start:.2f}", stamp(longest.start),
                                    start=longest.start, end=longest.end, value=len(paused)))
        return Outcome(tuple(found))


def _once(found: List[Finding], channels: int) -> List[Finding]:
    """*found* of a file of so many *channels* that are not dead, where a place that is
    blank in all of them is told once, and of none of them: a buffer that was lost is one
    place however many were recorded. The shortest speaks for the others."""
    if channels < 2:
        return found
    placed: Dict[str, Dict[Optional[int], List[Finding]]] = defaultdict(lambda: defaultdict(list))
    for f in sorted((f for f in found if f.end is not None and f.kind != "faint"),
                    key=lambda f: f.start):
        placed[f.kind][f.channel].append(f)
    told: Dict[Finding, Optional[Finding]] = {}
    for by_channel in placed.values():
        if len(by_channel) < channels:
            continue
        first, *others = by_channel.values()
        for f in first:
            # those of a channel do not overlap, so only one can be over the middle of this
            middle = (f.start + f.end) / 2
            same = [f, *(o[bisect(o, middle, key=lambda g: g.start) - 1] for o in others)]
            in_common = min(g.end for g in same) - max(g.start for g in same)
            if in_common >= IN_COMMON * max(g.end - g.start for g in same):
                told.update(dict.fromkeys(same))
                told[f] = replace(min(same, key=lambda g: g.end - g.start), channel=None)
    return [f for f in (told.get(f, f) for f in found) if f]


def _power_db(power: Any) -> Any:
    return 10.0 * np.log10(np.maximum(power, 1e-30))


def _away(y: np.ndarray, value: float, side: int) -> Tuple[float, float]:
    """How far *y*, which leads away from a blank held at *value*, is from it: all
    of it, and its first sample. nan when it is not *side* samples long."""
    if len(y) < side:
        return math.nan, math.nan
    y = np.abs(y.astype(np.float64) - value)
    return float(np.sqrt(np.mean(np.square(y)))), float(y[0])


def _joined(parts: Sequence[Mapping[str, Any]]) -> List[List[Any]]:
    """The gaps of a channel out of those of its parts, which look into each
    other: two that overlap at the same value are one. How it is before comes from
    the first of them, which sees the most of that side, and after from the last."""
    out: List[List[Any]] = []
    # two that both see all of it stay in the order of their parts
    for gap in sorted((g for p in parts for g in p["found"]), key=lambda g: g[:2]):
        start, stop, value, around, before, after = gap
        if not out or start > out[-1][1] or value != out[-1][2]:
            out.append(list(gap))
            continue
        last = out[-1]
        if stop > last[1] or stop == last[1] and math.isnan(last[5][0]):
            last[5] = after
        last[1], last[3] = max(stop, last[1]), min(around, last[3])
    return out


class Format(Check):
    code = "format"
    title = "Recording format"
    about = ("Channels, sample rate, sample format and length, against what you fill in. An OGG "
             "that was cut short does not show it anywhere else: fill in the shortest length.")
    needs = (HEADER,)
    params = (
        Param("channels", "Channels", "int", 0, min=0, max=1024, special="any"),
        Param("rate", "Sample rate", "int", 0, min=0, max=768000, suffix=" Hz", special="any"),
        Param("bits", "Sample format", "choice", "any",
              choices=("any", "16-bit", "24-bit", "32-bit", "32-bit float")),
        Param("shortest", "Shortest length", "float", 0.0, min=0.0, max=1e6, step=1.0, suffix=" s",
              special="any"),
        Param("longest", "Longest length", "float", 0.0, min=0.0, max=1e6, step=1.0, suffix=" s",
              special="any"))
    kinds = {
        "channels": Kind("Channels", UNUSABLE, "Channels: {}, not {}."),
        "rate": Kind("Sample rate", UNUSABLE, "Is at {} Hz, not {} Hz."),
        "bits": Kind("Sample format", UNUSABLE, "Is stored as {}, not as {}."),
        "shorter": Kind("Too short", UNUSABLE, "Is {} s long, shorter than {} s."),
        "longer": Kind("Too long", UNUSABLE, "Is {} s long, longer than {} s."),
    }
    #: soundfile's names for what `bits` offers, and for the others that turn up; one
    #: that is rarer still is shown as it is
    STORED = {"PCM_16": "16-bit", "PCM_24": "24-bit", "PCM_32": "32-bit", "FLOAT": "32-bit float",
              "PCM_U8": "8-bit", "PCM_S8": "8-bit", "DOUBLE": "64-bit float",
              "MPEG_LAYER_III": "MP3", "VORBIS": "Vorbis", "OPUS": "Opus", "ULAW": "mu-law",
              "ALAW": "A-law"}

    def __init__(self, settings: Optional[Mapping[str, Any]] = None):
        super().__init__(settings)
        if self.settings["shortest"] or self.settings["longest"]:
            self.needs = (HEADER, LENGTH)

    def missing(self, files: int) -> str:
        if all(v in (0, "any") for v in self.settings.values()):
            return "Fill in at least one of these first."
        return super().missing(files)

    def conclude(self, take: Take, measured: Sequence[Any]) -> Outcome:
        info, want = take.info, self.settings
        found = []
        for kind, has in (("channels", info.channels), ("rate", info.sr)):
            if want[kind] and has != want[kind]:
                found.append(self.found(kind, has, want[kind], value=has, threshold=want[kind]))
        # ffmpeg does not say, and then the ending has to do
        stored = self.STORED.get(info.subtype) or info.subtype or Path(
            take.path).suffix[1:].upper() or "?"
        if want["bits"] not in ("any", stored):
            found.append(self.found("bits", stored, want["bits"]))
        # to a hundredth, as the settings are: 10 s is not shorter than 10.00 s
        seconds = round(info.duration, 2)
        for kind, limit, off in (("shorter", want["shortest"], seconds < want["shortest"]),
                                 ("longer", want["longest"], seconds > want["longest"])):
            if limit and off:
                found.append(self.found(
                    kind, *(f"{s:.2f}".rstrip("0").rstrip(".") for s in (seconds, limit)),
                    value=seconds, unit="s", threshold=limit))
        return Outcome(tuple(found))


#: a tone goes on for this many seconds, or all through a shorter file, and gets no
#: more than so many dB quieter than it is on average: a motor may swell, and a voice
#: has pauses and a pitch that moves
STEADY_FOR, STEADY_WITHIN = 3.0, 10.0
#: a file of under a second is over before a voice has paused
STEADY_FILE = 1.0
#: and what is under this many Hz is not heard
LOWEST = 20.0
#: kudio makes a comb of this many lines or more
COMB_LINES = 3


class Tones(Check):
    code = "tones"
    title = "Steady tones and hum"
    about = ("Mains hum, whines and whistles. Only a note, since a machine or an instrument is "
             "meant to have them. A tone has to go on for 3 seconds, or all through a shorter "
             "file, or a voice would be one too. The columns Lines and Comb have every line that "
             "stands out, so there can be numbers in them and no note.")
    on = True
    kinds = {
        "comb": Kind("Hum", NOTE, "Steady tones: {}, all multiples of {} Hz."),
        "tones": Kind("Steady tones", NOTE, "Steady tones: {}, the clearest at {} Hz."),
    }
    columns = ("Lines", "Comb")

    def measure(self, part: Part) -> Any:
        channel, y = part.heard()
        found = kudio.tonal_lines(y, part.sr)
        return channel, found, _steady(y, part.sr, found)

    def conclude(self, take: Take, measured: Sequence[Any]) -> Outcome:
        channel = _mostly([heard for heard, *_ in measured])
        lines, strongest, comb, _ = _told([(found, found.lines) for _, found, _ in measured])
        values = {"lines": lines, "strongest_hz": strongest, "comb_hz": comb}
        if take.info.duration < STEADY_FILE:
            return Outcome((), values)
        lines, strongest, comb, members = _told([(found, steady) for _, found, steady in measured])
        if members:
            found = (self.found("comb", members, f"{comb:.2f}", channel=channel, value=comb,
                                unit="Hz"),)
        elif lines:
            found = (self.found("tones", lines, f"{strongest:.1f}", channel=channel,
                                value=strongest, unit="Hz"),)
        else:
            found = ()
        return Outcome(found, values)


def _steady(y: np.ndarray, sr: int, found: kudio.TonalLines) -> List[Any]:
    """The lines of *found* that go on, see `STEADY_FOR`, and can be heard."""
    if not found.lines:
        return []
    # the frames that kudio took the spectrum of
    size = round(sr / found.resolution_hz)
    window = np.hanning(size)
    at = np.rint([line.hz / found.resolution_hz for line in found.lines]).astype(int)
    bins = np.minimum(at[:, None] + np.arange(-1, 2), size // 2)
    powers = np.array([np.square(np.abs(np.fft.rfft(y[k:k + size] * window)[bins])).max(axis=1)
                       for k in range(0, len(y) - size + 1, size // 2)])
    frames = min(max(round(2 * STEADY_FOR * found.resolution_hz) - 1, 1), len(powers))
    lowest = sliding_window_view(powers, frames, axis=0).min(axis=-1).max(axis=0)
    steady = lowest >= powers.mean(axis=0) * 10 ** (-STEADY_WITHIN / 10)
    return [line for line, goes_on in zip(found.lines, steady) if goes_on and line.hz >= LOWEST]


def _told(parts: Sequence[Tuple[kudio.TonalLines, Sequence[Any]]]
          ) -> Tuple[int, float, float, int]:
    """What lasts of *parts*, each with the lines of it to go by: how many lines and the
    clearest, in Hz, and the comb with the most of them, in Hz, and how many it has."""
    resolution = parts[0][0].resolution_hz
    # each as (Hz, how far it stands out), with the part it is in
    lines = _lasting([[(line.hz, line.prominence_db) for line in kept] for _, kept in parts],
                     resolution)
    combs = [[(c.fundamental_hz, sum(line in kept for line in c.lines)) for c in found.combs]
             for found, kept in parts]
    combs = _lasting([[c for c in part if c[1] >= COMB_LINES][:1] for part in combs], resolution)
    strongest, _ = max(lines, key=lambda line: line[1], default=(math.nan, 0.0))
    return (len(lines), strongest, *max(combs, key=lambda c: c[1], default=(math.nan, 0)))


def _lasting(parts: Sequence[Sequence[Tuple[float, float]]],
             resolution: float) -> List[Tuple[float, float]]:
    """The frequencies that are in at least half of *parts*, each with the most
    it reached. Within a bin, or a thousandth, it is the same one: kudio puts
    the lines of a comb together by that."""
    groups: List[List[Tuple[float, float, int]]] = []
    for hz, much, k in sorted((hz, much, k) for k, part in enumerate(parts) for hz, much in part):
        if len(parts) > 1 and groups and hz - groups[-1][0][0] <= max(resolution, 0.001 * hz):
            groups[-1].append((hz, much, k))
        else:
            groups.append([(hz, much, k)])
    return [max(g, key=lambda line: line[1])[:2] for g in groups
            if 2 * len({k for _, _, k in g}) >= len(parts)]


#: a longer part is also judged in pieces of up to this many seconds: ten seconds
#: of talk are too small a share of ten minutes
SPEECH_PIECE = 60.0


class Speech(Check):
    code = "speech"
    title = "Possible speech"
    about = ("Picks out recordings to listen to. Knocks, and a machine that cycles, can pass for "
             "speech. Whispers are missed, and so are voices under a louder background. A long "
             "file is judged in pieces of up to a minute: a little talk that falls across two of "
             "them can be missed, and so can voices that fill one without a pause.")
    slow = True
    params = (
        Param("detector", "Judged by", "choice", "kudio", choices=survey.DETECTORS,
              names=("kudio's rules", "Silero VAD"),
              tip="kudio goes by rules, a short frame at a time. Silero VAD is a trained model, "
                  "and slower."),)
    kinds = {
        "speech": Kind("Possible speech", LOOK,
                       "Someone may be talking: {}% of that stretch sounds like speech, against "
                       "{}% for a steady sound with the same spectrum."),
        "short": Kind("Too short to tell", UNSURE, "Too short to tell whether anyone talks."),
    }
    columns = ("Voice",)

    @classmethod
    def describe(cls) -> Dict[str, Any]:
        """Only the detectors that are installed can be chosen."""
        out, there = super().describe(), survey.detectors()
        for p in out["params"]:
            p["choices"] = [c for c in p["choices"] if c[0] in there]
        return out

    def missing(self, files: int) -> str:
        if self.settings["detector"] == "silero" and not survey.silero_available():
            return "Silero VAD is not installed."
        return super().missing(files)

    def measure(self, part: Part) -> Optional[Dict[str, Any]]:
        channel, y = part.heard()
        if len(y) < part.sr // 10:
            return None

        def judged(first: int, last: int) -> Dict[str, Any]:
            self.halt()
            share, control = survey.voice_share(y[first:last], part.sr, self.settings["detector"])
            return {"channel": channel, "start": (part.first + first) / part.sr,
                    "seconds": (last - first) / part.sr, "voice": share, "voice_control": control}
        whole, count = judged(0, len(y)), math.ceil(part.seconds / SPEECH_PIECE)
        # the table has the share of the whole part; where to listen is of the pieces
        return {**whole, "pieces": [whole] if count == 1 else [
            judged(len(y) * k // count, len(y) * (k + 1) // count) for k in range(count)]}

    def conclude(self, take: Take, measured: Sequence[Any]) -> Outcome:
        def shares(parts: Sequence[Mapping[str, Any]]) -> Dict[str, float]:
            weights = [p["seconds"] for p in parts]
            return {name: float(np.average([p[name] for p in parts], weights=weights))
                    for name in ("voice", "voice_control")}
        heard = [m for m in measured if m and not math.isnan(m["voice"])]
        if not heard:
            return Outcome((self.found("short"),), {"voice": math.nan, "voice_control": math.nan})
        found = []
        # three minutes of talk are 5% of an hour, so each piece is held against its own copy
        pieces = [p for m in heard for p in m["pieces"] if not math.isnan(p["voice"])]
        for talk, group in groupby(pieces, lambda p: p["voice"]
                                   > p["voice_control"] + survey.VOICE_MARGIN):
            if talk:
                group = list(group)
                share, control = shares(group).values()
                where = {}
                if len(group) < len(pieces):        # or it is no matter of when
                    where = {"start": group[0]["start"],
                             "end": group[-1]["start"] + group[-1]["seconds"]}
                found.append(self.found(
                    "speech", f"{100 * share:.0f}", f"{100 * control:.0f}",
                    channel=group[0]["channel"], value=share,
                    threshold=control + survey.VOICE_MARGIN, **where))
        return Outcome(tuple(found), shares(heard))


#: how much of either side `seam_ratio` looks at, in samples
SEAM = 512
#: over this, two files do not belong together: 0 of 6000 cuts in speech were
SEAM_LIMIT = 2.0


class Join(Check):
    code = "join"
    title = "Do neighbouring files join"
    about = ("For one recording cut into files. Two that follow each other are compared when their "
             "names differ only by the last number or, in names with a time, by the time. Takes "
             "recorded one at a time do not join. A pass is no proof: with 9 ms gone at 16 kHz it "
             "shows in fewer than three of ten seams in speech, and in none in white noise. A "
             "whole file that is missing in between shows no better, and a number that is left "
             "out is not told.")
    group = BETWEEN
    needs = (SAMPLES, TWO_FILES)
    kinds = {
        "seam": Kind("Does not carry on", LOOK, "Does not carry on from the end of {}."),
        "again": Kind("Begins with a repeat", LOOK, "Begins with samples that {} ended on."),
        "unread": Kind("Nothing to hold it against", UNSURE,
                       "Comes after {}, which could not be used, so there was nothing to compare."),
        "rates": Kind("At another rate", UNSURE,
                      "Comes after {}, which is at another sample rate."),
        "still": Kind("Nothing to go by", UNSURE,
                      "Too short or too quiet to tell whether it carries on from {}."),
        "alone": Kind("Nothing to compare", UNSURE,
                      "Nothing was compared: no two files that follow each other in one folder "
                      "have names that differ only by the last number or a time."),
        "single": Kind("Nothing to compare", UNSURE,
                       "Nothing to compare it with: no file before or after it in the same folder "
                       "has a name that differs only by the last number or a time."),
    }
    columns = ("Join",)

    def __init__(self, settings: Optional[Mapping[str, Any]] = None):
        super().__init__(settings)
        self._head = self._tail = np.empty(0, np.float32)
        #: the file before: its take and how it ended
        self._before: Optional[Tuple[Take, np.ndarray]] = None
        #: the places in the list of the files that go on from the one before
        self._later: Set[int] = set()

    def begin(self, files, halt) -> Optional[Outcome]:
        super().begin(files, halt)
        series = [_series(p) for p in files]
        self._later = {i for i, (a, b) in enumerate(zip(series, series[1:]), 1) if a == b}
        return None if self._later else Outcome((self.found("alone"),))

    def measure(self, part: Part) -> None:
        y, _ = part.mean()
        if part.first == 0:
            self._head, self._tail = y[:SEAM].copy(), y[:0]
        self._tail = np.concatenate((self._tail, y[-survey.REPEAT_WINDOW:]))
        self._tail = self._tail[-survey.REPEAT_WINDOW:]

    def conclude(self, take: Take, measured: Sequence[Any]) -> Outcome:
        before, self._before = self._before, (take, self._tail)
        path = self.files[take.index - 1] if take.index else ""
        values: Mapping[str, Any] = {}
        if path and Path(path).parent == Path(take.path).parent:
            outcome = self._joined(take, path, before)
            if take.index in self._later:
                return outcome
            values = outcome.values     # the table has the figures of the survey
        # the first of a recording: its end is held against the file after it, if there is one
        found = () if take.index + 1 in self._later else (self.found("single"),)
        return Outcome(found, values, done=False)

    def _joined(self, take: Take, path: str,
                before: Optional[Tuple[Take, np.ndarray]]) -> Outcome:
        """*take* against the file at *path*, which is the one before it."""
        name = Path(path).name
        where = {"start": 0.0, "other": path}
        if before is None or before[0].index != take.index - 1:
            return Outcome((self.found("unread", name, **where),))
        info = before[0].info
        if info.sr != take.info.sr:
            return Outcome((self.found("rates", name, **where),))
        where["other_start"] = info.duration
        step, repeats = survey.join(before[1], self._head)
        ratio = kudio.seam_ratio(before[1][-SEAM:], self._head)
        found = ()
        if repeats and _again(before[1], self._head):
            found = (self.found("again", name, **where),)
        elif math.isnan(ratio):
            found = (self.found("still", name, **where),)
        elif ratio > SEAM_LIMIT:
            found = (self.found("seam", name, value=ratio, unit="×", threshold=SEAM_LIMIT,
                                **where),)
        return Outcome(found, {"join_ratio": step, "repeats": repeats, "seam_ratio": ratio})


def _series(path: str) -> Tuple[Path, str, str]:
    """What the files of one recording have in common: the folder, the format, and
    the name without its last number and what stands around it, so take and
    take (2) do, and day1_02 and day2_01 do not. Of a name with a time in it only
    the time goes, so the takes of mic1 and mic2 stay apart."""
    timed, path = not math.isnan(survey.name_time(path)), Path(path)
    number = survey.TIME_PATTERN if timed else r"\d+(?=\D*$)"
    return (path.parent, path.suffix.lower(),
            re.sub(rf"[\W_]*(?:{number})[\W_]*", "", path.stem).lower())


def _again(previous: np.ndarray, head: np.ndarray) -> bool:
    """Whether *head* begins with samples of *previous* that are no chance and no
    tone. In 8 bits the pauses are alike, so what counts is how often the value
    changes; and a tone is there more than once."""
    changes = np.flatnonzero(np.diff(head))
    if len(changes) < survey.REPEAT_SAMPLES:
        return False
    return survey.places(previous, head[:changes[survey.REPEAT_SAMPLES - 1] + 2]).size == 1


class Unlike(Check):
    code = "unlike"
    title = "Unlike the other files"
    about = ("For a folder that should sound alike. The loudness and the shape of the spectrum of "
             "every file are held against the median of all the files, and so are the noise and "
             "the SNR when they are measured. What is far from it is a note. The figures are "
             "those of the other checks: Level and quality has the loudness and the spectrum, "
             "and Background noise the noise and the SNR. It takes at least 10 files. It does "
             "not hear a room, and misses some when 30% of the files or more are wrong. The "
             "limits were set on short English sentences read in a studio, so with other "
             "recordings listen before you decide.")
    group = BETWEEN
    kinds = {
        "louder": Kind("Louder than the others", NOTE,
                       "{} dB louder than the median of the files, at {} LUFS."),
        "quieter": Kind("Quieter than the others", NOTE,
                        "{} dB quieter than the median of the files, at {} LUFS."),
        "faint": Kind("Much quieter than the others", NOTE,
                      "At least {} dB quieter than the median of the files, and under {} LUFS."),
        "noisier": Kind("Noisier than the others", NOTE,
                        "{} dB more noise than the median of the files, at {} dBFS."),
        "cleaner": Kind("Less noise than the others", NOTE,
                        "{} dB less noise than the median of the files, at {} dBFS."),
        "snr-low": Kind("A lower SNR than the others", NOTE,
                        "The SNR is {} dB under the median of the files, at {} dB."),
        "snr-high": Kind("A higher SNR than the others", NOTE,
                         "The SNR is {} dB over the median of the files, at {} dB."),
        "spectrum": Kind("Another spectrum than the others", NOTE,
                         "The shape of the spectrum is {} dB from the median of the files. It "
                         "differs most at {} Hz, by {} dB."),
        # why a file is not compared by one of them, so that it does not pass for alike
        "no-loudness": Kind("Loudness not compared", NOTE,
                            "The loudness was not compared: this file has none, as when it is "
                            "very short."),
        "no-floor": Kind("Noise not compared", NOTE,
                         "The noise was not compared: there is no figure of it for this file."),
        "no-snr": Kind("SNR not compared", NOTE,
                       "The SNR was not compared: there is no figure of it for this file."),
        "no-spectrum": Kind("Spectrum not compared", NOTE,
                            "The spectrum was not compared: this file has none, as when it is "
                            "very short."),
        "other-rate": Kind("Spectrum not compared, at a lower rate", NOTE,
                           "The spectrum was not compared: most of the files have a higher "
                           "sample rate."),
        # of no one file
        "all-loudness": Kind("Loudness of all the files", NOTE,
                             "Loudness: the median of {} files is {} LUFS. Unlike the others: {}."),
        "all-floor": Kind("Noise of all the files", NOTE,
                          "Noise: the median of {} files is {} dBFS. Unlike the others: {}."),
        "all-snr": Kind("SNR of all the files", NOTE,
                        "SNR: the median of {} files is {} dB. Unlike the others: {}."),
        "all-spectrum": Kind("Spectrum of all the files", NOTE,
                             "Spectrum: {} files compared. Unlike the others: {}."),
        "few-loudness": Kind("Loudness not compared", UNSURE,
                             "The loudness was not compared: that takes {} files that have one, "
                             "and there are {} here."),
        "few-floor": Kind("Noise not compared", UNSURE,
                          "The noise was not compared: that takes {} files with a figure of it, "
                          "and there are {} here."),
        "few-snr": Kind("SNR not compared", UNSURE,
                        "The SNR was not compared: that takes {} files that have one, and there "
                        "are {} here."),
        "few-spectrum": Kind("Spectrum not compared", UNSURE,
                             "The spectrum was not compared: that takes {} files that have one, "
                             "and there are {} here."),
        "few-files": Kind("Nothing compared", UNSURE,
                          "Nothing was compared: that takes at least {} files whose sound can be "
                          "read, and there are {} here."),
        "no-figures": Kind("Loudness and spectrum not compared", UNSURE,
                           "The loudness and the spectrum were not compared: they are figures of "
                           "Level and quality, which was not ticked."),
    }
    columns = ("Loudness", "Spectrum diff")
    #: what `outliers.compare` takes, under its names: the figure of the other check, the
    #: kinds for over and under the median, and the unit
    FIGURES = {"loudness": ("lufs", "louder", "quieter", "LUFS"),
               "floor": ("noise_dbfs", "noisier", "cleaner", "dBFS"),
               "snr": ("snr_db", "snr-high", "snr-low", "dB")}
    #: the column of the table that each kind belongs to
    SHOWS = {"louder": "Loudness", "quieter": "Loudness", "faint": "Loudness",
             "noisier": "Noise", "cleaner": "Noise", "snr-low": "SNR", "snr-high": "SNR",
             "spectrum": "Spectrum diff"}

    @classmethod
    def describe(cls) -> Dict[str, Any]:
        """What is said of all the files, and why one was not compared, makes nothing of a
        file, so the page has no choice for those."""
        out = super().describe()
        return {**out, "kinds": {k: out["kinds"][k] for k in cls.SHOWS}}

    def measure(self, part: Part) -> None:
        """Nothing of its own, but it needs a file that can be read."""

    def conclude(self, take: Take, measured: Sequence[Any]) -> object:
        return LATER

    def finish(self, tick: Callable[[int, int, str], None]
               ) -> Mapping[Optional[int], Outcome]:
        files = [c for c in self.checked if c.waits_for(self)]
        tick(0, len(files), "")
        own = [{k: v for o in c.outcomes.values() if o is not LATER for k, v in o.values.items()}
               for c in files]
        there = [name for name, (figure, *_) in self.FIGURES.items()
                 if any(figure in values for values in own)]
        # Level gives each file a spectrum, or None for one that is too short
        there += ["spectrum"] if any("spectrum" in values for values in own) else []
        # nan is not compared, and blank would be not measured
        none = Outcome(values={f"{name}_off": math.nan for name in there}, done=False)
        out: Dict[Optional[int], Outcome] = {c.take.index: none for c in files}
        # those without a sound would take the median with them
        own = [values for values, c in zip(own, files) if not c.soundless]
        files = [c for c in files if not c.soundless]
        if len(files) < outliers.FEWEST_FILES:
            few = self.found("few-files", outliers.FEWEST_FILES, len(files))
            return {**out, None: Outcome((few,))}
        against = outliers.compare(
            *([values.get(figure) for values in own] for figure, *_ in self.FIGURES.values()),
            [values.get("spectrum") for values in own], [c.take.info.sr for c in files])
        out[None] = Outcome((
            *(self._of_all(name, against[name]) for name in there),
            *([] if "loudness" in there else [self.found("no-figures")])))
        told = {name: {*against[name].told} for name in there}
        for i, c in enumerate(files):
            found = [f for name in there for f in self._of_one(
                name, against[name], i, i in told[name], own[i])]
            values = {f"{name}_off": against[name].away[i] for name in there}
            if "spectrum" in there and against["spectrum"].left_out[i] == "":
                values["spectrum_off_hz"], values["spectrum_off_db"] = against["spectrum"].bands[i]
            values["unlike"] = " ".join(name for name in there if i in told[name])
            out[c.take.index] = Outcome(tuple(found), values, done=any(
                not against[name].left_out[i] for name in there))
        return out

    def _of_all(self, name: str, a: outliers.Against) -> Finding:
        """What there is to say of one figure of all the files together."""
        if a.reason:
            return self.found(f"few-{name}", outliers.FEWEST_FIGURES, a.have)
        if name == "spectrum":
            return self.found("all-spectrum", a.have, len(a.told), threshold=a.limit, unit="dB")
        return self.found(f"all-{name}", a.have, f"{a.median:.1f}", len(a.told), value=a.median,
                          unit=self.FIGURES[name][-1], threshold=a.limit)

    def _of_one(self, name: str, a: outliers.Against, i: int, told: bool,
                own: Mapping[str, Any]) -> Iterable[Finding]:
        """The same of one file: how far it is from the median when that is far, or why it is
        not compared when the others are."""
        off, where = a.away[i], {"value": a.away[i], "unit": "dB", "threshold": a.limit}
        if a.left_out[i] and not a.reason:
            yield self.found("other-rate" if a.left_out[i] == outliers.OTHER_RATE
                             else f"no-{name}")
        elif not told:
            return
        elif name == "spectrum":
            hz, db = a.bands[i]
            yield self.found(name, f"{off:.1f}", round(hz), f"{db:+.1f}", **where)
        else:
            figure, over, under, _ = self.FIGURES[name]
            if own[figure] == -math.inf:
                yield self.found("faint", f"{-off:.1f}", round(outliers.QUIETEST), **where)
            else:
                yield self.found(over if off > 0 else under, f"{abs(off):.1f}",
                                 f"{own[figure]:.1f}", **where)


#: the lengths of a passage that `find_repeats` takes, in samples
PASSAGE = 128, 1 << 21
#: how a file is stored that it reads a piece at a time, where the header has the length.
#: Any other is decoded whole
IN_PIECES = ("PCM_", "FLOAT", "DOUBLE", "ULAW", "ALAW", "IMA_ADPCM", "MS_ADPCM")
#: and takes 8 bytes a sample meanwhile, however many channels it has: with more samples
#: than this, 35 minutes at 48 kHz, it is not looked through
MOST_DECODED = 100_000_000


class Repeats(Check):
    code = "repeats"
    title = "Repeated passages"
    about = ("What is there twice: a file that is a copy of another, or a passage that is also in "
             "another file or comes back in the same one, because it was pasted in or written "
             "again. A copy of a whole file is found however short it is, and a passage when it "
             "is at least as long as set here. A copy that was made louder or quieter, "
             "resampled, or saved as MP3 is not found, nor a passage that repeats in only some "
             "of the channels. In a recording so quiet that most samples are zero, passages are "
             "missed.")
    group = BETWEEN
    on = True
    params = (Param("least", "Shortest passage", "float", 0.5, min=0.1, max=10.0, step=0.1,
                    decimals=2, suffix=" s",
                    tip="A copy of a whole file is found however short it is."),)
    kinds = {
        "copy": Kind("Copy of another file", LOOK, "The same as {}, sample for sample."),
        "shared": Kind("Also in another file", LOOK,
                       "The {} s from {} on are also in {}, from {} on."),
        "within": Kind("Twice in the file", LOOK,
                       "The {} s from {} on are the same as those from {} on."),
        "short": Kind("Too short to tell", UNSURE,
                      "Only compared as a whole: {} samples are too few to look for a passage "
                      "in."),
        "rate": Kind("Not at this sample rate", UNSURE,
                     "Only compared as a whole: at {} Hz, passages of {} s cannot be looked for."),
        "unread": Kind("Changed or gone", UNSURE,
                       "Has changed or gone since it was read, so no passage was looked for in "
                       "it."),
        "long": Kind("Too long to look through", NOTE,
                     "Too long, so it was only compared as a whole. A WAV or FLAC of any length "
                     "is looked through if its header has the right length."),
    }

    def __init__(self, settings: Optional[Mapping[str, Any]] = None):
        super().__init__(settings)
        #: of the samples of the file that is being read. Those of a copy are the same when
        #: it was saved as FLAC, and the bytes of the file are not
        self._sum = hashlib.sha256()
        #: what is in a file -> the first that has it
        self._first: Dict[Tuple[Any, ...], Take] = {}
        #: the files to look through for passages
        self._left: List[Take] = []
        self._shown: Dict[str, str] = {}

    def begin(self, files, halt) -> None:
        super().begin(files, halt)
        self._shown = _told_apart(files)

    def measure(self, part: Part) -> None:
        if not part.first:
            self._sum = hashlib.sha256()
        self._sum.update(part.together()[0])

    def conclude(self, take: Take, measured: Sequence[Any]) -> Union[Outcome, object]:
        info, least = take.info, self.settings["least"]
        first = self._first.setdefault((info.sr, info.channels, self._sum.digest()), take)
        if first is not take:
            return Outcome((self.found("copy", self._shown[first.path], other=first.path),))
        if info.frames < PASSAGE[0]:
            return Outcome((self.found("short", info.frames, value=info.frames,
                                       threshold=PASSAGE[0]),))
        samples = math.ceil(round(least * info.sr, 6))      # as kudio counts them
        if info.frames < samples:
            return Outcome()            # no passage has room in it
        if not PASSAGE[0] <= samples <= PASSAGE[1]:
            return Outcome((self.found("rate", f"{info.sr:g}", f"{least:g}"),))
        if info.frames > MOST_DECODED and not _in_pieces(take):
            return Outcome((self.found("long"),))
        self._left.append(take)
        return LATER

    def finish(self, tick) -> Mapping[Optional[int], Outcome]:
        out, left, least = {}, [], self.settings["least"]
        for take in self._left:
            self.halt()
            # one that cannot be read would end it for all of them
            with contextlib.suppress(OSError):
                if as_checked(take):
                    left.append(take)
                    continue
            out[take.index] = Outcome((self.found("unread"),))
        found: Dict[int, List[Finding]] = defaultdict(list)
        for r in kudio.find_repeats([take.path for take in left], min_seconds=least,
                                    progress=lambda n, of, path: tick(n, of, path.name)):
            first, second = left[r.first], left[r.second]
            where = {"start": r.second_start, "end": r.second_start + r.duration,
                     "value": r.duration, "unit": "s", "threshold": least,
                     "other": first.path, "other_start": r.first_start}
            long, here, there = f"{r.duration:.2f}", stamp(r.second_start), stamp(r.first_start)
            found[second.index].append(
                self.found("within", long, here, there, **where) if first is second else
                self.found("shared", long, here, self._shown[first.path], there, **where))
        return {**out, **{i: Outcome(tuple(f)) for i, f in found.items()}}


def _in_pieces(take: Take) -> bool:
    """Whether `find_repeats` reads the file a piece at a time. It does not where the header
    has no length, or another than there was to read, as after a power cut."""
    try:
        return ((take.info.subtype or "").startswith(IN_PIECES)
                and sf.info(take.path).frames == take.info.frames)
    except sf.LibsndfileError:
        return False


#: a line of a list that sha256sum or KudioStudio wrote: the digest, a space, a
#: space or a star, and the name. Edited by hand it can have a tab there
_SUM = re.compile(r"\\?(?P<sum>[0-9a-fA-F]{64})(?: [ *]|[ \t])(?P<name>.+)")
#: and one that openssl or shasum --tag wrote
_TAGGED = re.compile(r"SHA(?:2-)?256 ?\((?P<name>.+)\) ?= ?(?P<sum>[0-9a-fA-F]{64})")


def _last(path: str) -> str:
    """The name at the end of *path*, as it is written there."""
    return Path(path.replace("\\", "/")).name


def _steps(path: str) -> Tuple[str, ...]:
    """The folders of *path* and its name, to compare: a list made on Linux has
    slashes, and Windows does not tell A from a."""
    path = os.path.normcase(os.path.normpath(path.replace("\\", "/"))).replace("\\", "/")
    return tuple(s for s in path.split("/") if s not in ("", "."))


def read_sums(path: str, halt: Callable[[], None] = lambda: None
              ) -> Tuple[List[Tuple[str, str]], int]:
    """``(digest, name)`` for every line of the list at *path* that is one, and how
    many more have a digest. In UTF-16 too, which is what ``>`` writes in Windows
    PowerShell, and in the encoding of the system, which is what Set-Content does.
    *halt* is called for each line and can raise to stop: any file can be chosen, and
    300 MB of text took four seconds.

    :raises UnicodeDecodeError: when it is no text in any of these."""
    with open(path, "rb") as f:
        wide = f.read(2) in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)
    try:
        return _read_sums(path, "utf-16" if wide else "utf-8-sig", halt)
    except UnicodeDecodeError:
        if wide or os.name != "nt":
            raise
        return _read_sums(path, "mbcs", halt)


def _read_sums(path: str, encoding: str, halt: Callable[[], None]
               ) -> Tuple[List[Tuple[str, str]], int]:
    sums, others = [], 0
    with open(path, encoding=encoding) as f:
        # by the line, and none without an end: a recording can be chosen by mistake
        for line in iter(lambda: f.readline(1 << 16), ""):
            halt()
            line = line.rstrip("\n")
            m = _SUM.fullmatch(line) or _TAGGED.fullmatch(line)
            if m and _steps(m["name"]):
                sums.append((m["sum"].lower(), m["name"]))
            elif re.search(r"\b[0-9a-fA-F]{64}\b", line):
                others += 1
    return sums, others


def _told_apart(paths: Iterable[str]) -> Dict[str, str]:
    """Each of *paths* by its name, with as many of the folders above it as it takes to
    tell it from the others of that name. All of them would give away whose they are."""
    steps = {path: [s for s in re.split(r"[\\/]", path) if s not in ("", ".")] for path in paths}
    ends = Counter(tuple(s[-k:]) for s in steps.values() for k in range(1, len(s) + 1))
    return {path: "/".join(next((s[-k:] for k in range(1, len(s)) if ends[tuple(s[-k:])] == 1), s))
            for path, s in steps.items()}


def write_sums(path: str, takes: Sequence[Take],
               tick: Callable[[int, int, str], None] = lambda *at: None,
               halt: Callable[[], None] = lambda: None, *, base: str = "",
               known: Optional[Mapping[str, str]] = None) -> Dict[str, str]:
    """Save the SHA256 sums of *takes* at *path*, as sha256sum has them, and give what
    was left out: the path, and why. The files are read now, and one that has another
    size or time than when it was checked is not what was checked: "changed". The others
    are "unread" now, or were "unseen" when it was their turn to be checked. With none to
    save, the file at *path* stays as it is. *tick* and *halt* are as for a `Check`;
    stopped, nothing is saved. *known* has the sums that the check itself took, by the
    path: those files are not read again.

    The names start from the folder of the list where all of the files are under it, and
    otherwise from *base*, or the one they have in common; those on two drives are whole
    paths."""
    sums, left = [], {}
    for n, take in enumerate(takes):
        tick(n, len(takes), Path(take.path).name)
        if take.modified is None:
            left[take.path] = "unseen"
            continue
        try:
            digest = (known or {}).get(take.path) or file_digest(take.path, halt)
            if as_checked(take):
                sums.append((digest, os.path.abspath(take.path)))
                continue
            left[take.path] = "changed"
        except OSError:
            left[take.path] = "unread"
    if sums:
        names = names_from(sums_from(path, [p for _, p in sums], base), [p for _, p in sums])
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.writelines(f"{digest}  {name}\n" for (digest, _), name in zip(sums, names))
    return left


def as_checked(take: Take) -> bool:
    """Whether the file has the size and the time that it had when it was checked."""
    stat = os.stat(take.path)
    return (stat.st_size, stat.st_mtime) == (take.size, take.modified)


def sums_from(path: str, paths: Sequence[str], base: str = "") -> str:
    """The folder that the names in a list of *paths* at *path* start from. In the list's
    own, sha256sum finds the files without being told where they are."""
    folder = os.path.dirname(os.path.abspath(path))
    if one_folder([folder, *paths]) == folder:
        return folder
    return base or one_folder([os.path.dirname(p) for p in paths])


def one_folder(folders: Iterable[str]) -> str:
    """The deepest folder that all of *folders* are in, or that is all of them; "" where
    there is none, as on two drives. A drive is one, since a stick often has the
    recordings right on it, and ``/`` is not: everything is in that."""
    try:
        folder = os.path.commonpath(list(dict.fromkeys(folders)))
    except ValueError:
        return ""
    return "" if folder == "/" else folder


def names_from(folder: str, paths: Iterable[str]) -> List[str]:
    """*paths* from *folder* on, with ``/`` on any system; whole ones without a folder."""
    return [Path(os.path.relpath(p, folder) if folder else p).as_posix() for p in paths]


def once(paths: Iterable[str]) -> List[str]:
    """*paths* as whole paths, each file one time however it is written: two spellings of
    one file would make it a copy of itself."""
    kept: Dict[str, List[str]] = defaultdict(list)
    for path in map(os.path.abspath, paths):
        alike = kept[path.casefold()]
        if not any(path == p or _same_file(path, p) for p in alike):
            alike.append(path)
    return [p for alike in kept.values() for p in alike]


def _same_file(one: str, other: str) -> bool:
    try:
        return os.path.samefile(one, other)
    except OSError:
        return False


class Changed(Check):
    code = "changed"
    title = "Changed since the list"
    about = "Every file against a list of SHA256 sums made earlier, by KudioStudio or sha256sum."
    group = LISTED
    needs = ("sums",)
    params = (Param("sums", "SHA256 list", "file", title="The SHA256 list",
                    types=("SHA256 lists (*.sha256;*.txt)", "All files (*.*)"),
                    placeholder="no list chosen"),)
    kinds = {
        "changed": Kind("Changed", UNUSABLE, "Not what it was: its SHA256 is not the list's."),
        "unlisted": Kind("Not in the list", LOOK, "Is not in the list."),
        "alike": Kind("Several of that name", UNSURE,
                      "{} files here are called {}, and the list does not tell which is which, so "
                      "this one may have changed."),
        "perhaps": Kind("May have changed", UNSURE,
                        "The list has this name with another SHA256: the file may have changed, "
                        "or be another one of that name."),
        "elsewhere": Kind("Under another name in the list", NOTE,
                          "The same as {} in the list, under another name or in another folder."),
        "gone": Kind("In the list and not here", LOOK, "{} is in the list and not here."),
        "not-chosen": Kind("In the list and not chosen", NOTE,
                           "In the list and here, but not chosen: {}."),
        "unclear": Kind("Lines not understood", UNSURE,
                        "Lines with a SHA256 that are not understood: {}."),
    }

    def __init__(self, settings: Optional[Mapping[str, Any]] = None):
        super().__init__(settings)
        self._sums: List[Tuple[str, str]] = []
        #: how many lines have a digest and are not understood
        self._unclear = 0
        #: a name in the list, by its steps -> as it is written there, and the
        #: digests it has: more than one when the list was added to
        self._written: Dict[Tuple[str, ...], str] = {}
        self._digests: Dict[Tuple[str, ...], Set[str]] = defaultdict(set)
        #: a file, by its index -> its name in the list
        self._name: Dict[int, Tuple[str, ...]] = {}
        #: the files that are where the list says
        self._placed: Set[int] = set()
        #: how many files went by the end of a name
        self._alike: Counter = Counter()
        #: a digest -> the names in the list that have it
        self._named: Dict[str, List[Tuple[str, ...]]] = defaultdict(list)
        #: the names that files here go by, and those whose files are here as something else
        self._taken: Set[Tuple[str, ...]] = set()
        self._elsewhere: Set[Tuple[str, ...]] = set()
        #: the folder of the list, and those that the names in it start from
        self._folder = ""
        self._roots: Set[str] = set()
        #: a name -> the digests of its own that files here have
        self._met: Dict[Tuple[str, ...], Set[str]] = defaultdict(set)
        #: what only `finish` can say -> the digest of that file
        self._open: Dict[int, str] = {}

    def missing(self, files: int) -> str:
        lacking = super().missing(files)
        if lacking:
            return lacking
        try:
            self._sums, self._unclear = read_sums(self.settings["sums"], self.halt)
        except OSError:
            return "The SHA256 list could not be opened."
        except UnicodeDecodeError:
            return "The SHA256 list cannot be read as text."
        if self._sums:
            return ""
        return ("No line with a SHA256 in that list is understood." if self._unclear else
                "There is no SHA256 sum in that list.")

    def begin(self, files, halt) -> None:
        """Which file is which line. Where the list says is where it is looked
        for first. The list or the folder may have moved since, so what is left
        goes by the longest end of its path that is a name in the list."""
        super().begin(files, halt)
        self._folder = os.path.dirname(os.path.abspath(self.settings["sums"]))
        folder = _steps(self._folder)
        names = [_steps(name) for _, name in self._sums]
        whole = [bool(re.match(r"[\\/]|[A-Za-z]:", name)) for _, name in self._sums]
        if all(whole):
            # as if made in the folder that all of them are under
            folder = os.path.commonprefix([name[:-1] for name in names])
        # a whole path into that folder is the same name as one without it
        names = [name[len(folder):] if full and name[:-1][:len(folder)] == folder else name
                 for name, full in zip(names, whole)]
        for (digest, written), name in zip(self._sums, names):
            self._written.setdefault(name, written)
            self._digests[name].add(digest)
            self._named[digest].append(name)
        there = {_steps(self._at(written)): name for name, written in self._written.items()}
        here = [_steps(os.path.abspath(path)) for path in files]
        self._name = {i: there[path] for i, path in enumerate(here) if path in there}
        self._placed = set(self._name)
        taken = set(self._name.values())
        for i, path in enumerate(here):
            ends = (path[k:] for k in range(len(path)))
            name = next((e for e in ends if e in self._written and e not in taken), None)
            if i not in self._placed and name:
                self._name[i] = name
                self._alike[name] += 1
        self._taken = set(self._name.values())

    def _at(self, written: str) -> str:
        """Where the list says that a file is: from its own folder on, or a whole path."""
        return os.path.join(self._folder, written.replace("\\", "/"))

    def conclude(self, take: Take, measured: Sequence[Any]) -> Outcome:
        digest, name = file_digest(take.path, self.halt), self._name.get(take.index)
        if name is not None and digest in self._digests[name]:
            self._met[name].add(digest)
            above = Path(os.path.abspath(take.path)).parents
            if len(name) <= len(above):     # a name with its drive is found as it is written
                self._roots.add(str(above[len(name) - 1]))
            return Outcome(values={"sha256": digest})
        if take.index in self._placed:
            return Outcome((self.found("changed"),), {"sha256": digest})
        if name is None or self._placed:
            # the list is where it was made, so this is another file of that name
            return self._unlisted(digest)
        self._open[take.index] = digest
        return LATER

    def _unlisted(self, digest: str) -> Outcome:
        """Of a file whose name is not in the list, and its samples may be."""
        found, names = self.found("unlisted"), self._named.get(digest)
        if names:
            # one name for each file, or a copy that is gone would not be missed
            name = next((n for n in names if n not in self._taken | self._elsewhere), names[0])
            self._elsewhere.add(name)
            written = self._written[name]
            found = self.found("elsewhere", _last(written), other=written)
        return Outcome((found,), {"sha256": digest})

    def finish(self, tick) -> Mapping[Optional[int], Outcome]:
        out: Dict[Optional[int], Outcome] = {}
        for i, digest in self._open.items():
            name = self._name[i]
            if self._met[name] == self._digests[name]:
                out[i] = self._unlisted(digest)
                continue
            if self._alike[name] > 1:
                found = self.found("alike", self._alike[name], _last(self._written[name]))
            else:
                # another file that has its sum shows the list is about these
                found = self.found("changed" if any(self._met.values()) else "perhaps")
            out[i] = Outcome((found,), {"sha256": digest})
        here = {name for i, name in self._name.items()
                if i in self._placed or not self._placed or self._met[name]}
        chosen = {_steps(os.path.abspath(path)) for path in self.files}

        def there(name: Tuple[str, ...], written: str) -> bool:
            """Whether the file is where the list says, or where the others are."""
            if os.path.exists(self._at(written)):
                return True
            paths = (os.path.join(root, *name) for root in self._roots)
            return any(os.path.exists(p) and _steps(p) not in chosen for p in paths)
        found, left, shown = [], 0, _told_apart(self._written.values())
        for n, (name, written) in enumerate(self._written.items()):
            tick(n, len(self._written), _last(written))
            if name in here or name in self._elsewhere:
                continue
            if there(name, written):
                left += 1               # sha256sum * has the notes too, and the list itself
            else:
                found.append(self.found("gone", shown[written], other=written))
        if left:
            found.append(self.found("not-chosen", left, value=left))
        if self._unclear:
            found.append(self.found("unclear", self._unclear, value=self._unclear))
        out[None] = Outcome(tuple(found))
        return out


#: in the order the page lists them
CHECKS = (Level, Noise, Dropouts, Changes, Format, Tones, Speech, Join, Repeats, Unlike,
          Changed)


def in_order(paths: Iterable[str]) -> List[str]:
    """*paths* folder by folder, and by the numbers in the names: rec_10 comes
    after rec_9 and not after rec_1, and take (2) after take."""
    def key(text: str) -> List[Any]:
        return [int(s) if i % 2 else s for i, s in enumerate(re.split(r"(\d+)", text.lower()))]
    return sorted(paths, key=lambda p: ([key(step) for step in Path(p).parts[:-1]],
                                        key(Path(p).stem), Path(p).suffix.lower()))


__all__ = ["CHECKS", "Level", "Dropouts", "Format", "Tones", "Speech", "Join", "Repeats",
           "Unlike", "Changed", "as_checked", "in_order", "names_from", "once", "one_folder",
           "read_sums", "sums_from", "write_sums"]
