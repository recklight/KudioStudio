// What the checks found, a line for each file, the worst first; and beside it the
// stretch of the file that a line is about (excerpt.js). In place of the list there can be
// the table of figures, the spectra of the folders, or the timeline.
//
// A run can have thousands of files. Of the list and of the table only the lines in view
// are on the page, all of them one height, with blank room above and below for the rest.

import { chart, clockText, clockTick, clockTicks } from "./chart.js";
import { modal } from "./dialogs.js";
import { Excerpt, channelName } from "./excerpt.js";
import { baseName, hertz, stamp } from "./format.js";
import { put, t } from "./i18n.js";
import { svg } from "./icons.js";
import * as ui from "./ui.js";

const $ = (id) => document.getElementById(id);

const LINE = 56;                 // px; matches .found-line
const ROW = 28;                  // px; matches .figure-line
const OVERSCAN = 8;              // lines drawn above and below the view
/** Lines move under a key that is held down, and the one it rests on for this long, in ms,
 *  is read. */
const REST = 150;

/** The list, and what can be in its place, by the buttons that they have. */
const VIEWS = { list: "lines", table: "table", spectra: "spectra", timeline: "timeline" };
/** The verdicts, the worst first: how many files have it, the word for one, and its mark. */
const TALLY = [["unusable", "{} not usable", "v-unusable"], ["look", "{} worth a look", "v-look"],
               ["unsure", "{} not clear", "v-unsure"],
               ["not checked", "{} not checked", "v-unseen"], ["pass", "{} passed", "v-pass"]];
const MARKS = { ...Object.fromEntries(TALLY.map(([verdict, , icon]) => [verdict, icon])),
                note: "v-note" };
/** Columns with words in them, which are translated; there are too many of the others. */
const WORDS = ["Band limit", "Join"];
/** Columns that are of the average of the channels, where Clipped and Flat tops are of each. */
const AVERAGED = ["Peak", "Loudness", "Spectrum diff", "Full scale", "Grid bits", "Band limit",
                  "Noise", "SNR", "Lines", "Comb", "Voice", "Join"];
/** Characters that a name gets in the table before it is cut off. */
const LONGEST = 40;
/** The column that is there when a value of the timeline was measured. */
const MEASURED = { RMS: "Peak", Peak: "Peak", "Band level": "Peak", Lines: "Lines",
                   Comb: "Comb", Voice: "Voice", Join: "Join" };

export function el(tag, className = "", text = "") {
  const node = document.createElement(tag);
  node.className = className;
  if (text) node.textContent = text;
  return node;
}

export function icon(name) {
  const node = el("i");
  node.dataset.icon = name;
  node.innerHTML = svg(name);
  return node;
}

/** The mark of *verdict*, which tells it by its shape as well as by its colour. */
export function mark(verdict) {
  const node = el("span", `mark ${verdict.replace(" ", "-")}`);
  node.append(icon(MARKS[verdict]));
  return node;
}

/** *text* in the current language as what an element is made of, with *nodes* in the places
 *  of its "{}". */
export const filled = (text, ...nodes) => (
  put(text, ...nodes.map((_, i) => `\x01${i}\x01`)).split("\x01")
    .map((part, i) => (i % 2 ? nodes[part] : part)).filter((part) => part !== ""));

/** *parts*, each said by itself, as one line. */
export const joined = (parts) => parts.filter(Boolean).map(t).join(t("; "));

