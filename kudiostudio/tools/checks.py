# -*- coding: utf-8 -*-
"""What a check on a folder of recordings says about itself, and the loop that
runs the checks.

A check gives its name, its settings, what it needs and what it can find. The
page draws its line from that and the loop hands it the samples, so a new
check is one class and touches neither.

Every file is read once, from end to end, for all the checks that were ticked, and
also when none of them needs the samples: whether a file has any sound, or breaks off
in the middle, shows nowhere else. A short one is a single `Part`. A long one comes as
parts of equal length, one after the other, because an hour at 48 kHz measured whole
takes about 11 GB. So a check has two steps: `Check.measure` looks at one part, and
`Check.conclude` puts the parts of a file together. With one part there is nothing to put
together, and the figures are those of the whole file.

For the panels that ship here. Plugins should not build on it yet: it has to
hold through a release first.
"""
from __future__ import annotations

import contextlib
import logging
import math
import os
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import (Any, BinaryIO, Callable, Collection, Dict, Iterator, List, Mapping, Optional,
                    Sequence, Set, Tuple, Union)

import numpy as np
import soundfile as sf

import kudio
from kudiostudio.tools.params import Param, coerce_all

log = logging.getLogger(__name__)

#: the verdicts, and how the page names them. NOTE is worth knowing and nothing
#: to act on, as a hum is under a machine: a file with only notes passes
PASS, NOTE, UNSURE, LOOK, UNUSABLE = "pass", "note", "unsure", "look", "unusable"
#: and a check that was not ticked, or a file that none was run on, has not passed
NOT_CHECKED = "not checked"
VERDICTS = {PASS: "Passed", NOTE: "Note", UNSURE: "Cannot tell",
            LOOK: "Worth a look", UNUSABLE: "Not usable", NOT_CHECKED: "Not checked"}
#: from what says the least against a file to what says the most
ORDER = (PASS, NOTE, UNSURE, LOOK, UNUSABLE)

#: where the page lists a check: on its own, against the files around it, or
#: against a list the user has
EACH, BETWEEN, LISTED = "Each recording", "Between files", "Against a list"

#: what a check can need. One that needs the samples has the header with them,
#: and one that needs neither also gets the files that will not open. LENGTH
#: beside HEADER is for one that goes by how long a file is, which is counted in the
#: samples: the header of an MP3 that was cut in half gives all of it. A need other
#: than these is the name of a setting of the check that holds a file
HEADER, LENGTH, SAMPLES, TWO_FILES = "header", "length", "samples", "two files"
#: what the page says while a need is missing
NEEDS = {TWO_FILES: "Needs at least two files.",
         "sums": "Choose the SHA256 list first."}

#: a file is one part up to this many frames, 167 s at 48 kHz: 571 MB at the
#: peak of an audio report
WHOLE_FRAMES = 8_000_000
#: a longer one comes in parts of up to this many seconds
PART_SECONDS = 60.0
#: the most samples in a part over all its channels, 128 MB of float32. 64
#: channels at 48 kHz come in parts of 10 s because of it
PART_SAMPLES = 32_000_000
#: the most findings of one kind that are kept for a file, in all its channels
MOST_FINDINGS = 100
#: a file this many seconds shorter than its header says is cut short. Under it
#: is what a compressed file's header can be off by: ffmpeg gives the length to
#: a tenth of a second, and an encoder pads the end
CUT_SHORT = 0.25
#: the lengths that say nothing: a program that streams its output writes the
#: header first and cannot go back to it. sox leaves 0x7FFFF000 there and ffmpeg
#: 0xFFFFFFFF, or 2 ** 63 - 1 in a W64; some take the size of the header off, or
#: add it
STREAMED = ((0x7FFFE000, 0x80001000), (0xFFFFE000, 0xFFFFFFFF), (2 ** 62, 2 ** 64 - 1))
#: the chunks looked through for the samples; a WAV has a dozen
MOST_CHUNKS = 4096
#: the sample rates that are worked with, in Hz. Lower, and the 20 ms that make a
#: dropout are hardly the 16 samples `find_gaps` takes; higher, and a frame of
#: 30 ms is longer than many a recording. A sensor can be stored at 500 Hz, so
#: neither says that the header is wrong
RATES = 1_000, 2_000_000
#: how many frames are read at a time to count them, or to find where a file is
#: damaged: half a second at 8 kHz
COUNTED = 4096
#: what a file holds whose name ends like this, as soundfile calls it
CONTENTS = {".wav": ("WAV", "WAVEX", "RF64"), ".flac": ("FLAC",), ".mp3": ("MP3",),
            ".ogg": ("OGG",), ".aiff": ("AIFF",), ".aif": ("AIFF",)}
#: the names of the formats that soundfile reads: one of these that will not open
#: is damaged, and no other program is missing
READ_HERE = {f".{name.lower()}" for name in sf.available_formats()} | {
    ".aif", ".aifc", ".snd", ".oga", ".opus"}
#: libsndfile's numbers for what is not about the recording: the system did not let
#: it read, and an encoding it does not support
SYSTEM, UNSUPPORTED = 2, 4
#: the average of the channels has lost the sound when it is this many dB under
#: the loudest of them: two turned against each other, or one of many that
#: alone has any. 64 with nothing in common come to 18
LOST = 20.0
#: what `Check.conclude` gives when only `Check.finish` can say
LATER = object()


