// A canvas whose x axis is time, with a selection, a playhead and markers.
//
// The waveform and the spectrogram show different things but behave the same
// along time: the same drag to select, the same click to seek, the same wheel
// to zoom. That behaviour lives here once, so the two cannot disagree about
// where "1.2 seconds" is.

import { ticks, timeTick } from "./format.js";
import { pixelRatio, pointIn } from "./zoom.js";

export const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

/** A drag shorter than this is a click. */
const CLICK_PIXELS = 3;
/** How close to a selection edge grabs the edge instead of starting anew. */
const EDGE_PIXELS = 6;

/** The right margin, and the wider one a second axis needs there. Both
 *  plots take the same one at the same time: they share a time axis, and a
 *  gutter on one and not the other would put one instant in two places. */
const RIGHT = 14;
export const RIGHT_GUTTER = 62;

export class TimePlot {
  /**
   * @param canvas   the element to draw on
   * @param view     the shared TimeView
   * @param hooks    { onSelect(t0, t1), onSeek(t), onHover(t, y) | onHover(null) };
   *                 without an onSelect a drag selects nothing
   */
  constructor(canvas, view, hooks = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.view = view;
    this.hooks = hooks;
    this.margin = { left: 64, right: RIGHT, top: 10, bottom: 24 };
    this.selection = null;      // [t0, t1] or null
    this.playhead = null;       // seconds or null
    this.markers = [];          // [{ start, end, label }]
    this.of = "";               // whose audio to ask the server for; "" the open clip
    this.origin = 0;            // where the audio starts in its file, for the axis
    this.timeText = timeTick;
    this.hoverX = null;
    this.drag = null;
    this.colors = {};
    this.pending = false;
    this.readColors();

    new ResizeObserver(() => this.resize()).observe(canvas);
    view.onChange(() => { this.viewChanged(); this.requestDraw(); });
    canvas.addEventListener("pointerdown", (e) => this.pointerDown(e));
    canvas.addEventListener("pointermove", (e) => this.pointerMove(e));
    canvas.addEventListener("pointerup", (e) => this.pointerUp(e));
    canvas.addEventListener("pointerleave", () => this.leave());
    canvas.addEventListener("wheel", (e) => this.wheel(e), { passive: false });
    canvas.addEventListener("dblclick", (e) => this.doubleClick(e));
    canvas.addEventListener("contextmenu", (e) => this.contextMenu(e));
  }

  readColors() {
    for (const name of ["canvas", "ink", "grid", "border", "axis", "hint", "wave", "wave-mid",
                        "loudness", "pitch", "select", "select-fill", "select-on-image",
                        "select-fill-on-image", "playhead", "marker", "marker-on-image"]) {
      this.colors[name] = css(`--${name}`);
    }
  }

  /** The colours of what lies over the plot. The spectrogram has others: what
   *  is under them there is its image, and not the canvas. */
  get over() {
    const c = this.colors;
    return { select: c.select, fill: c["select-fill"], playhead: c.playhead,
             marker: c.marker, tab: c.canvas };
  }

  // ------------------------------------------------------------ geometry

  resize() {
    const dpr = pixelRatio(this.canvas);
    const { clientWidth: w, clientHeight: h } = this.canvas;
    if (w === 0 || h === 0) return;
    this.dpr = dpr;
    this.width = w;
    this.height = h;
    this.canvas.width = Math.round(w * dpr);
    this.canvas.height = Math.round(h * dpr);
    this.resized();
    this.requestDraw();
  }

  /** The drawing area inside the axes, in CSS pixels. */
  get area() {
    const m = this.margin;
    return { x: m.left, y: m.top, w: Math.max(1, this.width - m.left - m.right),
             h: Math.max(1, this.height - m.top - m.bottom) };
  }

  timeToX(t) {
    const a = this.area;
    return a.x + ((t - this.view.t0) / this.view.span) * a.w;
  }

  xToTime(x) {
    const a = this.area;
    return this.view.t0 + ((x - a.x) / a.w) * this.view.span;
  }

