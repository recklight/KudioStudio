# -*- coding: utf-8 -*-
"""The page where a lot of recordings are checked: ``survey.*`` on the wire.

`kudiostudio.tools.recordings` on a folder, the Files list or the file that is
open, as a job; what it came to, a line per file; and one stretch of a recording
to look at and to listen to. That stretch is kept here, apart from the session,
and the page plays it itself, so nothing that is open for editing is touched.

It has a page of its own in the window (static/js/check.js) and no place on the
rail, so there is no page module here to be mounted in the panel column.
"""
from __future__ import annotations

import logging
import math
import os
import threading
import time
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple, Union

import soundfile as sf

from kudiostudio import i18n
from kudiostudio.tools import checkset, survey
from kudiostudio.tools.checks import (FILE_KINDS, LOOK, UNUSABLE, VERDICTS, Finding, Stopped,
                                      run_checks)
from kudiostudio.tools.excerpt import MEAN, Excerpt, read_excerpt, why
from kudiostudio.tools.recordings import CHECKS, as_checked, in_order, once, one_folder
from kudiostudio.tools.report import FILES, Report
from kudiostudio.web import analysis
from kudiostudio.web.commands import command
from kudiostudio.web.panels.base import WebPanel

log = logging.getLogger(__name__)

#: how long the headers are read for the length of it all, in seconds; and how often
#: the page hears how far a run is
COUNT_FOR, EVERY = 1.0, 0.2
#: closing the window, or another run, asks about results that nobody has saved when they
#: took longer, in seconds
WORTH_ASKING = 60.0

#: why nothing was saved
NOT_SAVED = {
    "stopped": "Stopped before it was saved.",
    "no end": "Stopped, so the files that were ticked were not saved.",
    "locked": "No permission to write in that folder.",
    "other": "It could not be saved in that folder.",
}


def _plain(value: float, digits: int = 2) -> Optional[float]:
    """*value* for the page: JSON has no nan or inf."""
    return round(float(value), digits) if math.isfinite(value) else None


def _known(outputs: Sequence[str]) -> List[str]:
    """*outputs*, when there are such files."""
    if unknown := sorted(set(outputs) - set(FILES)):
        raise ValueError(f"cannot save {', '.join(unknown)}")
    return list(outputs)


@dataclass(frozen=True)
class Source:
    """What there is to check."""

    #: folder, list or open; a folder is listed again for each run
    kind: str
    #: the folders, files and patterns that were chosen
    asked: Tuple[str, ...]
    files: Tuple[str, ...]
    #: recordings in the folders that are not looked at
    others: Tuple[str, ...]
    #: what came to nothing, and why: a name from `kudiostudio.tools.report.UNSEEN`
    lost: Mapping[str, str]
    #: where the names start from; "" for whole paths
    base: str
    #: None when there was no time to count
    seconds: Optional[float]

    @classmethod
    def of(cls, kind: str, asked: Sequence[str],
           tell: Callable[[int], None] = lambda files: None) -> "Source":
        """*asked*, looked up. *tell* is called with how many files there are so far, and
        stops it by raising."""
        from kudiostudio.web.studio import expand_paths, recordings_in  # it imports the panels
        files, others, folders, lost = [], [], [], {}
        for path in asked:
            tell(len(files))
            whole = os.path.abspath(path)
            if os.path.isdir(path):
                here, more, shut = recordings_in(path, lambda n, had=len(files): tell(had + n))
                folders.append(whole)
                others += more
                lost.update({os.path.abspath(folder): "shut" for folder in shut})
                if not (here or more or shut):
                    lost[whole] = "bare"
            else:
                found, bare = expand_paths([path])
                here = [p for p in found if os.path.isfile(p)]
                if not here:
                    lost[whole] = "bare" if bare else "gone"
            files += here
        files = in_order(once(files))
        return cls(kind, tuple(asked), tuple(files), tuple(in_order(once(others))), lost,
                   one_folder([*folders, *map(os.path.dirname, [*files, *lost])]),
                   _length(files))

    def as_dict(self) -> Dict[str, Any]:
        return {"kind": self.kind, "base": self.base, "files": len(self.files),
                "asked": list(self.asked) if self.kind == "folder" else [],
                "name": ", ".join(self.asked) if self.kind == "folder" else
                "".join(Path(p).name for p in self.asked[:1]) if self.kind == "open" else "",
                "seconds": self.seconds, "left_out": dict(Counter(
                    Path(p).suffix.lower() for p in self.others).most_common()),
                "lost": dict(Counter(self.lost.values()))}


