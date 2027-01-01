// The page for checking a lot of recordings at once: what to check, which checks and
// how they are set, and what to save. What came of it is in results.js.
//
// The page is built on the panel "survey" and speaks to it as a panel's module does.
// What was ticked and set is in the panel's memory here; Python gets all of it with
// each run, and a saved set of checks is the same thing in a file.

import { showContextMenu } from "./contextmenu.js";
import { ask, choosePath, confirm, confirmReplace } from "./dialogs.js";
import { baseName } from "./format.js";
import { put, t } from "./i18n.js";
import { Results, el, filled, icon, idle, joined, lasting, mark } from "./results.js";
import * as ui from "./ui.js";

const $ = (id) => document.getElementById(id);

/** What a finding can be made to count as; one that is no answer stays that. */
const COUNTS = ["note", "look", "unusable"];

/** Settings are asked about once they have been left alone for this long, in ms. */
const SETTLED = 250;

const SETS = ["Sets of checks (*.json)"];

/** A run says how much longer it will take once it has gone on for this long, in ms. */
const TELLS = 5000;

/** What is looked at in every file, whatever is ticked. */
const FILE = "Whether it opens, breaks off, or has no sound at all. This is always looked at.";

/** The first sentence of *text*, and the rest of it. */
const sentences = (text) => {
  const [first] = /^.*?(?:[.](?= |$)|。|$)/s.exec(text);
  return [first, text.slice(first.length).trim()];
};

const listed = (n) => (n ? `Listing the files: ${n} so far` : "Listing the files…");

export class CheckPage {
  /** *ctx* is what the panel gets; *shell* is what the keys and menus here share with the
   *  rest of the window: guide, quit, settings, size(step), mayOpenOver, edit, the other
   *  page, and cameFrom, which tells that one what was found in the file it has. */
  constructor(ctx, shell) {
    this.ctx = ctx;
    this.shell = shell;
    this.memory = ctx.memory;
    this.info = null;            // what the server says, once the page was opened
    this.view = "start";         // or "run", while it is on the page, or "results"
    this.job = null;             // "run" or "save", from the click until the end is told
    this.listing = null;         // { name, line } while what was chosen is listed
    this.progress = null;        // how far the job is, as the last event has it
    this.running = {};           // when the run began
    this.clock = null;           // moves the times on between two events
    this.sided = null;           // the check that the side is of
    this.choices = 0;
    this.starts = 0;             // counts the runs, and Stop as well
    this.unplaced = [];          // names that were dropped, and are nowhere to be found
    this.unsettled = new Map();  // code -> what asks at once what it lacks, as it is set now
    this.again = false;          // whether it was filled in by the run before
    this.told = 0;               // the number of the last run whose end is on the page
    this.results = new Results(ctx, {
      mayOpenOver: shell.mayOpenOver,
      saveIn: (folder, outputs) => this.saveIn(folder, outputs),
      edit: () => shell.edit(),
      busy: () => this.busy,
      cameFrom: (found) => shell.cameFrom?.(found),
    });
    $("found-another").addEventListener("click", () => this.chooseFolder());
    $("found-again").addEventListener("click", () => this.turn("start"));
    $("found-save").addEventListener("click", () => this.save());
    $("found-files").addEventListener("click", () => this.results.toFiles());
  }

  get plots() { return this.results.excerpt.plots; }

  loadColormap(name) { if (this.info) this.results.excerpt.loadColormap(name); }

  get busy() { return Boolean(this.job || this.info?.busy); }

  get canSave() { return Boolean(this.info?.result) && !this.busy; }

  /** The page comes forward. */
  async open() {
    if (this.info) { this.results.excerpt.refresh(); this.draw(); return; }
    const info = await this.ask("describe");
    if (!info || this.info) return;
    this.info = info;
    this.checks = new Map(info.checks.map((c) => [c.code, c]));
    this.memory.missing ??= {};
    if (!this.memory.ticked) {
      this.take(info.setup);
      // or it would be the defaults that were filled in
      this.again = JSON.stringify(info.setup) !== JSON.stringify(info.standard);
      if (info.notes.length) this.notes = { lines: info.notes, warn: true };
    }
    if (info.run) {              // it was begun on a page that is gone
      const { outputs, save_to: saveTo, verdicts } = info.run;
      Object.assign(this.memory, { outputs, saveTo, verdicts: { ...verdicts } });
    }
    this.results.excerpt.n = info.n;
    this.results.excerpt.loadColormap();
    this.adopt();
    if (info.run) {
      if (!info.busy) this.finished();          // while there was no page
    } else if (info.result) { this.view = "results"; this.results.load(info); }
    this.draw();
    await this.lacks([...this.checks.keys()]);
  }

