# -*- coding: utf-8 -*-
"""The local server the window's page talks to.

Bound to 127.0.0.1 on a port the system picks, and closed with the window:
nothing outside this machine can reach it, and nothing on it outlives the
run. Inside the machine any program, and any web page in a browser, can open
a connection to a local port, so two more checks stand between those and the
session: every request that reads or changes anything carries a token made
for this run, and the Host header has to name 127.0.0.1 or localhost -- the
second is what stops a page that has pointed its own domain at 127.0.0.1
from talking to the server under that domain's name.

Routes:

``GET /``                 the page, with this run's token in it
``GET /static/...``       its scripts and styles
``GET /plugins/<id>/...`` a plugin panel's page module, from its own package
``GET /theme.css``        the colours, from `kudiostudio.theme`
``GET /colormap.bin``     the spectrogram's 256 colours, RGB bytes; ``?map=`` names one
``GET /icons.json``       the line icons, from `kudiostudio.shapes`
``GET /assets/logo.png``  the application's mark
``POST /api/<command>``   run a `Studio` command, JSON in and out
``GET /data/peaks``       the waveform for a stretch of time, binary
``GET /data/image``       the spectrogram for a stretch of time, binary
``GET /data/excerpt``     the sound of the line that was clicked on the page of the
                          checks, ``?n=`` its number, as a WAV. ``of=survey`` in the
                          two above gives the waveform and the spectrogram of that
``GET /events``           a stream of what changed (server-sent events)
"""
from __future__ import annotations

import hmac
import json
import logging
import mimetypes
import queue
import re
import secrets
import socket
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import parse_qs, unquote, urlsplit

import numpy as np

from kudiostudio import i18n, theme
from kudiostudio.shapes import SHAPES
from kudiostudio.web.options import SPECTRUM_MAPS
from kudiostudio.web.studio import Studio

log = logging.getLogger(__name__)

STATIC = Path(__file__).resolve().parent / "static"
LOGO = Path(__file__).resolve().parent.parent / "assets" / "logo.png"

#: a page that has stopped reading still holds a thread; this is how often
#: the stream checks whether it is still there
KEEPALIVE_SECONDS = 15.0

#: the most of a refused POST's body that is waited for and read off the
#: connection before it closes; a body that claims more is left unread
REFUSED_BODY_LIMIT = 4 * 1024 * 1024


def theme_css(look: str = "dark") -> str:
    """Every colour in `kudiostudio.theme` as a CSS custom property:
    BASE_COLOR becomes ``--base``, PRIMARY_SOFT ``--primary-soft``, the
    SERIES_COLORS ``--series-1`` and on.

    Both looks are in it, each under ``:root[data-theme="dark"]`` or
    ``"light"`` for the page to switch between, with its TEXT_SETS under
    ``[data-text="bright"]`` and the like. *look* is also the plain ``:root``,
    which is what the page has until its first state arrives: without it a
    window kept dark would open white."""
    lines = []
    for name, sets in theme.TEXT_SETS.items():
        chosen = f':root[data-theme="{name}"]'
        lines += [f":root, {chosen} {{" if name == look else f"{chosen} {{",
                  f"  color-scheme: {name};"]
        for key in sorted(filter(str.isupper, dir(theme))):
            value = theme.in_look(key, name)
            if not isinstance(value, str) or key == "SPECTRUM_MAP":
                continue
            css = key[:-len("_COLOR")] if key.endswith("_COLOR") else key
            lines.append(f"  --{css.lower().replace('_', '-')}: {value};")
        lines += [f"  --series-{n}: {value};" for n, value in
                  enumerate(theme.in_look("SERIES_COLORS", name), 1)]
        lines.append("}")
        for text, colours in sets.items():
            if colours:
                body = " ".join(f"--{key}: {value};" for key, value in colours.items())
                lines.append(f'{chosen}[data-text="{text}"] {{ {body} }}')
    return "\n".join(lines) + "\n"