  inArea(x, y) {
    const a = this.area;
    return x >= a.x && x <= a.x + a.w && y >= a.y && y <= a.y + a.h;
  }

  // ------------------------------------------------------------ drawing

  requestDraw() {
    if (this.pending) return;
    this.pending = true;
    requestAnimationFrame(() => {
      this.pending = false;
      this.draw();
    });
  }

  draw() {
    if (!this.width) return;
    const ctx = this.ctx;
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    // painted, margins and all: a plot saved as an image stands on another ground
    ctx.fillStyle = this.colors.canvas;
    ctx.fillRect(0, 0, this.width, this.height);
    const a = this.area;

    ctx.save();
    ctx.beginPath();
    ctx.rect(a.x, a.y, a.w, a.h);
    ctx.clip();
    this.drawTimeGrid(ctx, a);
    this.drawContent(ctx, a);
    this.drawMarkers(ctx, a);
    this.drawSelection(ctx, a);
    this.drawPlayhead(ctx, a);
    this.drawHover(ctx, a);
    ctx.restore();

    this.drawTimeAxis(ctx, a);
    this.drawValueAxis(ctx, a);
    this.drawRightAxis(ctx, a);
  }

  /** What the plot is of; drawn over the grid and under the overlays. */
  drawContent() {}

  /** The vertical axis's labels, in the left margin. */
  drawValueAxis() {}

  /** A second axis in the right gutter, when the plot has one. */
  drawRightAxis() {}

  /** Make room on the right for a second axis, or give it back. */
  setRightGutter(on) {
    const right = on ? RIGHT_GUTTER : RIGHT;
    if (this.margin.right === right) return;
    this.margin.right = right;
    this.resized();
    this.requestDraw();
  }

  /** The ticks, round numbers in the file rather than from where the audio starts. */
  timeTicks(a) {
    return ticks(this.view.t0 + this.origin, this.view.t1 + this.origin, a.w, 90);
  }

  drawTimeGrid(ctx, a) {
    const { values } = this.timeTicks(a);
    ctx.strokeStyle = this.colors.grid;
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (const v of values) {
      const x = Math.round(this.timeToX(v - this.origin)) + 0.5;
      ctx.moveTo(x, a.y);
      ctx.lineTo(x, a.y + a.h);
    }
    ctx.stroke();
  }