  /** Go on with the job that is on, where it was not begun on this page: the window was
   *  loaded again in the middle of it, or there are two. */
  adopt() {
    const { info: { busy, run } } = this;
    this.job = !busy ? null : run ? "run" : "save";
    if (!run || !busy) return;
    this.view = "run";
    this.progress = run.progress?.total ? run.progress : null;      // none is left as it ends
    this.time(run.been);
  }

  /** A run is on, since *been* seconds ago, or null while its files are listed. */
  time(been = null) {
    this.running = been === null ? {} : { began: performance.now() - 1000 * been };
    clearInterval(this.clock);
    this.clock = setInterval(() => this.drawProgress(), 1000);
  }

  leave() { this.results.leave(); }

  async translate() {
    this.results.translate();
    this.sided = null;
    if (this.info) this.draw();
  }

  /** A command of the panel; null when it failed, which the status bar says, or when the
   *  answer is older than an event that has been here since. */
  async ask(name, args) {
    try {
      return await this.ctx.call(name, args);
    } catch {
      return null;
    }
  }

  event(e) {
    if (e.type !== "panel" || e.panel !== "survey") return;
    if (!this.info) {
      if (e.info?.busy) this.open();
      return;
    }
    if (e.progress) {
      // a folder can be listed while the one before it is still being checked
      if (this.listing && !e.progress.total) this.listing.done = e.progress.done;
      else this.progress = e.progress;
      this.drawProgress();
    }
    if (!e.info) return;
    if (e.info.busy) {
      this.info = { ...this.info, ...e.info };
      if (!this.job) { this.adopt(); this.draw(); }
      return;
    }
    const over = e.info.run;
    if (over && over.number === this.told) return;              // open() was told of it
    this.job = this.progress = null;
    clearInterval(this.clock);
    // with results to show, the page of the run stays until they are there
    if (over) this.info = { ...this.info, ...e.info };
    else this.show(e.info);
    if (e.saved) {
      this.results.saved = e.saved;
      this.results.head();
      if (e.saved.why) this.shell.finished(t(e.saved.why));
    }
    if (over) this.finished();
  }

  show(info) {
    if (!info) return;
    this.info = { ...this.info, ...info };
    this.draw();
  }

  /** Have the job *name* started by the command of that name. Its end is an event, which can
   *  be here before the answer is. */
  async start(name, args) {
    this.job = name;
    this.draw();
    let got = { started: false };
    try {
      got = await this.ctx.call(name, args);
    } catch { /* the status bar has it */ }
    if (!got) return;
    if (!got.started) this.job = null;
    this.show(got);
    if (got.busy && !this.job) { this.adopt(); this.draw(); }   // another one was before it
  }

  /** A run has ended, or was stopped. What was to be saved then is for the page that is the
   *  first to ask; what has been ticked here since is for the next run. */
  async finished() {
    const { info } = this;
    const { stopped, verdicts } = info.result ?? {};
    this.told = info.run.number;
    if (info.result) {
      this.turn("results");
      this.results.load(info);
      if (!stopped) {
        const { unusable, look, unsure, "not checked": unseen } = verdicts;
        this.shell.finished(put("The check is done: {}.", joined([
          `${unusable} not usable`, `${look} worth a look`,
          unsure && `${unsure} not clear`, unseen && `${unseen} not checked`,
          idle(info.result)])));
      }
    }
    let asked = null;
    // not by ask(): it is handed over once, however old the answer is
    try { ({ asked } = await this.ctx.window("survey.hand_over")); } catch { /* as in start() */ }
    if (this.job === "run") return;             // the next one has begun
    const toSave = Boolean(asked?.outputs.length && asked.save_to);
    if (!info.result) {
      const line = toSave
        ? "Stopped before the first file, so there are no results and nothing was saved."
        : "Stopped before the first file, so there are no results.";
      this.said([line], true);
      this.shell.finished(t(line));
    } else if (toSave && !stopped) this.saveIn(asked.save_to, asked.outputs);
    else if (toSave) {
      this.results.saved = { why: "Stopped, so the files that were ticked were not saved." };
      this.results.head();
    }
  }

  turn(view) {
    if (view !== this.view) this.leave();
    this.view = view;
    this.draw();
  }

  // ------------------------------------------------------------ what to check

  async chooseFolder() {
    const path = await choosePath("folder", { title: t("A folder of recordings to check") });
    if (path) this.choose("folder", [path]);
  }

  async choosePattern() {
    const path = await ask({ title: t("Check these recordings"), submit: t("Choose"),
                             placeholder: t("A folder, a file, or a pattern: D:\\rec\\*_s1.wav") });
    if (path) this.choose("folder", [path]);
  }

