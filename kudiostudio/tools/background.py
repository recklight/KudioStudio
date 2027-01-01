# -*- coding: utf-8 -*-
"""Two checks that go by the background of a recording: how loud it is next to the voice
(`Noise`), and whether it changes part of the way through (`Changes`).

kudio measures both over a whole file, and takes the blocks of it one after the other. The
loop in `kudiostudio.tools.checks` reads every file once, for all the checks, and hands out
its parts one after the other. So each of the two has kudio running in a thread of its own,
which waits there for the next part (`_Feed`), and the file is not read again.

The limits of `Noise` were set on 26 talkers of VoiceBank-DEMAND's training set, 100 sentences
of each, clean and with the corpus's noises at 16 kHz. Of the clean ones 0.3% are told as
noisy, and of 0.2% it cannot tell. With noise at an SNR of 15 dB it is 0.6 and 1.4%, at 10 dB
44 and 21%, at 5 dB 51 and 42%, and at 0 dB 26 and 72%: where the noise is as loud as the
voice, kudio mostly cannot make out the voice.
"""
from __future__ import annotations

import math
import threading
from typing import Any, Callable, Dict, Iterable, Iterator, Mapping, Optional, Sequence, Tuple

import numpy as np

import kudio
from kudiostudio.tools.checks import (LOOK, NOTE, UNSURE, Check, Finding, Kind, Outcome, Part,
                                      Stopped, Take, stamp)
from kudiostudio.tools.params import Param

#: the level is taken in frames of this many seconds, as kudio takes it
FRAME = 0.03
#: the loudest part of a recording that does not count in how loud all of it is: with one
#: knock it would pass for a voice. kudio leaves knocks out of the background as well
KNOCKS = 0.05
#: with that left out and the pauses in it, all of a recording is so many dB nearer to its
#: background than the voice is
PAUSES_IN_IT = 3.0
#: kudio's figure for the SNR says no more than "loud" under the one, and "clean" over the
#: other
LEAST_SNR, MOST_SNR = 5.0, 20.0
#: two levels that are less than this many dB apart are the same
SAME = 1.0
#: kudio's reasons for giving no SNR, in words
WHY = {"too short": "the recording is too short", "no pauses": "there is no pause in it",
       "digital silence": "the pauses are all zeros",
       "no clear speech": "no clear voice was made out"}


class _Feed:
    """What *read*, a function of kudio, makes of blocks that come one at a time."""

    def __init__(self, read: Callable[[Iterable[kudio.Block]], Any]):
        self._next: Any = None
        self._asked, self._given = threading.Semaphore(0), threading.Semaphore(0)
        self._found: Any = None
        self._error: Optional[BaseException] = None
        threading.Thread(target=self._run, args=(read,), daemon=True).start()
        self._asked.acquire()
        if self._error is not None:             # before it asked for anything
            raise self._error

    def _run(self, read: Callable[[Iterable[kudio.Block]], Any]) -> None:
        try:
            blocks = self._blocks()
            self._found = read(blocks)
            for _ in blocks:            # it may know before the end, and `give` still waits
                pass
        except BaseException as e:  # noqa: BLE001 - raised again in `give`
            self._error = e
        finally:
            self._asked.release()

    def _blocks(self) -> Iterator[kudio.Block]:
        while True:
            self._asked.release()
            self._given.acquire()
            if isinstance(self._next, Stopped):
                raise self._next
            if self._next is None:
                return
            yield self._next

    def give(self, block: Optional[kudio.Block]) -> Any:
        """Hand over the next block and wait until it has been dealt with. After the last
        comes None, and that gives the result."""
        self._next = block
        self._given.release()
        self._asked.acquire()
        if self._error is not None:
            raise self._error
        return self._found

    def drop(self) -> None:
        """Let go of a file that nobody will ask about any more."""
        self._next = Stopped()
        self._given.release()


