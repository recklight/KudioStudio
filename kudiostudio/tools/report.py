# -*- coding: utf-8 -*-
"""What a run of the checks came to: the lines of its page, and the files it is
saved as.

A file is known by its whole path, since sorting and filtering move the lines
about, and shown by its name from the folder that was chosen. What is said is in
English here; the page translates it, and what is saved has the language of the
window.

The table goes by what was judged. In a file of several channels that is each of
them, and a clipped left one next to a 0 for the average would say two things of
one file. `survey.csv` keeps the average, as the programs that read it expect,
and has the rest in columns after those.
"""
from __future__ import annotations

import csv
import dataclasses
import itertools
import math
import os
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from kudiostudio.tools import survey
from kudiostudio.tools.checks import (FILE_KINDS, LOOK, NOT_CHECKED, PASS, UNSURE, UNUSABLE,
                                      VERDICTS, Check, Checked, Finding, Outcome, Results, Take)
from kudiostudio.tools.recordings import (CHECKS, Unlike, as_checked, names_from, sums_from,
                                          write_sums)

#: what makes a file worth listing, the worst first
FOUND = (UNUSABLE, LOOK, UNSURE)
#: why a file was not checked: one that nobody mentions passes for a good one
UNSEEN = {
    "stopped": "Stopped before this file's turn.",
    "nothing": "None of the chosen checks applies to this file.",
    "ending": "{} files are not looked at.",
    "gone": "Not found: moved or renamed, perhaps, or on a drive that is not connected.",
    "shut": "This folder would not open, so nothing in it was checked.",
    "bare": "No recordings were found here.",
}
#: with a SHA256 list, after a stop
NOT_LISTED = "Files that are not in the list, because the run was stopped before their turn: {}."
#: what the filters are called that are neither a verdict nor a check
FILTERS = {"all": "All that were checked", "found": "Anything found, or not clear",
           "file": "The file itself"}
#: in the list of findings, for the ones over the most that are kept of a kind
MORE = "{} more like it, not listed one by one."
#: a column of the table, and the figure without which it is blank: a 0 would read as
#: measured
FIGURES = {"Peak": "peak_dbfs", "Clipped": "clipped", "Full scale": "full_scale",
           "Flat tops": "flat_tops", "Grid bits": "grid_bits", "Band limit": "band_limited",
           "Noise": "noise_dbfs", "SNR": "snr_db", "Lines": "lines", "Comb": "comb_hz",
           "Voice": "voice", "Join": "seam_ratio", "Loudness": "lufs",
           "Spectrum diff": "spectrum_off"}
#: the same for the filters that `survey_folders.csv` counts; any of them will do
COUNTED = {"any finding": ("problems", "join_ratio"), "clipped": ("clipped",),
           "band-limited": ("band_limited",), "coarse grid": ("grid_bits",),
           "narrowband lines": ("lines",), "rises and falls": ("voice",),
           "seam": ("join_ratio",)}
#: what there is of a file when none of its sound could be read
NOT_READ = ("out-of-reach", "unreadable", "breaks-off", "memory", "odd-rate", "empty")
#: for every check of a file without any sound. That the file has none is a finding of
#: its own, and one is enough
SKIPPED = "skipped"
#: for a check that Stop came before
CUT = "stopped"
#: for one that could not run, whatever the file
MISSING = "missing"
#: notes that a check has no answer, by name. A file with one has nothing that the check looks
#: for, so it does not count as one of those found by it
ASIDE = ("noise.unmeasured", "changes.short")
#: what stands in the place of an answer, in any of the checks
NO_ANSWERS = (SKIPPED, CUT, MISSING, "damaged", "failed")
#: and by name where it does in one: "speech.short" is all that one has to say of the file, and
#: "level.short" is not
NOTHING_SAID = ("speech.short", "join.single", "join.unread", "join.rates", "join.still",
                "repeats.unread", "noise.unclear", "noise.no-pause", *ASIDE,
                "unlike.no-loudness", "unlike.no-floor", "unlike.no-snr", "unlike.no-spectrum",
                "unlike.other-rate", "unlike.few-loudness", "unlike.few-floor", "unlike.few-snr",
                "unlike.few-spectrum", "unlike.no-figures")