/** *seconds* in words, by the minute from one on. */
export function lasting(seconds) {
  const minutes = Math.round(seconds / 60);
  if (seconds < 59.5) return seconds < 1.5 ? "1 second" : `${Math.round(seconds)} seconds`;
  return minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

/** How many checks of a run could not run at all, in words, or "". */
export function idle({ about }) {
  const n = about.filter((finding) => finding.kind === "missing").length;
  return n > 1 ? `${n} checks not run` : n ? "1 check not run" : "";
}

/** *name* in two parts, so that a long path is cut off before the folder's own name. */
const parted = (name) => {
  const [, before, own] = /^(.*?)([\\/]?[^\\/]*[\\/]?)$/s.exec(name);
  return [el("span", "before", before), el("span", "own", own)];
};

/** Whether *a* and *b* are one line. It goes by the file and the finding: in another order
 *  the lines have other numbers. */
const same = (a, b) => Boolean(a && b) && a.path === b.path && a.finding === b.finding;

const fileLine = (row) => ({ kind: "file", row, path: row.path, finding: row.finding,
                             name: row.name, text: row.text, detail: row.detail,
                             cells: row.cells });

/** How many characters of a fixed width *text* takes: a Chinese one is as wide as two. */
const wide = (text) => [...text].reduce((n, c) => n + (c > "\u2e80" ? 2 : 1), 0);

/** Put into *box* those of *lines* that are in view, each made by *make* and *height* px
 *  high, below what is in *above*. */
function fillView(box, lines, height, make, above = []) {
  const first = Math.max(0, Math.floor((box.scrollTop || 0) / height) - OVERSCAN);
  const last = Math.min(lines.length,
                        first + Math.ceil(box.clientHeight / height) + 2 * OVERSCAN);
  const room = (n) => {
    const blank = el("div");
    blank.style.height = `${n * height}px`;
    return blank;
  };
  box.replaceChildren(...above, room(first), ...lines.slice(first, last).map(make),
                      room(lines.length - last));
}

export class Results {
  /** *page* is what is around it: `mayOpenOver()`, `saveIn(folder, outputs)`, `busy()`,
   *  `edit()`, which changes to the other page, and `cameFrom({ at, of, label, start, text })`,
   *  by which that one knows what was found in the file that was opened there. */
  constructor(ctx, page) {
    this.ctx = ctx;
    this.page = page;
    this.memory = ctx.memory;
    this.excerpt = new Excerpt(ctx);
    this.excerpt.onPlayed = (line) => this.played(line);
    this.lines = [];
    this.rows = {};              // which -> its rows, once they are asked for
    this.more = new Map();       // path -> all that was found in that file, while it is open
    this.columns = [];           // of the table, by the checks that ran
    this.view = "list";          // or one of VIEWS
    this.table = null;           // { which, column, descending, channels, lines, box, ... }
    this.files = () => [];       // the paths of what the spectra or the timeline are made of
    this.timer = null;
    this.asked = this.filled = 0;
    $("excerpt-back").addEventListener("click", () => this.step(-1));
    $("excerpt-next").addEventListener("click", () => this.step(1));
    $("excerpt-edit").addEventListener("click", () => this.toEditor());
    for (const [view, name] of Object.entries(VIEWS)) {
      $(`found-${name}`).addEventListener("click", () => this.turn(view));
    }
    this.list = $("found-list");
    this.list.addEventListener("scroll", () => this.draw());
    const resized = new ResizeObserver(() => this.draw());
    for (const box of [this.list, $("found-view")]) resized.observe(box);
  }

  /** The results of a run that has just ended, or of the one before this page opened. */
  async load(info) {
    this.info = info;
    this.rows = {};
    this.lines = [];             // those of the run before are of other files
    this.more.clear();
    const { lost } = info.result.source;
    this.open = {
      // a folder that would not open is not to be looked for
      "not checked": Object.keys(lost).length > 0,
      pass: false,
    };
    clearTimeout(this.timer);
    this.picked = null;
    this.saved = info.saved;             // also by a page that is gone
    this.memory.heard = new Map();       // path -> the findings that were listened to
    // what these were narrowed or compared to may not be in this run
    this.table = { which: "all", column: "", descending: null,
                   channels: this.table?.channels ?? false, lines: [] };
    this.memory.reference = "";
    $("excerpt-edit").disabled = true;
    this.excerpt.clear();
    this.list.scrollTop = 0;
    this.turn("list");
    await this.refill();
  }

  /** The same files by other verdicts, or in another language. */
  async refill(info = this.info) {
    const mine = ++this.asked;
    this.info = info;
    this.head();
    const wanted = ["found", ...Object.keys(this.open).filter((which) => this.open[which])];
    const got = await Promise.all(wanted.map((which) => this.ask("survey.rows", [which])));
    if (mine !== this.asked || got.some((answer) => !answer)) return;
    this.rows = Object.fromEntries(got.map(({ which, rows }) => [which, rows]));
    this.columns = got[0].columns;
    await Promise.all([...this.more.keys()].map((path) => this.findings(path)));
    this.lay();
    this.foot();
    await this.fill();
  }

  /** A command's answer, or null when it failed: the status bar says why. */
  async ask(name, args) {
    try {
      return await this.ctx.window(name, args);
    } catch {
      return null;
    }
  }

  // --------------------------------------------------------------- the top

  head() {
    const { files, checks, seconds, stopped, undone, verdicts, source } = this.info.result;
    this.list.setAttribute("aria-label", t("What was found"));
    $("found-title").replaceChildren(...TALLY.filter(([verdict]) => verdicts[verdict]).map(
      ([verdict, words]) => {
        const button = el("button", verdict === "pass" ? "quiet" : "");
        const count = el("span", "", "");
        count.append(...filled(words, el("span", "n", String(verdicts[verdict]))));
        button.append(mark(verdict), count);
        button.addEventListener("click", () => this.goTo(verdict));
        return button;
      }));
    const run = $("found-run");
    const where = el("b");
    where.append(...parted(source.name || t("The Files list")));
    where.title = where.textContent;
    const facts = el("span", "", joined([
      files === 1 ? "1 file checked" : `${files} files checked`,
      checks === 1 ? "1 check" : `${checks} checks`,
      idle(this.info.result),
      `took ${lasting(seconds)}`]));
    if (stopped) {
      facts.append(t("; "), el("span", "caution", !undone.length ? t("stopped before the end")
        : put("stopped before the end, not finished: {}", undone.map(t).join(t(", ")))));
    }
    run.replaceChildren(where, facts);
    const { saved } = this;
    $("found-saved").replaceChildren(...(!saved ? []
      : saved.why ? [el("p", "caution", t(saved.why))] : savedLines(saved)));
  }

  /** Bring the files with *verdict* into view. */
  async goTo(verdict) {
    if (this.view !== "list") await this.turn("list");
    if (verdict in this.open && !this.open[verdict]) await this.unfold(verdict);
    const at = this.lines.findIndex((line) => (
      line.which === verdict || (line.kind === "file" && line.row.verdict === verdict)));
    this.list.scrollTop = at * LINE;
    this.draw();
  }

  // --------------------------------------------------- in place of the list

  /** Show the view *name*, or the "list" again. */
  async turn(name) {
    this.view = name;
    this.list.hidden = name !== "list";
    $("found-view").hidden = name === "list";
    $("found-view").replaceChildren();
    this.files = () => [];              // of the chart that is coming
    this.foot();
    this.draw();
    await this.fill();
  }

  /** The buttons for the views: which is on show, and for which there is something. */
  foot() {
    const has = { list: true, table: true, spectra: this.columns.includes("Peak"),
                  timeline: Object.values(MEASURED).some((c) => this.columns.includes(c)) };
    const says = {
      list: "",
      table: "What was measured in each file, a line for each. A click on a heading sorts by it, and a second click turns the order round.",
      spectra: "Each folder's takes averaged into one spectrum, laid over each other or taken from one of them.",
      timeline: "The takes at the time their names give, one value each, with the gaps between them." };
    const lacks = { spectra: "This needs the check called Level and quality.",
                    timeline: "None of the checks that ran measures anything to draw." };
    for (const [view, name] of Object.entries(VIEWS)) {
      const button = $(`found-${name}`);
      button.classList.toggle("active", this.view === view);
      button.setAttribute("aria-pressed", String(this.view === view));
      button.disabled = !has[view];
      button.title = t((has[view] ? says : lacks)[view]);
    }
    this.count();
  }

  /** The paths of the files on show, in the order they are in. */
  paths() {
    const { view, table, lines } = this;
    if (view === "spectra" || view === "timeline") return this.files();
    return [...new Set((view === "table" ? table.lines : lines)
      .filter((line) => line.kind === "file" && line.row.opens).map((line) => line.path))];
  }

  /** The button that puts them in the Files list says how many they are. */
  count() {
    const n = this.paths().length;
    const button = $("found-files");
    const where = ["spectra", "timeline"].includes(this.view) ? "on the chart" : "listed";
    button.textContent = t(`Put the ${n} ${where} in the Files list`);
    button.disabled = !n || this.page.busy();
  }

  /** What the view on show is made of, asked for again. */
  async fill() {
    const { view } = this;
    if (view === "list") return;
    const mine = ++this.filled;
    const made = await (view === "table" ? this.tablePage()
      : view === "spectra" ? spectraPage(this.ctx, () => this.count()) : this.timelinePage());
    if (!made || mine !== this.filled || view !== this.view) return;
    if (made.table) Object.assign(this.table, made.table);
    this.files = made.files;
    $("found-view").replaceChildren(made.page);
    this.count();
    this.draw();
  }

  /** The figures of each file, to be sorted and narrowed down. */
  async tablePage() {
    const { which, column, descending, channels } = this.table;
    let got = await this.ask("survey.rows", [which, column, descending, channels]);
    // no file has that verdict any more, since a finding counts otherwise now; or none was
    // checked at all, and the first filter is of those
    if (got?.filters.length && !got.filters.some((filter) => filter.which === which)) {
      got = await this.ask("survey.rows", [got.filters[0].which, column, descending, channels]);
    }
    if (!got) return null;
    const { columns, rows, filters } = got;
    // the channels of a file are under it, wherever it is
    const lines = rows.flatMap((row) => [fileLine(row), ...(row.each ?? []).map(
      ([, ...cells], i) => ({ kind: "channel", row,
                              cells: [channelName(i, row.channels), ...cells] }))]);
    const text = (cell, i) => (WORDS.includes(columns[i]) ? t(cell) : cell);
    const widths = columns.map((name, i) => {
      const cells = lines.map((line) => line.cells[i]);
      const said = WORDS.includes(name) ? [...new Set(cells)].map((cell) => t(cell)) : cells;
      const most = said.reduce((n, cell) => Math.max(n, wide(cell)), wide(t(name)) + 2);
      // the name has its mark in front of it
      return i ? `calc(${most}ch + 20px)` : `calc(${Math.min(most, LONGEST)}ch + 36px)`;
    });
    const bar = el("div", "bar");
    bar.append(ui.select(filters.map(({ which: name, label, files }) => (
      [name, `${name.includes(".") ? "\u2003" : ""}${t(label)} (${files})`])), {
      value: got.which, onChange: (v) => { this.table.which = v; this.fill(); } }),
               ui.hint("Click a heading to sort by it, and again to turn the order round. Click a line to look at it and to hear it, as in the list."));
    const head = el("div", "figure-line figure-head");
    head.append(...columns.map((name, i) => {
      const button = el("button", i ? "num" : "", t(name) + (
        name !== got.column ? "" : got.descending ? " ▼" : " ▲"));
      button.addEventListener("click", () => {
        this.table.descending = name === got.column ? !got.descending : null;
        this.table.column = name;
        this.fill();
      });
      return button;
    }));
    const box = el("div", "figure-box");
    box.style.setProperty("--columns", widths.join(" "));
    box.addEventListener("scroll", () => this.draw());
    const page = el("div", "figure-page");
    let each = null;
    page.append(bar);
    // the medians, and how many are far from them or why there is none
    const against = this.info.result.about.filter(({ check }) => check === "unlike");
    if (against.length) {
      const about = el("div", "bar");
      about.append(el("p", "hint", against.map(({ text: said }) => t(said)).join(" ")));
      page.append(about);
    }
    const averaged = AVERAGED.filter((name) => columns.includes(name)).map((name) => t(name));
    if (averaged.length && rows.some((row) => row.channels > 1)) {
      const level = columns.includes("Clipped");
      const about = el("div", "bar");
      about.append(el("p", "hint", put(level
        ? "In a file with more than one channel, these are of the average of the channels: {}. Clipped and Flat tops count every channel."
        : "In a file with more than one channel, measured on the average of the channels: {}.", averaged.join(t(", ")))));
      if (level) {                              // the one check that measures each of them
        each = ui.check("Each channel on a line of its own", {
          checked: channels, onChange: (on) => this.apart(on) });
        each.title = t("What was measured on the average alone is blank. With Every channel in full ticked there is more of each.");
        about.append(each);
      }
      page.append(about);
    }
    page.append(box);
    return { page, table: { which: got.which, lines, head, text, box, each } };
  }

  /** Give every channel a line of its own, or no longer. The file that is picked stays where
   *  it was, or the one at the top when that is out of view. */
  async apart(on) {
    const { table } = this;
    const at = (path) => ROW * table.lines.findIndex(
      (line) => line.kind === "file" && line.path === path);
    let path = this.picked?.path;
    let under = at(path) - table.box.scrollTop;
    if (under < 0 || under + 2 * ROW > table.box.clientHeight) {        // the head is a line too
      ({ path } = table.lines[Math.floor(table.box.scrollTop / ROW)].row);
      under = 0;
    }
    table.channels = on;
    await this.fill();
    table.box.scrollTop = at(path) - under;
    this.draw();
    // the box that was ticked is another one now, and Space would play
    if (document.activeElement === document.body) table.each?.input.focus();
  }

  figures({ kind, row, cells }) {
    const { verdict, text } = row;
    const node = el("div", `figure-line file ${kind}`);
    const [name, ...figures] = cells;
    const why = el("span", "why", t(text));
    why.title = why.textContent;                // the columns can be few, and it is cut off
    node.append(el("span", "", name), ...(verdict === "not checked" ? [why]
      : figures.map((cell, i) => this.figure(row, kind === "file" && row.unlike[i + 1],
                                             this.table.text(cell, i + 1)))));
    if (kind === "file") node.children[0].prepend(mark(verdict));
    node.children[0].title = `${row.name}\n${kind === "file" ? t(this.info.verdicts[verdict]) : name}`;
    node.classList.toggle("picked", row.path === this.picked?.path);
    node.addEventListener("click", (e) => this.pick(fileLine(row), e));
    return node;
  }

  /** One cell. Where it is far from those of the other files, a click on it says how far. */
  figure(row, unlike, text) {
    const node = el("span", unlike ? "num unlike" : "num", text);
    if (!unlike) return node;
    node.title = t(unlike.text);
    node.addEventListener("click", (e) => {
      e.stopPropagation();
      this.pick({ ...fileLine(row), ...unlike, detail: "", f: { ...unlike, start: null } }, e);
    });
    return node;
  }

  /** The files at the time their names give; a click on one is a click on its line. */
  async timelinePage() {
    const all = await this.ask("survey.rows", ["all"]);
    if (!all) return null;
    const lines = new Map(all.rows.map((row) => [row.path, fileLine(row)]));
    const metrics = this.info.metrics.filter((m) => this.columns.includes(MEASURED[m]));
    return timelinePage(this.ctx, metrics, this.info.time_pattern,
                        (path, click) => this.pick(lines.get(path), click), () => this.count());
  }

  // -------------------------------------------------------------- the lines

  /** Which lines there are, top to bottom. Of what a file has a great many of, only the first
   *  ones are kept, and the last line of the file says how many more there were. */
  lay() {
    const { result } = this.info;
    const lines = result.about.map((finding) => ({ kind: "about", finding }));
    const rows = (which) => {
      for (const row of this.rows[which] ?? []) {
        lines.push(fileLine(row));
        const more = this.more.get(row.path)?.filter((f) => f.index !== row.finding);
        if (!more) continue;
        lines.push(...more.map((f) => ({ kind: "place", row, f, path: row.path, finding: f.index,
                                         name: row.name, text: f.text, detail: f.detail })));
        if (row.more > more.length) lines.push({ kind: "rest", n: row.more - more.length });
      }
    };
    rows("found");
    for (const which of ["not checked", "pass"]) {
      if (!result.verdicts[which]) continue;
      lines.push({ kind: "fold", which });
      if (this.open[which]) rows(which);
    }
    this.lines = lines;
    this.draw();
    this.tally();
    this.count();
  }

  /** The sound of *line* has begun, or there is none and what is known of it is here. */
  played({ path, finding }) {
    const { heard } = this.memory;
    if (heard.get(path)?.has(finding)) return;
    heard.set(path, (heard.get(path) ?? new Set()).add(finding));
    this.draw();
    this.tally();
  }

  /** How many of the files with something found have been listened to, and which of them is
   *  picked. */
  tally() {
    const files = this.rows.found ?? [];
    const at = this.at();
    $("excerpt-where").textContent = at ? t(`File ${at} of ${files.length}`) : "";
    const seen = files.filter((row) => this.memory.heard.has(row.path)).length;
    $("found-heard").textContent = !seen ? ""             // some of them cannot be heard
      : t(seen < files.length ? `${seen} gone through, ${files.length - seen} to go`
        : `All ${seen} gone through`);
  }

  /** Which of the files with something found is picked, from 1 on, or 0. */
  at() {
    const { picked } = this;
    return picked ? 1 + (this.rows.found ?? []).findIndex((row) => row.path === picked.path) : 0;
  }

  draw() {
    const { list, lines, table, view } = this;
    if (view === "list") {
      const on = document.activeElement;
      const within = on !== list && list.contains(on);
      fillView(list, lines, LINE, (line) => this.line(line));
      // the button that a key was pressed on is another one now, or out of view
      if (within) {
        const again = [...list.querySelectorAll("button")].find(
          (button) => button.dataset.of && button.dataset.of === on.dataset.of);
        (again ?? list).focus({ preventScroll: true });
      }
    } else if (view === "table" && table.box) {
      fillView(table.box, table.lines, ROW, (line) => this.figures(line), [table.head]);
    }
  }

  line(line) {
    const node = el("div", `found-line ${line.kind}`);
    if (line.kind === "fold") return this.fold(node, line);
    if (line.kind === "rest") {
      node.textContent = t(`${line.n} more in this file, which are only counted`);
      return node;
    }
    const { row } = line;
    const about = line.kind === "about" ? line.finding : null;
    const verdict = about?.verdict ?? line.f?.verdict ?? row.verdict;
    node.classList.add(verdict.replace(" ", "-"));
    const badge = el("div", "found-verdict");
    badge.append(mark(verdict), el("span", "", t(this.info.verdicts[verdict])));
    // a line about no one file says so, where the others have the name of theirs
    const name = about ? this.subject(about) : line.name;
    const top = el("div", "found-name");
    const file = el("span", "found-file", name);
    file.title = name;
    top.append(file);
    if (line.kind === "file" && row.more) top.append(this.moreButton(row));
    if (this.memory.heard.get(line.path)?.has(line.finding)) {
      const heard = el("span", "found-heard");
      heard.append(icon("heard"), t(row.seconds ? "Heard" : "Seen"));
      top.append(heard);
    }
    const { channel } = line.f ?? row ?? about;     // null in a file that has only one
    const text = el("div", "found-text", [
      channel !== null && channelName(channel, row.channels),
      t((about ?? line).text)].filter(Boolean).join(" · "));
    text.title = text.textContent;
    const words = el("div", "found-words");
    words.append(top, text);
    node.append(badge, words, strip(line), this.playButton(line));
    if (about) return node;
    const picked = same(line, this.picked);
    node.setAttribute("role", "option");
    node.setAttribute("aria-selected", String(picked));
    node.classList.toggle("picked", picked);
    node.addEventListener("click", (e) => this.pick(line, e));
    return node;
  }

  /** What *finding* is about, which is no one file: a check that has no answer for any of them,
   *  by its name. */
  subject({ check, kind }) {
    const { title } = this.info.checks.find((c) => c.code === check);
    return kind === "missing" ? put("Not run: {}", t(title))
      : ["failed", "alone"].includes(kind) || check === "unlike" ? t(title)
        : t("Not about any one file");
  }

  moreButton(row) {
    const shown = this.more.has(row.path);
    const button = el("button", "found-more", t(row.more === 1 ? "1 more place"
                                                              : `${row.more} more places`));
    button.append(shown ? " ▴" : " ▾");
    button.dataset.of = row.path;
    button.addEventListener("click", async (e) => {
      e.stopPropagation();
      if (shown) this.more.delete(row.path);
      else await this.findings(row.path);
      this.lay();
    });
    return button;
  }

  async findings(path) {
    const got = await this.ask("survey.findings", [path]);
    if (got) this.more.set(path, got.findings);
  }

  playButton({ kind, row, f }) {
    if (kind === "about" || !row.seconds) {        // it did not open, or has no samples
      const none = el("span", "found-mute");
      none.append(icon("mute"), t("Can't play"));
      none.title = t("There is nothing to play here.");
      return none;
    }
    const start = f ? f.start : row.start;
    const button = el("button", "found-play");
    button.tabIndex = -1;                     // ↑, ↓ and Space do it, however long the list is
    for (const [name, when] of [["play", "when-stopped"], ["stop", "when-playing"]]) {
      const sign = icon(name);
      sign.className = when;
      button.append(sign);
    }
    button.append(start !== null ? stamp(start)
      : el("span", "words", t(row.seconds <= 60 ? "Whole file" : "First 60 s")));
    return button;
  }

  fold(node, { which }) {
    const n = this.info.result.verdicts[which];
    const open = this.open[which];
    const button = el("button");
    button.dataset.of = which;
    button.append(mark(which), `${t(`${n} ${which === "pass" ? "passed" : "not checked"}`)} ${
      open ? "▾" : "▸"}`);
    node.append(button);
    if (open && which !== "pass") node.append(el("span", "why", t("each with its reason")));
    node.addEventListener("click", () => this.unfold(which));
    return node;
  }

  /** Show the files under the line that folds *which* away, or fold them away again. */
  async unfold(which) {
    this.open[which] = !this.open[which];
    if (this.open[which] && !this.rows[which]) {
      const got = await this.ask("survey.rows", [which]);
      if (got) this.rows[which] = got.rows;
    }
    this.lay();
  }

  // --------------------------------------------------------------- one line

  pick(line, click = {}) {
    if (click.detail > 1) return;             // the second half of a double click would stop it
    clearTimeout(this.timer);
    const { excerpt } = this;
    if (same(line, this.picked) && excerpt.canPlay) {
      // the ▶ of the line that plays is its stop, and plays it from its place again
      if (excerpt.sounds) { excerpt.stop(); return; }
      if (!excerpt.got.swapped) { excerpt.restart(); return; }
    }
    this.mark(line);
    this.show(line);
  }

  mark(line) {
    this.picked = { path: line.path, finding: line.finding };
    $("excerpt-edit").disabled = !line.row.seconds;
    this.draw();
    this.tally();
  }

  show(line) {
    if (!line.row.seconds) this.excerpt.tell(line);
    else this.excerpt.look(line);
  }

  /** The line *way* places on. *held*: the key repeats, and the lines only go by. */
  step(way, held = false) {
    const { table, picked } = this;
    const inTable = this.view === "table";
    // the first line of the table is under its head, which stays where it is
    const [box, lines, height, head] = inTable ? [table.box, table.lines, ROW, ROW]
                                               : [this.list, this.lines, LINE, 0];
    let at = lines.findIndex((line) => line.path && (
      inTable ? line.path === picked?.path : same(line, picked)));
    if (at < 0) at = way > 0 ? -1 : lines.length;
    do at += way; while (lines[at] && !lines[at].path);
    const line = lines[at];
    if (!line) return;
    let last = at;                              // with its channels, or as many as there is room for
    while (lines[last + 1]?.kind === "channel") last += 1;
    const top = at * height;
    const end = (last + 1) * height + head;
    if (top < box.scrollTop) box.scrollTop = top;
    else if (end > box.scrollTop + box.clientHeight) {
      box.scrollTop = Math.min(top, end - box.clientHeight);
    }
    this.mark(line);
    clearTimeout(this.timer);
    if (!held) { this.show(line); return; }
    this.excerpt.turnTo(line);
    this.timer = setTimeout(() => this.show(line), REST);
  }

  /** The file whose picture is here, which may be the other one of the finding. */
  async toEditor() {
    const { picked, excerpt } = this;
    const other = Boolean(excerpt.got?.swapped);
    if (!picked || !(await this.page.mayOpenOver())) return;
    const [at, of] = [this.at(), this.rows.found?.length];
    const { label, start, text } = excerpt.asked.f ?? excerpt.asked.row;
    const got = await this.ask("survey.open_path", [picked.path, picked.finding, other]);
    if (!got?.opened) return;
    this.page.edit();
    // a file with nothing found in it has no place among them, and what was found names the
    // other one
    this.page.cameFrom(at && !other ? { at, of, label, start, text } : null);
  }

  // ----------------------------------------------------------------- onward

  /** The files on show, in the order they are in, into the Files list. */
  async toFiles() {
    const paths = this.paths();
    if (!paths.length || !(await this.page.mayOpenOver())) return;
    if ((await this.ask("survey.to_files", [paths]))?.put) this.page.edit();
  }

  /** Ask what to save, and where. */
  async save() {
    const { memory, info } = this;
    const chosen = await modal((form, done) => {
      form.append(el("h3", "", t("Save the results")));
      const outputs = Object.entries(info.outputs).map(([name, label]) => [
        name, ui.check(label, { checked: (memory.saved ?? ["csv", "findings"]).includes(name),
                                onChange: () => ready() })]);
      const folder = ui.path({ kind: "folder", title: "The folder to save in",
                               placeholder: "no folder chosen", onChange: () => ready() });
      folder.value = memory.saveTo;
      const row = el("div", "button-row");
      const cancel = ui.button("Cancel", { onClick: () => done(null) });
      const ok = ui.button("Save", { primary: true });
      ok.type = "submit";
      const wanted = () => outputs.filter(([, box]) => box.value).map(([name]) => name);
      const ready = () => { ok.disabled = !folder.value || !wanted().length; };
      ready();
      row.append(cancel, ok);
      form.append(...outputs.map(([, box]) => box), folder, row);
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        if (!ok.disabled) done({ folder: folder.value, outputs: wanted() });
      });
    });
    if (!chosen) return;
    memory.saveTo = chosen.folder;
    memory.saved = chosen.outputs;
    this.page.saveIn(chosen.folder, chosen.outputs);
  }

  /** The page is left. */
  leave() {
    clearTimeout(this.timer);
    this.excerpt.leave();
  }

  translate() {
    this.excerpt.draw();
    if (this.info) { this.head(); this.foot(); this.draw(); this.tally(); this.fill(); }
  }
}

