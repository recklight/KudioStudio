// One stretch of a recording to look at and to listen to, beside the list of what
// the checks found.
//
// The server cuts it out of the file and keeps one, apart from the clip that is open
// for editing; the plots and the sound are asked for from there. The browser plays it.
// Nothing that is open for editing is touched, and none of its settings, the gain least
// of all, goes for this one: a very quiet recording is heard as it is.
//
// Every click on a line raises a number, and an answer to an older one is dropped.
// Stopping and leaving the page raise it as well, so nothing begins to play afterwards.

import { hertz, stamp, timeTick } from "./format.js";
import { t } from "./i18n.js";
import { SpectrogramPlot } from "./spectrogram.js";
import { TimeView } from "./view.js";
import { WaveformPlot } from "./waveform.js";

const $ = (id) => document.getElementById(id);

const TOKEN = document.querySelector('meta[name="kudio-token"]').content;

/** A file that takes longer than this to answer, in ms, says that it is being read. */
const SLOW = 300;

const SAID = {
  reading: "Reading…",
  nothing: "There is nothing to play through on this computer right now, so ▶ makes no sound. The picture is still there to look at.",
  failed: "It would not play. Check the speakers or headphones and press ▶ again.",
  press: "Press ▶ to play.",
};

/** Whether the browser tells how many devices there are to play through. Chrome, Edge and
 *  the window on Windows do; others want the microphone allowed first, and say none. */
export function tellsDevices({ userAgent = "", mediaDevices } = {}) {
  return Boolean(mediaDevices?.enumerateDevices) && /\b(Chrome|Edg)\//.test(userAgent)
    && !/QtWebEngine/.test(userAgent);
}

/** A tick of the axis: a time in the file, with as many decimals as tell it from the next. */
export function placeTick(seconds, step) {
  if (step >= 0.1) return stamp(seconds);
  const [whole, rest] = timeTick(Math.max(0, seconds), step).split(".");
  return `${stamp(Number(whole))}.${rest}`;
}

/** The running clock: the tenth is always there, or the figures would jump. */
export function clockText(seconds) {
  const tenths = Math.floor(10 * Math.max(0, seconds) + 1e-6);
  return `${stamp(Math.floor(tenths / 10))}.${tenths % 10}`;
}

/** What a channel is called: *channel* from 0, or "mean", of *channels*. */
export function channelName(channel, channels) {
  if (channel === "mean") return t("All channels averaged");
  if (channels === 2) return t(channel ? "Right channel" : "Left channel");
  return t(`Channel ${channel + 1}`);
}

export class Excerpt {
  /** *ctx* is what a panel gets. */
  constructor(ctx) {
    this.ctx = ctx;
    this.n = 0;               // the newest click
    this.asked = null;        // { path, finding, name, text, detail }, the line that is on show
    this.got = null;          // the server's answer to it; the plots and the sound are of that
    this.said = "";
    this.onPlayed = null;     // is told the line, once its sound can be heard or there is none
    this.view = new TimeView();
    const hooks = (which) => ({
      onSeek: (time) => this.seek(time),
      onHover: (time, value) => this.hover(which, time, value),
      onDoubleClick: () => this.view.full(),
    });
    this.wave = new WaveformPlot($("excerpt-wave"), this.view, hooks("wave"));
    this.spec = new SpectrogramPlot($("excerpt-spec"), this.view, hooks("spec"));
    this.plots = [this.wave, this.spec];
    for (const plot of this.plots) {
      plot.of = "survey";
      plot.timeText = placeTick;
    }
    // no part of the page that is built again in another language, or the sound would stop
    this.audio = document.createElement("audio");
    this.audio.addEventListener("play", () => this.playing(true));
    this.audio.addEventListener("pause", () => this.playing(false));
    this.audio.addEventListener("playing", () => {
      // without an answer yet, it is of the line before
      if (this.got && this.said !== "nothing") this.onPlayed?.(this.asked);
    });
    // the device is gone in the middle of it, say
    this.audio.addEventListener("error", () => {
      if (!this.canPlay) return;
      this.audio.pause();
      this.say("failed");
    });
    this.audio.addEventListener("ended", () => {
      if (!this.canPlay) return;
      this.audio.currentTime = this.got.from - this.got.t0;     // ▶ plays it again
      this.playing(false);
    });
    $("check-play").addEventListener("click", () => this.toggle());
    $("excerpt-channel").addEventListener("change", (e) => {
      const { value } = e.target;
      e.target.blur();                        // or the arrows would go on choosing here
      this.again({ channel: value === "mean" ? value : Number(value), other: this.got.swapped });
    });
    $("excerpt-other").addEventListener("click", () => {
      if (this.got) this.look(this.asked, { other: !this.got.swapped });
    });
    $("excerpt-spectrogram").addEventListener("click", () => {
      ctx.memory.noSpectrogram = !ctx.memory.noSpectrogram;
      this.drawLower();
    });
    globalThis.navigator?.mediaDevices?.addEventListener?.("devicechange", () => this.replugged());
    this.draw();
  }