class _WholeFile(Check):
    """A check by a function of kudio that has to go through the whole of a file.

    It goes by what `Part.heard` has of the first part with any sound in it, the average or a
    channel, and stays with that to the end."""

    #: both of them together take half the time again of the checks that are ticked at first
    slow = True

    def __init__(self, settings: Optional[Mapping[str, Any]] = None):
        self._feed: Optional[_Feed] = None
        self._channel: Optional[int] = None
        self._settled = False
        super().__init__(settings)

    # static, all of them: a thread that waits must not be what keeps its check alive
    @staticmethod
    def _read(blocks: Iterable[kudio.Block]) -> Any:
        raise NotImplementedError

    def _drop(self) -> None:
        feed, self._feed = self._feed, None
        if feed is not None:
            feed.drop()

    # a file with damaged samples never gets to `conclude`, nor does one that Stop came in
    __del__ = _drop

    def measure(self, part: Part) -> np.ndarray:
        if part.first == 0:
            self._drop()
            self._settled = False
            self._feed = _Feed(self._read)
        together, _ = part.together()
        if not self._settled:
            self._channel, _ = part.heard()
            self._settled = bool(together.any())
        y = part.mean()[0] if self._channel is None else together[:, self._channel]
        self._feed.give(kudio.Block(y, part.sr, part.first, 0, 0))
        return y

    def _answer(self) -> Any:
        feed, self._feed = self._feed, None
        return feed.give(None)