/** Where in its file the finding of *line* begins: a tick on a line as long as the file. */
function strip({ kind, row, f }) {
  const start = kind === "about" ? null : f ? f.start : row.start;
  const node = el("div", "found-strip");
  if (start === null || !row.seconds) {
    node.classList.add("none");
    return node;
  }
  const tick = el("i");
  tick.style.left = `${100 * Math.min(1, start / row.seconds)}%`;
  node.append(tick);
  return node;
}

/** What was *saved*, where, and what has become of the files since they were checked. */
function savedLines({ folder, written, base, notes, changed, gone, unread, unseen, sums_base: sums }) {
  const lines = [el("p"), ...notes.map((note) => el("p", "caution", t(note)))];
  const add = (text) => lines.at(-1).append(el("span", "after", text));
  lines[0].append(...filled("Saved in {}: {}.", el("b", "", folder), written.join(t(", "))));
  if (base) lines[0].append(el("span", "after", put("The names in it start from {}.", base)));
  const say = ([n, names], one, many) => {
    if (!n) return;
    const named = names.join(t(", "));
    lines.push(el("p", "caution", n === 1 ? put(one, named)
      : put(many, n, n > names.length ? put("{} and {} more", named, n - names.length) : named)));
  };
  say(unseen, "1 file could not be read when it was checked, so it is not in the SHA256 list: {}.",
      "{} files could not be read when they were checked, so they are not in the SHA256 list: {}.");
  say(unread, "1 file could not be read just now, so it is not in the SHA256 list: {}.",
      "{} files could not be read just now, so they are not in the SHA256 list: {}.");
  say(changed, "1 file has changed since it was checked: {}.",
      "{} files have changed since they were checked: {}.");
  say(gone, "1 file is not where it was any more: {}.",
      "{} files are not where they were any more: {}.");
  if (changed[0] || gone[0]) {
    add(t(sums === undefined
      ? "What is saved is what was found when they were checked."
      : "What is saved is what was found when they were checked. The SHA256 list leaves them out."));
  }
  return lines;
}