  /** The spectrogram has its colours only once this is there. */
  loadColormap(name) { return this.spec.loadColormap(name); }

  // ---------------------------------------------------------------- one line

  /** Show *line*, { path, finding, name, text, detail }, and play it. *from* is where in the
   *  file to begin, or null for where the server says; *play* false leaves it stopped. */
  async look(line, { channel = null, other = false, from = null, play = true } = {}) {
    const n = this.turnTo(line);
    const slow = setTimeout(() => {
      if (n !== this.n) return;
      this.say("reading");
      this.draw();
    }, SLOW);
    let got = null;
    try {
      got = await this.ctx.window("survey.look", [line.path, line.finding, n], { channel, other });
    } catch { /* the status bar has it */ } finally {
      clearTimeout(slow);
    }
    if (n !== this.n) return;
    this.got = got && { ...got, swapped: other };
    this.said = "";
    this.draw();
    if (!got || got.why) return;
    this.point(from ?? got.from);
    if (play) await this.play();
  }

  /** It is *line* from now on. The picture stays until there is another one, but ▶ is not
   *  for what was before. Gives the number of this click. */
  turnTo(line) {
    const n = this.stop();
    this.asked = line;
    this.got = null;
    return n;
  }

  /** The same place again, by another channel: it goes on from the second it is at. */
  again(how) {
    if (!this.canPlay) return;
    const { currentTime, paused } = this.audio;
    this.look(this.asked, { ...how, from: this.got.t0 + currentTime, play: !paused });
  }

  /** Show what is known of a *line* that there is nothing to hear of. */
  tell(line) {
    this.turnTo(line);
    this.said = "";
    this.draw();
    if (line) this.onPlayed?.(line);
  }

  clear() { this.tell(null); }

  // ------------------------------------------------------------------- sound

  get canPlay() { return Boolean(this.got && !this.got.why); }

  /** Put the sound at *time* in the file, ready to be played. */
  point(time) {
    const { n, t0 } = this.got;
    const src = `/data/excerpt?token=${encodeURIComponent(TOKEN)}&n=${n}`;
    if (this.src !== src) {
      this.src = src;
      this.audio.src = src;
    }
    this.audio.currentTime = Math.max(0, time - t0);
    this.tick();
  }

  async play() {
    const { n } = this;
    if (await this.silent()) {
      if (n !== this.n) return;
      this.say("nothing");
    } else if (n !== this.n) {
      return;
    } else {
      this.say("");
    }
    try {
      await this.audio.play();
    } catch (error) {
      // the next line cuts this one off, and that is no failure
      if (n !== this.n || error.name === "AbortError") return;
      this.say(error.name === "NotAllowedError" ? "press" : "failed");
    }
  }

  /** Stop, and drop whatever is on its way. Gives the number of the click that comes next. */
  stop() {
    this.n += 1;
    this.audio.pause();
    if (this.said === "reading") this.say("");      // its answer will not be taken
    return this.n;
  }

  /** The page is left. What was still on its way does not come any more, so its line is
   *  here without a picture. */
  leave() {
    this.stop();
    if (!this.got) this.draw();
  }

  get sounds() { return !this.audio.paused; }

  /** From where the line begins again. */
  restart() {
    this.point(this.got.from);
    this.play();
  }

  toggle() {
    if (this.sounds) this.stop();
    else if (this.canPlay) this.play();
  }

  /** To *time*, seconds from the start of the stretch; what plays goes on from there. */
  seek(time) {
    if (!this.canPlay) return;
    this.audio.currentTime = time;
    this.tick();
  }

  /** Whether there is nothing to play through. The browser itself would not say: it runs
   *  its clock with no sound, and the file would be taken for a silent one. */
  async silent() {
    const { navigator } = globalThis;
    if (!tellsDevices(navigator)) return false;
    try {
      const all = await navigator.mediaDevices.enumerateDevices();
      return !all.some((d) => d.kind === "audiooutput");
    } catch {
      return false;
    }
  }

  async replugged() {
    if (this.said === "nothing" && !(await this.silent())) this.say("");
  }