  /** *unplaced* are the names of what was dropped along with it and is not in it. */
  async choose(kind, paths = [], unplaced = []) {
    if (!this.info) await this.open();
    if (!this.info) return;                     // the status bar says why
    const mine = ++this.choices;
    this.unplaced = unplaced;
    this.listing = { name: paths.join(", "), done: 0, line: el("div", "check-line") };
    this.turn("start");
    $("start-main").scrollTop = 0;              // where it says what was chosen
    const info = await this.ask("choose", [kind, paths]);
    if (mine !== this.choices) return;
    this.listing = null;
    this.show(info ?? {});
    // some need two files at least
    await this.lacks([...this.checks.keys()].filter((c) => "two files" in this.checks.get(c).needs));
  }

  /** None of what was dropped could be placed, and *unplaced* are the names. What was chosen
   *  before stays. */
  leftOut(unplaced) {
    this.unplaced = unplaced;
    this.turn("start");
    $("start-main").scrollTop = 0;
  }

  /** The folder as it is, into the Files list, with nothing checked. */
  async onlyList() {
    if (!(await this.shell.mayOpenOver())) return;
    try {
      await this.ctx.window("open_files", [this.info.source.asked]);
      this.shell.edit();
    } catch { /* the status bar has it */ }
  }

  // --------------------------------------------------------------- the checks

  /** Tick and set everything as it is by default. */
  async standard() {
    this.take({ ...this.info.standard, outputs: this.memory.outputs });
    this.draw();
    this.rejudge();
    await this.lacks([...this.checks.keys()]);
  }

  /** Tick and set everything as *setup* has it. */
  take(setup) {
    const { memory } = this;
    this.again = false;
    this.notes = null;
    memory.ticked = {};
    memory.settings = {};
    for (const c of this.checks.values()) {
      const saved = setup.checks[c.code];
      memory.ticked[c.code] = Boolean(saved);
      memory.settings[c.code] = {
        ...Object.fromEntries(c.params.filter((p) => p.kind !== "note").map((p) => [p.name, p.default])),
        ...saved?.settings };
    }
    memory.verdicts = { ...setup.verdicts };
    memory.outputs = [...setup.outputs];
    this.sided = null;
  }

  /** What *code* still needs before it can run, or "". Whether there are two files is known
   *  only once there is a list of what was chosen last, and then at once: what was said of it
   *  can be of what was chosen before. */
  lacking(code) {
    const said = this.memory.missing[code] || "";
    const alone = this.info.source && !this.listing && this.info.source.files < 2;
    return !alone && said === this.checks.get(code).needs["two files"] ? "" : said;
  }

  get ticked() { return [...this.checks.values()].filter((c) => this.memory.ticked[c.code]); }

  /** The checks that will run. */
  get chosen() { return this.ticked.filter((c) => !this.lacking(c.code)); }

  /** Ask what each of *codes* still needs, as it is set now. */
  async lacks(codes) {
    const { memory } = this;
    await Promise.all(codes.map(async (code) => {
      const settings = memory.settings[code];
      const got = await this.ctx.window("survey.missing", [code, settings]).catch(() => null);
      if (got && settings === memory.settings[code]) memory.missing[code] = got.missing;
    }));
    this.touch();
  }

  /** The user has set *code* to *settings*. */
  set(code, settings) {
    const { memory, unsettled } = this;
    const lacked = this.lacking(code);
    memory.settings[code] = settings;
    clearTimeout(unsettled.get(code)?.timer);
    let asked = null;
    const ask = () => {
      clearTimeout(ask.timer);
      asked ??= this.lacks([code]).then(() => {
        if (unsettled.get(code) !== ask) return;          // it has been set again since
        unsettled.delete(code);
        // whoever fills in what it needs wants it to run
        if (lacked && !this.lacking(code)) { memory.ticked[code] = true; this.touch(); }
      });
      return asked;
    };
    ask.timer = setTimeout(ask, SETTLED);
    unsettled.set(code, ask);
  }

  /** The set of checks as it is ticked and set. It has those as well that cannot run on what
   *  is chosen now: with a single file there are no neighbours to check. */
  setup() {
    const { memory, info } = this;
    const { checks: _, ...rest } = info.setup;
    return { ...rest, outputs: memory.outputs, verdicts: memory.verdicts,
             checks: Object.fromEntries(this.ticked.map((c) => [
               c.code, { version: c.version, settings: memory.settings[c.code] }])) };
  }

  async judge(name, verdict, own) {
    const { memory } = this;
    if (verdict === own) delete memory.verdicts[name];
    else memory.verdicts[name] = verdict;
    await this.rejudge();
  }

  /** The results that are there, by what each finding counts as now. */
  async rejudge() {
    if (!this.info.result && this.job !== "run") return;
    const info = await this.ask("judge", [this.memory.verdicts]);
    if (!info) return;
    this.info = { ...this.info, ...info };
    if (this.job !== "run") this.results.refill(this.info);     // or the end of it comes yet
  }

