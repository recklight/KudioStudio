# -*- coding: utf-8 -*-
"""Capture from an input device -- `kudio.record` and `kudio.StreamRecorder`.

Two ways to record, because they answer different questions. Fixed length
(`kudio.record`) is one blocking call: you say how long up front and nothing
is observable until it returns. Right for a scripted capture, useless for a
person at a microphone. Until stopped (`kudio.StreamRecorder`) opens the
stream and hands frames back as they arrive, so the level is visible
*before* the take is committed -- the only moment at which a clipped
recording can still be prevented rather than diagnosed.

Both go through sounddevice and take the indices `kudio.list_devices` gives,
so one list serves both modes. Its first choice is the input kudio takes when
it is given none (`kudio.CheckDevice.default_input`): the system's default
input, or with none, the last input that opens and starts. A take until
stopped works that index out before it opens the device, so the panel can say
which device the take is made on.
"""
from __future__ import annotations

import importlib.util
import logging
from typing import List, Optional, Tuple

import numpy as np

import kudio

log = logging.getLogger(__name__)

COMMON_RATES = (48000, 44100, 32000, 22050, 16000, 8000)

MODE_FIXED = "fixed length"
MODE_STREAM = "until stopped"
MODES = (MODE_FIXED, MODE_STREAM)

#: Meter floor. Below -60 dBFS the difference between "quiet" and "silent"
#: stops being useful to look at.
METER_FLOOR_DB = -60.0
#: How often the level is read and the newly-arrived audio handed on, ms. The
#: display throttles itself, but the audio must be collected on every tick:
#: `drain()` hands each sample over once, and skipping a tick would lose it.
METER_INTERVAL_MS = 50

MONITOR_TIP = ("Denoise the rolling display as it arrives (kudio.StreamEnhancer).\n"
               "Monitoring only — the take is committed exactly as recorded.\n"
               "Only the per-frame methods can stream; the rest need the whole\n"
               "spectrogram and are in the Enhance panel.")
TAKE_NOTE = ("The recording replaces the current audio and becomes the new baseline for "
             "Undo and Metrics. Needs kudio[audio]. Every take is checked for clipping "
             "and level as soon as it lands — a clipped take is best redone, since "
             "nothing downstream can undo it.")
MONITOR_OFF = "off — show what the microphone sends"
#: the first choice when the system names no default input: what kudio takes then
NO_DEFAULT_INPUT = "Last input that starts (the system names no default)"

NO_BACKEND = "No input devices found — is kudio[audio] installed?"
NO_INPUTS = ("{} is installed but the system offers it no input device: check that a "
             "microphone is connected and enabled in the sound settings.")


def rms_db(block: np.ndarray, previous: float, smoothing: float = 0.7) -> float:
    """Smoothed RMS level in dBFS. A per-block reading alone jitters too much
    to read, and the number it feeds is a difference of two of them."""
    if block.size == 0:
        return previous
    rms = float(np.sqrt(np.mean(np.square(block, dtype=np.float64))))
    now = 20.0 * np.log10(rms) if rms > 0 else float("-inf")
    if not np.isfinite(previous) or not np.isfinite(now):
        return now
    return smoothing * previous + (1.0 - smoothing) * now


def _has_default_input() -> bool:
    try:
        with kudio.CheckDevice() as check:
            check.p.get_default_input_device_info()
        return True
    except Exception:  # noqa: BLE001 - none there, or no sounddevice at all
        return False


def input_devices() -> List[Tuple[str, Optional[int]]]:
    """The inputs both modes take, by `kudio.list_devices` index, after a first
    choice of None: the input kudio takes when it is given none. When the
    system names no default, that choice says what None opens instead."""
    devices: List[Tuple[str, Optional[int]]] = []
    try:
        for d in kudio.list_devices("input"):
            # the host API tells apart the same microphone under MME, WASAPI
            # and WDM-KS, each with its own index
            api = f" ({d['api']})" if d.get("api") else ""
            devices.append((f"[{d['index']}] {d['name']}{api}", d["index"]))
    except Exception as e:  # noqa: BLE001 - no audio backend on this machine
        log.warning("device enumeration failed: %s", e)
    first = "System default" if not devices or _has_default_input() else NO_DEFAULT_INPUT
    return [(first, None)] + devices


def default_input() -> int:
    """The index kudio takes when it is given none, for a take until stopped.

    :raises DeviceError: when the system's default input does not start, or
        no input starts.
    """
    with kudio.CheckDevice() as check:
        return int(check.default_input())


def no_devices_reason() -> str:
    """Why the device list holds no input: sounddevice missing, PortAudio not
    starting, or both there and the system giving them nothing. Telling
    someone with sounddevice installed to install it sends them the wrong way."""
    if importlib.util.find_spec("sounddevice") is None:
        return NO_BACKEND
    try:
        kudio.list_devices("input")
    except Exception as e:  # noqa: BLE001 - the reason is what it says
        return f"{type(e).__name__}: {e}"
    return NO_INPUTS.format("sounddevice")


def device_space() -> str:
    return "sounddevice device indices (kudio.list_devices)"


def call_text(streaming: bool, seconds: float, sr: int, channels: int,
              device: Optional[int]) -> str:
    if streaming:
        if device is None:
            device = "kudio.CheckDevice().default_input()"
        return (f"kudio.StreamRecorder(device={device}, sr={sr}, "
                f"channels={channels}).start() … .stop()")
    return f"kudio.record(seconds={seconds}, sr={sr}, channels={channels}, device={device})"


def mono(y: np.ndarray) -> np.ndarray:
    """A take as the session holds it: float32, channels mixed down."""
    y = np.asarray(y, dtype=np.float32)
    return y.mean(axis=1) if y.ndim > 1 else y


def check_take(y: np.ndarray, sr: int) -> Optional[Tuple[str, List[str]]]:
    """``(summary, problems)`` for a take that has just landed, or None when
    it cannot be measured -- a check must never break a take.

    Said now, not after the session ends: a clipped take cannot be repaired,
    and the only fix, recording it again, is only possible while the
    microphone is still set up.
    """
    try:
        report = kudio.audio_report(y, sr)
    except Exception as e:  # noqa: BLE001
        log.debug("take report failed: %s", e)
        return None
    summary = (f"peak {report.peak_dbfs:+.1f} dBFS"
               if report.peak_dbfs != float("-inf") else "silent")
    if np.isfinite(report.lufs):
        summary += f"  ·  {report.lufs:.1f} LUFS"
    return summary, list(report.problems())


def take_text(summary: str, problems: List[str]) -> str:
    if problems:
        return summary + "\n· " + "\n· ".join(problems)
    return summary + "  ·  take looks clean"


def monitor_text(label: str, raw_db: float, clean_db: float, latency_s: float) -> str:
    """How much the live denoiser is taking off, and how far behind it is."""
    return (f"{label} — removing {raw_db - clean_db:.1f} dB right now  ·  "
            f"{latency_s * 1000:.0f} ms behind")


__all__ = ["COMMON_RATES", "METER_FLOOR_DB", "METER_INTERVAL_MS", "MODES", "MODE_FIXED",
           "MODE_STREAM", "MONITOR_OFF", "MONITOR_TIP", "NO_BACKEND", "NO_DEFAULT_INPUT",
           "NO_INPUTS", "TAKE_NOTE", "no_devices_reason",
           "call_text", "check_take", "default_input", "device_space", "input_devices",
           "mono", "monitor_text", "rms_db", "take_text"]