  playing(on) {
    $("check-results").classList.toggle("playing", on);
    if (on) this.run();
    else this.tick();
  }

  run() {
    if (this.audio.paused) return;
    this.tick();
    this.view.follow(this.audio.currentTime);
    requestAnimationFrame(() => this.run());
  }

  /** The clock and the playhead, by the sound's own clock. */
  tick() {
    if (!this.canPlay) return;
    const at = this.audio.currentTime;
    $("check-time").textContent = clockText(this.got.t0 + at);
    for (const plot of this.plots) plot.setPlayhead(at);
  }

  // ------------------------------------------------------------- on the page

  /** Say *what*, a name from SAID, under the name of the file; "" says nothing. */
  say(what) {
    this.said = what;
    this.drawWords();
  }

  drawWords() {
    const { asked, got } = this;
    $("excerpt-name").textContent = $("excerpt-name").title = got?.name ?? asked?.name ?? "";
    $("excerpt-text").textContent = t(got?.text ?? asked?.text ?? "");
    // that it is too short now for the place says as much
    $("excerpt-changed").hidden = !got?.changed || Boolean(got.why);
    const said = got?.why ?? SAID[this.said] ?? "";
    $("excerpt-said").textContent = t(said);
    $("excerpt-said").hidden = !said;
    $("excerpt-detail").textContent = asked?.detail ?? "";
    $("excerpt-more").hidden = !asked?.detail;
  }

  /** The spectrogram, or only the button that brings it back. */
  drawLower() {
    const { noSpectrogram } = this.ctx.memory;
    $("excerpt-lower").hidden = Boolean(noSpectrogram);
    $("excerpt-spectrogram").textContent = `${t("Spectrogram")} ${noSpectrogram ? "▾" : "▴"}`;
  }

  draw() {
    const { asked, canPlay } = this;
    const got = canPlay ? this.got : null;
    this.drawWords();
    this.drawLower();
    $("excerpt").classList.toggle("bare", !asked);
    $("excerpt-plots").hidden = !got;
    $("check-play").disabled = !got;
    $("check-time").textContent = clockText(got ? got.from : 0);
    $("check-total").textContent = got ? `/ ${stamp(got.seconds)}` : "";
    const lead = got?.mark ? got.mark[0] - got.from : 0;
    $("check-span").textContent = !got ? "" : lead > 0.95
      ? t(`From ${Math.round(lead)} s before it`)
      : !got.mark && got.t1 < got.seconds - 0.05 ? t("Only the first 60 s") : "";
    const channels = got?.channels ?? 1;
    const box = $("excerpt-channel");
    box.hidden = channels < 2;
    box.replaceChildren(...[...Array(channels).keys(), "mean"].map((channel) => {
      const option = document.createElement("option");
      option.value = String(channel);
      option.textContent = channelName(channel, channels);
      return option;
    }));
    box.value = String(got?.channel ?? "mean");
    const other = $("excerpt-other");
    other.hidden = !this.got?.other;
    other.textContent = t(this.got?.swapped ? "Back to the first file" : "Hear the other file");
    if (!got) {
      for (const plot of this.plots) plot.clear();
      return;
    }
    if (this.drawn === got) return;           // the same one, in another language
    this.drawn = got;
    this.view.reset(got.t1 - got.t0, 0);
    // a place without an end is one line
    const mark = got.mark && got.mark.map((time) => (time ?? got.mark[0]) - got.t0);
    this.wave.flag = got.mark ? stamp(got.mark[0]) : "";
    for (const plot of this.plots) {
      plot.origin = got.t0;
      plot.setSelection(mark);
    }
    this.wave.setAudio(got.n, got.peak);
    this.spec.setAudio(got.n);
  }

  hover(which, time, value) {
    const out = $("excerpt-readout");
    if (time === null || !this.canPlay) { out.textContent = ""; return; }
    const at = placeTick(this.got.t0 + time, 0.01);
    out.textContent = which === "wave" ? `${at} · ${value.toFixed(3)}`
      : this.spec.yUnits === "Hz" ? `${at} · ${hertz(value)}Hz`
      : `${at} · ${t(this.spec.label)} ${Math.floor(value)}`;
  }

  /** The analysis may have been set otherwise on the other page. */
  refresh() { if (this.canPlay) this.spec.refresh(); }

  pan(share) { if (this.canPlay) this.view.pan(this.view.span * share); }

  zoom(factor) { if (this.canPlay) this.view.zoomAt(this.audio.currentTime, factor); }
}