/** The average spectrum of each folder, one over the other, or each less one of them. Gives
 *  { page, files }, as timelinePage does: *files*() are the paths of what is in the chart,
 *  and *drawn* is called once there is another one. */
async function spectraPage(ctx, drawn) {
  const { memory } = ctx;
  memory.statistic ??= "mean";
  memory.logFreq ??= true;
  const page = el("div", "chart-page");
  const place = el("div");
  const note = ui.readout("");
  const reference = ui.select([], { onChange: (v) => { memory.reference = v; draw(); } });
  const bar = ui.form();
  bar.row("average", ui.select([["mean", "mean power"], ["median", "median of the takes"]], {
    value: memory.statistic, translate: true,
    onChange: (v) => { memory.statistic = v; draw(); } }), { tip: "Mean power: the loud takes weigh most, as in a model trained on the folder. Median: the typical take, which one loud take cannot move." });
  bar.row("subtract", reference, { tip: "Take one folder's spectrum from the others: what one class of recording holds that the other does not." });
  bar.row("", ui.check("Log frequency axis", {
    checked: memory.logFreq, onChange: (on) => { memory.logFreq = on; draw(); } }));
  page.append(bar.el, place, note);

  let files = [];
  let asked = 0;                              // a long folder can answer after the one that is next
  async function draw() {
    const mine = ++asked;
    let got;
    try {
      got = await ctx.window("survey.spectra", [memory.statistic, memory.reference]);
    } catch { return; }                       // the status bar has it
    if (mine !== asked) return;
    files = got.paths;
    const names = [["", t("nothing")], ...got.keys.map((key, i) => [key, got.names[i]])];
    reference.replaceChildren(...names.map(([key, name]) => new Option(name, key)));
    reference.value = memory.reference;
    place.replaceChildren(chart(got.series, {
      logX: memory.logFreq, xLabel: "Hz",
      yLabel: got.reference ? put("dB over {}", got.reference)
                            : t("dB re full scale per Hz"),
      xTick: (v) => hertz(v), xRead: (v) => `${Math.round(v)} Hz`,
      yRead: (v) => (v === null ? "—" : `${v.toFixed(1)} dB`),
    }));
    note.show(got.note ? t(got.note) : "");
    drawn();
  }
  await draw();
  return { page, files: () => files };
}

