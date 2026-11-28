// The Files and Markers column: widened by dragging its right edge, and a
// name too long for it cut in the middle, so that the start, which tells one
// recording from another, and the extension both stay in sight.
//
// While the edge is dragged only a guide line moves: changing the column on
// every pointer move would lay the plots out and draw them again each time.
// The width is taken when the button is let go, and the plots redraw once.

/** *width* held to *bounds* ({ min, max }), and to what leaves the plots
 *  *room* pixels of a window *available* wide. Whole pixels. */
export function clampWidth(width, bounds, available = Infinity, room = 0) {
  const high = Math.max(bounds.min, Math.min(bounds.max, available - room));
  return Math.round(Math.min(Math.max(Number(width) || bounds.min, bounds.min), high));
}

/** *name* as it fits, by *fits* (a text -> whether it fits): whole when it
 *  does, otherwise cut in the middle with an ellipsis, keeping the start and
 *  the extension and a little of what is before it:
 *  "very_long_recording_session_take3.wav" -> "very_long_recordi…_take3.wav". */
export function middleEllipsis(name, fits) {
  if (fits(name)) return name;
  const dot = name.lastIndexOf(".");
  // an extension is short and not the whole name: ".wav", ".flac"
  const ext = dot > 0 && name.length - dot <= 6 ? name.slice(dot) : "";
  const stem = ext ? name.slice(0, dot) : name;
  const cut = (kept) => {
    const tail = Math.floor(kept * 0.3);
    return stem.slice(0, kept - tail) + "…" + (tail ? stem.slice(stem.length - tail) : "") + ext;
  };
  // the most of the stem that fits, found by halving
  let low = 0;
  let high = stem.length - 1;
  while (low < high) {
    const mid = Math.ceil((low + high) / 2);
    if (fits(cut(mid))) low = mid; else high = mid - 1;
  }
  return cut(low);
}

/** Each `.name` of *list* cut to its own width, from the whole name kept in
 *  its `data-full`. */
export function fitNames(list) {
  const canvas = fitNames.canvas ??= document.createElement("canvas");
  const context = canvas.getContext("2d");
  for (const span of list.querySelectorAll(".name[data-full]")) {
    const full = span.dataset.full;
    const room = span.clientWidth;
    if (!room) { span.textContent = full; continue; }
    const style = getComputedStyle(span);
    context.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    span.textContent = middleEllipsis(full, (text) => context.measureText(text).width <= room);
  }
}

/** Make *handle* drag the width of *app*'s first column. *bounds* gives the
 *  default, min and max; *room* is what the plots keep; *done(width)* is told
 *  the width once it is taken, by a drag or by a double-click back to the
 *  default. */
export function resizable(app, handle, guide, { bounds, room, done }) {
  const available = () => app.clientWidth;
  const widthAt = (event) => {
    // the pointer and the box are in the window's pixels; the column is in
    // the page's, which Settings may zoom
    const box = app.getBoundingClientRect();
    const scale = box.width ? app.clientWidth / box.width : 1;
    return clampWidth((event.clientX - box.left) * scale, bounds(), available(), room);
  };
  const take = (width) => {
    app.style.setProperty("--side-w", `${width}px`);
    done(width);
  };
  let dragging = false;
  handle.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    dragging = true;
    handle.setPointerCapture(event.pointerId);
    guide.style.left = `${widthAt(event)}px`;
    guide.hidden = false;
    app.classList.add("resizing");
    event.preventDefault();
  });
  handle.addEventListener("pointermove", (event) => {
    if (dragging) guide.style.left = `${widthAt(event)}px`;
  });
  const end = (event, keep) => {
    if (!dragging) return;
    dragging = false;
    guide.hidden = true;
    app.classList.remove("resizing");
    if (keep) take(widthAt(event));
  };
  handle.addEventListener("pointerup", (event) => end(event, true));
  handle.addEventListener("pointercancel", (event) => end(event, false));
  handle.addEventListener("dblclick", () => take(bounds().default));
  // the keyboard as well: the arrows move it 16 pixels at a time
  handle.addEventListener("keydown", (event) => {
    const step = event.key === "ArrowLeft" ? -16 : event.key === "ArrowRight" ? 16 : 0;
    if (!step) return;
    const now = Number.parseFloat(getComputedStyle(app).getPropertyValue("--side-w"))
      || bounds().default;
    take(clampWidth(now + step, bounds(), available(), room));
    event.preventDefault();
  });
}
