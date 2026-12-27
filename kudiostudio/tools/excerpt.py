# -*- coding: utf-8 -*-
"""A stretch of a recording to look at and to listen to: `read_excerpt`.

The results of the checks play the place a finding is about, and the file that is
open for editing has nothing to do with that. One channel, or all of them
averaged, and never more than a minute: the size then goes by the rate alone,
11.5 MB at 48 kHz and 46 MB at 192.

It reads through `kudio.file_blocks`, as the checks do, so what is heard are the
samples that were checked. An MP3 or an OGG is decoded from its beginning for
that, and a place late in a long one takes a moment.
"""
from __future__ import annotations

import contextlib
import io
from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple, Union

import numpy as np
import soundfile as sf

import kudio

#: the longest there is, in seconds; what is read either side of a finding; and
#: how long before it the playing begins
MOST, BESIDE, BEFORE = 60.0, 15.0, 1.0
#: for a channel: all of them averaged
MEAN = "mean"

#: why there is nothing to hear. The names of errors and the folders are for the log
WHY = {
    "gone": "The file is not there any more: moved or renamed, perhaps.",
    "locked": "It could not be read: no permission, or another program has it open.",
    "shorter": "The file is only {} s long now and does not get this far.",
    "memory": "There was not enough memory to read this stretch.",
    "other": "It could not be read.",
}


class Shorter(Exception):
    """The file ends before the place that was asked for."""

    def __init__(self, seconds: float):
        super().__init__(f"{seconds:.3f} s")
        self.seconds = seconds


@dataclass(frozen=True)
class Excerpt:
    """One channel of a stretch of a file. Times are seconds from the start of the file."""

    y: np.ndarray
    sr: int
    #: when its first sample is
    start: float
    #: where to begin playing
    play_from: float
    #: the number of the channel from 0, or MEAN
    channel: Union[int, str]
    #: how many the file has, and how long all of it is
    channels: int
    seconds: float

    @property
    def end(self) -> float:
        return self.start + len(self.y) / self.sr

    @property
    def peak(self) -> float:
        return float(np.abs(self.y).max(initial=0.0))

    def wav(self) -> bytes:
        """As a WAV in 32-bit float, for the page to play."""
        out = io.BytesIO()
        sf.write(out, self.y, self.sr, format="WAV", subtype="FLOAT")
        return out.getvalue()


def stretch(start: Optional[float], end: Optional[float]) -> Tuple[float, float, float]:
    """From where to where to read for something that goes from *start* to *end*, and
    where to begin playing. No *end* is a moment, and no *start* the file as a whole,
    which is heard from its beginning. Of something long the beginning is what fits."""
    if start is None:
        return 0.0, MOST, 0.0
    first = max(start - BESIDE, 0.0)
    return first, min(max(end or 0.0, start) + BESIDE, first + MOST), max(start - BEFORE, first)


def read_excerpt(path: str, channel: Union[int, str] = MEAN, start: Optional[float] = None,
                 end: Optional[float] = None,
                 halt: Callable[[], None] = lambda: None) -> Excerpt:
    """What `stretch` says for *start* and *end* of the file at *path*. A *channel* that
    it does not have is the average. Samples that are not numbers are 0 here: with them
    the spectrogram is blank and a player may make any noise. *halt* is called after each
    second that was read, and raises to stop.

    :raises OSError: when the file is gone, or is not to be read.
    :raises Shorter: when it does not get as far as *start*.
    :raises kudio.AudioIOError: when nothing can be read there."""
    with open(path, "rb"):
        pass                            # soundfile does not say which of the two it is
    info = kudio.audio_info(path, peak=False)
    if channel != MEAN and not 0 <= int(channel) < info.channels:
        channel = MEAN
    first, last, play_from = stretch(start, end)
    parts: List[np.ndarray] = []
    at, late = first, 0.001
    try:
        with contextlib.closing(kudio.file_blocks(path, seconds=1.0, start=first,
                                                  end=last)) as blocks:
            for block in blocks:
                halt()
                if not parts:
                    at = block.offset / block.sr
                y = np.nan_to_num(block.own, nan=0.0, posinf=0.0, neginf=0.0)
                if y.ndim > 1:
                    y = y.mean(axis=1) if channel == MEAN else y[:, int(channel)].copy()
                parts.append(y)
    except kudio.AudioIOError:
        # damaged further on: up to there it can be heard, but for the second it is in
        if not parts:
            raise
        late = 1.0
    y = np.concatenate(parts) if parts else np.empty(0, np.float32)
    there = at + len(y) / info.sr
    if start is not None and start > (there if parts else info.duration) + late:
        raise Shorter(there if parts else info.duration)
    if not len(y):
        raise kudio.AudioIOError("there are no samples in it")
    return Excerpt(y, info.sr, at, play_from, channel, info.channels, info.duration)


def why(error: BaseException) -> str:
    """What the page says when `read_excerpt` ended in *error*."""
    cause = error.__cause__ or error
    if isinstance(error, Shorter):
        return WHY["shorter"].format(f"{error.seconds:.1f}")
    for kind, name in ((FileNotFoundError, "gone"), (PermissionError, "locked"),
                       (MemoryError, "memory")):
        if isinstance(cause, kind):
            return WHY[name]
    return WHY["other"]


__all__ = ["MOST", "BESIDE", "BEFORE", "MEAN", "WHY", "Shorter", "Excerpt", "stretch",
           "read_excerpt", "why"]