  async saveSet() {
    const { memory } = this;
    let path = await choosePath("save", { title: t("Save this set of checks"),
                                          suggested: "checks.json", types: SETS });
    if (!path) return;
    let got = await this.ask("save_setup", [path, this.setup(), Boolean(memory.paths)]);
    // the ending was put on after the dialog had asked about the name without it
    if (got?.confirm_replace) {
      path = got.confirm_replace;
      if (!(await confirm({ title: put("Replace {}?", baseName(path)), submit: t("Replace"),
                            focusCancel: true }))) return;
      got = await this.ask("save_setup", [path, this.setup(), Boolean(memory.paths), true]);
    }
    if (got) this.said(got.why ? [got.why] : [["Saved as {}.", baseName(got.path)]], Boolean(got.why));
  }

  /** Put a saved set on the screen. Nothing is run. */
  async loadSet() {
    const path = await choosePath("open", { title: t("Open a set of checks"), types: SETS });
    if (!path) return;
    const got = await this.ask("load_setup", [path]);
    if (!got) return;
    if (got.why) { this.said([got.why], true); return; }
    this.take(got.setup);
    this.said([["{} is open.", baseName(path)], ...got.notes], got.notes.length > 0);
    this.rejudge();
    if (got.setup.source) this.choose("folder", got.setup.source);
    await this.lacks([...this.checks.keys()]);
  }

  /** Lines under the checks about the set that was saved or opened last; one with a name
   *  in it is [sentence, name]. */
  said(lines, warn = false) {
    this.notes = { lines, warn };
    this.draw();
  }

  // ------------------------------------------------------------------ the run

  /** Why it cannot start yet, or "". */
  get waits() {
    const { info, memory } = this;
    if (!this.listing) {                  // it starts once that is done
      if (!info.source) return "Choose the recordings first.";
      if (!info.source.files) return "There are no recordings in it.";
    }
    if (!this.chosen.length) {
      const [first] = this.ticked;
      return first ? this.lacking(first.code) : "Tick at least one check first.";
    }
    if (memory.outputs.length && !memory.saveTo) return "Choose the folder to save in first.";
    return "";
  }

  async run() {
    if (this.info.unsaved && !(await this.mayReplace())) return;
    this.shell.starts();
    this.leave();
    this.job = "run";
    this.notes = null;
    this.time();
    this.turn("run");
    const { choices, memory } = this;
    const mine = ++this.starts;
    // a check that has just been given what it needs is to run as well
    await Promise.all([...this.unsettled.values()].map((ask) => ask()));
    if (mine === this.starts && choices === this.choices) {
      const lacking = this.ticked.map((c) => c.code).filter((code) => this.lacking(code));
      await this.start("run", [this.setup(), lacking,
                               (memory.outputs.length && memory.saveTo) || ""]);
    } else if (this.job === "run") {
      this.job = null;
      this.draw();
    }
  }

  /** Whether a run may take the place of results that took long and are in no file. */
  mayReplace() {
    return confirmReplace({
      title: t("Start without saving the last results?"), submit: t("Start without saving"),
      text: put("The last check took {}, and its results are in no file. The new one takes their place, and they are lost.", t(lasting(this.info.unsaved))),
    });
  }

  /** Stop the "job", which is a run or files that are saved, or the "list" of what was
   *  chosen last. A run that has not been sent yet is not, either way. */
  stop(what) {
    this.starts += 1;
    this.ask("stop", [what]);
  }

  /** What to ask before the window closes: over a run that is at *stage*, *done* files of
   *  *total*, over files that are being saved, or over results that *took* so many seconds and
   *  are in no file. */
  atStake({ saving, took, stage, done, total }) {
    if (saving) {
      return { title: t("Stop saving and quit?"), submit: t("Stop and quit"),
               text: t("The results are still being saved. If you quit now, none of these files is kept.") };
    }
    if (took) {
      return { title: t("Quit without saving the results?"), submit: t("Quit without saving"),
               text: put("The check took {}, and its results are in no file. If you quit now they are lost.", t(lasting(took))) };
    }
    const at = Math.min(Math.floor(done) + 1, total);
    const far = !total ? t("The check is still listing the files.")
      : stage ? put("The check is at {}, file {} of {}.", t(stage), at, total)
        : put("The check is at file {} of {}.", at, total);
    return { title: t("Stop the check and quit?"), submit: t("Stop and quit"),
             text: `${far} ${t("If you quit now it stops, and what it has found is lost.")}` };
  }

  save() { if (this.canSave) { this.turn("results"); this.results.save(); } }

  saveIn(folder, outputs) { this.start("save", [folder, outputs]); }