def colormap_bytes(name: str = theme.SPECTRUM_MAP) -> bytes:
    """256 RGB triples of matplotlib's *name* colour map."""
    from matplotlib import colormaps
    rgba = colormaps[name](np.linspace(0.0, 1.0, 256))
    return (np.round(rgba[:, :3] * 255).astype(np.uint8)).tobytes()


def _json_default(value):
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f"{type(value).__name__} is not JSON")


#: The ports the fetch standard blocks, which Chrome, Edge and so the
#: window's WebView2 refuse to load a page from. Windows hands out ports from
#: 1024 up where its dynamic range has been widened, as Hyper-V and WSL do,
#: and a page served on 6000 or 10080 then never opens.
BLOCKED_PORTS = frozenset({
    1, 7, 9, 11, 13, 15, 17, 19, 20, 21, 22, 23, 25, 37, 42, 43, 53, 69, 77, 79, 87, 95,
    101, 102, 103, 104, 109, 110, 111, 113, 115, 117, 119, 123, 135, 137, 139, 143, 161,
    179, 389, 427, 465, 512, 513, 514, 515, 526, 530, 531, 532, 540, 548, 554, 556, 563,
    587, 601, 636, 989, 990, 993, 995, 1719, 1720, 1723, 2049, 3659, 4045, 4190, 5060,
    5061, 6000, 6566, 6665, 6666, 6667, 6668, 6669, 6679, 6697, 10080})


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False
    #: connections that wait to be taken. The page asks for several things at once, and with
    #: socketserver's 5 Windows refuses the sixth while this process is busy
    request_queue_size = 128

    def __init__(self, studio: Studio, port: int = 0):
        self.studio = studio
        self.token = secrets.token_urlsafe(24)
        self.closing = threading.Event()
        self._colormaps: Dict[str, bytes] = {}
        super().__init__(("127.0.0.1", port), Handler)

    def server_bind(self) -> None:
        """Bind, and bind again while the port the system chose is one a
        browser will not load from. A port asked for is kept as it is."""
        asked = self.server_address[1]
        super().server_bind()
        while asked == 0 and self.server_address[1] in BLOCKED_PORTS:
            self.socket.close()
            self.socket = socket.socket(self.address_family, self.socket_type)
            self.server_address = ("127.0.0.1", 0)
            super().server_bind()

    @property
    def port(self) -> int:
        return self.server_address[1]

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/?token={self.token}"

    def colormap(self, name: Optional[str] = None) -> bytes:
        """The spectrogram's colours: *name* when it is one of the maps
        Settings offers, else the one Settings has."""
        if name not in SPECTRUM_MAPS:
            name = self.studio.options["spectrum_map"]
        if name not in self._colormaps:
            self._colormaps[name] = colormap_bytes(name)
        return self._colormaps[name]

    def start(self) -> threading.Thread:
        thread = threading.Thread(target=self.serve_forever, name="kudiostudio-server",
                                  daemon=True)
        thread.start()
        return thread

    def close(self) -> None:
        self.closing.set()
        self.shutdown()
        self.server_close()

    def handle_error(self, request, client_address) -> None:
        """The page drops a request for peaks or an image as soon as a newer
        one replaces it, which it does on every zoom; the write to a socket
        it has closed is not an error worth a traceback."""
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            return
        super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    server: LocalServer
    protocol_version = "HTTP/1.1"
    #: true from the start of a POST until its body has been read
    _body_unread = False

    def log_message(self, fmt, *args) -> None:  # quiet: one line per request
        log.debug("%s " + fmt, self.address_string(), *args)

    # ------------------------------------------------------------ checks

    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").lower()
        return host in (f"127.0.0.1:{self.server.port}", f"localhost:{self.server.port}")

    def _token_ok(self, query: Dict[str, list]) -> bool:
        given = self.headers.get("X-Kudio-Token") or (query.get("token") or [""])[0]
        return hmac.compare_digest(given.encode(), self.server.token.encode())

    # ------------------------------------------------------------ replies

    def _send(self, status: int, body: bytes, content_type: str,
              headers: Optional[Dict[str, str]] = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, payload) -> None:
        body = json.dumps(payload, default=_json_default, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def _refuse(self, status: int, why: str) -> None:
        # a POST refused before its body was read waits for that body and
        # reads it off first: data still unread when a socket closes, or
        # arriving after the close, draws a TCP reset, and on Windows the
        # client then loses the 403 it has not read yet. The connection is
        # closed all the same, since a body over REFUSED_BODY_LIMIT, or with
        # no usable length, is left on it, and a kept-alive connection would
        # take it for the next request line.
        if self._body_unread:
            self._drop_body()
        self.close_connection = True
        body = json.dumps({"ok": False, "error": why}).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8", {"Connection": "close"})

    def _drop_body(self) -> None:
        self._body_unread = False
        try:
            left = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return
        if left > REFUSED_BODY_LIMIT:
            return
        while left > 0:
            chunk = self.rfile.read(min(left, 65536))
            if not chunk:
                return
            left -= len(chunk)

    # ------------------------------------------------------------ routing

    def do_GET(self) -> None:  # noqa: N802 - http.server's name
        parts = urlsplit(self.path)
        query = parse_qs(parts.query)
        path = unquote(parts.path)
        if not self._host_ok():
            return self._refuse(HTTPStatus.FORBIDDEN, "wrong host")
        if path in ("/", "/index.html"):
            return self._page(query)
        if path == "/theme.css":
            css = theme_css(self.server.studio.options["look"])
            return self._send(HTTPStatus.OK, css.encode(), "text/css; charset=utf-8")
        if path == "/icons.json":
            return self._json(HTTPStatus.OK, SHAPES)
        if path == "/colormap.bin":
            return self._send(HTTPStatus.OK, self.server.colormap((query.get("map") or [None])[0]),
                              "application/octet-stream")
        if path == "/assets/logo.png":
            return self._file_under(LOGO.parent, LOGO.name)
        if path.startswith("/static/"):
            return self._static(path[len("/static/"):])
        if path.startswith("/plugins/"):
            return self._plugin_file(path[len("/plugins/"):])
        if not self._token_ok(query):
            return self._refuse(HTTPStatus.FORBIDDEN, "token")
        if path == "/data/peaks":
            return self._peaks(query)
        if path == "/data/image":
            return self._image(query)
        if path == "/data/excerpt":
            return self._excerpt(query)
        if path == "/events":
            return self._events()
        return self._refuse(HTTPStatus.NOT_FOUND, "no such page")

    def do_POST(self) -> None:  # noqa: N802
        self._body_unread = True
        parts = urlsplit(self.path)
        if not self._host_ok():
            return self._refuse(HTTPStatus.FORBIDDEN, "wrong host")
        if not self._token_ok(parse_qs(parts.query)):
            return self._refuse(HTTPStatus.FORBIDDEN, "token")
        if not parts.path.startswith("/api/"):
            return self._refuse(HTTPStatus.NOT_FOUND, "no such command")
        name = parts.path[len("/api/"):]
        if name not in self.server.studio.commands:
            return self._refuse(HTTPStatus.NOT_FOUND, f"no command {name!r}")
        length = int(self.headers.get("Content-Length") or 0)
        self._body_unread = False
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return self._refuse(HTTPStatus.BAD_REQUEST, "the body is not JSON")
        args = payload.get("args") or []
        kwargs = payload.get("kwargs") or {}
        try:
            result = self.server.studio.call(name, args, kwargs)
        except (TypeError, ValueError) as e:
            return self._refuse(HTTPStatus.BAD_REQUEST, f"{type(e).__name__}: {e}")
        except Exception as e:  # noqa: BLE001 - the page shows it; the server lives
            log.exception("command %s failed", name)
            return self._json(HTTPStatus.OK, {"ok": False, "error": self._said(e)})
        return self._json(HTTPStatus.OK, {"ok": True, "result": result})

    def _said(self, error: Exception) -> str:
        """*error* for the page. How many MiB numpy could not have, and for an array of which
        shape, is for the log."""
        if isinstance(error, MemoryError):
            return i18n.translate("There was not enough memory for this.",
                                  self.server.studio.language)
        return f"{type(error).__name__}: {error}"

    # ------------------------------------------------------------ static

    def _page(self, query) -> None:
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        # the token is only written into the page for a request that already
        # had it, so loading "/" from another origin learns nothing
        token = self.server.token if self._token_ok(query) else ""
        html = html.replace("%%TOKEN%%", token)
        html = html.replace("%%LANG%%", self.server.studio.language.replace("_", "-"))
        self._send(HTTPStatus.OK, html.encode("utf-8"), "text/html; charset=utf-8")

    def _static(self, relative: str) -> None:
        self._file_under(STATIC, relative)

    def _plugin_file(self, rest: str) -> None:
        panel_id, _, relative = rest.partition("/")
        panel = self.server.studio.panel(panel_id)
        if panel is None or panel.static_dir is None:
            return self._refuse(HTTPStatus.NOT_FOUND, "no such plugin")
        self._file_under(Path(panel.static_dir).resolve(), relative)

    def _file_under(self, folder: Path, relative: str) -> None:
        """A file below *folder*, and nothing a ``..`` reaches outside it."""
        target = (folder / relative).resolve()
        if folder not in target.parents or not target.is_file():
            return self._refuse(HTTPStatus.NOT_FOUND, "no such file")
        self._file(target)

    def _file(self, path: Path) -> None:
        kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if path.suffix == ".js":
            kind = "text/javascript"    # Windows' registry has said otherwise
        if kind.startswith("text/"):
            kind += "; charset=utf-8"
        self._send(HTTPStatus.OK, path.read_bytes(), kind)

    # ------------------------------------------------------------ data

    @staticmethod
    def _number(query, name: str, default: float) -> float:
        try:
            return float(query.get(name, [default])[0])
        except (TypeError, ValueError):
            return default

    def _plotted(self, query):
        """Who has what the plot shows: the window, or the panel that ``of`` names. None for
        any other name, which must not come back as the clip that is open."""
        of = query.get("of", [""])[0]
        studio = self.server.studio
        return studio if not of else studio.panel(of) if of == "survey" else None

    def _peaks(self, query) -> None:
        plotted = self._plotted(query)
        if plotted is None:
            return self._refuse(HTTPStatus.BAD_REQUEST, "nothing of that name to plot")
        t0 = self._number(query, "t0", 0.0)
        t1 = self._number(query, "t1", 0.0)
        columns = int(np.clip(self._number(query, "columns", 800), 1, 16384))
        result, version = plotted.peaks(t0, t1, columns)
        if result is None:
            return self._send(HTTPStatus.OK, b"", "application/octet-stream",
                              {"X-Kudio-Version": str(version), "X-Kudio-Kind": "empty"})
        self._send(HTTPStatus.OK, result.values.astype("<f4").tobytes(),
                   "application/octet-stream", {
                       "X-Kudio-Version": str(version),
                       "X-Kudio-Kind": result.kind,
                       "X-Kudio-Start": repr(result.start),
                       "X-Kudio-Step": repr(result.step),
                   })

    def _image(self, query) -> None:
        plotted = self._plotted(query)
        if plotted is None:
            return self._refuse(HTTPStatus.BAD_REQUEST, "nothing of that name to plot")
        t0 = self._number(query, "t0", 0.0)
        t1 = self._number(query, "t1", 0.0)
        columns = int(np.clip(self._number(query, "columns", 800), 1, 8192))
        rows = int(np.clip(self._number(query, "rows", 400), 1, 4096))
        y0 = self._number(query, "y0", 0.0)
        y1 = self._number(query, "y1", float("inf"))
        try:
            img, version = plotted.image()
        except Exception as e:  # noqa: BLE001 - a view kudio cannot make
            log.warning("analysis failed: %s", e)
            return self._refuse(HTTPStatus.UNPROCESSABLE_ENTITY, self._said(e))
        if img is None:
            return self._send(HTTPStatus.OK, b"", "application/octet-stream",
                              {"X-Kudio-Version": str(version), "X-Kudio-Kind": "empty"})
        from kudiostudio.web.analysis import image_slice, lowest_log_hz
        settings = self.server.studio.settings
        log_axis = bool(settings.log_freq) and img.y_units == "Hz"
        scale, unit = {"stft": (10.0, "dB"), "mel": (1.0, "dB")}.get(settings.mode, (1.0, ""))
        part = image_slice(img, t0, t1, columns, rows, y0, min(y1, img.y_max), log=log_axis)
        headers = {
            "X-Kudio-Version": str(version),
            "X-Kudio-Kind": "image",
            "X-Kudio-Rows": str(part.pixels.shape[0]),
            "X-Kudio-Columns": str(part.pixels.shape[1] if part.pixels.ndim == 2 else 0),
            "X-Kudio-T0": repr(part.t0),
            "X-Kudio-T1": repr(part.t1),
            "X-Kudio-Y0": repr(part.y0),
            "X-Kudio-Y1": repr(part.y1),
            "X-Kudio-Ymax": repr(img.y_max),
            "X-Kudio-Label": img.y_label,
            "X-Kudio-Units": img.y_units or "",
            "X-Kudio-Scale": "log" if part.log else "linear",
            # the colour scale, for the exported image's key: the STFT is
            # log10 of the power, ten of them to a decibel
            "X-Kudio-Levels": ",".join(f"{v * scale:.2f}" for v in img.levels),
            "X-Kudio-Level-Unit": unit,
            "X-Kudio-Ymin": repr(lowest_log_hz(img) if log_axis else 0.0),
        }
        if img.bands_hz:
            # a mel axis labelled in Hz: the centre of each band, a few
            # kilobytes for 256 bands
            headers["X-Kudio-Bands-Hz"] = ",".join(f"{f:.1f}" for f in img.bands_hz)
        self._send(HTTPStatus.OK, part.pixels.tobytes(), "application/octet-stream", headers)

    def _excerpt(self, query) -> None:
        """The sound, or the bytes of it that a player asks for when it goes to a place
        that it has not loaded."""
        sound = self.server.studio.panel("survey").excerpt(self._number(query, "n", -1))
        if sound is None:
            return self._refuse(HTTPStatus.NOT_FOUND, "no longer there")
        headers = {"Accept-Ranges": "bytes"}
        asked = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range") or "")
        if not asked:
            return self._send(HTTPStatus.OK, sound, "audio/wav", headers)
        first = int(asked[1])
        last = min(int(asked[2] or len(sound)), len(sound) - 1)
        if first > last:
            return self._send(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE, b"", "audio/wav",
                              {"Content-Range": f"bytes */{len(sound)}"})
        headers["Content-Range"] = f"bytes {first}-{last}/{len(sound)}"
        self._send(HTTPStatus.PARTIAL_CONTENT, sound[first:last + 1], "audio/wav", headers)

    # ------------------------------------------------------------ events

    def _events(self) -> None:
        studio = self.server.studio
        q = studio.events.subscribe()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        try:
            with studio.lock:
                first = {"type": "state", "state": studio.state()}
            self._event(first)
            while not self.server.closing.is_set():
                try:
                    event = q.get(timeout=KEEPALIVE_SECONDS)
                except queue.Empty:
                    self.wfile.write(b": still here\n\n")
                    self.wfile.flush()
                    continue
                self._event(event)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            studio.events.unsubscribe(q)
            self.close_connection = True

    def _event(self, event) -> None:
        data = json.dumps(event, default=_json_default, ensure_ascii=False)
        self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
        self.wfile.flush()


__all__ = ["LocalServer", "Handler", "theme_css", "colormap_bytes", "STATIC"]
