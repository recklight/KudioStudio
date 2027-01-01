# -*- coding: utf-8 -*-
"""Everything the page can ask for, in one object.

`Studio` holds the session, the player and the analysis settings, and its
`command` methods are what the page calls, by name, through the local server.
So are those of its parts -- the edit commands, the markers -- and of every
tool panel, under the panel's id. Changes go back to the page as events: the
session's signals and the player's end are turned into small JSON messages on
an `EventHub`, which the server streams to every page that is listening.

All of it runs on the server's request threads, so one lock covers the
session and the player. The analysis image is computed outside it, from a
copy of the reference to the audio taken under it -- edits replace the array
rather than writing into it, so the copy cannot change underneath.
"""
from __future__ import annotations

import json
import logging
import math
import os
import queue
import threading
import weakref
import webbrowser
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

import kudio
from kudiostudio import __version__, i18n, plugins
from kudiostudio.i18n import system_language
from kudiostudio.measure import TRUE_PEAK_WARN_DBTP, measure
from kudiostudio.session import AudioSession, RecordingError
from kudiostudio.tools.checks import trouble
from kudiostudio.tools.manifest import is_manifest
from kudiostudio.web import analysis
from kudiostudio.web.commands import command, commands_of
from kudiostudio.web.editing import Editing
from kudiostudio.web.jobs import Jobs
from kudiostudio.web.markers import Markers
from kudiostudio.web.monitor import LiveMonitor
from kudiostudio.web.options import Options
from kudiostudio.web.panels import ORDER, PANEL_CLASSES, rail
from kudiostudio.web.player import Player

log = logging.getLogger(__name__)

#: A duration change below this is the same clip. A step that works in frames
#: or resamples can hand back a few milliseconds more or less than it was
#: given, and treating that as a new clip would reset the colour scale after
#: every denoise, which is when it is wanted kept. The page holds its zoom and
#: amplitude axis by the same rule (main.js, SAME_CLIP_S).
SAME_CLIP_S = 0.05

#: what the open dialog lists: what `kudio.file_load` reads, which is what
#: soundfile reads. That has no AAC, so no .m4a
AUDIO_TYPES = ("Audio files (*.wav;*.flac;*.ogg;*.mp3;*.aiff;*.aif)",
               "All files (*.*)")

#: the endings a folder given to `open_files` is searched for, the ones the
#: open dialog lists
AUDIO_SUFFIXES = (".wav", ".flac", ".ogg", ".mp3", ".aiff", ".aif")

#: and the endings of other recordings, which a folder can hold and is not searched for
OTHER_SUFFIXES = (".m4a", ".mp4", ".aac", ".wma", ".opus", ".oga", ".amr", ".3gp", ".webm",
                  ".mka", ".w64", ".rf64", ".caf", ".au", ".snd", ".aifc", ".mp2", ".ape",
                  ".wv", ".ac3", ".dsf", ".dff", ".voc", ".sph", ".raw", ".pcm")

#: the dialogs `choose_path` can show
PATH_KINDS = ("open", "open_many", "save", "folder")


def _hidden(path: Path) -> bool:
    """Whether *path* is no recording for all its name says: the ``._take.wav``
    a Mac leaves beside every take.wav, or one that was thrown away. Windows keeps
    a folder of its own on every drive, and lets nobody in."""
    return any(step.startswith(".") or step.upper() in (
        "$RECYCLE.BIN", "SYSTEM VOLUME INFORMATION") for step in path.parts)


def expand_paths(paths: Sequence[str]) -> Tuple[List[str], List[str]]:
    """*paths* with each folder replaced by the audio files under it, sorted,
    and each pattern (``*``, ``?``, ``[``) by the files it matches; and the
    folders and patterns that came to nothing.

    The shell on Windows passes a pattern on as it is, and a few hundred
    takes named in full run past the 32767 characters a command line holds,
    so a folder or a pattern is how a corpus gets in. A path that is there
    as it stands is no pattern, whatever is in it: ``take [1].wav``.
    """
    import glob

    out: List[str] = []
    empty: List[str] = []
    for p in paths:
        if any(c in p for c in "*?[") and not Path(p).exists():
            found = sorted(f for f in glob.glob(p, recursive=True) if Path(f).is_file())
        elif Path(p).is_dir():
            found = sorted(str(f) for f in Path(p).rglob("*")
                           if f.suffix.lower() in AUDIO_SUFFIXES and f.is_file()
                           and not _hidden(f.relative_to(p)))
        else:
            out.append(p)
            continue
        out.extend(found)
        if not found:
            empty.append(p)
    return out, empty


def recordings_in(folder: str, tell: Callable[[int], None] = lambda files: None,
                  ) -> Tuple[List[str], List[str], List[str]]:
    """The audio files under *folder*, as `expand_paths` has them; the recordings there with
    another ending; and the folders that would not open. Of the last two it does not say a
    word, and nobody would know that they were not looked at. *tell* is called at each folder
    with how many files there are so far, and stops it all by raising."""
    files, others, shut = [], [], []
    for at, folders, names in os.walk(folder, onerror=lambda e: shut.append(e.filename)):
        tell(len(files))
        folders[:] = [name for name in folders if not _hidden(Path(name))]
        for path in (Path(at, name) for name in names if not _hidden(Path(name))):
            if path.suffix.lower() in AUDIO_SUFFIXES:
                files.append(str(path))
            elif path.suffix.lower() in OTHER_SUFFIXES:
                others.append(str(path))
    return files, others, shut


#: the user guide; its Chinese pages are under zh-TW/ (mkdocs.yml)
GUIDE_URL = "https://recklight.github.io/KudioStudio/"