def stamp(seconds: float) -> str:
    """A time as the buttons of the page have it: 0:12, 1:03.2, and 1:02:05 from an
    hour on. ``stamp`` in ``format.js`` goes by the same rule."""
    whole, tenth = divmod(math.floor(10 * max(seconds, 0.0) + 0.5), 10)
    minutes, rest = divmod(whole, 60)
    text = f"{minutes // 60}:{minutes % 60:02d}" if minutes >= 60 else f"{minutes}"
    return f"{text}:{rest:02d}" + (f".{tenth}" if tenth else "")


class Stopped(Exception):
    """The user pressed Stop. The loop catches it; a check lets it through."""


@dataclass(frozen=True)
class Kind:
    """One thing a check can find, or one reason it cannot tell."""

    #: its name in the list where the user sets which finds make a file unusable
    label: str
    #: what it makes of the file until the user says otherwise; UNSURE for a reason
    verdict: str
    #: one sentence about what was measured and not about why, with {} for the
    #: figures. It is translated as a template, so the figures are not in it
    says: str


@dataclass(frozen=True)
class Finding:
    """Something in one file. Times are seconds from the start of the file."""

    check: str
    kind: str
    verdict: str
    text: str
    #: from 0; None for the file as a whole
    channel: Optional[int] = None
    start: Optional[float] = None
    end: Optional[float] = None
    value: Optional[float] = None
    unit: str = ""
    #: what *value* was held against in this run
    threshold: Optional[float] = None
    #: the other file it is about, and where in that one
    other: str = ""
    other_start: Optional[float] = None
    #: the error behind it, in English and in its own words, without the folders
    detail: str = ""

    @property
    def name(self) -> str:
        """What a saved set of checks and the user's own verdicts know it by."""
        return f"{self.check}.{self.kind}"

    def counts(self, chosen: Optional[Mapping[str, str]] = None) -> str:
        """The verdict it brings to its file. *chosen* is what the user made of some of
        them, by `name`; a reason for having no answer stays one."""
        return self.verdict if self.verdict == UNSURE else (chosen or {}).get(
            self.name, self.verdict)


@dataclass(frozen=True)
class Outcome:
    """What one check makes of one file. No findings is a pass."""

    findings: Tuple[Finding, ...] = ()
    #: figures for the table and the CSV, under the names of `SurveyRow`'s
    #: fields. A field that no check gave stays blank there: a 0 would read as
    #: measured
    values: Mapping[str, Any] = field(default_factory=dict)
    #: how many findings of each kind there were; the loop counts them, and
    #: keeps the first MOST_FINDINGS of a kind by time
    totals: Mapping[str, int] = field(default_factory=dict)
    #: False when there was nothing to hold the file against: that is no pass
    done: bool = True


@dataclass(frozen=True)
class Take:
    """One file of the run. *index* is its place in the list, so a check that
    compares neighbours can tell when the file before this one did not open."""

    index: int
    path: str
    #: the header, None for a file that will not open; once the samples are
    #: read, with the length they had
    info: Optional[kudio.AudioInfo] = None
    #: when the file was last written to, in seconds since 1970, and how many bytes it
    #: has; both from before it was read
    modified: Optional[float] = None
    size: Optional[int] = None


