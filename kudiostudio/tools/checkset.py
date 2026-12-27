# -*- coding: utf-8 -*-
"""A set of checks: which are ticked, how each is set, what the user made of the
findings, and what is to be saved after a run.

The page sends it to run, and saves it to use again on the next folder. It is
the same thing both times, a plain dict:

    {"kudiostudio_checks": 1,
     "checks": {"level": {"version": 1, "settings": {"clip_run": "3"}}},
     "verdicts": {"level.clipped": "unusable"},
     "outputs": ["csv", "findings", "sha256"]}

A check that is not in it is not ticked. The names are those of
`kudiostudio.tools.recordings` and are never translated.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from kudiostudio.tools.checks import FILE_KINDS, LOOK, NOTE, UNUSABLE, Check, Kind
from kudiostudio.tools.recordings import CHECKS

#: what the file says it is, and by which rules it was written
MARK, FORMAT = "kudiostudio_checks", 1
#: a set of checks has a few kilobytes: a larger file is something else, and a
#: recording chosen by mistake can have gigabytes
MOST_BYTES = 1 << 20
#: what can be saved after a run, as the page lists it
OUTPUTS = {"csv": "Figures of every file, and of each folder (CSV)",
           "findings": "Everything that was found (CSV)",
           "sha256": "SHA256 list, to see later whether a file has changed"}
#: what a finding can be made to mean. One that has no answer stays without one
JUDGED = (NOTE, LOOK, UNUSABLE)

#: why a file is no set of checks, or none was saved
WHY = {
    "not one": "This is no saved set of checks.",
    "newer": "This set of checks is from a newer KudioStudio.",
    "not opened": "The file could not be opened.",
    "not saved": "It could not be saved there.",
}
#: and what of a set was passed over
NOTES = {
    "check": "There is no check called {} here, so it was left out.",
    "version": "{} works another way now than when this set was saved, so it can find other "
               "things.",
    "setting": "{} has no setting called {} here, so it was left out.",
    "value": "{}: {} cannot be {} here, so it is {}.",
    "verdict": "What was set for {} is not understood, so it was left out.",
    "output": "{} cannot be saved here, so it was left out.",
}


class NotASet(ValueError):
    """The file is no set of checks; its text is what the page says."""


def kinds() -> Dict[str, Kind]:
    """Everything that can be found, by the name that `Finding.name` gives it."""
    return {**{f"file.{k}": kind for k, kind in FILE_KINDS.items()},
            **{f"{c.code}.{k}": kind for c in CHECKS for k, kind in c.kinds.items()}}


def standard() -> Dict[str, Any]:
    """What is ticked when the page opens."""
    return packed([c() for c in CHECKS if c.on])


def packed(checks: Sequence[Check], verdicts: Optional[Mapping[str, str]] = None,
           outputs: Sequence[str] = (), paths: bool = False) -> Dict[str, Any]:
    """*checks* as a set. The files that they are set to are in it with *paths*."""
    out: Dict[str, Any] = {}
    for check in checks:
        saved = check.saved()
        out[check.code] = {"version": saved["version"],
                           "settings": dict(check.settings) if paths else saved["settings"]}
    return {MARK: FORMAT, "checks": out, "verdicts": dict(verdicts or {}),
            "outputs": list(outputs)}


def made(setup: Mapping[str, Any]) -> List[Check]:
    """The checks of *setup*, new ones, in the order of the page.

    :raises ValueError: for one that there is not, or a setting that it cannot have."""
    asked = setup.get("checks") or {}
    unknown = sorted(set(asked) - {c.code for c in CHECKS})
    if unknown:
        raise ValueError(f"no check called {', '.join(unknown)}")
    return [c(asked[c.code].get("settings")) for c in CHECKS if c.code in asked]


def judged(verdicts: Mapping[str, str]) -> Dict[str, str]:
    """*verdicts* once each of them was looked at.

    :raises ValueError: for a finding that there is not, or a verdict that it cannot have."""
    for name, verdict in verdicts.items():
        if not _can_be(name, verdict):
            raise ValueError(f"{name} cannot be {verdict}")
    return dict(verdicts)


def _can_be(name: str, verdict: Any) -> bool:
    kind = kinds().get(name)
    return kind is not None and kind.verdict in JUDGED and verdict in JUDGED


def save(path: str, setup: Mapping[str, Any], source: Sequence[str] = (),
         paths: bool = False) -> None:
    """Write *setup* to *path*. With *paths* it has the files that the checks are set to,
    and *source*, the folders that were chosen: they have the user's own name in them more
    often than not.

    :raises OSError: when it cannot be written."""
    out = packed(made(setup), judged(setup.get("verdicts") or {}),
                 [o for o in OUTPUTS if o in (setup.get("outputs") or ())], paths)
    if paths and source:
        out["source"] = list(source)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(out, indent=2, ensure_ascii=False) + "\n")


def load(path: str) -> Tuple[Dict[str, Any], List[str]]:
    """The set at *path*, as `read` gives it.

    :raises OSError: when the file cannot be read.
    :raises NotASet: when it is something else."""
    with open(path, "rb") as f:
        data = f.read(MOST_BYTES + 1)
    try:
        setup = json.loads(data.decode("utf-8-sig")) if len(data) <= MOST_BYTES else None
    except (ValueError, RecursionError):
        setup = None
    return read(setup)


def read(setup: Any) -> Tuple[Dict[str, Any], List[str]]:
    """*setup*, which was saved some time ago, and a sentence for each thing in it that this
    version does not know. Those are left out, or set as they are by default, and the rest
    is used.

    :raises NotASet: when it is something else."""
    if not isinstance(setup, dict) or not isinstance(setup.get(MARK), int):
        raise NotASet(WHY["not one"])
    if setup[MARK] > FORMAT:
        raise NotASet(WHY["newer"])
    notes: List[str] = []
    checks, known = [], {c.code: c for c in CHECKS}
    for code, saved in _dict(setup, "checks").items():
        if code not in known or not isinstance(saved, dict):
            notes.append(NOTES["check"].format(code))
            continue
        if saved.get("version") != known[code].version:
            notes.append(NOTES["version"].format(known[code].title))
        checks.append(known[code](_settings(known[code], _dict(saved, "settings"), notes)))
    verdicts = {}
    for name, verdict in _dict(setup, "verdicts").items():
        if _can_be(name, verdict):
            verdicts[name] = verdict
        else:
            notes.append(NOTES["verdict"].format(name))
    outputs = setup.get("outputs")
    outputs = outputs if isinstance(outputs, list) else []
    notes += [NOTES["output"].format(o) for o in outputs if o not in tuple(OUTPUTS)]
    out = packed(checks, verdicts, [o for o in OUTPUTS if o in outputs], paths=True)
    source = setup.get("source")
    if isinstance(source, list) and source and all(isinstance(p, str) for p in source):
        out["source"] = source
    return out, notes


def _dict(of: Mapping[str, Any], name: str) -> Dict[str, Any]:
    return of[name] if isinstance(of.get(name), dict) else {}


def _settings(check: type, saved: Mapping[str, Any], notes: List[str]) -> Dict[str, Any]:
    """The *saved* settings that *check* can have."""
    out, params = {}, {p.name: p for p in check.params if p.kind != "note"}
    for name, value in saved.items():
        if name not in params:
            notes.append(NOTES["setting"].format(check.title, name))
            continue
        param = params[name]
        try:
            out[name] = param.coerce(value)
        except (TypeError, ValueError, OverflowError):
            out[name] = param.coerce(None)
        if out[name] != value and str(out[name]) != str(value):
            notes.append(NOTES["value"].format(check.title, param.label or param.text, value,
                                               out[name]))
    return out


def with_ending(path: str, ending: str) -> str:
    """*path*, ending in *ending*. The .5 of ``day 1.5`` is no ending."""
    return path if path.lower().endswith(ending) else path + ending


__all__ = ["MARK", "FORMAT", "OUTPUTS", "JUDGED", "WHY", "NOTES", "NotASet", "kinds",
           "standard", "packed", "made", "judged", "save", "load", "read", "with_ending"]