  // --------------------------------------------------------------------- keys

  keyDown(e) {
    if (e.defaultPrevented) return;             // Esc has shut a menu
    const ctrl = e.ctrlKey || e.metaKey;
    const key = e.key.toLowerCase();
    // a box keeps its keys, but for the one that saves
    if (!(ctrl && key === "s")
        && e.target.matches?.("input[type=text], input[type=number], select, textarea")) {
      if (e.key === "Escape") { e.preventDefault(); e.target.blur(); }
      return;
    }
    const { shell, results } = this;
    const { excerpt } = results;
    const listed = this.view === "results";
    if (ctrl) {
      if (key === "c") return;                  // the browser copies what is marked
      e.preventDefault();                       // or Ctrl+S would save the page
      const act = { o: () => this.chooseFolder(), q: shell.quit, ",": shell.settings,
                    s: () => this.save(), "shift s": () => this.save(),
                    "=": () => shell.size(1),
                    "+": () => shell.size(1), "shift +": () => shell.size(1),
                    "-": () => shell.size(-1), 0: () => shell.size(0) };
      if (!e.repeat) act[e.shiftKey ? `shift ${key}` : key]?.();
      return;
    }
    const act = key === "f1" ? shell.guide : listed && {
      " ": () => { if (!e.repeat) excerpt.toggle(); },
      arrowup: () => results.step(-1, e.repeat),
      arrowdown: () => results.step(1, e.repeat),
      arrowleft: () => excerpt.pan(-0.15),
      arrowright: () => excerpt.pan(0.15),
      escape: () => { if (results.view !== "list") results.turn("list"); },
      "+": () => excerpt.zoom(0.5),
      "=": () => excerpt.zoom(0.5),
      "-": () => excerpt.zoom(2),
    }[key];
    if (!act) return;
    e.preventDefault();
    act();
  }

  // -------------------------------------------------------------- on the page

  draw() {
    if (!this.info) return;
    // it did not begin, or was over before there was anything to show
    if (this.view === "run" && !this.busy) this.view = "start";
    if (!this.busy) clearInterval(this.clock);
    const { view } = this;
    for (const name of ["start", "run", "results"]) $(`check-${name}`).hidden = name !== view;
    $("found-save").disabled = !this.canSave;
    this.results.count();
    if (view === "start") {
      $("start-main").replaceChildren(this.sourceCard(), this.checksPart(), this.outputsPart());
      if (this.sided !== (this.memory.shown ?? "")) this.drawSide();
      $("check-go").replaceChildren(...this.goPart());
      this.touch();
    } else if (view === "run") {
      $("check-run").replaceChildren(this.runPart());
    } else {
      $("found-busy").replaceChildren(...(this.busy ? this.progressPart() : []));
    }
    this.drawProgress();
  }

  /** What follows from the settings, on what is there: draw() would take the focus away. */
  touch() {
    if (!this.info || this.view !== "start") return;
    const { chosen, waits, go, memory } = this;
    this.heading.textContent = t(`Checks: ${chosen.length} chosen`);
    for (const [code, { box, words }] of this.boxes) {
      const lacking = this.lacking(code);
      const ticked = Boolean(memory.ticked[code]);
      box.value = ticked;
      // one that is ticked can be unticked, or the results would go on to say that it did not run
      box.input.disabled = Boolean(lacking) && !ticked;
      box.classList.toggle("disabled", box.input.disabled);
      const about = t(this.checks.get(code).about);
      words.textContent = lacking ? t(lacking) : sentences(about)[0];
      words.title = about;
      words.classList.toggle("caution", Boolean(lacking));
    }
    if (!go) return;
    go.button.disabled = Boolean(waits);
    go.words.textContent = t(waits || "The files are only read. Nothing in them is changed.");
    go.words.className = waits ? "caution" : "hint";
    go.summary.textContent = joined([
      chosen.length === 1 ? "1 check" : `${chosen.length} checks`,
      memory.outputs.length ? "the results are saved as well"
        : "nothing saved, only looked at here"]);
  }

  /** The line above a part of the page: *title*, *hint*, and *buttons* at its right. */
  title(title, hint, ...buttons) {
    const line = el("div", "start-h");
    line.append(title, el("span", "hint", hint));
    if (buttons.length) {
      const row = el("span", "button-row");
      row.append(...buttons);
      line.append(row);
    }
    return line;
  }

  /** What was chosen: its *name*, *lines* under it, and *buttons* at its right. */
  source(name, lines, ...buttons) {
    const box = el("section", "source");
    const words = el("div", "words");
    words.append(el("div", "source-name", name), ...lines.filter(Boolean).map((line) => (
      typeof line === "string" ? el("div", "check-line", line) : line)));
    const row = el("span", "button-row");
    row.append(...buttons.filter(Boolean));
    box.append(icon("folder"), words, row);
    return box;
  }