#: the files of each thing that can be saved
FILES = {"csv": ("survey.csv", "survey_folders.csv"), "findings": ("survey_findings.csv",),
         "sha256": ("survey.sha256",)}
#: the columns of `survey.csv` after those of `survey.CSV_FIELDS`. New ones go at the end
ADDED = ("seam_ratio", "verdict", "clipped_by_channel", "not_run", "channels",
         "peak_dbfs_by_channel", "rms_dbfs_by_channel", "full_scale_by_channel",
         "grid_bits_by_channel", "band_edge_hz_by_channel", "flat_tops", "first_flat_top",
         "flat_tops_by_channel", "same_channels", "same_gain_db", "same_delay", "same_inverted",
         "lufs", "unlike", "loudness_off", "floor_off", "snr_off", "spectrum_off",
         "spectrum_off_hz", "spectrum_off_db",
         "noise_dbfs", "snr_db", "noise_low_dbfs", "noise_mid_dbfs", "noise_high_dbfs",
         "noise_reason", "changes", "change_at", "noise_before", "noise_after", "voice_before",
         "voice_after")
#: how many are named of the files that have changed since they were checked, or are gone
NAMED = 3
LISTED = ("file", "verdict", "check", "kind", "channel", "start", "end", "value", "unit",
          "threshold", "other", "text")
#: what a finding is called, by its name
LABELS = {f"{code}.{k}": kind.label for code, kinds in (
    ("file", FILE_KINDS), *((c.code, c.kinds) for c in CHECKS)) for k, kind in kinds.items()}

_ROW = {f.name for f in dataclasses.fields(survey.SurveyRow)}


def _cell(text: str) -> str:
    """*text*, which may begin with the name of a file, for a table: Excel takes what begins
    with one of these for a formula. ``./=1.wav`` is the same file."""
    return f"./{text}" if text.startswith(("=", "+", "-", "@")) else text


def _plain(value: Any) -> Any:
    """*value* for the page: JSON has no nan or inf."""
    if isinstance(value, (float, np.floating)):
        return float(value) if math.isfinite(value) else None
    return value