class EventHub:
    """Fan-out of events to every listening page, one queue each."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._queues: List[queue.Queue] = []

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=1000)
        with self._lock:
            self._queues.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._queues:
                self._queues.remove(q)

    def publish(self, kind: str, **data: Any) -> None:
        event = {"type": kind, **data}
        with self._lock:
            targets = list(self._queues)
        for q in targets:
            try:
                q.put_nowait(event)
            except queue.Full:
                # a page that stopped reading; it will resync from `state`
                log.debug("event queue full, dropping %s", kind)


#: the Files and Markers column, in CSS pixels: how wide it starts, and how
#: narrow and how wide it may be dragged. Under 200 the buttons of Markers
#: wrap; over 640 the plots get too little of a small window
SIDEBAR_WIDTH = 232
SIDEBAR_WIDTHS = (200, 640)


def sidebar_width(value) -> int:
    """*value* as the column's width: a whole number of pixels, held to
    SIDEBAR_WIDTHS. ValueError for what is not a finite number."""
    if isinstance(value, bool):
        raise ValueError("the width is a number of pixels")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("the width is a number of pixels")
    low, high = SIDEBAR_WIDTHS
    return int(round(min(max(value, low), high)))


def config_dir() -> Path:
    """Where the window keeps its settings between runs."""
    base = os.environ.get("APPDATA") or os.environ.get("XDG_CONFIG_HOME") \
        or str(Path.home() / ".config")
    return Path(base) / "Kudio" / "KudioStudio"


class Prefs:
    """A small JSON file of settings that outlive a run."""

    def __init__(self, path: Optional[Path] = None):
        self.path = path or (config_dir() / "window.json")
        try:
            self._data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(self._data, dict):
                self._data = {}
        except (OSError, ValueError):
            self._data = {}

    def get(self, key: str, default=None):
        return self._data.get(key, default)

    def set(self, key: str, value) -> None:
        self._data[key] = value
        self._write()

    def clear(self) -> None:
        """Forget everything saved: ``kudiostudio --reset``."""
        self._data = {}
        self._write()

    def _write(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._data, indent=2,
                                            ensure_ascii=False), encoding="utf-8")
        except OSError as e:
            log.warning("settings not saved: %s", e)


def shown_names(paths: Sequence[str]) -> List[str]:
    """Each file's name for the Files list, with as many of its folders in
    front as it takes to tell it from another of the same name. A test set
    holds clean/spk1_01.wav and noisy/spk1_01.wav, and two lines that both
    read spk1_01.wav are an easy way to pick the wrong reference."""
    parts = [Path(p).parts for p in paths]
    depth = [1] * len(parts)
    while True:
        # a root part ends in its separator, C:\ or /, and the join adds one
        shown = ["/".join(part.rstrip("\\/") for part in q[-d:])
                 for q, d in zip(parts, depth)]
        times = Counter(shown)
        grow = [i for i, s in enumerate(shown) if times[s] > 1 and depth[i] < len(parts[i])]
        if not grow:
            return shown
        for i in grow:
            depth[i] += 1


def writable(folder: str) -> bool:
    """Whether a file can be made in *folder*. Tried rather than asked:
    on Windows os.access reads only the read-only attribute, and a share
    mounted read-only, or a folder whose rights forbid writing, has none."""
    import tempfile
    try:
        with tempfile.TemporaryFile(dir=folder):
            return True
    except OSError:
        return False


def _lu(value: float) -> str:
    """A loudness difference to 0.1 LU, signed. Rounded first and then
    added to 0.0, so that a gap of nothing, or of -0.04, reads +0.0 rather
    than -0.0."""
    return f"{round(value, 1) + 0.0:+.1f}"

class Studio:
    """The window's back end: one session, one player."""

    def __init__(self, prefs: Optional[Prefs] = None,
                 language: Optional[str] = None):
        self.prefs = prefs if prefs is not None else Prefs()
        self.language = i18n.normalize(language or self.prefs.get("language")
                                       or system_language())
        # this process has one window, so `tr` follows its language and
        # `translate` never has to swap tables
        i18n.load(self.language)
        self.events = EventHub()
        self.lock = threading.RLock()
        self.session = AudioSession()
        self.player = Player(on_finished=self._on_finished,
                             on_failed=self._on_play_failed)
        self.jobs = Jobs(self)
        saved = self.prefs.get("analysis") or {}
        try:
            self.settings = analysis.Settings(**saved).checked()
        except (TypeError, ValueError):
            self.settings = analysis.Settings()
        try:
            self.sidebar_width = sidebar_width(self.prefs.get("sidebar_width", SIDEBAR_WIDTH))
        except (TypeError, ValueError):
            self.sidebar_width = SIDEBAR_WIDTH
        self.files: List[str] = []
        #: bumped when the list changes; a state that leaves the list out
        #: says which list the page should still have
        self.files_version = 0
        #: folders a save dialog was kept out of, said once each
        self._unwritable: set = set()
        self._files_pushed = -1
        #: the status bar's line, in English, and whether it is a warning: to be
        #: said again in another language, or to a page that comes later
        self._said: Tuple[str, bool] = ("", False)
        #: bumped whenever the plots are to show another array, so the page
        #: can tell a reply about the audio it has from one about the audio
        #: before an edit. See `_sync_version`.
        self.version = 0
        self._shown: Optional[weakref.ref] = None
        self.playhead = 0.0
        self.loop = False
        self.selection_only = True
        self.gain_db = 0.0
        #: start and end of what was last played, for loop and for the
        #: playhead going back after playback runs out
        self.segment: Tuple[float, float] = (0.0, 0.0)
        #: a panel's rendered audio being auditioned: (y, sr, t0, panel id).
        #: Loops until something else claims playback.
        self._preview: Optional[Tuple[np.ndarray, int, float, str]] = None
        #: a curve a panel drew over the spectrogram, {"times", "hz"}, in
        #: seconds on the clip's timeline and Hz (None where there is none)
        self._overlay: Optional[Dict] = None
        #: the edit it was measured on, and what the page was last sent
        self._overlay_on: Optional[weakref.ref] = None
        self._overlay_sent: Optional[Dict] = None
        #: open and save dialogs, when there is a window to show them
        self.dialogs = None
        #: closes that window; its closing event still waits for jobs, and
        #: has the page ask about unsaved audio
        self.close_window: Optional[Callable[[], None]] = None
        #: when the page was asked to, on `time.monotonic`; None once it has
        #: answered `stay`
        self.quit_asked: Optional[float] = None
        #: it answered that what no file holds may go
        self.quit_anyway = False
        self._image_lock = threading.Lock()
        self._image_key = None
        self._image: Optional[analysis.Image] = None
        #: the colour scale of the last one that was drawn, and what it was drawn of
        self._scale: Optional[Tuple[Any, float, Tuple[float, float]]] = None
        self._levels: Dict[int, Dict] = {}

        self.editing = Editing(self)
        self.markers = Markers(self)
        #: the Settings dialog's values; they set the session's undo depth
        #: and crossfade as they are read
        self.options = Options(self)
        #: the plots while a take is running
        self.monitor = LiveMonitor(self)
        self.panels = [cls(self) for cls in PANEL_CLASSES]
        #: every plugin found, including the ones that were left out
        self.plugins = plugins.discover()
        for plugin in self.plugins:
            if plugin.panel is None:
                continue
            try:
                panel = plugin.panel(self)
                if not panel.id:
                    raise ValueError("it has no id")
                # Inspect is on the rail with no panel behind it, so the
                # panels built so far do not hold every id the rail uses
                if panel.id in ORDER or any(p.id == panel.id for p in self.panels):
                    raise ValueError(f"its id {panel.id!r} is already on the rail")
                # a panel's commands are named after its id, and markers.*
                # and options.* are the window's own
                if panel.id in ("markers", "options"):
                    raise ValueError(f"its id {panel.id!r} names the window's own commands")
                if not panel.script:
                    raise ValueError("it has no script, the module that draws it")
            except Exception as e:  # noqa: BLE001 - one plugin must not stop the window
                plugin.error = f"{type(e).__name__}: {e}"
                log.warning("plugin %s left out -- %s", plugin.name, plugin.error)
                continue
            self.panels.append(panel)
        #: name -> bound method, for every command the page may call
        self.commands: Dict[str, Callable] = commands_of(self)
        self.commands.update(commands_of(self.editing))
        self.commands.update(commands_of(self.markers, "markers."))
        self.commands.update(commands_of(self.options, "options."))
        for panel in self.panels:
            self.commands.update(commands_of(panel, panel.id + "."))

        s = self.session
        s.changed.connect(self._on_changed)
        s.selection_changed.connect(lambda *_: self._push_state())
        s.compare_changed.connect(self._on_compare)
        s.markers_changed.connect(self._push_state)
        s.clipboard_changed.connect(lambda _: self._push_state())
        s.message.connect(self.say)

    # ------------------------------------------------------------- dispatch

    def call(self, name: str, args=(), kwargs=None):
        """Run the command *name* for the page; raises KeyError if there is
        no such command. One that would change the audio during a recording is
        said in the status bar and answered with None."""
        fn = self.commands[name]
        with self.lock:
            try:
                answer = fn(*(args or ()), **(kwargs or {}))
            except RecordingError as e:
                self.say(str(e))
                return None
            # a panel's state is numbered as its events are (WebPanel.publish)
            panel = self.panel(name.partition(".")[0]) if "." in name else None
            if panel is not None and isinstance(answer, dict) and "busy" in answer:
                answer = {**answer, "serial": getattr(panel, "_serial", 0)}
            return answer

    def panel(self, panel_id: str):
        """The panel *panel_id*, or None."""
        return next((p for p in self.panels if p.id == panel_id), None)

    def title_of(self, owner: str) -> str:
        """The title of the panel whose jobs run as *owner*, in the window's
        language, for a sentence to name it: the table holds the sentence
        around a name, not the name in it."""
        panel = self.panel(owner)
        return i18n.translate(panel.title if panel is not None else owner, self.language)

    # ---------------------------------------------------------------- events

    def say(self, text: str, warn: bool = False) -> None:
        """A line for the status bar; with *warn* in the colour of an error."""
        log.info("%s", text)
        self._said = (text, warn)
        self.events.publish("message", **self._line())

    def _line(self) -> Dict:
        """The status bar's line as the page takes it."""
        text, warn = self._said
        return {"text": i18n.translate(text, self.language), **({"warn": True} if warn else {})}

    def _push_state(self) -> None:
        # the list goes out when it has changed since the last push: a few
        # thousand files are half a megabyte, and the page keeps the last one
        self.events.publish("state", state=self.state(
            files=self._files_pushed != self.files_version))
        self._files_pushed = self.files_version

    def _sync_version(self) -> None:
        """Bump the version if the plots now show a different array.

        Counting the session's `changed` signals is not enough: loading a
        file clears the selection, and announces that, before it announces
        the new audio, so a state pushed in between would carry the new
        audio under the old number. Edits, undo and A/B all swap the array
        rather than writing into it, so its identity is what changed. A weak
        reference, so the old array is not kept alive for this.
        """
        y, _ = self.session.preview() if self.session.has_audio else (None, 0)
        before = self._shown() if self._shown is not None else None
        if y is not before:
            self._shown = weakref.ref(y) if y is not None else None
            self.version += 1

    def _on_changed(self) -> None:
        self.end_preview()          # the audio it was rendered from is gone
        playing = self.player.playing
        self.player.stop()
        self.playhead = 0.0
        if playing:
            self.events.publish("playback", playing=False, position=0.0)
        # whichever panel drew the curve, it was measured on other audio
        self.clear_overlay()
        for panel in self.panels:
            panel.on_session_changed()
        self._push_state()

    def _on_compare(self, on: bool) -> None:
        # rebase playback first: hearing the switch late is what makes an
        # A/B hard to judge
        if self.player.playing and self._preview is None:
            self._play_range(self.player.position, self.segment[1])
        # a curve measured on the edit is off the plots while they show the
        # original, and back with the edit
        self.sync_overlay()
        self.say(self._compare_message(on))
        self._push_state()

    def _compare_message(self, on: bool) -> str:
        if not on:
            return "A/B — monitoring the edit"
        gap = self.session.loudness_gap()
        if gap is None:
            return ("A/B — the original, level as-is "
                    "(too short to measure loudness)")
        if self.session.loudness_matched:
            return (f"A/B — the original, levelled to the edit "
                    f"({_lu(-gap)} LU applied)")
        return (f"A/B — the original, {_lu(gap)} LU against the edit; "
                f"turn on Match loudness to compare fairly")

    def _on_finished(self, end: float) -> None:
        with self.lock:
            if self.player.playing:         # something else, begun since that one ended
                return
            if self._preview is not None:
                self._replay_preview()      # auditioning loops until stopped
                return
            # running to the end is not a choice of position: go back to the
            # start of what was played, so pressing play again repeats it
            self.playhead = self.segment[0]
            if self.loop and self.session.has_audio:
                self._play_range(*self.segment)
            else:
                self.events.publish("playback", playing=False,
                                    position=self.playhead)

    def _on_play_failed(self, message: str) -> None:
        with self.lock:
            self.end_preview()
            self.events.publish("playback", playing=False, position=self.playhead)
            self.say(f"Playback failed — {message}")

    # ----------------------------------------------------------------- state

    @command
    def state(self, files: bool = True) -> Dict:
        """Everything the page shows that is not the plots' data; with
        *files* False, all but the Files list, whose version says which list
        it is."""
        self._sync_version()
        s = self.session
        selection = s.selection()
        out = {
            "version": self.version,
            "has_audio": s.has_audio,
            "name": s.name,
            "path": str(s.path) if s.path else "",
            "sr": s.sr,
            "duration": s.duration,
            "samples": len(s.y) if s.has_audio else 0,
            "selection": list(selection) if selection else None,
            "can_undo": s.can_undo(),
            "can_redo": s.can_redo(),
            "can_revert": s.original() is not None,
            "can_compare": s.can_compare(),
            "comparing": s.comparing,
            "match_loudness": s.loudness_matched,
            "can_copy": s.can_copy(),
            "can_paste": s.can_paste(),
            "has_history": s.has_history(),
            # no file holds the clip as it is now
            "unsaved": s.has_unsaved_audio(),
            # the file whose name the clip has does, which is what the name is marked by
            "in_its_file": s.in_its_file,
            # replacing the clip loses that, or what a revert has just taken out
            "would_lose": s.would_lose_audio(),
            # the file the clip was opened from, which Save As does not change
            "opened": str(s.origin.path or "") if s.origin else "",
            "crossfade_ms": s.crossfade_ms,
            "files_version": self.files_version,
            "markers": [{"start": m.start, "end": m.end, "label": m.label}
                        for m in s.markers],
            "playing": self.player.playing,
            "previewing": self._preview[3] if self._preview else "",
            "playhead": self.playhead,
            "loop": self.loop,
            "selection_only": self.selection_only,
            "gain_db": self.gain_db,
            "analysis": dict(self.settings.__dict__),
            "call": self.settings.call(),
            "language": self.language,
            "options": dict(self.options.values),
            "sidebar": {"width": self.sidebar_width, "default": SIDEBAR_WIDTH,
                        "min": SIDEBAR_WIDTHS[0], "max": SIDEBAR_WIDTHS[1]},
            "busy": [owner for owner, _ in self.jobs.running()],
            "jobs": dict(self.jobs.running()),
            "monitoring": self.monitor.running,
            "version_info": {"kudiostudio": __version__, "kudio": kudio.__version__},
        }
        if files:
            out["files"] = [{"path": p, "name": name}
                            for p, name in zip(self.files, shown_names(self.files))]
        return out

    @command
    def rail(self) -> List[Dict]:
        """The tool rail's entries, in order."""
        return rail(self.panels)

    # --------------------------------------------------------------- dialogs

    def _last_dir(self) -> str:
        return self.prefs.get("last_dir", "") or str(Path.home())

    def _save_dir(self) -> str:
        """Where a save dialog starts: the output folder Settings names, else
        the folder last saved to, else the one last opened from. One folder
        for both sent every export back into the recordings folder the
        moment the next take there was opened.

        A recordings folder is often one that cannot be written to, a
        read-only copy or a share; a save dialog that starts there fails
        only at the end. So a folder that will not take a file is said
        once and the dialog starts in the home folder instead."""
        chosen = self.options["output_dir"]
        if chosen and Path(chosen).is_dir():
            folder = chosen
        else:
            folder = self.prefs.get("last_save_dir", "") or self._last_dir()
        if Path(folder).is_dir() and not writable(folder):
            if folder not in self._unwritable:
                self._unwritable.add(folder)
                self.say(f"{folder} cannot be written to: the save starts in the home folder. "
                         "Settings → Output folder sets where every save starts.")
            return str(Path.home())
        return folder

    def remember_dir(self, path) -> None:
        """Start the next open dialog in *path*'s folder."""
        self.prefs.set("last_dir", str(Path(path).parent))

    def remember_save_dir(self, path) -> None:
        """Start the next save dialog in the folder *path* was written to."""
        self.prefs.set("last_save_dir", str(Path(path).parent))

    def _show(self, dialog: Callable, *args):
        # the dialog waits for the person, not for this lock
        self.lock.release()
        try:
            return dialog(*args)
        finally:
            self.lock.acquire()

    def _types_shown(self, file_types: Sequence[str]) -> Tuple[str, ...]:
        """*file_types* as the window's dialog has them, in its language."""
        return tuple(i18n.translate(name, self.language) for name in file_types)

    @command
    def choose_path(self, kind: str, title: str = "",
                    file_types: Sequence[str] = (), suggested: str = "") -> Dict:
        """Ask for a path in the window's own dialog.

        *kind* is one of `PATH_KINDS`. *suggested* is a file name, put in
        the folder last saved to (``save``) or last opened from (the rest),
        or a full path. Returns ``{"path": ...}`` -- a list for
        ``open_many``, None when the person cancelled -- or
        ``{"needs_path": True, "suggested": ...}`` when there is no window,
        so the page asks for one itself.

        A folder dialog picks inputs as often as outputs (Batch, the
        corpus panels), so it starts where files are opened from.
        """
        if kind not in PATH_KINDS:
            raise ValueError(f"unknown dialog {kind!r}")
        base = self._save_dir() if kind == "save" else self._last_dir()
        if suggested and Path(suggested).is_absolute():
            start = Path(suggested)
        elif suggested:
            start = Path(base) / suggested
        else:
            start = Path(base)
        if self.dialogs is None:
            return {"needs_path": True, "suggested": str(start)}
        types = self._types_shown(file_types or ("All files (*.*)",))
        if kind == "folder":
            path = self._show(self.dialogs.folder, str(start))
        elif kind == "save":
            path = self._show(self.dialogs.save_file, str(start.parent),
                              start.name, types)
        else:
            chosen = self._show(self.dialogs.open_files,
                                str(start if start.is_dir() else start.parent),
                                types, kind == "open_many")
            path = list(chosen) if kind == "open_many" else (chosen[0] if chosen else None)
        return {"path": path or None}

    # ----------------------------------------------------------------- files

    @command
    def open_dialog(self) -> Dict:
        """Ask for files in the window's own dialog; ``needs_path`` when
        there is no window, so the page asks for a path itself."""
        if self.dialogs is None:
            return {"opened": False, "needs_path": True}
        paths = self._show(self.dialogs.open_files, self._last_dir(),
                           self._types_shown(AUDIO_TYPES), True)
        if not paths:
            return {"opened": False}
        self.open_files(list(paths))
        return {"opened": True}

    @command
    def open_files(self, paths: List[str]) -> Dict:
        """Add *paths* to the file list and open the first.

        A manifest among them goes to the Manifest panel instead: given to
        `kudio.file_load` it only fails as a file that is not audio. A path
        that is not a file stays out of the list, and the status line names
        it: written the way Git Bash writes them (``/c/Users/...``), a few
        thousand paths once filled the list with entries none of which would
        open.
        """
        paths, empty = expand_paths([str(p) for p in paths if str(p).strip()])
        absent = [p for p in paths if not Path(p).is_file()]
        missing = set(absent)                       # a few thousand paths at a time
        paths = [p for p in paths if p not in missing]
        manifests = [p for p in paths if is_manifest(p)]
        paths = [p for p in paths if not is_manifest(p)]
        if manifests:
            # one panel, one manifest: the last one named is the one shown
            self.open_manifest(manifests[-1])
        known = set(self.files)
        for p in paths:
            resolved = str(Path(p).resolve())
            if resolved not in known:
                self.files.append(resolved)
                known.add(resolved)
                self.files_version += 1
        if paths:
            self._open(str(Path(paths[0]).resolve()), len(paths) - 1)
        if empty:
            self.say(f"No audio in {empty[0]}" + (f" and {len(empty) - 1} more" if len(empty) > 1
                                                   else "") + ".")
        if absent:
            # said last, so "Loaded ..." does not take its place on the line
            first = Path(absent[0]).name or absent[0]
            if len(absent) == 1:
                self.say(f"Not found: {first} — left out of the Files list.")
            else:
                self.say(f"Not found: {first} and {len(absent) - 1} more — "
                         f"left out of the Files list.")
        return self.state()

    @command
    def open_dropped(self, paths: List[str], unplaced: Sequence[str] = ()) -> Dict:
        """`open_files` for what was dropped on the window; *unplaced* names
        the files that came without a path that is there (`app.take_drops`)."""
        state = self.open_files(paths)
        if unplaced:
            # after "Loaded ...", as in open_files
            first = unplaced[0]
            if len(unplaced) == 1:
                self.say(f"Not opened: {first} — the window could not tell where it is "
                         f"on disk. Open it from the File menu instead.")
            else:
                self.say(f"Not opened: {first} and {len(unplaced) - 1} more — the window "
                         f"could not tell where they are on disk. Open them from the "
                         f"File menu instead.")
        return state

    @command
    def open_manifest(self, path: str) -> Dict:
        """Read *path* in the Manifest panel and bring the panel forward.
        The table fills in a moment later; the status line says when."""
        self.panel("manifest").load(path)
        self.remember_dir(path)
        self.events.publish("tool", id="manifest")
        return {"opened": True}

    @command
    def load(self, path: str) -> Dict:
        self._open(path)
        # the list has not changed, and with a few thousand files in it is
        # most of what a reply would weigh
        return self.state(files=False)

    def _open(self, path: str, others: int = 0) -> None:
        """Make *path* the clip, or say why not. *others* came into the Files list with it,
        and without a word about them it looks as if a whole folder had not opened."""
        try:
            self.session.load_file(path)
        except Exception as e:  # noqa: BLE001 - reported to the person
            found = trouble(e, path)
            log.info("could not open %s: %s", path, found.detail)
            said = f"{found.text} · {Path(path).name} was not opened"
            self.say(f"{said}; others in the Files list: {others}" if others else said, warn=True)
            return
        self.remember_dir(path)
        self.remember_file(path)

    def remember_file(self, path: str) -> None:
        """Note the file the clip now is, for reopening it at the next start."""
        self.prefs.set("last_file", str(Path(path).resolve()))

    def reopen_last(self) -> bool:
        """Open the file the window last had, when Settings asks for it and
        the file is still there; for a start with no file named."""
        last = self.prefs.get("last_file")
        if not (self.options["reopen_last"] and last and Path(last).is_file()):
            return False
        self.open_files([last])
        return True

    @command
    def remove_file(self, path: str) -> Dict:
        if path in self.files:
            self.files.remove(path)
            self.files_version += 1
            self._push_state()
        return self.state()

    # ------------------------------------------------------------- selection

    @command
    def set_selection(self, start: float, end: float) -> Dict:
        if self.session.has_audio:
            if end - start < 1e-4:
                self.session.clear_selection()
            else:
                self.session.set_selection(float(start), float(end))
        return self.state()

    @command
    def clear_selection(self) -> Dict:
        self.session.clear_selection()
        return self.state()

    @command
    def select_all(self) -> Dict:
        if self.session.has_audio:
            self.session.set_selection(0.0, self.session.duration)
        return self.state()

    # -------------------------------------------------------------- playback

    @command
    def play(self, selection_only: Optional[bool] = None) -> Dict:
        """Play the selection if there is one, otherwise from the playhead."""
        if selection_only is not None:
            self.selection_only = bool(selection_only)
        self.end_preview()
        if not self.session.has_audio:
            return self._playback_state()
        sel = self.session.selection() if self.selection_only else None
        if sel is not None:
            self._play_range(*sel)
        else:
            y, sr = self.session.preview()
            total = len(y) / sr
            start = self.playhead if self.playhead < total - 1e-3 else 0.0
            self._play_range(start, total)
        return self._playback_state()

    def _play_range(self, start: float, end: float) -> None:
        y, sr = self.session.preview()
        if y is None or sr <= 0 or len(y) == 0:
            return
        end = min(end, len(y) / sr)
        start = max(0.0, min(start, end))
        if end - start < 1e-3:
            return
        self.segment = (start, end)
        self.playhead = start
        playback = self.player.play(y[int(start * sr):int(end * sr)], sr,
                                    self.gain_db, t0=start)
        if playback is not None:
            self.events.publish("playback", playing=True, start=playback.start,
                                end=playback.end)

    @command
    def stop(self) -> Dict:
        self.end_preview()
        if self.player.playing:
            self.playhead = self.player.stop()
            self.events.publish("playback", playing=False, position=self.playhead)
        return self._playback_state()

    @command
    def toggle_play(self) -> Dict:
        return self.stop() if self.player.playing else self.play()

    @command
    def play_range(self, start: float, end: Optional[float] = None) -> Dict:
        """Play from *start* to *end*, or to the end of the clip, whatever the
        selection and Selection only say: the plots' right-click menu plays
        from a point, or the selection, without flipping that switch."""
        self.end_preview()
        if self.session.has_audio:
            total = self.session.duration
            self._play_range(max(0.0, float(start)), total if end is None else float(end))
        return self._playback_state()

    @command
    def seek(self, seconds: float) -> Dict:
        """Move the playhead; keep playing from there if it already was."""
        if not self.session.has_audio:
            return self._playback_state()
        self.end_preview()
        self.playhead = max(0.0, min(float(seconds), self.session.duration))
        if self.player.playing:
            start, end = self.segment
            self._play_range(self.playhead, end if start <= self.playhead < end
                             else self.session.duration)
        else:
            self.player.seek(self.playhead)
            self.events.publish("playback", playing=False, position=self.playhead)
        return self._playback_state()

    @command
    def set_transport(self, loop: Optional[bool] = None,
                      selection_only: Optional[bool] = None,
                      gain_db: Optional[float] = None) -> Dict:
        if loop is not None:
            self.loop = bool(loop)
        if selection_only is not None:
            self.selection_only = bool(selection_only)
        if gain_db is not None:
            self.gain_db = float(np.clip(gain_db, -24.0, 12.0))
        return self.state()

    def position(self, at: Optional[float] = None) -> float:
        """Where the playhead is now. While the clip plays that is where
        playback has got to, not where it started; a panel's preview loops
        audio of its own, so its clock is not the clip's playhead. *at*, a
        time the page names, as the plots' right-click menu does, comes back
        held to the clip instead."""
        if at is not None:
            return min(max(float(at), 0.0), self.session.duration)
        if self.player.playing and self._preview is None:
            return min(self.player.position, self.session.duration)
        return self.playhead

    def _playback_state(self) -> Dict:
        return {"playing": self.player.playing, "position": self.player.position
                if self.player.playing else self.playhead,
                "segment": list(self.segment)}

    # --------------------------------------------------------------- preview

    def start_preview(self, owner: str, y: np.ndarray, sr: int) -> bool:
        """Audition a panel's rendered audio. Loops; never touches the session.

        Sits at the selection's place on the timeline so the playhead lands
        where the effect would. An effect that changes the length -- a time
        stretch -- runs the playhead past the selection; the audio is right,
        the playhead is approximate.
        """
        y = np.asarray(y, dtype=np.float32)
        if sr <= 0 or y.size == 0:
            return False
        if self._preview is not None and self._preview[3] != owner:
            # another panel's preview is replaced, and that panel is told,
            # or its button stays down over audio it is no longer playing
            self.end_preview()
        sel = self.session.selection()
        self._preview = (y, int(sr), sel[0] if sel else 0.0, owner)
        self._replay_preview()
        return True

    def _replay_preview(self) -> None:
        y, sr, t0, owner = self._preview
        self.segment = (t0, t0 + len(y) / sr)
        self.playhead = t0
        playback = self.player.play(y, sr, self.gain_db, t0=t0)
        if playback is not None:
            self.events.publish("playback", playing=True, start=playback.start,
                                end=playback.end, preview=owner)

    def previewing(self, owner: str) -> bool:
        """Whether what is playing is *owner*'s preview."""
        return self._preview is not None and self._preview[3] == owner

    def end_preview(self) -> None:
        """Stop treating playback as a panel's preview, and tell the panel."""
        if self._preview is None:
            return
        owner = self._preview[3]
        self._preview = None
        for panel in self.panels:
            panel.cancel_preview()
        self.events.publish("preview", owner=owner, on=False)

    @command
    def stop_preview(self) -> Dict:
        """A panel's Preview switched off."""
        if self._preview is not None:
            self.end_preview()
            self.playhead = self.player.stop()
            self.events.publish("playback", playing=False, position=self.playhead)
        return self._playback_state()

    # --------------------------------------------------------------- overlay

    def set_overlay(self, times, hz) -> None:
        """Draw a curve over the spectrogram: *times* in seconds on the
        clip's timeline, *hz* with NaN where there is nothing, which the
        page leaves as a gap rather than joining across it.

        The curve belongs to the edit as it is now. While the plots show
        something else -- the original under A/B, a take as it runs -- it is
        hidden and comes back after; when the audio changes it is dropped.
        """
        times = np.asarray(times, dtype=np.float64)
        hz = np.asarray(hz, dtype=np.float64)
        self._overlay = {
            "times": [round(float(t), 5) for t in times],
            "hz": [round(float(v), 2) if np.isfinite(v) else None for v in hz],
        }
        self._overlay_on = weakref.ref(self.session.y) if self.session.has_audio else None
        self.sync_overlay()

    def clear_overlay(self) -> None:
        self._overlay = self._overlay_on = None
        self.sync_overlay()

    def _overlay_shown(self) -> Optional[Dict]:
        if self._overlay is None or self.session.comparing or self.monitor.running:
            return None
        if self._overlay_on is not None and self._overlay_on() is not self.session.y:
            # an edit ends the A/B before it says the audio changed, and the
            # curve must not come back over audio it was not measured on
            return None
        return self._overlay

    def sync_overlay(self) -> None:
        """Send the page the curve to draw now, or None, unless that is what
        it already has."""
        shown = self._overlay_shown()
        if shown is not self._overlay_sent:
            self._overlay_sent = shown
            self.events.publish("overlay", curve=shown)

    @command
    def overlay(self) -> Optional[Dict]:
        """The curve over the spectrogram, for a page that has just loaded."""
        return self._overlay_shown()

    # ------------------------------------------------------------- the edit

    @command
    def undo(self) -> Dict:
        if not self.session.undo():
            self.say("Nothing to undo.")
        return self.state()

    @command
    def redo(self) -> Dict:
        if not self.session.redo():
            self.say("Nothing to redo.")
        return self.state()

    @command
    def revert(self) -> Dict:
        if not self.session.revert():
            self.say("No original to revert to.")
        return self.state()

    @command
    def set_compare(self, on: bool) -> Dict:
        self.session.set_compare(bool(on))
        return self.state()

    @command
    def set_match_loudness(self, on: bool) -> Dict:
        self.session.set_loudness_match(bool(on))
        return self.state()

    # -------------------------------------------------------------- analysis

    @command
    def set_analysis(self, **changes) -> Dict:
        """Change the view and its parameters, e.g. ``mode="mel"``."""
        values = dict(self.settings.__dict__)
        values.update({k: (v if k == "mode" else bool(v) if k == "log_freq" else int(v))
                       for k, v in changes.items() if k in values})
        before = self.settings
        self.settings = analysis.Settings(**values).checked()
        self.prefs.set("analysis", dict(self.settings.__dict__))
        if self.monitor.running and self.settings != before:
            # a rolling view cannot analyse again what has already scrolled
            # past, so new settings start the picture over; better than a
            # window whose left half was computed one way and its right half
            # another
            self.monitor.start(self.monitor.sr)
        return self.state()

    def audio(self) -> Tuple[Optional[np.ndarray], int, int]:
        """What the plots show -- the edit, or the original under A/B -- with
        the version it belongs to."""
        with self.lock:
            self._sync_version()
            if not self.session.has_audio:
                return None, 0, self.version
            y, sr = self.session.preview()
            return y, sr, self.version

    def peaks(self, t0: float, t1: float, columns: int):
        y, sr, version = self.audio()
        if y is None:
            return None, version
        return analysis.peaks(y, sr, t0, t1, columns), version

    def image(self) -> Tuple[Optional[analysis.Image], int]:
        """The spectrogram of what the plots show, made once per version.

        An edit that leaves the clip the same length -- a denoise, a gain, an
        A/B swap -- keeps the colour scale of the version before it. That is
        exactly when two versions are being compared, and levels picked
        afresh from each image would draw a denoised clip as bright as the
        noisy one. Another file, another take, other analysis settings, or a
        trim start from the new image's own levels.
        """
        y, sr, version = self.audio()
        if y is None:
            return None, version
        # the log axis is how the image is drawn, not what it holds
        settings = replace(self.settings, log_freq=False)
        origin = self.session.origin
        key = (version, settings, origin)
        with self._image_lock:
            if self._image_key != key:
                of, seconds, levels = self._scale or (None, 0.0, None)
                if of != key[1:] or abs(len(y) / sr - seconds) > SAME_CLIP_S:
                    levels = None
                # let go of the last one first: of a long clip there is no room for two
                self._image = self._image_key = None
                self._image = analysis.image(y, sr, settings, levels)
                self._image_key = key
                self._scale = key[1:], self._image.duration, self._image.levels
            return self._image, version

    @command
    def levels(self) -> Dict:
        """The Levels readout for what the plots show, measured once per
        version of the audio."""
        self._sync_version()
        version = self.version
        if version in self._levels:
            return self._levels[version]
        y, sr, _ = self.audio()
        if y is None:
            return {"version": version, "empty": True}
        self.lock.release()            # half an hour of sound takes half a minute
        try:
            measured = measure(analysis.mono(y), sr)
        finally:
            self.lock.acquire()
        report = measured.report
        problems = list(report.problems())
        over = measured.true_peak_db >= TRUE_PEAK_WARN_DBTP
        # kudio already names clipped samples, a peak past full scale and one
        # against it; the true peak is a finding of its own only without them
        named = report.clipped_samples > 0 or report.peak_dbfs > -0.5
        if over and not named:
            problems.append(
                f"true peak {measured.true_peak_db:+.1f} dBTP — the waveform "
                f"between the samples is at or above the usual -1 dBTP "
                f"ceiling, so this can clip on conversion")
        curve = measured.curve
        result = {
            "version": version,
            # short-term loudness over the clip, or None when it is shorter
            # than the window; silence as None, a gap in the line
            "curve": None if curve is None else {
                "times": [round(float(t), 4) for t in curve.times],
                "lufs": [_audible(v) for v in curve.lufs],
            },
            "short_term_s": float(kudio.SHORT_TERM),
            "peak_dbfs": _finite(report.peak_dbfs),
            "clipped": bool(report.clipped_samples > 0 or report.peak_dbfs > -0.5),
            "true_peak_db": _finite(measured.true_peak_db),
            "true_peak_over": bool(over),
            "lufs": _finite(report.lufs),
            "range_lu": _finite(measured.range_lu),
            "bandwidth_hz": _finite(report.bandwidth_hz),
            "band_limited": bool(report.band_limited),
            "problems": [i18n.translate(p, self.language) for p in problems],
            # what the figures are of, when that is not the file's one channel
            "mixed": i18n.translate(f"{self.session.mixed_from} channels mixed into one",
                                    self.language)
            if self.session.mixed_from > 1 else "",
        }
        self._levels = {version: result}
        return result

    # ---------------------------------------------------------------- locale

    @command
    def translations(self) -> Dict:
        return {"language": self.language,
                "languages": dict(i18n.LANGUAGES),
                "messages": i18n.table(self.language)}

    @command
    def set_sidebar_width(self, width) -> int:
        """The Files and Markers column's width, kept for the next run. The page
        has laid it out already; this says what it was held to."""
        self.sidebar_width = sidebar_width(width)
        self.prefs.set("sidebar_width", self.sidebar_width)
        return self.sidebar_width

    @command
    def set_language(self, code: str) -> Dict:
        """Takes effect at once: the page asks for its table again."""
        self.language = i18n.normalize(code)
        i18n.load(self.language)
        self.prefs.set("language", self.language)
        self._levels = {}              # its problem lines are in the old language
        # the status bar keeps its line until the next one comes, and in the
        # old language that reads as a switch that did not take
        if self._said[0]:
            self.events.publish("message", **self._line())
        return self.translations()

    # ----------------------------------------------------------------- about

    @command
    def about(self) -> Dict:
        """The versions, the plugins on the rail, and the ones left off it,
        which the page names in the status bar when it opens."""
        line = self._line()
        return {"kudiostudio": __version__, "kudio": kudio.__version__,
                "plugins": [p.source for p in self.plugins if not p.error],
                "left_out": [self._say_left_out(p) for p in self.plugins if p.error],
                # the status line's last word, for a page that was not there to
                # hear it: files named on the command line open before it comes
                "said": line["text"], "said_warn": "warn" in line}

    @command
    def first_page(self) -> Dict:
        """Where a page that has just loaded begins: with the checks, or with what is open
        already, a clip or a manifest, on the page where those are. So is the button that
        stops a take. ``check`` says that the page of the checks has something to hear of,
        whichever is in front."""
        manifest, record = self.panel("manifest"), self.panel("record")
        reading = manifest.busy or manifest.view()["loaded"]
        there = reading or self.session.has_audio or record.busy or record.streaming
        return {"page": "edit" if there else "check",
                "tool": manifest.id if reading else "",
                "check": self.panel("survey").expects_page}

    @command
    def open_guide(self) -> Dict:
        """The user guide, in the default browser and the window's language,
        beside the window rather than in place of it."""
        url = GUIDE_URL + ("zh-TW/" if self.language == "zh_TW" else "")
        webbrowser.open(url)
        self.say(f"The user guide opens in your browser: {url}")
        return {"url": url}

    def _say_left_out(self, plugin) -> str:
        return i18n.translate(f"Plugin {plugin.name} was left out — {plugin.error}",
                              self.language)

    @command
    def quit(self, anyway: bool = False) -> Dict:
        """Close the window, through the same wait for running jobs and the
        same question about unsaved audio as its close button; *anyway* is
        that question answered with yes. A page in a browser has no window to
        close."""
        if self.close_window is None:
            return {"closing": False}
        # a yes stands: asked to quit once more while a job is waited for, the
        # window would stay open, and the next X close it without a question
        self.quit_anyway = self.quit_anyway or bool(anyway)
        threading.Thread(target=self.close_window, name="quit", daemon=True).start()
        return {"closing": True}

    @command
    def stay(self) -> None:
        """The question about unsaved audio answered with no: the window stays
        open, and closing it asks again."""
        self.quit_asked = None

    def shutdown(self) -> None:
        self.player.shutdown()
        for panel in self.panels:
            panel.shutdown()


def _finite(value) -> Optional[float]:
    value = float(value)
    return value if np.isfinite(value) else None


#: BS.1770's absolute gate: a block quieter than this counts as no level at
#: all, and the loudness curve shows it as a gap
SILENCE_LUFS = -70.0


def _audible(value) -> Optional[float]:
    """A point of the loudness curve, or None where there is silence. Digital
    silence measures -inf; a pause after sound measures the K-weighting
    filter's decaying tail, finite and absurd -- -2000 LUFS and lower -- and
    drawn as a level it drags the curve's axis down with it."""
    value = _finite(value)
    return value if value is not None and value >= SILENCE_LUFS else None


__all__ = ["Studio", "EventHub", "Prefs", "AUDIO_TYPES", "PATH_KINDS", "SIDEBAR_WIDTH",
           "SIDEBAR_WIDTHS", "config_dir", "shown_names", "sidebar_width",
           "system_language"]