  drawTimeAxis(ctx, a) {
    const { step, values } = this.timeTicks(a);
    ctx.fillStyle = this.colors.axis;
    ctx.font = `11px ${monoFont()}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    for (const v of values) {
      const x = this.timeToX(v - this.origin);
      if (x < a.x + 12 || x > a.x + a.w - 12) continue;
      ctx.fillText(this.timeText(v, step), x, a.y + a.h + 6);
    }
  }

  drawMarkers(ctx, a) {
    if (!this.markers.length) return;
    const { marker } = this.over;
    ctx.save();
    for (const m of this.markers) {
      const x0 = this.timeToX(m.start);
      if (m.end !== null && m.end !== undefined && m.end > m.start) {
        const x1 = this.timeToX(m.end);
        ctx.globalAlpha = 0.1;
        ctx.fillStyle = marker;
        ctx.fillRect(x0, a.y, x1 - x0, a.h);
        ctx.globalAlpha = 1;
      }
      ctx.strokeStyle = marker;
      ctx.setLineDash([4, 4]);
      ctx.beginPath();
      ctx.moveTo(Math.round(x0) + 0.5, a.y);
      ctx.lineTo(Math.round(x0) + 0.5, a.y + a.h);
      ctx.stroke();
    }
    ctx.setLineDash([]);
    this.drawMarkerLabels(ctx, a);
    ctx.restore();
  }

  /** Each marker's name at the top of its line, on a tab so it reads over
   *  whatever is drawn there, cut short where the next marker or the edge
   *  of the plot comes first. The list beside the plots has it in full. */
  drawMarkerLabels(ctx, a) {
    const { marker, tab } = this.over;
    ctx.font = `11px ${css("--font-ui")}`;
    ctx.textBaseline = "top";
    ctx.textAlign = "left";
    const shown = this.markers.filter((m) => m.label)
      .map((m) => ({ label: m.label, x: this.timeToX(m.start) }))
      .filter((m) => m.x >= a.x - 1 && m.x <= a.x + a.w)
      .sort((p, q) => p.x - q.x);
    shown.forEach((m, i) => {
      const left = m.x + 2;
      const right = Math.min(a.x + a.w, i + 1 < shown.length ? shown[i + 1].x - 2 : Infinity);
      let text = m.label;
      while (text.length > 1 && ctx.measureText(text).width + 8 > right - left) {
        text = `${text.slice(0, -2)}…`;
      }
      const w = ctx.measureText(text).width + 8;
      if (w > right - left || text === "…") return;
      ctx.fillStyle = tab;
      ctx.fillRect(left, a.y + 2, w, 16);
      ctx.fillStyle = marker;
      ctx.fillText(text, left + 4, a.y + 4);
    });
  }

  drawSelection(ctx, a) {
    const s = this.selection;
    if (!s) return;
    const x0 = this.timeToX(s[0]);
    const x1 = this.timeToX(s[1]);
    const { select, fill } = this.over;
    ctx.fillStyle = fill;
    ctx.fillRect(x0, a.y, x1 - x0, a.h);
    ctx.strokeStyle = select;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    for (const x of [x0, x1]) {
      ctx.moveTo(x, a.y);
      ctx.lineTo(x, a.y + a.h);
    }
    ctx.stroke();
  }

  drawPlayhead(ctx, a) {
    if (this.playhead === null) return;
    const x = Math.round(this.timeToX(this.playhead)) + 0.5;
    if (x < a.x || x > a.x + a.w) return;
    ctx.strokeStyle = ctx.fillStyle = this.over.playhead;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(x, a.y);
    ctx.lineTo(x, a.y + a.h);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(x - 5, a.y);
    ctx.lineTo(x + 5, a.y);
    ctx.lineTo(x, a.y + 6);
    ctx.closePath();
    ctx.fill();
  }

  drawHover(ctx, a) {
    if (this.hoverX === null || this.drag) return;
    ctx.save();
    ctx.globalAlpha = 0.4;
    ctx.strokeStyle = this.over.playhead;
    ctx.lineWidth = 1;
    ctx.beginPath();
    const x = Math.round(this.hoverX) + 0.5;
    ctx.moveTo(x, a.y);
    ctx.lineTo(x, a.y + a.h);
    ctx.stroke();
    ctx.restore();
  }

  // ------------------------------------------------------------ state

  setSelection(selection) { this.selection = selection; this.requestDraw(); }
  setPlayhead(seconds) { this.playhead = seconds; this.requestDraw(); }
  setMarkers(markers) { this.markers = markers || []; this.requestDraw(); }

  /** Called when the view changes; a subclass fetches new data here. */
  viewChanged() {}
  resized() {}

  // ------------------------------------------------------------ input

  pointerDown(e) {
    if (!this.view.duration) return;
    const { x, y } = pointIn(e, this.canvas);
    if (!this.inArea(x, y)) return;
    this.canvas.setPointerCapture(e.pointerId);
    if (e.button === 1 || (e.button === 0 && e.altKey)) {
      this.drag = { mode: "pan", x, t0: this.view.t0 };
      return;
    }
    if (e.button !== 0) return;
    const selects = Boolean(this.hooks.onSelect);
    if (e.shiftKey && selects) {
      // Shift carries the selection to the click, from whichever edge is
      // further away, or selects from the playhead when there is none
      const t = Math.min(Math.max(this.xToTime(x), 0), this.view.duration);
      let anchor = this.playhead ?? t;
      if (this.selection) {
        const [a, b] = this.selection;
        anchor = Math.abs(t - a) < Math.abs(t - b) ? b : a;
      }
      this.selection = [Math.min(anchor, t), Math.max(anchor, t)];
      this.drag = { mode: "edge", x, anchor };
      this.hooks.onSelecting?.(this.selection);
      this.requestDraw();
      return;
    }
    let mode = "pending";
    let anchor = this.xToTime(x);
    if (this.selection && selects) {
      const xa = this.timeToX(this.selection[0]);
      const xb = this.timeToX(this.selection[1]);
      if (Math.abs(x - xa) <= EDGE_PIXELS) { mode = "edge"; anchor = this.selection[1]; }
      else if (Math.abs(x - xb) <= EDGE_PIXELS) { mode = "edge"; anchor = this.selection[0]; }
    }
    this.drag = { mode, x, anchor };
  }

  pointerMove(e) {
    const { x, y } = pointIn(e, this.canvas);
    const d = this.drag;
    if (!d) {
      const inside = this.inArea(x, y) && this.view.duration > 0;
      this.hoverX = inside ? x : null;
      this.canvas.style.cursor = inside && this.nearEdge(x) ? "ew-resize" : "";
      this.hooks.onHover?.(inside ? this.xToTime(x) : null, inside ? this.valueAt(y) : null);
      this.requestDraw();
      return;
    }
    if (d.mode === "pan") {
      const dt = ((x - d.x) / this.area.w) * this.view.span;
      this.view.set(d.t0 - dt, d.t0 - dt + this.view.span);
      return;
    }
    if (d.mode === "pending" && Math.abs(x - d.x) < CLICK_PIXELS) return;
    if (!this.hooks.onSelect) { d.mode = "nothing"; return; }       // nor is it a click
    if (d.mode === "pending") d.mode = "select";
    const t = Math.min(Math.max(this.xToTime(x), 0), this.view.duration);
    this.selection = [Math.min(d.anchor, t), Math.max(d.anchor, t)];
    this.hooks.onSelecting?.(this.selection);
    this.requestDraw();
  }

  pointerUp(e) {
    const d = this.drag;
    this.drag = null;
    if (!d) return;
    if (d.mode === "pending") {
      const { x } = pointIn(e, this.canvas);
      this.hooks.onSeek?.(Math.min(Math.max(this.xToTime(x), 0), this.view.duration));
    } else if ((d.mode === "select" || d.mode === "edge") && this.selection) {
      this.hooks.onSelect?.(this.selection[0], this.selection[1]);
    }
  }

  /** A right click: the time and value under it, or the value axis, for
   *  the menu the window builds. */
  contextMenu(e) {
    e.preventDefault();
    if (!this.view.duration) return;
    const { x, y } = pointIn(e, this.canvas);
    const a = this.area;
    if (y < a.y || y > a.y + a.h || x > a.x + a.w) return;
    const onAxis = x < a.x;
    this.hooks.onContextMenu?.(e, {
      time: onAxis ? null : Math.min(Math.max(this.xToTime(x), 0), this.view.duration),
      value: this.valueAt(y), onAxis,
    });
  }

  leave() {
    this.hoverX = null;
    this.hooks.onHover?.(null, null);
    this.requestDraw();
  }

  nearEdge(x) {
    if (!this.selection || !this.hooks.onSelect) return false;
    return Math.abs(x - this.timeToX(this.selection[0])) <= EDGE_PIXELS ||
           Math.abs(x - this.timeToX(this.selection[1])) <= EDGE_PIXELS;
  }

  wheel(e) {
    if (!this.view.duration) return;
    e.preventDefault();
    const time = this.xToTime(pointIn(e, this.canvas).x);
    // a trackpad's sideways swipe, or Shift with a wheel, scrolls; the plain
    // wheel zooms around the pointer, as in every audio editor
    const sideways = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : (e.shiftKey ? e.deltaY : 0);
    if (sideways) {
      this.view.pan((sideways / this.area.w) * this.view.span);
      return;
    }
    this.view.zoomAt(time, Math.exp(e.deltaY * 0.0015));
  }

  /** The vertical axis's value at *y*, for the hover readout. */
  valueAt() { return null; }

  /** Zoom to the selection or out to the whole clip; a plot with a
   *  vertical axis of its own can take double-clicks on that instead. */
  doubleClick() { this.hooks.onDoubleClick?.(); }
}

export function monoFont() {
  return css("--font-mono") || "monospace";
}