  sourceCard() {
    const { info, listing, unplaced } = this;
    const { source } = info;
    const [first] = unplaced;
    const strays = unplaced.length ? el("div", "check-line caution", unplaced.length === 1
      ? put("Left out: {}. The window could not tell where it is on disk, so choose it with the button here.", first)
      : put("Left out: {} and {} more. The window could not tell where they are on disk, so choose them with the button here.", first, unplaced.length - 1)) : null;
    const change = ui.button(source ? "Choose another…" : "Something else…", {
      onClick: (e) => showContextMenu(e, [
        { label: "A folder…", run: () => this.chooseFolder() },
        { label: "The Files list", run: () => this.choose("list"),
          enabled: () => Boolean(this.ctx.state()?.files?.length) },
        { label: "The open file", run: () => this.choose("open"),
          enabled: () => Boolean(this.ctx.state()?.path) },
        { label: "Type a path or a pattern…", run: () => this.choosePattern() },
      ]) });
    if (listing) {
      return this.source(listing.name || t("The Files list"), [listing.line, strays],
                         ui.button("Stop", { onClick: () => this.stop("list") }));
    }
    if (!source) {
      const choose = ui.button("Choose a folder…", { primary: true,
                                                     onClick: () => this.chooseFolder() });
      choose.classList.add("large");
      const empty = this.source(t("No recordings chosen yet"), [
        t("Choose a folder, or drop one on the window. The folders inside it are checked too."),
        strays], choose, change);
      empty.classList.add("unchosen");
      return empty;
    }
    const { files, seconds, lost, kind } = source;
    const more = (line) => el("div", "check-line caution", t(line));
    return this.source(source.name || t("The Files list"), [
      files ? joined([files === 1 ? "1 recording" : `${files} recordings`,
                      seconds && `${lasting(seconds)} of sound`,
                      kind === "folder" && "with the folders inside"])
        : more("There are no recordings in it."),
      kind === "open" && t("As it is on disk: what has not been saved is not in it."),
      ...Object.entries(source.left_out).map(([ending, n]) => more(
        `${n} more will not be checked: ${ending}`)),
      lost.gone && more(`Not found, of what was chosen: ${lost.gone}`),
      lost.shut && more(`Folders that would not open: ${lost.shut}`),
      files && lost.bare && more(`Nothing to check in: ${lost.bare}`),
      strays,
    ], kind === "folder" && files ? ui.button("Open the files without checking", {
      onClick: () => this.onlyList() }) : null, change);
  }

  checksPart() {
    const { memory } = this;
    const part = el("div");
    this.boxes = new Map();
    this.rows = new Map();
    this.heading = el("span");
    const paths = ui.check("Save the paths in the set too", {
      checked: Boolean(memory.paths), onChange: (on) => { memory.paths = on; } });
    paths.title = t("The folder that was chosen, and where the SHA256 list is. Those often have your own name in them.");
    part.append(this.title(this.heading,
                           t("Click one to see what it finds, what it misses, and its settings."),
                           ui.button("Open a set…", { onClick: () => this.loadSet() }),
                           ui.button("Save the set…", { onClick: () => this.saveSet() }), paths));
    if (this.again) {
      const again = el("div", "check-line", t("Ticked and set as they were last time."));
      const back = el("button", "unfold", t("Back to the defaults"));
      back.addEventListener("click", () => this.standard());
      again.append(" ", back);
      part.append(again);
    }
    if (this.notes) {
      part.append(...this.notes.lines.map((line) => el(
        "div", `check-line${this.notes.warn ? " caution" : ""}`, put(...[line].flat()))));
    }
    const list = el("div", "check-list");
    let group = "";
    for (const c of this.checks.values()) {
      if (c.group !== group) list.append(el("div", "check-group", t(c.group)));
      if (!group) {
        list.append(this.row("file", "The file itself", el("span"),
                             el("span", "check-about", t(FILE))));
      }
      group = c.group;
      const box = ui.check("", {
        onChange: (on) => { memory.ticked[c.code] = on; this.touch(); } });
      box.input.setAttribute("aria-label", t(c.title));
      const words = el("span", "check-about");
      this.boxes.set(c.code, { box, words });
      list.append(this.row(c.code, c.title, box, words, c.slow));
    }
    part.append(list);
    return part;
  }

  /** A line of the list, which a click anywhere on it shows at the side. Only one on *box*
   *  ticks it: whoever reads what each of them is about would untick them one by one. */
  row(code, title, box, words, slow = false) {
    const line = el("div", "check-row");
    const more = el("button", "unfold");
    more.append(icon("chev-right"));
    more.setAttribute("aria-label", put("Settings for {}", t(title)));
    line.append(box, el("span", "check-name", t(title)), words, slow ? el("span", "check-slow", t("Slower")) : el("span"), more);
    line.classList.toggle("picked", this.memory.shown === code);
    line.dataset.check = code;
    line.addEventListener("click", () => this.look(code));
    this.rows.set(code, line);
    return line;
  }