class Part:
    """A stretch of a file, or all of it, with some of what lies either side.

    Each method gives the part alone, or with *margin* seconds more on both
    sides where the file has them, and the time in the file of the first sample
    given. A check that looks for something with a length asks for the margin,
    or it misses what lies across two parts; `Check.margin` says how much.

    The checks share the samples, so they cannot be written to.
    """

    def __init__(self, y: np.ndarray, sr: int, first: int, last: int, offset: int,
                 frames: int, halt: Callable[[], None], subtype: Optional[str] = None):
        #: (frames, channels), from frame *offset* of a file of *frames*
        self._y = y[:, None] if y.ndim == 1 else y
        self._y.flags.writeable = False
        self._offset, self._frames = offset, frames
        self._halt = halt
        self._mean: Optional[np.ndarray] = None
        self._loudest: Optional[Tuple[int, float]] = None
        self.sr = sr
        #: how the samples are stored, as in `kudio.AudioInfo`
        self.subtype = subtype
        #: the frames of the file that are this part's own: a count takes these
        #: alone, or a click in the margin is counted twice. *first* is 0 in the
        #: first part of a file, and nowhere else
        self.first, self.last = first, last

    @property
    def seconds(self) -> float:
        return (self.last - self.first) / self.sr

    @property
    def whole(self) -> bool:
        """Whether it is all of the file."""
        return not self.first and self.last == self._frames

    def reach(self, margin: float) -> float:
        """How much of *margin* there is: with a thousand channels it is cut to the
        length of a part. A check that looks for something longer has to look for
        a piece of that length, and put the pieces together."""
        return _beside(margin, self.sr, self._y.shape[1]) / self.sr

    def _cut(self, margin: float) -> Tuple[slice, float]:
        extra = _beside(margin, self.sr, self._y.shape[1])
        start, stop = max(self.first - extra, 0), min(self.last + extra, self._frames)
        if start < self._offset or stop > self._offset + len(self._y):
            # given less than it asked for, a check would come out one way on its
            # own and another beside one with a wider margin
            raise ValueError(f"asked for {margin} s past the part, more than was read")
        return slice(start - self._offset, stop - self._offset), start / self.sr

    def mean(self, margin: float = 0.0) -> Tuple[np.ndarray, float]:
        """The channels averaged, as `kudio.file_load` averages them."""
        if self._mean is None:
            self._mean = self._y[:, 0] if self._y.shape[1] == 1 else self._y.mean(axis=1)
            self._mean.flags.writeable = False
        cut, start = self._cut(margin)
        return self._mean[cut], start

    def channels(self, margin: float = 0.0) -> Iterator[Tuple[int, np.ndarray, float]]:
        """Each channel on its own: its number from 0, its samples and the time
        of the first. Stop takes hold between two of them: a full look at 64
        channels runs for more than a minute."""
        cut, start = self._cut(margin)
        for i in range(self._y.shape[1]):
            self._halt()
            yield i, self._y[cut, i], start

    def loudest(self) -> int:
        """The channel that moves the most in this part."""
        if self._loudest is None:
            own = slice(self.first - self._offset, self.last - self._offset)
            moves = [float(y[own].std(dtype=np.float64)) for y in self._y.T]
            self._loudest = max(range(len(moves)), key=moves.__getitem__), max(moves)
        return self._loudest[0]

    def heard(self) -> Tuple[Optional[int], np.ndarray]:
        """What there is to listen to: None and the average, or the number and
        the samples of the loudest channel where the average has lost it."""
        y, _ = self.mean()
        if self._y.shape[1] > 1:
            i = self.loudest()
            if y.std(dtype=np.float64) < 10 ** (-LOST / 20) * self._loudest[1]:
                return i, self._y[self._cut(0.0)[0], i]
        return None, y

    def together(self, margin: float = 0.0) -> Tuple[np.ndarray, float]:
        """All the channels, (frames, channels)."""
        cut, start = self._cut(margin)
        return self._y[cut], start

    def damaged(self) -> Tuple[int, bool, Optional[float], Set[int]]:
        """How many samples of its own are NaN or inf, whether any is in the margin
        too, which belongs to the part next to this, the time of the first of its own,
        and the channels that have one."""
        bad = ~np.isfinite(self._y)
        own = bad[self.first - self._offset:self.last - self._offset]
        count, first = int(np.count_nonzero(own)), None
        if count:
            first = (self.first + int(own.any(axis=1).argmax())) / self.sr
        return count, bool(bad.any()), first, set(np.flatnonzero(own.any(axis=0)).tolist())


class _OddRate(Exception):
    """The sample rate in the header is none of RATES."""


def _count(path: str, sr: int, halt: Callable[[], None]
           ) -> Tuple[int, Optional[kudio.AudioIOError]]:
    """How many frames there are to read, and the error that ended it before the
    file did."""
    count = 0
    try:
        with contextlib.closing(kudio.file_blocks(path, seconds=COUNTED / sr)) as blocks:
            for block in blocks:
                halt()
                count += len(block.samples)
    except kudio.AudioIOError as e:
        return count, e
    return count, None