class Report:
    """*files* by *checks*, in their order. *others* are recordings that were left out,
    *lost* has the paths that came to nothing with the reason, a name from UNSEEN, and
    *base* is the folder that the names start from, or "" for whole paths."""

    def __init__(self, base: str, files: Sequence[str], others: Sequence[str],
                 checks: Sequence[Check], results: Results, seconds: float,
                 verdicts: Optional[Mapping[str, str]] = None,
                 lost: Optional[Mapping[str, str]] = None):
        self.base, self.results, self.seconds = base, results, seconds
        #: what the user made of the findings, by their names
        self.verdicts: Dict[str, str] = dict(verdicts or {})
        self._lost = dict(lost or {})
        everything = [*files, *others, *self._lost]
        self.names: Dict[str, str] = dict(zip(everything, names_from(base, everything)))
        self._checks = [c for c in CHECKS if c.code in {check.code for check in checks}]
        self._ran = [c for c in self._checks if not any(
            f.kind == MISSING for f in results.about.get(c.code, Outcome()).findings)]
        self._files = {c.take.path: c for c in results.files}
        self._late, self._others = list(files[len(results.files):]), list(others)
        self._values = {c.take.path: {k: v for o in c.outcomes.values()
                                      for k, v in o.values.items()} for c in results.files}
        #: what `_each` has made: every sort and filter of the table asks for it again
        self._channels: Dict[str, List[List[str]]] = {}

    # ------------------------------------------------------------ one file

    def __contains__(self, path: str) -> bool:
        return path in self.names

    def take(self, path: str) -> Optional[Take]:
        """What is known of the file at *path*; None for one that was not read."""
        return self._files[path].take if path in self._files else None

    def finding(self, path: str, index: int) -> Finding:
        """The one that `findings` gives *index* to."""
        found = self._files[path].findings if path in self._files else []
        if not 0 <= index < len(found):
            raise ValueError(f"no finding {index} in that file")
        return found[index]

    def findings(self, path: str) -> Dict[str, Any]:
        """All that was found in a file, the worst first, and how many of each there were:
        of a kind, `checks.MOST_FINDINGS` at the most are kept."""
        c = self._files.get(path)
        return {"findings": self._numbered(self._listed(c)) if c else [],
                "totals": _totals(c) if c else {}}

    def _ranked(self, c: Checked) -> List[Tuple[int, Finding]]:
        # the order goes by the verdicts, which can change, and the number stays
        place = {id(f): i for i, f in enumerate(c.findings) if f.kind != SKIPPED}
        return [(place[id(f)], f) for f in c.ranked(self.verdicts) if id(f) in place]

    def _listed(self, c: Checked) -> List[Tuple[int, Finding]]:
        """`_ranked` for the page. The top of it says what Stop has left undone, so that is
        a line of the file only where nothing worse was found, and no "1 more place"."""
        return [(i, f) for n, (i, f) in enumerate(self._ranked(c)) if not n or f.kind != CUT]

    def _numbered(self, ranked: Sequence[Tuple[int, Finding]]) -> List[Dict[str, Any]]:
        return [{**self._said(f), "index": i} for i, f in ranked]

    def _said(self, f: Finding) -> Dict[str, Any]:
        out = {k: _plain(v) for k, v in dataclasses.asdict(f).items()}
        return {**out, "verdict": f.counts(self.verdicts),
                "label": LABELS.get(f.name, "")}

    # ------------------------------------------------------------ the page

    def summary(self) -> Dict[str, Any]:
        """The top of the page."""
        verdicts = Counter(c.verdict(self.verdicts) for c in self._files.values())
        verdicts[NOT_CHECKED] = len(self._unseen())
        return {"files": sum(verdicts[v] for v in (PASS, *FOUND)), "checks": len(self._ran),
                "seconds": round(self.seconds, 1), "stopped": self.results.stopped,
                "undone": self.results.undone,
                "verdicts": {v: verdicts[v] for v in (PASS, *reversed(FOUND), NOT_CHECKED)},
                "about": [self._said(f) for o in self.results.about.values()
                          for f in o.findings]}

    def _unseen(self) -> List[Tuple[str, str]]:
        """What was not checked, each with the reason."""
        return ([(p, UNSEEN[why]) for p, why in self._lost.items()]
                + [(p, next((f.text for f in c.findings), UNSEEN["nothing"]))
                   for p, c in self._files.items() if c.verdict() == NOT_CHECKED]
                + [(p, UNSEEN["stopped"]) for p in self._late]
                + [(p, UNSEEN["ending"].format(Path(p).suffix.lower())) for p in self._others])

    def _not_run(self, path: str, say: Callable[[str], str]) -> List[str]:
        """The checks that have no answer for the file at *path*, each with the reason."""
        out, c = [], self._files.get(path)
        for check in self._checks if c else ():
            outcome = c.outcomes.get(check.code)
            found = self.results.about.get(check.code, Outcome()).findings
            # with nothing of its own, the reason is the same for all of the files
            if outcome and (outcome.done or outcome.findings):
                own = [f for f in outcome.findings
                       if f.kind in NO_ANSWERS or f.name in NOTHING_SAID]
                # and so it is for a figure that none of them was compared by
                found = own if any(f.kind in NO_ANSWERS for f in own) else [
                    *own, *(f for f in found if f.name in NOTHING_SAID)]
            elif outcome and check.code == Unlike.code and c.soundless:
                found = [c.soundless]           # and was left out for that
            out += [f"{check.code}: {say(f.text)}" for f in found]
        return out

    def _seen(self) -> List[Checked]:
        return [c for c in self._files.values() if c.verdict() != NOT_CHECKED]

    def columns(self) -> List[str]:
        """Those that the checks of this run have something for."""
        there = {column for check in self._ran for column in check.columns}
        return [c for c in survey.COLUMNS if c in there or c not in FIGURES]

    def rows(self, which: str = "all", column: str = "", descending: Optional[bool] = None,
             channels: bool = False) -> Dict[str, Any]:
        """The lines of *which*, one of `filters`, sorted by *column*. Without one the list
        of what was found has the worst first, and any other the order of the files. A
        name goes from A to Z and a figure from the largest down, unless *descending*
        says otherwise; a file that has nothing there comes last both ways. What was not
        checked has no figures, so there only the name sorts, and ``column`` comes back
        blank for any other. ``opens`` is false for what cannot go into the Files list: a
        folder, a file that is gone, or a format that is not read. With *channels* a file
        that has more than one has the cells of each of them under ``each``."""
        columns = self.columns()
        if which not in FILTERS and which not in VERDICTS and which.partition(".")[0] not in (
                "file", *(c.code for c in CHECKS)):
            raise ValueError(f"no filter {which!r}")
        if column and column not in columns:
            raise ValueError(f"no column {column!r}")
        if which == NOT_CHECKED and column != "File":
            column = ""
        if descending is None:
            descending = bool(column) and column != "File"
        if which == NOT_CHECKED:
            blank = [""] * (len(columns) - 1)
            never = {*self._lost, *self._others}
            rows = [self._line(path, NOT_CHECKED, why, [self.names[path], *blank],
                               opens=path not in never) for path, why in self._unseen()]
            rows = rows[::-1] if descending else rows
        else:
            picked = [c for c in self._seen() if which in self._under(c)]
            shown = {c.take.path: self._shown(c) for c in picked}
            if not column and which == "found":
                picked.sort(key=lambda c: FOUND.index(c.verdict(self.verdicts)))
            elif column == "File":
                picked = picked[::-1] if descending else picked
            elif column:
                order = survey.sort_rows(list(shown.values()), survey.COLUMNS.index(column),
                                         descending)
                picked = [self._files[r.path] for r in order]
            rows = [self._row(c, shown[c.take.path], columns) for c in picked]
            if channels:
                for row in rows:
                    path = row["path"]
                    if path not in self._channels:
                        self._channels[path] = self._each(path, shown[path], columns)
                    row["each"] = self._channels[path]
        return {"which": which, "column": column, "descending": descending,
                "filters": self.filters(), "columns": columns, "rows": rows}

    def _under(self, c: Checked) -> set:
        """The filters that have *c* in them. One that was not compared with the others is
        not unlike them, and one too short to look for a change has none: what only says that
        there is no answer, `ASIDE`, has a filter of its own alone."""
        verdict = c.verdict(self.verdicts)
        found = [f for f in c.findings if f.kind != SKIPPED]
        return {"all", verdict, *(["found"] if verdict in FOUND else []), *(f.name for f in found),
                *(f.check for f in found if f.name not in ASIDE
                  and (f.check != Unlike.code or f.kind in Unlike.SHOWS))}

    def filters(self) -> List[Dict[str, Any]]:
        """What the list can be narrowed to in this run, with how many files it has then."""
        counts = Counter(name for c in self._seen() for name in self._under(c))
        counts[NOT_CHECKED] = len(self._unseen())
        # one of a kind stands under the name of its check, even where that has no file
        named = {name.partition(".")[0] for name, files in counts.items() if files}
        labels = {"all": FILTERS["all"], "found": FILTERS["found"],
                  **{v: VERDICTS[v] for v in (*FOUND, PASS, NOT_CHECKED)}, "file": FILTERS["file"],
                  **{f"file.{k}": kind.label for k, kind in FILE_KINDS.items()}}
        for check in self._checks:
            labels[check.code] = check.title
            labels.update({f"{check.code}.{k}": kind.label for k, kind in check.kinds.items()})
        return [{"which": which, "label": label, "files": counts[which]}
                for which, label in labels.items() if counts[which] or which in named]

    @staticmethod
    def _line(path: str, verdict: str, text: str, cells: List[str], **rest) -> Dict[str, Any]:
        return {"path": path, "name": cells[0], "verdict": verdict, "text": text, "detail": "",
                "finding": None, "label": "", "start": None, "more": 0, "seconds": None,
                "channel": None, "channels": None, "cells": cells, "opens": True, "unlike": {},
                **rest}

    def _row(self, c: Checked, shown: survey.SurveyRow, columns: Sequence[str]) -> Dict[str, Any]:
        ranked, listed = self._ranked(c), self._listed(c)
        total = sum(_totals(c).values()) - (len(ranked) - len(listed))
        index, first = next(iter(listed), (None, None))
        path, info = c.take.path, c.take.info
        cells = dict(zip(survey.COLUMNS, survey.cells(shown, self.names[path])))
        for column, figure in FIGURES.items():
            if figure not in self._values[path]:
                cells[column] = ""
        if info is None:
            cells["Rate"] = cells["Seconds"] = ""
        #: by the place of the cell, what `Unlike` has to say of it
        unlike = {columns.index(Unlike.SHOWS[f.kind]): {
            "finding": i, "text": f.text, "label": LABELS[f.name]} for i, f in listed
            if f.check == Unlike.code and Unlike.SHOWS.get(f.kind) in columns}
        return self._line(path, c.verdict(self.verdicts), first.text if first else "",
                          [cells[column] for column in columns], finding=index,
                          detail=first.detail if first else "",
                          label=LABELS.get(first.name, "") if first else "",
                          start=_plain(first.start) if first else None,
                          channel=first.channel if first else None,
                          channels=info.channels if info else None, unlike=unlike,
                          more=max(total - 1, 0), seconds=info.duration if info else None)

    def _each(self, path: str, shown: survey.SurveyRow,
              columns: Sequence[str]) -> List[List[str]]:
        """The cells of every channel of a file with more than one: blank where there is a
        figure of the average alone, or of the whole file."""
        suffix, out, row = "_by_channel", [], dataclasses.replace(shown)
        each = {k[:-len(suffix)]: v for k, v in self._values[path].items() if k.endswith(suffix)}
        for figures in zip(*each.values()):
            own = dict(zip(each, figures))
            if "band_edge_hz" in own:
                own.update(band_limited=math.isfinite(own["band_edge_hz"]), source_rates=())
            vars(row).update(own)
            cells = dict(zip(survey.COLUMNS, survey.cells(row, "")))
            out.append([cells[c] if FIGURES.get(c) in own else "" for c in columns])
        return out

    def _shown(self, c: Checked) -> survey.SurveyRow:
        """*c* as the table has it, by what was judged: the clipped samples of all the
        channels, and the seam as `Join` measures it. What was not measured has no place
        in the order of its column."""
        values = self._values[c.take.path]
        row = self._measured(c)
        row.error, row.problems = "", [""] * sum(_totals(c).values())
        if not c.take.info:
            row.sr = row.seconds = math.nan
        row.clipped = sum(values.get("clipped_by_channel") or [values.get("clipped", math.nan)])
        join = c.outcomes.get("join")
        row.join_ratio = values.get("seam_ratio", math.nan) if join and join.done else math.nan
        row.repeats = any(f.name == "join.again" for f in c.findings)
        return row

    # -------------------------------------------- the columns of the survey

    def _measured(self, c: Checked) -> survey.SurveyRow:
        """*c* with every figure that the checks that ran have measured."""
        path, take = c.take.path, c.take
        row = survey.SurveyRow(path, str(Path(path).parent), **{
            k: v for k, v in self._values[path].items() if k in _ROW})
        if take.modified is not None:
            row.modified = take.modified
        if take.info:
            row.sr, row.seconds = take.info.sr, take.info.duration
        row.error = next((f.text for f in c.problems if f.kind in NOT_READ), "")
        return row

    def measured(self) -> List[survey.SurveyRow]:
        """The files for the spectra of the folders and the timeline."""
        return [self._measured(c) for c in self._seen()]

    def flagged(self, path: str) -> bool:
        """Whether the timeline puts a ring on the file."""
        return self._files[path].verdict(self.verdicts) in FOUND

    # ------------------------------------------------------------- to files

    def save(self, folder: str, outputs: Sequence[str], say: Callable[[str], str] = str,
             tick: Callable[[int, int, str], None] = lambda *at: None,
             halt: Callable[[], None] = lambda: None) -> Dict[str, Any]:
        """Write *outputs*, names from FILES, into *folder*. With any of their names taken,
        all of them get ``_2``, or the next number that is free. *say* translates; *tick*
        and *halt* are as for a `Check`. Stopped or failed, it leaves nothing there.

        Gives the names under ``written``; the recordings that are not as they were
        checked any more under ``changed`` and those that are not there under ``gone``,
        (how many, the first few names); in the same way the others that are missing from
        the SHA256 list, under ``unread`` and ``unseen``, as `write_sums` has them; a
        sentence for all that a stop left out of it, under ``notes``; and the folder that
        the names in the files start from under ``base``, with ``sums_base`` for those in
        the SHA256 list.

        :raises OSError: when it cannot be written."""
        writers = {"survey.csv": lambda path: self._write_files(path, say),
                   "survey_folders.csv": self._write_folders,
                   "survey_findings.csv": lambda path: self._write_findings(path, say, halt)}
        wanted = [name for o in FILES if o in outputs for name in FILES[o]]

        def free() -> Dict[str, Path]:
            return next(names for names in (
                {n: Path(folder, n if k == 1 else f"{Path(n).stem}_{k}{Path(n).suffix}")
                 for n in wanted} for k in itertools.count(1))
                if not any(p.exists() for p in names.values()))
        parts = {name: path.with_name(path.name + ".part") for name, path in free().items()}
        there, left, out = [], {}, {"base": self.base}
        try:
            for name, part in parts.items():
                halt()
                if name in writers:
                    writers[name](str(part))
                else:
                    left = write_sums(str(part), [c.take for c in self._files.values()], tick,
                                      halt, base=self.base, known={
                                          p: v["sha256"] for p, v in self._values.items()
                                          if "sha256" in v})
                    out["sums_base"] = sums_from(str(part), sorted(
                        self._files.keys() - left.keys()), self.base)
            since = self._since(halt)
            final = free()              # again: the sums can take minutes
            for name, part in parts.items():
                if part.exists():       # with nothing to list, there is no list
                    os.replace(part, final[name])
                    there.append(final[name])
        except BaseException:
            for path in (*parts.values(), *there):
                path.unlink(missing_ok=True)
            raise
        told = {path for paths in since.values() for path in paths}
        for path, why in left.items():
            if path not in told:
                since[why].append(path)
        return {**out, "written": [path.name for path in there],
                "notes": [NOT_LISTED.format(len(self._late))]
                if self._late and "sums_base" in out else [],
                **{how: (len(paths), [self.names[p] for p in paths[:NAMED]])
                   for how, paths in since.items()}}

    def _since(self, halt: Callable[[], None]) -> Dict[str, List[str]]:
        """What has become of the files since they were checked. None is read, or it would
        take as long as the check. Of one that could not be read then nobody knows."""
        since: Dict[str, List[str]] = {"changed": [], "gone": [], "unread": [], "unseen": []}
        for path, c in self._files.items():
            halt()
            if c.take.modified is None:
                continue
            try:
                if not as_checked(c.take):
                    since["changed"].append(path)
            except OSError:
                since["gone"].append(path)
        return since

    def _folder(self, path: str) -> str:
        """The folder that *path* is counted in: its own when it is one that would not open,
        which is not one file more in the one that it is in."""
        return path if self._lost.get(path) in ("shut", "bare") else str(Path(path).parent)

    def _write_files(self, path: str, say: Callable[[str], str]) -> None:
        fields = [*survey.CSV_FIELDS, *ADDED]
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(fields)
            for c in self._seen():
                values = {**self._values[c.take.path], "verdict": c.verdict(self.verdicts),
                          "not_run": "; ".join(self._not_run(c.take.path, say))}
                if c.take.info:
                    values["channels"] = c.take.info.channels
                for k in [k for k in values if k.endswith("_by_channel")]:
                    # + 0 for the -0.0 of a peak right under full scale. Excel would take what
                    # begins with a minus for a formula, and show -3.0 -15.4 as -18.4
                    text = " ".join(str(round(v, 3) + 0) for v in values[k])
                    values[k] = f" {text}" if text.startswith("-") else text
                there = {"path", "folder", "error", *values,
                         *(["sr", "seconds"] if c.take.info else []),
                         *(["modified"] if c.take.modified is not None else [])}
                old = zip(survey.CSV_FIELDS, survey.csv_line(self._measured(c)))
                w.writerow([v if k in there else "" for k, v in old]
                           + [values.get(k, "") for k in ADDED])
            for file, why in self._unseen():
                line = {"path": file, "folder": self._folder(file), "verdict": NOT_CHECKED,
                        "not_run": "; ".join(self._not_run(file, say)) or say(why)}
                w.writerow([line.get(k, "") for k in fields])

    def _write_folders(self, path: str) -> None:
        there = {name for values in self._values.values() for name in values}
        verdicts = {}
        for c in self._seen():
            verdicts.setdefault(str(Path(c.take.path).parent), Counter())[
                c.verdict(self.verdicts)] += 1
        for file, _ in self._unseen():
            verdicts.setdefault(self._folder(file), Counter())[NOT_CHECKED] += 1
        added = (*FOUND, PASS, NOT_CHECKED)
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, ["folder", "files", "failed", *survey.FILTERS,
                                   *(VERDICTS[v] for v in added)])
            w.writeheader()
            for line in survey.folder_summary(self.measured()):
                line.update({k: "" for k, names in COUNTED.items() if not there & set(names)})
                counts = verdicts.pop(line["folder"])
                w.writerow({**line, **{VERDICTS[v]: counts[v] for v in added}})
            for folder, counts in verdicts.items():         # where no file was checked
                w.writerow({"folder": folder, "files": 0, "failed": 0,
                            VERDICTS[NOT_CHECKED]: counts[NOT_CHECKED]})

    def _write_findings(self, path: str, say: Callable[[str], str],
                        halt: Callable[[], None]) -> None:
        def line(name: str, f: Mapping[str, Any]) -> Dict[str, Any]:
            channel = None if f["channel"] is None else f["channel"] + 1
            return {**{k: f[k] for k in LISTED if k in f}, "file": name, "channel": channel,
                    "other": _cell(self.names.get(f["other"], f["other"])),
                    "text": _cell(say(f["text"]))}
        with open(path, "w", newline="", encoding="utf-8-sig") as out:
            w = csv.DictWriter(out, LISTED)
            w.writeheader()
            for c in self._seen():
                halt()
                file = c.take.path
                name, found = _cell(self.names[file]), self._numbered(self._ranked(c))
                w.writerows(line(name, f) for f in found)
                kept = Counter((f["check"], f["kind"], f["verdict"]) for f in found)
                for (check, kind, verdict), n in kept.items():
                    more = _totals(c)[f"{check}.{kind}"] - n
                    if more:
                        w.writerow({"file": name, "verdict": verdict, "check": check,
                                    "kind": kind, "value": more, "text": say(MORE.format(more))})
            w.writerows(line("", f) for f in self.summary()["about"])
            w.writerows({"file": _cell(self.names[file]), "verdict": NOT_CHECKED, "text": say(why)}
                        for file, why in self._unseen())


def _totals(c: Checked) -> Dict[str, int]:
    """How many of each finding there were in *c*, with those that were not kept."""
    return {**Counter(f.name for f in c.findings if f.kind != SKIPPED),
            **{f"{code}.{kind}": n for code, o in c.outcomes.items()
               for kind, n in o.totals.items()}}


__all__ = ["FOUND", "UNSEEN", "NOT_LISTED", "FILTERS", "MORE", "FILES", "ADDED", "LISTED",
           "Report"]