/** One of *metrics* for each file, at the time that its name gives by *pattern*. *pick* gets
 *  the path of the one that is clicked, and the click. */
async function timelinePage(ctx, metrics, pattern, pick, drawn) {
  const { memory } = ctx;
  if (!metrics.includes(memory.metric)) [memory.metric] = metrics;
  memory.clock ??= "name";
  memory.pattern ??= "";
  memory.bandLow ??= 0;
  memory.bandHigh ??= 0;
  const page = el("div", "chart-page");
  const place = el("div");
  const summary = ui.readout("");
  const bar = ui.form();
  bar.row("value", ui.select(metrics, { value: memory.metric, translate: true,
    onChange: (v) => { memory.metric = v; fits(); draw(); } }));
  const edges = [["band from", "bandLow", ""], ["band to", "bandHigh", "Nyquist"]].map(
    ([label, name, special]) => bar.row(label, ui.number({
      value: memory[name], min: 0, max: 1e6, step: 100, suffix: "Hz", special,
      onChange: (v) => { memory[name] = v; } })));
  bar.row("time from", ui.select([["name", "the file name"],
                                  ["modified", "when the file was written"]], {
    value: memory.clock, translate: true,
    onChange: (v) => { memory.clock = v; fits(); draw(); } }), { tip: "The file name: the date and time it holds. When the file was written: the take's end, so its length is taken off." });
  const reads = bar.row("name pattern", ui.text({ value: memory.pattern, placeholder: pattern,
    onChange: (v) => { memory.pattern = v; } }), { tip: "A regular expression whose groups are year, month, day, hour, minute, second and, if there is one, milliseconds. Empty, it reads 20261111_143111, 2026-11-11T14:31:11 and the like." });
  bar.row("", ui.button("Draw", { primary: true, onClick: () => draw() }));
  page.append(bar.el, place, summary,
              ui.hint("Click a file to look at it and to hear it. Shaded: a gap, where at least a whole take and two seconds are missing. Ringed: a file with something found in it."));

  /** The edges of the band are for one of the values, and the pattern for the names alone. */
  function fits() {
    const show = (row, on) => { row.hidden = row.previousElementSibling.hidden = !on; };
    for (const row of edges) show(row, memory.metric === "Band level");
    show(reads, memory.clock === "name");
  }

  let files = [];
  let asked = 0;
  async function draw() {
    const mine = ++asked;
    let got, wrong;
    try {
      got = await ctx.window("survey.timeline", [memory.metric, memory.clock, memory.pattern,
                                                 memory.bandLow, memory.bandHigh]);
    } catch (e) {
      wrong = t(String(e.message ?? e));
    }
    if (mine !== asked) return;
    if (!got) { summary.show(wrong, "warn"); return; }
    files = got.series.flatMap((s) => s.paths.filter((_, i) => s.y[i] !== null));
    const series = got.series.map((s) => ({ ...s, label: s.paths.map(baseName) }));
    const unit = got.unit ? ` ${t(got.unit)}` : "";
    place.replaceChildren(chart(series, {
      points: true, spans: got.gaps, xLabel: t("time"), yLabel: t(memory.metric) + unit,
      xTicks: clockTicks, xTick: clockTick,
      xRead: (v) => clockText(v, { millis: true }),
      yRead: (v) => (v === null ? "—" : `${v.toFixed(memory.metric === "Lines" ? 0 : 1)}${unit}`),
      onPick: (i, j, click) => pick(series[i].paths[j], click),
    }));
    summary.show(t(got.summary), files.length ? "ok" : "warn");
    drawn();
  }
  fits();
  await draw();
  return { page, files: () => files };
}