  /** Show what *code* finds at the side, and its settings. */
  look(code) {
    this.memory.shown = code;
    for (const [other, line] of this.rows) line.classList.toggle("picked", other === code);
    this.drawSide();
  }

  drawSide() {
    const { memory } = this;
    const code = this.sided = memory.shown ?? "";
    const c = this.checks.get(code);
    const side = $("start-side");
    if (!code) {
      side.replaceChildren(el("p", "hint excerpt-hint", t("Click a check on the left. What it finds, what it misses and its settings come here.")));
      return;
    }
    const parts = [el("h2", "", t(c ? c.title : "The file itself")),
                   ...sentences(t(c ? c.about : FILE)).filter(Boolean).map((s) => el("p", "", s))];
    if (c?.params.length) {
      const form = ui.params(c.params.map((p) => ({ ...p, choices: p.choices.map(
        (choice) => (Array.isArray(choice) ? [choice[0], t(choice[1])] : [choice, t(choice)])) })),
      { onChange: () => this.set(code, form.values()) });
      form.set(memory.settings[code]);
      parts.push(el("h3", "", t("Settings")), form.el);
    }
    const kinds = c ? c.kinds : this.info.file_kinds;
    if (Object.values(kinds).some(({ verdict }) => COUNTS.includes(verdict))) {
      parts.push(el("h3", "", t("What each of these makes of the file")),
                 ui.hint("The results go by it at once, with nothing to run again."),
                 this.counting(code, kinds));
    }
    side.replaceChildren(...parts);
    side.scrollTop = 0;
  }

  /** What each of *kinds* counts as, to be chosen. */
  counting(code, kinds) {
    const form = ui.form();
    for (const [kind, { label, verdict }] of Object.entries(kinds)) {
      if (!COUNTS.includes(verdict)) continue;
      const name = `${code}.${kind}`;
      form.row(label, ui.select(COUNTS.map((v) => [v, this.info.verdicts[v]]), {
        value: this.memory.verdicts[name] ?? verdict, translate: true,
        onChange: (v) => this.judge(name, v, verdict) }));
    }
    form.el.classList.add("check-counts");
    return form.el;
  }

  outputsPart() {
    const { memory, info } = this;
    const open = Boolean(memory.outputsOpen);
    const kept = memory.outputs.length;
    const button = el("button", "unfold", `${t(open ? "Show less" : "Choose")} ${open ? "▴" : "▾"}`);
    button.dataset.unfolds = "outputs";
    const parts = { button };
    // all of them are new then, and whoever pressed one with a key goes on from there
    const redraw = (name) => { this.draw(); this.outputs[name].focus(); };
    this.outputs = parts;
    button.addEventListener("click", () => { memory.outputsOpen = !open; redraw("button"); });
    const part = el("div", "outputs");
    part.append(this.title(
      el("span", "", kept ? t(`Files to save: ${kept}`) : t("Files to save: none, only look at it here")),
      !kept ? t("They can be saved afterwards too, with nothing to run again.")
        : memory.saveTo ? put("In {}, once all of it is checked", memory.saveTo) : "", button));
    if (!open) return part;
    for (const [name, label] of Object.entries(info.outputs)) {
      const box = ui.check(label, { checked: memory.outputs.includes(name), onChange: (on) => {
        // in the order of the page, however they were ticked
        memory.outputs = Object.keys(info.outputs).filter((o) => (
          o === name ? on : memory.outputs.includes(o)));
        redraw(name);
      } });
      parts[name] = box.input;
      part.append(box);
    }
    const folder = ui.path({ kind: "folder", title: "The folder to save in",
                             placeholder: "no folder chosen",
                             onChange: (path) => { memory.saveTo = path; redraw("folder"); } });
    parts.folder = folder.button;
    folder.value = memory.saveTo;
    part.append(folder);
    if (memory.outputs.includes("sha256")) {
      part.append(ui.hint("To check the list with sha256sum -c or a program like it, save it in the folder of the recordings and run it there: the names in it are relative to that folder."));
    }
    return part;
  }

  /** The way on, or how far the job is that something else was chosen in the middle of. */
  goPart() {
    this.go = null;
    if (this.busy) return this.progressPart();
    const button = ui.button("Start checking", { primary: true, onClick: () => this.run() });
    button.classList.add("large");
    const words = el("span");
    const summary = el("span", "summary");
    this.go = { button, words, summary };
    return [button, ...(this.info.result ? [ui.button("Back to the results", {
      onClick: () => this.turn("results") })] : []), words, summary];
  }