def _length(files: Sequence[str]) -> Optional[float]:
    """How many seconds *files* have together, or None when a second is not enough to
    read it, or one of them does not say."""
    total, until = 0.0, time.monotonic() + COUNT_FOR
    for path in files:
        if time.monotonic() > until:
            return None
        try:
            info = sf.info(path)
        except (RuntimeError, TypeError):       # the run says what is wrong with it
            continue
        if info.frames >= 2 ** 62:
            return None
        total += info.duration
    return total


@dataclass
class Kept:
    """The stretch that the page has open, or why there is none."""

    n: int
    excerpt: Optional[Excerpt] = None
    #: it as a WAV. A player comes for that a piece at a time, and libsndfile puts the time
    #: into each one it writes
    sound: Optional[bytes] = None
    #: the spectrogram and the settings it was made with. Not in the window's own cache:
    #: there a clip as long as the last takes its colours over
    settings: Optional[analysis.Settings] = None
    image: Optional[analysis.Image] = None


class SurveyPanel(WebPanel):
    id = "survey"
    title = "Check"

    def __init__(self, studio) -> None:
        super().__init__(studio)
        self._stop = threading.Event()
        self._source: Optional[Source] = None
        self._report: Optional[Report] = None
        #: what the report is about, which is not what was chosen since
        self._ran: Optional[Source] = None
        #: the number of the newest click on a line, which the page counts
        self._n = 0
        self._kept: Optional[Kept] = None
        self._image_lock = threading.Lock()
        #: counts what was chosen: a folder can take longer to list than the next one. Stop
        #: counts as well, and what is being listed is dropped
        self._choices = 0
        #: set once the newest of them is listed
        self._listed = threading.Event()
        self._listed.set()
        #: how far the run is that is going on
        self._at: Optional[Dict[str, Any]] = None
        #: when its first file was begun
        self._since: Optional[float] = None
        #: what it is of, what is saved where at its end, and whether it is ``over``, for a page
        #: that is loaded in the middle of it. At the very end there can be none, so this stays
        #: until one has heard of that
        self._asked: Optional[Dict[str, Any]] = None
        #: counts them, so a page can tell whether it has shown the end of this one
        self._runs = 0
        #: what the findings mean, as it was last set, also in the middle of a run
        self._verdicts: Dict[str, str] = {}
        #: whether the results of the last one are in a file
        self._saved = False
        #: what became of the files that were last to be saved of them, as the page shows it
        self._files: Optional[Dict[str, Any]] = None
        self._given_up = False          # the window closes over it, and has asked

    def _unlocked(self, work: Callable, *args) -> Any:
        """*work* without the window's lock, which every command is called with."""
        self.studio.lock.release()
        try:
            return work(*args)
        finally:
            self.studio.lock.acquire()

    def info(self) -> Dict:
        return {"busy": self.busy, "n": self._n,
                "source": self._source.as_dict() if self._source else None,
                "unsaved": self._unsaved(), "saved": self._files,
                "run": {**self._asked, "verdicts": self._verdicts, "progress": self._at,
                        "been": self._since and time.monotonic() - self._since}
                if self._asked else None,
                "result": {**self._report.summary(), "source": self._ran.as_dict()}
                if self._report else None}

    @property
    def expects_page(self) -> bool:
        """Whether a job is on, or a run has ended that no page has heard of."""
        return self.busy or self._asked is not None

    def _unsaved(self) -> Optional[float]:
        """How many seconds the results took that are in no file. None when there are none, or
        when they are soon there again: the page asks before the others are lost."""
        if self._report and not self._saved and self._report.seconds > WORTH_ASKING:
            return self._report.seconds
        return None

    @command
    def describe(self) -> Dict:
        standard = checkset.standard()
        setup, notes = standard, []
        last = self.studio.prefs.get("checks")
        if last:
            try:
                setup, notes = checkset.read(last)
            except checkset.NotASet as e:
                log.info("the checks of last time are left out: %s", e)
        return {**super().describe(), **self.info(),
                "checks": [c.describe() for c in CHECKS],
                "file_kinds": {k: {"label": v.label, "verdict": v.verdict}
                               for k, v in FILE_KINDS.items()},
                "verdicts": dict(VERDICTS), "outputs": dict(checkset.OUTPUTS),
                "setup": setup, "standard": standard, "notes": notes,
                "metrics": [m for m, _ in survey.TIMELINE_METRICS],
                "time_pattern": survey.TIME_PATTERN}

    # -------------------------------------------------------------- before

    @command
    def choose(self, kind: str, paths: Sequence[str] = ()) -> Dict:
        """What to check: ``"folder"`` with folders, files or patterns in *paths*, the
        Files ``"list"``, or the ``"open"`` file as it is on disk."""
        if kind == "folder":
            asked = [str(p) for p in paths if str(p).strip()]
        elif kind == "list":
            asked = list(self.studio.files)
        elif kind == "open":
            asked = [str(self.session.path)] if self.session.path else []
        else:
            raise ValueError(f"no source {kind!r}")
        self._choices = choice = self._choices + 1
        self._listed = listed = threading.Event()
        try:
            source = self._unlocked(Source.of, kind, asked,
                                    self._counting(lambda: choice != self._choices))
            if choice == self._choices:
                self._source = source
        except Stopped:
            pass
        finally:
            listed.set()
        return self.info()

    def _counting(self, stopped: Callable[[], bool]) -> Callable[[int], None]:
        """What `Source.of` tells how many files there are, until *stopped*."""
        telling = self._telling()

        def tell(files: int) -> None:
            if stopped():
                raise Stopped
            telling("", files, 0, "")
        return tell

    @command
    def stop(self, what: str = "") -> Dict:
        """Stop the ``"job"``, which is a run or files that are saved, or the ``"list"`` of
        what was chosen last, with the run that waits for it; or both."""
        if what != "job":
            self._choices += 1
        if what != "list" or not self.busy:
            self._stop.set()
        return self.info()

    @command
    def missing(self, code: str, settings: Mapping[str, Any]) -> Dict:
        """What the check *code* still needs, set like this, before it can run on what was
        chosen; "" when nothing is. It reads a SHA256 list from end to end, so it is for
        when that is chosen, and not for each time that the page is drawn."""
        (check,) = checkset.made({"checks": {code: {"settings": settings}}})
        files = len(self._source.files) if self._source else 0
        return {"missing": self._unlocked(check.missing, files)}

    @command
    def save_setup(self, path: str, setup: Mapping[str, Any], with_paths: bool = False,
                   replace: bool = False) -> Dict:
        """Save the set of checks. The folders and the SHA256 list go in only *with_paths*.
        The window's dialog asks before a file is written over, but by the name as it was
        typed, and the page asks nothing: then it is not written without *replace*."""
        typed, path = path, checkset.with_ending(path, ".json")
        if (not replace and (typed != path or self.studio.dialogs is None)
                and os.path.exists(path)):
            return {"confirm_replace": path}
        source = self._source.asked if self._source and self._source.kind == "folder" else ()
        try:
            checkset.save(path, setup, source, bool(with_paths))
        except OSError:
            log.info("no set of checks saved", exc_info=True)
            return {"why": checkset.WHY["not saved"]}
        self.studio.remember_save_dir(path)
        return {"path": path}

    @command
    def load_setup(self, path: str) -> Dict:
        """A saved set, and what this version does not know of it. Nothing runs yet."""
        try:
            setup, notes = checkset.load(path)
        except checkset.NotASet as e:
            return {"why": str(e)}
        except OSError:
            log.info("no set of checks opened", exc_info=True)
            return {"why": checkset.WHY["not opened"]}
        return {"setup": setup, "notes": notes}

    # ----------------------------------------------------------------- run

    @command
    def run(self, setup: Mapping[str, Any], lacking: Sequence[str] = (),
            save_to: str = "") -> Dict:
        """Check what was chosen by *setup* (`kudiostudio.tools.checkset`), once it is
        listed; ``started`` says whether it is going. The next start of the window has the
        same checks ticked. *lacking* are those of them that the page has said cannot run, so
        that is in the results and no file is in doubt for it. *save_to* is the folder that
        the outputs of *setup* are saved in once it is over, whether there is a page then or
        not; after Stop they are not, since half a list would look like all of it."""
        checks = checkset.made(setup)
        verdicts = checkset.judged(setup.get("verdicts") or {})
        outputs = _known(setup.get("outputs") or ())
        started = False
        if not self.busy:               # or a Stop that was just pressed would be lost
            self._stop.clear()
            self._verdicts = verdicts
        while not self._listed.is_set() and not self._stop.is_set():
            self._unlocked(self._listed.wait, EVERY)
        source = self._source
        if self.busy:
            self.report("Another job is already running.")
        elif self._stop.is_set():
            pass
        elif source is None:
            self.report("Choose the recordings first.")
        elif not checks:
            self.report("Tick at least one check first.")
        else:
            self._report = self._kept = self._since = None
            self._at, self._saved = {"stage": "", "done": 0, "total": 0, "name": ""}, False
            self._files = None
            self._runs += 1
            asked = self._asked = {
                "number": self._runs, "source": source.as_dict(), "save_to": save_to,
                "outputs": outputs, "over": False,
                "checks": [c.code for c in checks if c.code not in lacking]}
            self._given_up = False
            found: Counter = Counter()

            def work() -> Optional[Tuple[Source, Report]]:
                began, now = time.monotonic(), source
                if source.kind == "folder":
                    try:
                        now = Source.of(source.kind, source.asked,
                                        self._counting(self._stop.is_set))
                    except Stopped:
                        return None
                self._since = time.monotonic()
                results = run_checks(now.files, checks, progress=self._telling(found),
                                     stop=self._stop.is_set, told=lacking,
                                     each=lambda c: found.update([c.verdict(self._verdicts)]))
                return now, Report(now.base, now.files, now.others, checks, results,
                                   time.monotonic() - began, lost=now.lost)

            def done(came_to: Optional[Tuple[Source, Report]]) -> Callable[[], None]:
                self._at = None
                if came_to:                     # or it was stopped while its files were listed
                    self._ran, self._report = came_to
                    self._report.verdicts = self._verdicts
                    if self._source is source:
                        self._source = self._ran
                    if save_to and outputs and came_to[1].results.stopped:
                        self._files = {"why": NOT_SAVED["no end"]}

                def over() -> None:
                    asked["over"] = True
                    if save_to and outputs and came_to and not came_to[1].results.stopped:
                        self._write(came_to[1], save_to, outputs)
                    self._tell()
                return over
            started = self.start_job(f"Checking {len(source.files)} files …", work,
                                     on_done=done, on_failed=self._failed)
            self.studio.prefs.set("checks", checkset.packed(checks, self._verdicts))
            self._tell()                # to a page that was loaded while this waited
        return {**self.info(), "started": started}

    def _failed(self, message: str) -> Callable[[], None]:
        self._at = self._asked = None
        self.report(f"The check failed — {message}")
        return self._tell

    def _tell(self) -> None:
        """The state as it is now: when a run is on, and when it is over."""
        self.publish(info=self.info())

    def _telling(self, found: Optional[Mapping[str, int]] = None
                 ) -> Callable[[str, float, int, str], None]:
        """What `run_checks` tells how far it is, for the page and not too often; with how
        many files of each verdict there are in *found* by then."""
        last = -EVERY

        def tell(stage: str, done: float, total: int, name: str) -> None:
            nonlocal last
            at = {"stage": stage, "done": done, "total": total, "name": name}
            if found is not None:
                at["found"] = {verdict: found[verdict] for verdict in (UNUSABLE, LOOK)}
                self._at = at
            if time.monotonic() - last >= EVERY:
                last = time.monotonic()
                self.publish(progress=at)
        return tell

    # ------------------------------------------------------------- results

    def _results(self, path: Optional[str] = None) -> Report:
        if self._report is None:
            raise ValueError("nothing was checked yet")
        if path is not None and path not in self._report:
            raise ValueError("not a file of this run")
        return self._report

    @command
    def rows(self, which: str = "all", column: str = "", descending: Optional[bool] = None,
             channels: bool = False) -> Dict:
        """The lines of the page or of its table; see `Report.rows`."""
        return self._results().rows(which, column, descending, channels)

    @command
    def findings(self, path: str) -> Dict:
        """All that was found in one file."""
        return self._results(path).findings(path)

    @command
    def judge(self, verdicts: Mapping[str, str]) -> Dict:
        """What the findings mean from now on, all of them that are not as they come: in the
        results, and in those of the run that is on."""
        self._verdicts = checkset.judged(verdicts)
        if self._report:
            self._report.verdicts = self._verdicts
        return self.info()

    @command
    def heard(self, number: int) -> None:
        """A page has said that run *number* is over, so the next one that is loaded need not."""
        if self._asked and self._asked["number"] == number:     # or the next one is on
            self._asked = None

    @command
    def spectra(self, statistic: str = "mean", reference: str = "") -> Dict:
        """Each folder's averaged spectrum, or each one less the folder
        *reference* names (``folder|rate``, as ``keys`` lists them)."""
        from kudiostudio.web.studio import shown_names
        found = survey.folder_spectra(self._results().measured(), statistic)
        if not found:
            return {"series": [], "keys": [], "names": [], "paths": [],
                    "note": "No file is long enough for a spectrum."}
        keys = [f"{f.folder}|{f.sr}" for f in found]
        names = shown_names([f.folder for f in found])
        rates = {f.sr for f in found}
        if len(rates) > 1:
            names = [f"{n} @ {f.sr} Hz" for n, f in zip(names, found)]
        labels = [f"{n} ({len(f.paths)})" for n, f in zip(names, found)]
        base = None
        if reference:
            if reference not in keys:
                raise ValueError(f"no folder {reference!r} in the survey")
            base = found[keys.index(reference)]
        series, left_out = [], 0
        for key, label, f in zip(keys, labels, found):
            if base is not None:
                if key == reference:
                    continue
                if f.sr != base.sr:
                    left_out += 1
                    continue
                db = f.db - base.db
            else:
                db = f.db
            series.append({"name": label, "key": key,
                           "x": [round(float(v), 2) for v in f.freqs],
                           "y": [_plain(v) for v in db]})
        note = ""
        if left_out:
            note = f"{left_out} folder(s) at another rate than the reference left out."
        return {"series": series, "keys": keys, "names": labels, "note": note,
                "paths": [path for f in found for path in f.paths],
                "unit": "dB" if base is not None else "dB re full scale per Hz",
                "reference": labels[keys.index(reference)] if base is not None else ""}

    @command
    def timeline(self, metric: str = "RMS", clock: str = "name", pattern: str = "",
                 low: float = 0.0, high: float = 0.0) -> Dict:
        """The takes on one clock, *metric* for each, and the gaps."""
        from kudiostudio.web.studio import shown_names
        units = dict(survey.TIMELINE_METRICS)
        if metric not in units:
            raise ValueError(f"no metric {metric!r}")
        report = self._results()
        line = survey.timeline(report.measured(), metric, clock=clock, pattern=pattern,
                               band=(float(low), float(high)))
        names = shown_names([s["folder"] for s in line.series]) if line.series else []
        series = [{"name": f"{n} ({len(s['x'])})", "x": s["x"],
                   "y": [_plain(v) for v in s["y"]], "paths": s["paths"],
                   "seconds": s["seconds"], "flags": [report.flagged(p) for p in s["paths"]]}
                  for n, s in zip(names, line.series)]
        timed = sum(len(s["x"]) for s in series)
        if line.gaps:
            longest = max(b - a for a, b in line.gaps)
            gaps = f"{len(line.gaps)} gap(s), the longest {longest:.0f} s"
        else:
            gaps = "no gap"
        if line.untimed:
            summary = f"{timed} takes on the clock, {gaps}; {line.untimed} without a time."
        else:
            summary = f"{timed} takes on the clock, {gaps}."
        return {"series": series, "gaps": [list(g) for g in line.gaps], "unit": units[metric],
                "summary": summary}

    # -------------------------------------------------- to look and listen

    def _place(self, path: str, finding: Optional[int], other: bool
               ) -> Tuple[Optional[Finding], str, Optional[float], Optional[float]]:
        """The *finding* of *path*, and where it is: in that file, or in the *other* one that
        it is about, from when to when."""
        report = self._results(path)
        found = None if finding is None else report.finding(path, int(finding))
        start, end = (found.start, found.end) if found else (None, None)
        if other:
            if found is None or found.other not in report:
                raise ValueError("there is no other file to that")
            length = None if start is None or end is None else end - start
            path, start = found.other, found.other_start
            end = None if start is None or length is None else start + length
        return found, path, start, end

    @command
    def look(self, path: str, finding: Optional[int] = None, n: int = 0,
             channel: Union[int, str, None] = None, other: bool = False) -> Dict:
        """Stop what plays in the editor, and read the place of *finding* in *path*, or its
        beginning without one. *n* is the page's number for this click: an older one that
        comes in late changes nothing. *channel* counts from 0, or is ``"mean"``; left out,
        it is the one that the finding is about. *other* is the other file of the finding."""
        report, n = self._results(path), int(n)
        found, path, start, end = self._place(path, finding, other)
        if channel is None:
            channel = MEAN if found is None or found.channel is None else found.channel
        take = report.take(path)
        reply = {"n": n, "path": path, "name": report.names[path],
                 "other": report.names[found.other] if found and found.other in report else "",
                 "text": found.text if found else "", "channel": channel,
                 "channels": take.info.channels if take and take.info else None}
        if n < self._n:
            return reply
        self._n = n
        self.studio.stop()

        def halt() -> None:
            if self._n != n:
                raise Stopped
        excerpt = sound = None

        def read() -> Tuple[Excerpt, bytes, bool]:
            changed = take is not None and not as_checked(take)
            got = read_excerpt(path, channel, start, end, halt)
            return got, got.wav(), changed
        try:
            excerpt, sound, reply["changed"] = self._unlocked(read)
        except Stopped:
            return reply
        except Exception as e:  # noqa: BLE001 - the page says so, and the log has the rest
            log.info("nothing to hear of %s", path, exc_info=True)
            reply["why"] = why(e)
        else:
            reply.update(channel=excerpt.channel, channels=excerpt.channels, t0=excerpt.start,
                         t1=excerpt.end, mark=None if start is None else [start, end],
                         seconds=excerpt.seconds, peak=excerpt.peak)
            reply["from"] = excerpt.play_from
            if found is not None and found.check == "changes" and start is not None:
                # the sound before it has to be in the ear for the change to be heard
                reply["from"] = max(start - 3.0, excerpt.start)
        if self._n == n and self._report is report:     # or a run has begun since
            self._kept = Kept(n, excerpt, sound)
        return reply

    def excerpt(self, n: float) -> Optional[bytes]:
        """The sound of click *n* as a WAV, while it is the one that is kept."""
        kept = self._kept
        return kept.sound if kept and kept.n == n else None

    def peaks(self, t0: float, t1: float, columns: int):
        """As `Studio.peaks`, of the stretch that is kept; the times are from its start."""
        kept = self._kept
        if not kept or not kept.excerpt:
            return None, self._n
        return analysis.peaks(kept.excerpt.y, kept.excerpt.sr, t0, t1, columns), kept.n

    def image(self) -> Tuple[Optional[analysis.Image], int]:
        """As `Studio.image`, of the stretch that is kept, by the settings of now."""
        kept = self._kept
        if not kept or not kept.excerpt:
            return None, self._n
        settings = replace(self.studio.settings, log_freq=False)
        with self._image_lock:
            if kept.settings != settings:
                kept.image = analysis.image(kept.excerpt.y, kept.excerpt.sr, settings)
                kept.settings = settings
            return kept.image, kept.n

    # -------------------------------------------------------------- onward

    @command
    def open_path(self, path: str, finding: Optional[int] = None, other: bool = False) -> Dict:
        """Open the file for editing, or the *other* one that the *finding* is about, with
        the place of it selected; ``opened`` says whether it could be."""
        _, path, start, end = self._place(path, finding, other)
        if path not in self.studio.files:
            self.studio.files.append(path)
            self.studio.files_version += 1
        self.studio.load(path)
        opened = self.session.path == Path(path)
        if opened and start is not None:
            if end is not None and end > start:
                self.studio.set_selection(start, end)
            else:
                self.studio.seek(start)
        return {**self.studio.state(), "opened": opened}

    @command
    def to_files(self, paths: Sequence[str]) -> Dict:
        """*paths*, in the order they are in on the page, become the Files list; ``put`` says
        whether there was one to put in it."""
        for path in paths:
            self._results(path)
        never = {*self._ran.lost, *self._ran.others}        # they would only fail to open
        paths = [path for path in paths if path not in never]
        if not paths:
            self.report("No file to put in the list.")
            return {**self.studio.state(), "put": False}
        self.studio.files[:] = paths
        self.studio.files_version += 1
        self.report(f"{len(paths)} files in the Files list.")
        self.studio.load(paths[0])
        return {**self.studio.state(), "put": True}

    @command
    def save(self, folder: str, outputs: Sequence[str]) -> Dict:
        """Save what *outputs* names (`checkset.OUTPUTS`) in *folder*, as a job: for a SHA256
        list every file is read again. The page hears of it in a ``saved`` event."""
        report, outputs = self._results(), _known(outputs)
        if not outputs:
            raise ValueError("cannot save nothing")
        if self.busy:
            self.report("Another job is already running.")
            return {**self.info(), "started": False}
        self._stop.clear()
        self._given_up = False
        started = self._write(report, folder, outputs)
        return {**self.info(), "started": started}

    def _write(self, report: Report, folder: str, outputs: Sequence[str]) -> bool:
        """The job of `save`. A Stop that came as the run ended goes for this as well."""
        tell, language = self._telling(), self.studio.language

        def halt() -> None:
            if self._stop.is_set():
                raise Stopped

        def work() -> Dict[str, Any]:
            try:
                return {"folder": folder, **report.save(
                    folder, outputs, lambda text: i18n.translate(text, language),
                    lambda *at: tell("SHA256 list", *at), halt)}
            except Stopped:
                return {"why": NOT_SAVED["stopped"]}
            except OSError as e:
                log.warning("nothing saved in %s: %s", folder, e)
                return {"why": NOT_SAVED["locked" if isinstance(e, PermissionError)
                                         else "other"]}

        def done(saved: Dict[str, Any]) -> Callable[[], None]:
            if "written" in saved:
                # a list of sums has nothing of what was found
                self._saved = self._saved or list(outputs) != ["sha256"]
                self.studio.remember_save_dir(os.path.join(folder, "survey.csv"))
            self._files = saved
            return lambda: self.publish(info=self.info(), saved=saved)

        def failed(message: str) -> Callable[[], None]:
            log.error("nothing saved in %s: %s", folder, message)
            return done({"why": NOT_SAVED["other"]})
        return self.start_job("Saving the results …", work, on_done=done, on_failed=failed)

    def at_stake(self) -> Dict[str, Any]:
        """What closing the window now would lose, for the page to ask about first: how far
        the run is that would be stopped, that files are ``saving``, of which none would be
        kept, or how many seconds the results ``took`` that are in no file. Empty for nothing,
        and for results that are soon there again."""
        if self._given_up:
            return {}
        if self._at:
            return {k: self._at[k] for k in ("stage", "done", "total")}
        if self.busy:
            return {"saving": True}
        took = self._unsaved()
        return {} if took is None else {"took": took}

    def stop_job(self) -> bool:
        self._given_up = True
        self._stop.set()
        return True

    def shutdown(self) -> None:
        self._stop.set()


__all__ = ["SurveyPanel", "Source"]
