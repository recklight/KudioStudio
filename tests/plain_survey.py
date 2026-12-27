# -*- coding: utf-8 -*-
"""A folder measured the plain way: every file read whole and all of it in one row, with
the measures called one after the other. The checks read a long file in parts and put
the parts together, and their figures are held against these."""
from __future__ import annotations

import csv
import os
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import numpy as np

import kudio
from kudiostudio.tools.survey import (CSV_FIELDS, SurveyRow, csv_line, join, take_spectrum,
                                      voice_share)


def survey_file(path: str, *, clip_run: int = 3, lines: bool = True, voice: bool = False
                ) -> Tuple[SurveyRow, Optional[np.ndarray]]:
    """The row for *path*, and its samples for the join with the next file;
    a row with *error* set when the file will not load, or holds nothing the
    measures can take, as one with no samples in it."""
    row = SurveyRow(path=str(path), folder=str(Path(path).parent))
    try:
        return row, _measure(row, clip_run, lines, voice)
    except Exception as e:  # noqa: BLE001 - one bad file is a row, not a stop
        row.error = f"{type(e).__name__}: {e}"
        return row, None


def _measure(row: SurveyRow, clip_run: int, lines: bool, voice: bool) -> np.ndarray:
    """Fill *row* in from its file, and return the file's samples."""
    row.modified = os.stat(row.path).st_mtime
    y, sr = kudio.file_load(row.path, sr=None, mono=True)
    y = np.asarray(y, dtype=np.float32)
    row.sr, row.seconds = int(sr), len(y) / sr
    report = kudio.audio_report(y, sr, clip_run=clip_run)
    row.peak_dbfs = report.peak_dbfs
    row.rms_dbfs = report.rms_dbfs
    row.clipped = int(report.clipped_samples)
    row.full_scale = int(report.full_scale_samples)
    row.grid_bits = float(report.grid_bits)
    row.band_limited = bool(report.band_limited)
    row.band_edge_hz = float(report.band_edge_hz)
    row.source_rates = tuple(report.source_rates)
    row.problems = list(report.problems())
    finite = not report.non_finite_samples
    if lines and finite:
        found = kudio.tonal_lines(y, sr)
        row.lines = len(found.lines)
        if found.strongest is not None:
            row.strongest_hz = found.strongest.hz
        if found.combs:
            row.comb_hz = found.combs[0].fundamental_hz
    if voice and finite and len(y) >= sr // 10:
        row.voice, row.voice_control = voice_share(y, sr)
    if finite:
        row.spectrum = take_spectrum(y, sr)
    return y


def run_survey(files: Sequence[str], *, clip_run: int = 3, lines: bool = True,
               voice: bool = False, seams: bool = False) -> List[SurveyRow]:
    """Every file of *files*, in order. The join is taken between neighbours
    in the same folder at the same rate."""
    rows: List[SurveyRow] = []
    last: Optional[Tuple[str, int, np.ndarray]] = None
    for path in files:
        row, y = survey_file(path, clip_run=clip_run, lines=lines, voice=voice)
        if seams and y is not None and len(y):
            if last is not None and last[0] == row.folder and last[1] == row.sr:
                row.join_ratio, row.repeats = join(last[2], y)
            # the end of this file is all the next one needs
            last = (row.folder, row.sr, y[-4 * 1024 * 1024:])
        elif y is None:
            last = None
        rows.append(row)
    return rows


def write_csv(rows: Sequence[SurveyRow], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(CSV_FIELDS)
        w.writerows(map(csv_line, rows))