  /** The bar that fills up. */
  track() {
    const track = el("div", "check-track");
    const fill = el("div", "check-fill");
    track.setAttribute("role", "progressbar");
    track.append(fill);
    return { track, fill };
  }

  /** How far a job is in one line, with a button to stop it. */
  progressPart() {
    const words = el("span", "check-line mono");
    const { track, fill } = this.track();
    this.far = { track, fill, words };
    return [track, words, ui.button("Stop", { onClick: () => this.stop("job") })];
  }

  /** The page of a run. Until the window has it going it is of what is chosen here. */
  runPart() {
    const { memory, listing, info } = this;
    const run = info.run?.progress ? info.run : {
      source: listing ?? info.source, checks: this.chosen.map((c) => c.code), save_to: memory.saveTo,
      outputs: memory.outputs };
    const name = run.source?.name || t("The Files list");
    const chosen = run.checks.map((code) => this.checks.get(code));
    const checks = chosen.map((c) => t(c.title));
    const later = chosen.filter((c) => c.group !== "Each recording").map((c) => t(c.title));
    const saveTo = run.outputs.length ? run.save_to : "";
    const box = el("div", "run-box");
    const count = el("div", "run-count");
    const now = el("div", "run-now");
    const [so, left] = [el("span"), el("span")];
    const times = el("div", "run-time");
    times.append(so, left);
    const found = el("div", "run-found");
    const soFar = Object.fromEntries(["unusable", "look"].map((v) => [v, el("span", "count")]));
    const comma = t(", ");
    found.append(el("span", "hint", t("Found so far")), ...Object.values(soFar),
                 el("p", "hint", later.length ? put(
                   "Not the final count. The checks between files ({}) run last, and can add to it.",
                   later.join(comma)) : t("Not the final count.")));
    const stop = el("div", "run-stop");
    stop.append(ui.button("Stop", { onClick: () => this.stop("job") }), ui.hint(
      "What has been checked is kept. The files whose turn had not come are listed as not checked."));
    const what = el("p", "hint", put(checks.length === 1 ? "1 check: {}." : "{} checks: {}.",
      ...(checks.length === 1 ? [] : [checks.length]),
      checks.join(t("; "))));                 // the name of one can have a comma in it
    const { track, fill } = this.track();
    this.far = { track, fill, count, now, so, left, found, soFar };
    box.append(el("h1", "", put("Checking {}", name)), count, track, now, times, found, stop, what,
               el("p", "hint", saveTo ? put("Saved in {} at the end.", saveTo)
                 : t("Nothing is saved at the end; the results are looked at here.")));
    return box;
  }

  drawProgress() {
    // a run waits for its list
    const { stage = "", done = 0, total = 0, name = "", found } = this.progress ?? this.listing ?? {};
    if (this.listing) this.listing.line.textContent = t(listed(this.listing.done));
    if (!this.busy || !this.far) return;
    const { far } = this;
    const share = total ? 100 * Math.min(1, done / total) : 0;
    far.fill.style.width = `${share}%`;
    far.track.setAttribute("aria-valuenow", String(Math.round(share)));
    const at = Math.min(Math.floor(done) + 1, total);
    if (far.words) {
      far.words.textContent = !total ? t(this.job === "save" ? "Saving the results …" : listed(done))
        : [stage && t(stage), t(`File ${at} of ${total}`), name].filter(Boolean).join(" · ");
      far.words.title = name;
      return;
    }
    far.count.replaceChildren(...(!total ? [t(listed(done))]
      : [...(stage ? [t(stage), " · "] : []),
         ...filled("File {} of {}", el("span", "n", String(at)), String(total))]));
    far.now.textContent = far.now.title = name;
    this.drawTimes(done, total, stage);
    far.found.hidden = !found;
    if (!found) return;
    for (const [verdict, words] of [["unusable", "{} not usable"], ["look", "{} worth a look"]]) {
      const count = el("span");
      count.append(...filled(words, el("span", "n", String(found[verdict]))));
      far.soFar[verdict].replaceChildren(mark(verdict), count);
    }
  }

  /** How long the run has been on, and how much longer it will be, by the files so far. The
   *  checks between files say nothing of that, nor do the first few seconds. */
  drawTimes(done, total, stage) {
    const { running, far } = this;
    if (total) running.began ??= performance.now();
    const been = running.began === undefined ? 0 : performance.now() - running.began;
    far.so.textContent = been ? t(`So far ${lasting(been / 1000)}`) : "";
    far.left.textContent = been < TELLS || !done || stage ? ""
      : t(`About ${lasting(been / 1000 * (total - done) / done)} to go`);
  }
}