class Noise(_WholeFile):
    code = "noise"
    title = "Background noise"
    about = ("How far the voice is over what is left in the pauses. It is for recordings of "
             "talk: in one of a machine or a steady sound nothing stands out, and it says that "
             "it cannot tell. A room that echoes counts as noise, and people who talk in the "
             "background count as voice. Noise that gets much louder part of the way through can "
             "be missed, and so can noise in only one of several channels, since it goes by "
             "their average.")
    params = (
        Param("under", "Voice over the background by less than", "float", 12.0, min=3.0,
              max=MOST_SNR, step=1.0, decimals=0, suffix=" dB",
              tip="At 12 dB, about half of the recordings with noise 10 dB under the voice are "
                  "told as noisy, and hardly any with noise 15 dB under it."),)
    kinds = {
        "noisy": Kind("Noisy", LOOK,
                      "Noisy: the voice is about {} dB over the background, or less."),
        "low": Kind("Noisy, mostly low", LOOK,
                    "Noisy, and most of it is under 300 Hz: the voice is about {} dB over the "
                    "background, or less."),
        "unclear": Kind("Cannot tell how noisy", UNSURE,
                        "No clear voice over the background, which is at {} dBFS: nobody may be "
                        "talking, or the noise covers it."),
        "no-pause": Kind("No pause to measure the noise in", UNSURE,
                         "Too short, without a pause, or with pauses that are all zeros, so the "
                         "background cannot be measured, and the quiet moments are hardly "
                         "quieter than the rest."),
        # a note, or a folder of short clean sentences would be one that it cannot tell of
        "unmeasured": Kind("Voice over the background not measured", NOTE,
                           "How far the voice is over the background was not measured: {}. All of "
                           "it together is {} dB over its quiet moments, so it does not count as "
                           "noisy."),
    }
    columns = ("Noise", "SNR")

    @classmethod
    def describe(cls) -> Dict[str, Any]:
        """Why there is no figure makes nothing of a file, so the page has no choice there."""
        out = super().describe()
        del out["kinds"]["unmeasured"]
        return out

    @staticmethod
    def _read(blocks: Iterable[kudio.Block]) -> kudio.BackgroundNoise:
        return kudio.BackgroundNoise.from_blocks(blocks)

    def measure(self, part: Part) -> np.ndarray:
        """The power of each frame, without its offset."""
        y, size = super().measure(part), max(round(FRAME * part.sr), 1)
        return np.var(y[:len(y) // size * size].reshape(-1, size), axis=1,
                      dtype=np.float64).astype(np.float32)

    def conclude(self, take: Take, measured: Sequence[np.ndarray]) -> Outcome:
        noise = self._answer()
        values = {"noise_dbfs": noise.floor_dbfs, "noise_low_dbfs": noise.low_dbfs,
                  "noise_mid_dbfs": noise.mid_dbfs, "noise_high_dbfs": noise.high_dbfs,
                  "snr_db": noise.snr_db, "noise_reason": noise.snr_reason}
        under, where = self.settings["under"], {"channel": self._channel, "unit": "dB"}
        if noise.snr_db < under:
            low = noise.low_dbfs > noise.floor_dbfs - 10.0 * math.log10(2.0)
            return Outcome((self.found(
                "low" if low else "noisy", f"{max(noise.snr_db, LEAST_SNR):.0f}",
                value=noise.snr_db, threshold=under, **where),), values)
        frames = np.concatenate(measured)
        power = frames[frames > 0]
        if noise.snr_reason and len(frames) and not len(power):
            return Outcome((), values, done=False)          # all zeros, and the file says so
        if noise.snr_reason:
            # a noise that goes on is not over the quietest moments, so what stands out over
            # those by enough is not in noise, whoever or whatever it is
            over = 0.0
            if len(power):
                floor = (float(np.percentile(power, 10)) if noise.floor_reason
                         else 10.0 ** (noise.floor_dbfs / 10.0))
                kept = np.sort(power)[:math.ceil((1.0 - KNOCKS) * len(power))]
                over = float(kept.mean()) / floor - 1.0
            over = 10.0 * math.log10(over) if over > 0 else -math.inf
            least = under - PAUSES_IN_IT
            if over >= least:
                found = self.found("unmeasured", WHY.get(noise.snr_reason, noise.snr_reason),
                                   f"{over:.0f}", value=over, threshold=least, **where)
            elif noise.floor_reason:
                found = self.found("no-pause", **where)
            else:
                found = self.found("unclear", f"{noise.floor_dbfs:.0f}", **where)
            return Outcome((found,), values)
        return Outcome((), values)


class Changes(_WholeFile):
    code = "changes"
    title = "Changes part of the way through"
    about = ("Where the background gets louder or quieter and stays that way: the gain was "
             "turned, another microphone was used, a fan came on. It needs 40 seconds or more. "
             "In a meeting about half of the changes of the gain by 6 dB are missed, and so are "
             "slow ones, and those that are taken back within two minutes. A change in only one "
             "of several channels can be missed too, since it goes by their average. Not every "
             "change is a fault.")
    kinds = {
        "louder": Kind("Background gets louder", LOOK,
                       "From {} on, the background is {} dB louder."),
        "quieter": Kind("Background gets quieter", LOOK,
                        "From {} on, the background is {} dB quieter."),
        "voice": Kind("Voice at another level", LOOK,
                      "From {} on, the voice is at {} dBFS. Before that it is at {} dBFS."),
        "other": Kind("Quiet moments at another level", LOOK,
                      "From {} on, the quiet moments are at another level."),
        # no more than a note, or every short file would be one that it cannot tell of
        "short": Kind("Too short to look for a change", NOTE,
                      "Less than 40 s of sound, too short to look for a change."),
    }

    @classmethod
    def describe(cls) -> Dict[str, Any]:
        """Why a file was not looked at makes nothing of it, so the page has no choice there."""
        out = super().describe()
        del out["kinds"]["short"]
        return out

    @staticmethod
    def _read(blocks: Iterable[kudio.Block]) -> kudio.Changes:
        return kudio.Changes.from_blocks(blocks)

    def measure(self, part: Part) -> None:
        super().measure(part)

    def conclude(self, take: Take, measured: Sequence[None]) -> Outcome:
        changes = self._answer()
        if changes.reason:
            return Outcome((self.found("short", channel=self._channel),), done=False)
        values = {"changes": len(changes)}
        if changes:
            pairs = list(zip(*((c.time, *c.floor_dbfs, *c.speech_dbfs) for c in changes.found)))
            values.update(zip(("change_at", "noise_before", "noise_after", "voice_before",
                               "voice_after"), map(_in_a_row, pairs)))
        return Outcome(tuple(self._told(c) for c in changes.found), values)

    def _told(self, c: kudio.Change) -> Finding:
        at, where = stamp(round(c.time)), {"start": c.time, "channel": self._channel}
        by, voice = (after - before for before, after in (c.floor_dbfs, c.speech_dbfs))
        # nan is no difference either. Found by the quiet moments, a change can leave both as
        # they were: a gate that was switched on, or a noise that comes and goes
        if abs(by) >= SAME:
            return self.found("louder" if by > 0 else "quieter", at, f"{abs(by):.0f}", value=by,
                              unit="dB", **where)
        if abs(voice) >= SAME:
            before, after = c.speech_dbfs
            return self.found("voice", at, f"{after:.0f}", f"{before:.0f}", value=voice,
                              unit="dB", **where)
        return self.found("other", at, **where)


def _in_a_row(figures: Tuple[float, ...]) -> str:
    """*figures* in one cell of a CSV. Excel takes what begins with a minus for a formula."""
    text = " ".join(f"{x:.1f}" for x in figures)
    return f" {text}" if text.startswith("-") else text


__all__ = ["Noise", "Changes"]