def read_parts(take: Take, margin: float = 0.0,
               halt: Callable[[], None] = lambda: None) -> Iterator[Part]:
    """The samples of *take*, in one `Part` or several, each with *margin*
    seconds of its neighbours. *halt* is called where the reading can stop, and
    raises `Stopped` when it should. A header that has more than there is only
    makes the parts shorter. They are equally long, or the last could be a few
    samples and have no noise floor or bit depth to speak of; `file_blocks` sees
    to that by itself only where the header has a length."""
    info, last = take.info, 0
    longest = min(WHOLE_FRAMES, PART_SAMPLES // info.channels)
    if info.frames > longest:
        longest = min(longest, int(PART_SECONDS * info.sr))
        longest = math.ceil(info.frames / math.ceil(info.frames / longest))
    extra = _beside(margin, info.sr, info.channels)
    with contextlib.closing(kudio.file_blocks(take.path, seconds=longest / info.sr,
                                              margin=extra / info.sr)) as blocks:
        for block in blocks:
            there = block.offset + len(block.samples)
            last = there - block.after
            yield Part(block.samples, info.sr, block.offset + block.before, last, block.offset,
                       there if block.after < extra else info.frames, halt, info.subtype)
            halt()
    if not last:
        yield Part(np.empty((0, info.channels), np.float32), info.sr, 0, 0, 0, 0, halt,
                   info.subtype)


def _beside(margin: float, sr: int, channels: int) -> int:
    """*margin* seconds in frames, and no more than a part has, or many channels
    would make it many times one."""
    return min(math.ceil(margin * sr), PART_SAMPLES // channels)


class Check:
    """One line of the list of checks: subclass it, name it and say what it
    finds. An instance lives for one run and sees the files in their order, so
    it can hold on to what it needs of the file before."""

    #: what a saved set of checks knows it by: never translated, never changed
    code = ""
    #: raised when the same file can come out differently, so that two reports
    #: say when they were not made alike
    version = 1
    title = ""
    #: one or two sentences for the page: what it looks at, and what it misses
    about = ""
    group = EACH
    #: ticked when the page opens
    on = False
    #: marked as slower on the page
    slow = False
    needs: Tuple[str, ...] = (SAMPLES,)
    params: Tuple[Param, ...] = ()
    kinds: Mapping[str, Kind] = {}
    #: the columns of the table it fills; the page shows those of ticked checks
    columns: Tuple[str, ...] = ()
    #: whether it has had its run: what it holds on to is of that one
    ran = False
    #: the files as the checks have left them, for a `finish` that goes by the figures of
    #: the others
    checked: Sequence["Checked"] = ()

    def __init__(self, settings: Optional[Mapping[str, Any]] = None):
        # one that was dropped without a word would pass what it was to stop
        unknown = sorted(set(settings or {}) - {p.name for p in self.params})
        if unknown:
            raise ValueError(f"{self.title} has no setting called {', '.join(unknown)}")
        self.settings = coerce_all(self.params, settings or {})
        self.files: Sequence[str] = ()
        self.halt: Callable[[], None] = lambda: None

    @classmethod
    def describe(cls) -> Dict[str, Any]:
        """All of the above for the page, in English; the page translates it."""
        return {"code": cls.code, "version": cls.version, "title": cls.title,
                "about": cls.about, "group": cls.group, "on": cls.on, "slow": cls.slow,
                "needs": {n: NEEDS[n] for n in cls.needs if n in NEEDS},
                "params": [p.as_dict() for p in cls.params],
                "kinds": {k: {"label": v.label, "verdict": v.verdict}
                          for k, v in cls.kinds.items()},
                "columns": list(cls.columns)}

    def saved(self) -> Dict[str, Any]:
        """What a saved set of checks has of this one; ``type(self)(settings)`` makes it
        again. A file is left out: its path has the user's own name in it more often than
        not, and without one the check asks for it."""
        files = {p.name for p in self.params if p.kind == "file"}
        return {"code": self.code, "version": self.version,
                "settings": {k: v for k, v in self.settings.items() if k not in files}}

    def missing(self, files: int) -> str:
        """What is still to be chosen before this can run on *files* files;
        empty when nothing is."""
        for need in self.needs:
            if need in NEEDS and not (files >= 2 if need == TWO_FILES else self.settings[need]):
                return NEEDS[need]
        return ""

    def found(self, kind: str, *figures, **where) -> Finding:
        """A `Finding` of *kind*, with *figures* in its sentence. *where* is the
        rest of the finding: channel, start, end, value, unit, threshold."""
        k = self.kinds[kind]
        for at in where.keys() & {"start", "end"}:
            # to a microsecond, a fifth of a sample at 192 kHz: counted from the
            # start of its part, the same place differs in the last bit
            where[at] = round(float(where[at]), 6)
        return Finding(self.code, kind, k.verdict, k.says.format(*figures), **where)

    # ------------------------------------------------------- one run, in order

    def begin(self, files: Sequence[str], halt: Callable[[], None]) -> Optional[Outcome]:
        """Before the first file. *files* is all of them, the ones that will not
        open too. Call *halt* now and then in anything that takes long: it
        raises `Stopped` once the user has pressed Stop. Gives what their names
        alone say of all of them together, if anything: that holds after a stop."""
        self.files, self.halt = files, halt

    def margin(self) -> float:
        """How many seconds past a part `measure` looks, with these settings."""
        return 0.0

    def measure(self, part: Part) -> Any:
        """One part of a file. What it gives is kept until the last part has
        been read, so give figures and not samples. A check that does keep
        something of a file to itself drops it where ``part.first`` is 0: a file
        with damaged samples never gets to `conclude`."""
        raise NotImplementedError

    def conclude(self, take: Take, measured: Sequence[Any]) -> Union[Outcome, object]:
        """The file, from what `measure` gave for each of its parts; an empty
        list for a check that does not need the samples. LATER when only
        `finish` can say."""
        raise NotImplementedError

    def finish(self, tick: Callable[[int, int, str], None]
               ) -> Mapping[Optional[int], Outcome]:
        """After the last file: the outcomes left for LATER, by the index of the
        file, where one that is left out is a pass; and under None what belongs
        to none of the files. Call *tick* with how many are done, of how many,
        and a name; Stop comes through it."""
        return {}


#: what is found in a file whatever is ticked
FILE_KINDS = {
    # locked, moved, on a drive that came loose, or in need of a program that is
    # not here: none of it is about the recording
    "out-of-reach": Kind("Not read this time", UNSURE,
                         "Could not be read on this computer just now: {}."),
    "unreadable": Kind("Will not open", UNUSABLE, "Would not open: {}."),
    "breaks-off": Kind("Damaged part-way", UNUSABLE,
                       "Reads as far as {}, and is damaged there."),
    "memory": Kind("Too large to read", UNSURE, "There was not enough memory to read it."),
    # not LOOK, which can be waved through: nothing was measured
    "odd-rate": Kind("Sample rate out of range", UNSURE,
                     "Its sample rate is {} Hz. Only files from 1,000 to 2,000,000 Hz can be "
                     "checked here, so the sound was not checked."),
    "empty": Kind("Nothing in it", UNUSABLE, "There are no samples in the file."),
    "short": Kind("Shorter than it says", LOOK,
                  "Ends at {}, although it is marked as {} long."),
    "beyond": Kind("Longer than it says", LOOK,
                   "It is marked as {} long. About {} more follows, and was not looked at."),
    "no-length": Kind("Does not say how long it is", LOOK,
                      "It does not say how long it is, as after a power cut. {} was read here; "
                      "another program may find nothing in it."),
    "misnamed": Kind("Not what its name says", LOOK, "Its name ends in {}, and it holds {}."),
    "salvaged": Kind("Only ffmpeg could read it", LOOK,
                     "It is no regular {} file. Only what ffmpeg could read of it was checked."),
    "silent": Kind("Silent throughout", UNUSABLE, "No sound at all: every sample is zero."),
    "stuck": Kind("Stuck throughout", UNUSABLE,
                  "Nothing was recorded: the value never changes."),
    "not-finite": Kind("Damaged samples", UNUSABLE,
                       "Samples that are not numbers (NaN or infinite): {}."),
}
#: why a check has no answer, for any of them
NO_ANSWER = {
    "failed": "This check ended in an error.",
    "memory": "There was not enough memory for this check.",
    "damaged": "Not run, because some samples are not numbers.",
    "skipped": "Not run, because no sound could be read from the file.",
}
#: the same after a stop. What the others came to by then goes first, as the end of a long line
#: is not on show: one of them has no answer, there is something from them in the list, or nothing
SO_FAR = "Stopped", "Something found, but stopped", "Nothing found, but stopped"
#: for one check, for two and for three: no more than those wait for the last file
CUT_OFF = (" before this was done: {}.", " before these were done: {} and {}.",
           " before these were done: {}, {} and {}.")


def _file(kind: str, *figures, **where) -> Finding:
    k = FILE_KINDS[kind]
    return Finding("file", kind, k.verdict, k.says.format(*figures), **where)


def _no_answer(check: Check, kind: str, text: str, detail: str = "") -> Outcome:
    return Outcome((Finding(check.code, kind, UNSURE, text, detail=detail),))


#: the reasons that help whoever reads them. libsndfile has a hundred others, about
#: chunks and markers, and those are for the log
HELPFUL = re.compile(
    r"it is not a valid \S+ file: (Format not recognised\.|soundfile found no MP3 frame in it)"
    r"|soundfile does not (recognise the format|support the encoding)(, and it could not be"
    r" decoded|\. Such a file is decoded with (audioread and )?ffmpeg, and audioread ).*"
    r"|no samples came out of it|no such file|No such file or directory|Permission denied")
#: and what is said for them: of a file that may be a good one, and of one that is not
NOT_CLEAR, DAMAGED = "the reason is not clear", "it is damaged, or stored in a way not read here"
#: the folders before a name, also where the backslashes are doubled
FOLDERS = re.compile(r"(?<![\w.])(?:[A-Za-z]:)?[\\/]+(?:[^\\/:*?\"<>|\r\n]+[\\/]+)+")


def _words(error: BaseException) -> str:
    """What *error* says, without the folders of the files in it: they have the user's
    own name in them more often than not."""
    cause = error.__cause__ or error
    text = getattr(cause, "error_string", "") or getattr(cause, "strerror", "") or str(cause)
    return FOLDERS.sub("", text)


def _reason(error: BaseException, otherwise: str) -> str:
    """What the page says of *error*, in a sentence that has its own full stop; *otherwise*
    where its words would not help."""
    text = re.sub(r"Error opening (['\"]).*?\1: ", "", _words(error))
    if not HELPFUL.fullmatch(text):
        return otherwise
    # one colon is enough for a sentence, and "Would not open: " has it
    return re.sub(r" file: (\w)(.*)$", lambda m: f" file ({m[1].lower()}{m[2]})",
                  text.rstrip("."))


def _detail(error: BaseException) -> str:
    """*error* for whoever is to find out what went wrong."""
    return f"{type(error.__cause__ or error).__name__}: {_words(error)}".rstrip(": ")


@dataclass
class Checked:
    """One file, and what the checks made of it."""

    take: Take
    #: what is wrong with the file itself
    problems: List[Finding] = field(default_factory=list)
    #: by the code of the check; one that is not here was not run
    outcomes: Dict[str, Outcome] = field(default_factory=dict)

    def waits_for(self, check: Check) -> bool:
        """Whether *check* has left this file for its `Check.finish`."""
        return self.outcomes.get(check.code) is LATER

    @property
    def findings(self) -> List[Finding]:
        return self.problems + [f for o in self.outcomes.values() if o is not LATER
                                for f in o.findings]

    def ranked(self, chosen: Optional[Mapping[str, str]] = None) -> List[Finding]:
        """The findings, those that say the most against the file first, and then by time.
        The first is what `verdict` goes by, so it is the one to show for the file."""
        return sorted(self.findings,
                      key=lambda f: (-ORDER.index(f.counts(chosen)), f.start or 0.0))

    @property
    def soundless(self) -> Optional[Finding]:
        """What is said of the file itself when there is no sound in it, in any channel."""
        return next((f for f in self.problems if f.kind in ("silent", "stuck")), None)

    def verdict(self, chosen: Optional[Mapping[str, str]] = None) -> str:
        """The worst of the findings by `Finding.counts`, or NOT_CHECKED when no check was
        done. In the middle of a run it is by what has been found so far."""
        if not self.problems and not any(o is not LATER and o.done
                                         for o in self.outcomes.values()):
            return NOT_CHECKED
        worst = max((f.counts(chosen) for f in self.findings), key=ORDER.index, default=PASS)
        return PASS if worst == NOTE else worst


@dataclass
class Results:
    """What a run came to."""

    files: List[Checked] = field(default_factory=list)
    #: by the code of the check, what belongs to none of the files: one that a
    #: list has and the folder has not, or why the check was not run at all
    about: Dict[str, Outcome] = field(default_factory=dict)
    #: Stop was pressed before the end
    stopped: bool = False
    #: the titles of the checks whose `Check.finish` was still to come then, or was cut short
    undone: List[str] = field(default_factory=list)


def run_checks(files: Sequence[str], checks: Sequence[Check], *,
               progress: Optional[Callable[[str, float, int, str], None]] = None,
               stop: Callable[[], bool] = lambda: False,
               each: Callable[[Checked], None] = lambda checked: None,
               told: Collection[str] = ()) -> Results:
    """Every file of *files*, in order, by *checks*, which are made anew for
    each run. *progress* gets the title of the check that compares the files,
    or "" while they are read, how many are done, of how many, and a file's
    name. In a long file it is called after each part, with the share of it that
    was read: 2.4 is two files and 40% of the third. *each* gets every file once it was
    read, before the checks that compare the files have their say. After *stop* says so, what
    was finished by then comes back. A file or a check that fails is a line of
    the result and does not end the run. A check that cannot run leaves every file in doubt,
    unless its code is in *told*: then whoever ticked it knew.

    :raises ValueError: for a check that has had its run."""
    for check in checks:
        if check.ran:
            raise ValueError(f"{check.title} has had its run: make a new one for each")
        check.ran = True

    def halt() -> None:
        if stop():
            raise Stopped

    def tell(stage: str, done: float, total: int, name: str) -> None:
        halt()
        if progress is not None:
            progress(stage, done, total, name)

    out, ready = Results(), []
    #: what was ticked and could not be run: no file has passed it
    undone: Dict[str, Outcome] = {}
    #: whose `Check.finish` has had its say
    finished: Set[str] = set()
    try:
        for check in checks:
            try:
                check.halt = halt
                lacking = check.missing(len(files))
                if lacking:
                    out.about[check.code] = _no_answer(check, "missing", lacking)
                    if lacking != NEEDS[TWO_FILES] and check.code not in told:
                        undone[check.code] = out.about[check.code]
                    continue
                said = check.begin(files, halt)
                if said is not None:
                    out.about[check.code] = _settled(said, None)
                ready.append(check)
            except Stopped:
                raise
            except Exception as e:  # noqa: BLE001 - the other checks can still run
                out.about[check.code] = undone[check.code] = _failed(check, e)
        for i, path in enumerate(files):
            def read(share: float) -> None:
                tell("", i + share, len(files), Path(path).name)
            read(0)
            out.files.append(_check_file(Take(i, str(path)), ready, halt, read))
            out.files[-1].outcomes.update(undone)
            each(out.files[-1])
        for check in ready:
            check.checked = out.files
            waiting = [c for c in out.files if c.waits_for(check)]
            try:
                # what is said of no file is the only place that has it, so all of it stays
                late = {i: _settled(o, None if i is None else MOST_FINDINGS)
                        for i, o in check.finish(
                            lambda *at, title=check.title: tell(title, *at)).items()}
            except Stopped:
                raise
            except Exception as e:  # noqa: BLE001 - the other checks still count
                failed = _failed(check, e)
                late = {c.take.index: failed for c in waiting} or {None: failed}
            for c in waiting:
                c.outcomes[check.code] = late.get(c.take.index, Outcome())
            if None in late:
                out.about[check.code] = late[None]
            finished.add(check.code)
    except Stopped:
        out.stopped = True
        # also where no file waits for it: a line of the list that has no file, say, comes last
        out.undone = [c.title for c in checks if type(c).finish is not Check.finish
                      and c.code not in finished | out.about.keys()]
        for c in out.files:
            _cut_off(c, [check for check in ready if c.waits_for(check)])
    return out


def _cut_off(c: Checked, waiting: Sequence[Check]) -> None:
    """Say of *c* that Stop came before *waiting* had their say, all of them in one sentence,
    and what the other checks came to: without that, it reads as if none had been done."""
    if not waiting:
        return
    so_far = SO_FAR[0]
    if (any(o is not LATER and o.done for o in c.outcomes.values())
            and all(f.verdict != UNSURE for f in c.findings)):
        so_far = SO_FAR[1 if c.findings else 2]
    text = so_far + CUT_OFF[len(waiting) - 1].format(*(check.title for check in waiting))
    for check in waiting:
        c.outcomes[check.code] = _no_answer(check, "stopped", text)


def _settled(outcome: Any, most: Optional[int] = MOST_FINDINGS) -> Outcome:
    """*outcome* with its findings counted, and *most* of a kind kept: the first of
    each channel, or one with many would hide that there is another, and then the
    first by time. A check that forgot to give one has not passed the file."""
    if not isinstance(outcome, Outcome):
        raise TypeError("the check gave no outcome")
    kinds: Dict[str, List[Finding]] = {}
    for f in outcome.findings:
        kinds.setdefault(f.kind, []).append(f)
    kept: List[Finding] = []
    for found in kinds.values():
        found.sort(key=lambda f: f.start or 0.0)
        first: Dict[Optional[int], int] = {}
        for i, f in enumerate(found):
            first.setdefault(f.channel, i)
        # the first of each channel goes before the rest, and what is kept is by time again
        chosen = sorted(range(len(found)), key=lambda i: (first[found[i].channel] != i, i))
        kept += [found[i] for i in sorted(chosen[:most])]
    return replace(outcome, totals={kind: len(found) for kind, found in kinds.items()},
                   findings=tuple(kept))


def _failed(check: Check, error: Exception, path: str = "") -> Outcome:
    log.warning("check %s failed%s", check.code, path and f" on {path}", exc_info=error)
    return _no_answer(check, "failed", NO_ANSWER[
        "memory" if isinstance(error.__cause__ or error, MemoryError) else "failed"],
        _detail(error))


def _samples_in(f: BinaryIO) -> Optional[Tuple[int, int]]:
    """How many bytes of samples the header of a WAV, RF64, W64, AIFF or AU says it
    has, and where they begin; None for any other file."""
    head = f.read(40)
    if head[:4] == b".snd":             # AU, which has no chunks
        return int.from_bytes(head[8:12], "big"), int.from_bytes(head[4:8], "big")
    wide = head[:4] == b"riff" and head[24:28] == b"wave"           # W64
    big = head[:4] == b"FORM" and head[8:11] == b"AIF"
    if not (wide or big or head[:4] in (b"RIFF", b"RF64") and head[8:12] == b"WAVE"):
        return None
    at, long, end = 40 if wide else 12, None, f.seek(0, os.SEEK_END)
    for _ in range(MOST_CHUNKS):
        # a W64 can say that a chunk is longer than a file can be
        f.seek(min(at, end))
        chunk = f.read(24)
        if len(chunk) < 8:
            return None
        if wide:                        # a name of 16 bytes; the size counts it
            at, length = at + 24, max(int.from_bytes(chunk[16:], "little") - 24, 0)
        else:
            at, length = at + 8, int.from_bytes(chunk[4:8], "big" if big else "little")
        if chunk[:4] == b"ds64":        # RF64 has the size that 32 bits cannot hold here
            long = int.from_bytes(chunk[16:], "little")
        if chunk[:4] in (b"data", b"SSND"):
            return length if long is None or length != 0xFFFFFFFF else long, at
        at += length
        at += -at % (8 if wide else 2)
    return None


def _off_by(info: kudio.AudioInfo, f: BinaryIO, says: int, at: int,
            halt: Callable[[], None]) -> float:
    """By how many seconds the samples of *f* fall short of the *says* bytes from
    *at* on that its header has them at, or go on past it, as a negative number.
    kudio gives the length of what can be read, and that is the shorter of the
    two."""
    there = f.seek(0, os.SEEK_END) - at
    if says < there:
        f.seek(at + says + says % 2)
        after = f.read(4)
        if len(after) < 4 or after.isascii() and after.decode("ascii").isprintable():
            return 0.0                  # what follows is a chunk with a name
        while after and not after.strip(b"\0"):
            halt()
            after = f.read(1 << 20)
        if not after:
            return 0.0                  # or space that was taken and never used
    elif any(low <= says <= high for low, high in STREAMED):
        return 0.0
    return info.duration * (says - there) / min(says, there) if min(says, there) else 0.0


def _refusal(path: str) -> Optional[int]:
    """libsndfile's number for why it does not read *path*; None when it does."""
    try:
        sf.info(path)
    except (sf.LibsndfileError, TypeError) as e:
        return getattr(e, "code", 0)    # a .raw has no header, and soundfile wants its rate
    return None


def _as_named(info: kudio.AudioInfo, path: str) -> List[Finding]:
    """Whether what is in a file is what its name says."""
    suffix = Path(path).suffix
    holds = CONTENTS.get(suffix.lower())
    if holds is None or info.format in holds:
        return []
    if info.format:
        return [_file("misnamed", suffix, info.format)]
    # kudio had it from ffmpeg, which gives what it can of a damaged file too
    return [] if _refusal(path) == UNSUPPORTED else [_file("salvaged", suffix)]


def _check_file(take: Take, checks: Sequence[Check], halt: Callable[[], None],
                read: Callable[[float], None]) -> Checked:
    """*take* by *checks*. *read* is called after each part but the last, with the share
    of the file that was read."""
    out = Checked(take)
    measured: Dict[str, List[Any]] = {c.code: [] for c in checks}
    failed: Dict[str, Outcome] = {}
    listening = [c for c in checks if SAMPLES in c.needs]
    bad, bad_at, hurt, tainted, moves = 0, None, set(), False, False
    try:
        stat = os.stat(take.path)
        out.take = take = replace(take, modified=stat.st_mtime, size=stat.st_size)
        info = kudio.audio_info(take.path, peak=False)
        with open(take.path, "rb") as f:
            stored = _samples_in(f)
            off = _off_by(info, f, *stored, halt) if stored else 0.0
        says = info.duration + (max(off, 0.0) if stored else info.missing_seconds or 0.0)
        out.take = replace(take, info=info)
        if not RATES[0] <= info.sr <= RATES[1]:
            raise _OddRate(info.sr)
        part, margin = None, max((c.margin() for c in listening), default=0.0)
        for part in read_parts(out.take, margin, halt):
            frames = part.last
            if not frames:
                break
            own, beside, first, channels = part.damaged()
            bad, tainted, hurt = bad + own, tainted or beside, hurt | channels
            bad_at = first if bad_at is None else bad_at
            y, _ = part.together()
            if not part.first:
                stuck = y[0].copy()
            moves = moves or bool((y != stuck).any())
            for check in listening:
                if check.code in failed or tainted:
                    continue
                halt()
                try:
                    measured[check.code].append(check.measure(part))
                except Stopped:
                    raise
                except Exception as e:  # noqa: BLE001 - one check, not the file
                    failed[check.code] = _failed(check, e, take.path)
            if part.last < info.frames:
                read(part.last / info.frames)
        if part is None:                # "Every sample is zero" would be said of it
            raise ValueError("no samples came out of it")
        info = replace(info, frames=frames, duration=frames / info.sr)
        out.take = replace(take, info=info)
        out.problems += _as_named(info, take.path)
        if not frames:
            out.problems.append(_file("empty"))
        elif not moves:
            out.problems.append(_file("stuck" if stuck.any() else "silent"))
        if frames and stored and not stored[0]:
            out.problems.append(_file("no-length", stamp(info.duration), value=info.duration,
                                      unit="s"))
        if frames and says - info.duration > CUT_SHORT:
            out.problems.append(_file("short", stamp(info.duration), stamp(says),
                                      start=info.duration, value=info.duration, unit="s",
                                      threshold=says))
        if -off > CUT_SHORT:
            out.problems.append(_file("beyond", stamp(info.duration), stamp(-off),
                                      start=info.duration, value=-off, unit="s"))
        if bad:
            # the figure is of all channels, so one is named only when it has all of them
            out.problems.append(_file("not-finite", bad, start=bad_at, channel=(
                min(hurt) if info.channels > 1 and len(hurt) == 1 else None)))
    except Stopped:
        raise
    except Exception as e:  # noqa: BLE001 - one bad file is a line, not a stop
        log.info("could not read %s: %s", take.path, e.__cause__ or e,
                 exc_info=log.isEnabledFor(logging.DEBUG))
        out.problems = [trouble(e, take.path, halt)]
        frames = 0
    for check in checks:
        if (not frames and (check in listening or LENGTH in check.needs)
                or HEADER in check.needs and not out.take.info):
            out.outcomes[check.code] = _no_answer(check, "skipped", NO_ANSWER["skipped"])
        elif bad and check in listening:
            out.outcomes[check.code] = _no_answer(check, "damaged", NO_ANSWER["damaged"])
        elif check.code in failed:
            out.outcomes[check.code] = failed[check.code]
        else:
            halt()
            try:
                outcome = check.conclude(out.take, measured[check.code])
                out.outcomes[check.code] = outcome if outcome is LATER else _settled(outcome)
            except Stopped:
                raise
            except Exception as e:  # noqa: BLE001
                out.outcomes[check.code] = _failed(check, e, take.path)
    return out


def trouble(error: Exception, path: str, halt: Callable[[], None] = lambda: None) -> Finding:
    """What *error* says about the file at *path*, or that it says nothing."""
    if isinstance(error.__cause__ or error, MemoryError):
        return _file("memory", detail=_detail(error))
    if isinstance(error, _OddRate):
        return _file("odd-rate", error)
    try:
        return replace(_looked_at_again(error, path, halt), detail=_detail(error))
    except Stopped:
        raise
    except Exception as e:  # noqa: BLE001 - the drive can drop off in here as well
        return _file("out-of-reach", _reason(e, NOT_CLEAR), detail=_detail(e))


def _looked_at_again(error: Exception, path: str, halt: Callable[[], None]) -> Finding:
    """Whether it is the file at *path* that is damaged. A good one that could not be
    read for a moment is not, nor one that another program is needed for."""
    cause = error.__cause__ or error
    with open(path, "rb") as f:
        head = f.read(8)
    if not head:
        return _file("empty")
    refusal, away = _refusal(path), _file("out-of-reach", _reason(error, NOT_CLEAR))
    if isinstance(cause, OSError) or refusal == SYSTEM:
        return away
    if refusal is None and isinstance(cause, sf.LibsndfileError):
        # its header is all right, so it is somewhere in the samples
        sr = sf.info(path).samplerate
        frames, again = _count(path, sr, halt)
        if again is None or getattr(again.__cause__, "code", 0) == SYSTEM:
            return away
        if frames:
            at = frames / sr
            return _file("breaks-off", stamp(at), start=at, value=at, unit="s")
    elif refusal is None and isinstance(error, kudio.AudioIOError):
        try:
            kudio.audio_info(path, peak=False)
            return away
        except kudio.AudioIOError:
            pass                        # it says so every time
    other = head[4:] == b"ftyp" or head[:4] == b"\x1aE\xdf\xa3"        # MP4 and WebM
    if ((other or refusal == UNSUPPORTED or Path(path).suffix.lower() not in READ_HERE)
            and not _decoders()):
        return away
    return _file("unreadable", _reason(error, DAMAGED))


def _decoders() -> bool:
    """Whether there is a program here for what soundfile does not read."""
    try:
        import audioread
    except ImportError:
        return False
    # its own reader of WAV and AIFF has nothing that soundfile lacks
    return any(b.__name__ != "RawAudioFile" for b in audioread.available_backends())


__all__ = ["PASS", "NOTE", "UNSURE", "LOOK", "UNUSABLE", "VERDICTS", "NOT_CHECKED", "EACH",
           "BETWEEN", "LISTED", "HEADER", "LENGTH", "SAMPLES", "TWO_FILES", "NEEDS", "FILE_KINDS",
           "NO_ANSWER", "LATER", "Stopped", "Kind", "Finding", "Outcome", "Take", "Part",
           "Check", "Checked", "Results", "read_parts", "run_checks", "stamp", "trouble"]
