# Editing and markers

An effect works on the selection, or on the whole clip when nothing is
selected. The Enhance panel always denoises the whole clip, because the noise
estimate needs all of it. Cut, copy, delete and crop do not fall back to the
whole clip: they need a selection, or one keystroke could delete everything,
and ++ctrl+a++ is right there when everything is what you mean. Every edit can
be undone.

## Cut, copy and paste

The **Edit** menu has the usual ones: **Cut** (++ctrl+x++), **Copy**
(++ctrl+c++), **Paste** (++ctrl+v++), **Delete** (++del++), **Crop to
selection** (++ctrl+t++) and **Insert silence…**. Two of them are also in the
row of buttons at the top, by what they do to the clip: **Keep the
selection** is the crop, and **Delete the selection** the delete. Cut, copy,
delete and crop are greyed out until there is a selection, and their keys only
get a line in the status bar asking for one.

- **Paste** replaces the selection. With nothing selected it goes in at the
  playhead, even while the clip plays, where the playhead has got to. The
  pasted range comes out selected, so pasting twice does not stack two copies
  where you cannot see them.
- **Insert silence…** asks for a length in seconds, and goes in the same way:
  over the selection, or at the playhead.
- To put either somewhere else, right-click that point on a plot and choose
  **Paste here** or **Insert silence here…**: it goes in at the point and
  leaves the selection's audio as it was
  ([The right-click menu](window.md#the-right-click-menu)).
- The clipboard keeps **its own sample rate**. An 8 kHz snippet pasted into a
  16 kHz clip is resampled on the way in, rather than played at double speed.

**File → Save selection as…** (++ctrl+shift+e++) writes just the selected
range to a file of its own. **File → Export analysis image…** saves the
waveform and the analysis image as a PNG, exactly as they are on screen, zoom,
selection and markers included. A header on top says what they are: the file
with its rate and length, the kudio call behind the image, and the colour
scale from its lowest level to its highest, so a figure pasted into a report
still says what it shows.

## Every join crossfades

A hard cut leaves a step in the waveform, and a step is a click. So every cut,
delete, paste and insert blends the two sides over a few milliseconds, 5 ms
until you set another length. The status line after each edit says how much was applied, including
when the answer is none: changing audio without saying so is worse than a
click.

A crossfade overlaps the two sides, so each join takes its length off the
clip. At 5 ms, deleting 1 s shortens it by 1.005 s, inserting 0.5 s of silence
lengthens it by 0.490 s, and pasting a 1 s clip over a 1 s selection takes a
7 s file to 6.990 s.

The length is on the transport, as **Splice xf**, rather than behind a dialog,
because the right length depends on the edit. 5 ms inside a word and 200 ms
between two takes are different jobs, and a setting that takes a dialog to
change is one nobody changes. **Edit → Splice crossfade…** types an exact
value into the same control, and 0 turns it off. Whichever way it is set, the
length is kept for the next start, and [Settings](window.md#settings) shows the
same value.

Applying an effect to a selection is not crossfaded. The effect replaces the
range with a processed copy of itself, and blending the edges back would leave
5 ms at each end without the effect.

## Saving

**File → Save** (++ctrl+s++) writes the clip to the file it was last saved in.
The first time there is none, for a file you opened and edited as for a take
recorded here, and the same keys open **Save As** (++ctrl+shift+s++): two keys
are not enough to write over the recording you started from. To do that all
the same, choose its name in the dialog, which asks before it replaces a file.

**Not saved** at the top right means that the clip as it is now is not in the
file whose name is beside it. It goes out once the clip is saved, and also when
undo has taken it back to what that file holds; ++ctrl+s++ then leaves the file
alone. After **Save As**, that file is the new one: a revert goes back to the
recording you opened, and **Not saved** comes back.

The [markers](#markers) go along with every save, into `clip.wav.labels.json`
beside the file. When they are all that has changed, ++ctrl+s++ writes that
file and nothing else, even for a recording that was never saved from here.
Clear the list and save, and the file has none in it either. The status line
says which files were written, or that nothing has changed.

When a marker file cannot be read, say because an edit by hand left a comma out,
the status line says so as the clip opens. Saving the clip leaves that file as it
is and says that the markers were not saved. **Save** under **Markers** writes
over it.

The window holds one channel, so a stereo file is mixed down when it is opened
and what is saved is mono. The status line says how many channels went into it.
A fault on one side only, such as clipping, may not show in the mix;
[the checks](checks.md) look at each channel.

What is saved has the bit depth of the file the clip was opened from:

| Opened from | Written as |
|---|---|
| 24-bit, 32-bit or 32-bit float | the same |
| 64-bit float | 32-bit float, which is what the samples are held in here |
| 16-bit or less, a format with no bit depth such as MP3 or OGG, a take recorded here | 16-bit |

FLAC holds 24 bits at most and no floating point, so anything more goes into a
`.flac` as 24-bit, and the status line says so. **Bit depth** in
[Settings](window.md#settings) writes one depth whatever the source was.
**File → Save selection as…** and an exported script go by the same setting.

## Undo and Revert

++ctrl+z++ undoes the last edit, back through the last 20 (Settings keeps 1 to
100), and **Edit → Redo** (++ctrl+y++ or ++ctrl+shift+z++) puts back what
Undo took out, markers and all, until a new edit is made or a marker is
added, renamed or removed: Redo would bring back the marker list from before
that change.

**Revert to original** goes straight back to the file as it was opened, without
an edit or a marker. It is one step, so it asks nothing: ++ctrl+z++ brings the
edits and the markers back, all of them at once.

The edits behind a script export are kept in full, so an edit too old for the
undo list is still in the [script](#your-edits-as-a-script). It is still in
the audio, after all.

## Before a clip is replaced

Opening a file, with **Open**, from **Files**, by dropping it on the window,
with a manifest row's **Open** or from the **Check** page, and recording a take
both replace the clip that is open. When the clip holds something no file
does, an edit made since it was opened or last saved or a take never written
to a file, the window asks first, **Open another file?** for a file and
**Record over the open clip?** for a take, and **Cancel** leaves everything as
it was. A clip just opened or saved, or one undone back to a point a file
holds, is replaced without a question, because nothing would be lost. Right
after **Revert to original** the clip is as it was opened, and the window asks
all the same: the edits it took out are only in Undo, which another clip
empties. Markers alone are not asked about.

Closing the window, by its close button or with **File → Quit**, asks in the
same cases, **Quit without saving?**, once any running job has finished. On
Windows the window comes to the front to ask, minimized or behind another one;
while you work in another program, Windows may flash its taskbar button
instead. Close it again with the question still open and it closes, so a page
that has stopped responding cannot keep it there. An open-ended take that is
still running is asked about as well, **Quit while recording?**, since closing
the window would lose it.

A check of a folder is not waited for. While one runs, the window asks at once,
**Stop the check and quit?**, says which file it is at and of how many, and only
**Stop and quit** stops it. It asks as well while the results are being saved,
and when a check took more than a minute and its results have not been
[saved](panels/survey.md#saving-the-results). In that last case **Start
checking** asks too, since the new results replace them.

**Cancel** has the focus in all of these questions, so Enter and the space bar
never lose an edit.

**Ask before unsaved audio is replaced** in [Settings](window.md#settings)
turns all of them off.

## A/B against the original

++ctrl+b++, or the **A / B** button on the transport, swaps the whole window
between your edit and the file as it was opened: playback, the waveform and the
analysis image. It works while the clip plays. Playback carries on from the
same instant in the other version, so you compare the same moment, and not
whatever was playing when you pressed the key.

**Match loudness** is on by default, and it matters more than it sounds. Of
two versions of a clip, the louder one is reliably preferred whatever its
quality, so an A/B that is not level-matched is partly a loudness test. The
window measures both versions with `kudio.loudness` (ITU-R BS.1770) and scales
the original by the difference, and the status line says by how much. After a
gain of −6 dB, for instance, it reads the first line with Match loudness on and
the second with it off:

```text
A/B — the original, levelled to the edit (-6.0 LU applied)
A/B — the original, +6.0 LU against the edit; turn on Match loudness to compare fairly
```

An effect that only changed the level, like that gain, then sounds identical,
which is the right answer. Turn Match loudness off when the level is what you
are judging.

A clip shorter than BS.1770's 400 ms block has no loudness to measure, and
neither does a version that is all silence. Then the original plays at its own
level, and the line reads `A/B — the original, level as-is (too short to measure loudness)`.

The axes do not rescale between the two. A denoiser that also halved the level
should look half as tall, not be stretched back to fill the plot, and the zoom
stays put for the same reason.

<figure markdown>
![A/B: the original noisy clip](images/ab_original.png){ .shot width="420" }
![A/B: after spectral subtraction](images/ab_edited.png){ .shot width="420" }
<figcaption markdown="span">The same clip, axes and instant, before and after `specsub`
with the `mcra` noise estimate, which is where the Enhance panel starts. Most of
the noise is gone and the chirp is left; the specks that remain are the musical
noise spectral subtraction leaves behind.</figcaption>
</figure>

The panels always work on the edit. Listening to the original is a way of
monitoring, not a mode you could process in by accident.

## Your edits as a script

**File → Export edits as Python script…** writes the undo history out as a
plain Python script. It reads the original file the way KudioStudio read it,
repeats every edit in order, each under its undo label and each as the kudio
call or the slicing that made it, and saves the result. Run on the original,
it makes the same samples the session holds, not an approximation of them.
The test suite runs an exported script in a separate interpreter and checks
exactly that.

```python
# 2. highpass
head, y, tail = y[:4800], y[4800:14400], y[14400:]  # 0.300–0.900 s
y = kudio.highpass(y, sr, cutoff=120.0, order=4, zero_phase=True)
y = np.concatenate([head, y, tail])

clip = y[8000:11200].copy()  # pasted in step 4

# 3. delete
y = kudio.splice([y[:3200], y[6400:]], sr, 0.03)  # 0.200–0.400 s

# 4. paste
y = kudio.splice([y[:24000], clip, y[24000:]], sr, 0.03)  # at 1.500 s
```

- **Undo takes the step back out.** Revert to original takes them all out, and
  undoing it puts them all back. Opening another file and a new recording
  start the history again.
- Every join carries the crossfade it actually used, and an effect on a
  selection goes back in without one, as it was applied.
- **A paste pastes what was copied**, not whatever is at those samples by the
  time the script gets there: the `clip = …` line goes where the copy was
  made. A clipboard copied before an edit that was later undone, or from
  another file, is rebuilt from that file first. One copied from an earlier
  recording has no file to rebuild it from, however alike the takes are, so
  the script stops there and the export says why.
- **The script checks what it runs on.** It carries the SHA-256 of the file the
  edits were made on and stops if `SOURCE` holds anything else. Save As
  suggests the opened file's name as a `.wav`, in the folder last saved to,
  or the one the file was opened from when nothing has been saved yet; so
  for a WAV you have just opened it can suggest that very file. Once the edit has
  been saved over it, a script that read it back would apply every edit a
  second time; the export warns about that too, as soon as it can tell. Point
  `SOURCE` at a copy of the original, or delete the check to run the same
  edits on another file. A
  learned model's files are checked the same way, so a model trained again in
  the same folder since the edit stops the script rather than denoise with
  different weights.
- An effect left on a **random** seed gets the seed Apply actually drew
  written into its call, so the script repeats that result instead of rolling
  again. Denoising is recorded too, a learned model as
  `Enhancer.load(run_dir).enhance(y)` from kudioenhance, resampling included.
- **Nothing is skipped quietly.** An edit that cannot be written as code stops
  the script with a `raise` at that step, the script's header lists it, and
  the export says so in the status bar. A script missing a step would write a
  different file with nothing about it looking wrong. A recording that was
  never a file gets a placeholder `SOURCE` and the same warning.

From Python, `session.edit_script()` returns the same text, and
`session.history` holds the steps behind it.

## Markers

A selection is single, unnamed and gone the moment you make another one.
Markers are named points and ranges that stay.

![The marker list](images/sidebar_markers.png){ .shot .side }

- **＋ At playhead** adds a point where the playhead is, or where playback has
  got to while the clip plays. **Add a marker here** in a plot's right-click
  menu adds one where you clicked.
- **＋ Selection** turns the selection into a range.
- **Find speech** fills the list with every span `kudio.vad` finds speech in.
  It replaces the list rather than adding to it, so a second run, after an
  edit say, does not lay a second answer over the first. Above 48 kHz the
  frames are judged on 100–4000 Hz only, so that the noise of an ultrasonic recording, which has more of its power
  above 20 kHz than speech has in all, does not count as voice.
- **Find events…** asks for a band and a threshold and marks every span
  where the level in that band stands that far above the clip's median, in
  frames of 5 ms: a knock, a click, a burst in one band. To leaves 0 for
  Nyquist. Spans closer than 20 ms are one event. It replaces the list as
  Find speech does, and the box remembers what was asked last.
- Click a marker to move the playhead to it; double-click a range to select
  it. **Rename**, **Remove** and **Clear** work on the list.

Each marker's name is written at the top of its line on both plots, cut
short where the next marker or the edge of the plot comes first; the list has
it in full.

Markers are positions in time, so an edit that changes the length moves them:
delete two seconds and everything after it shifts two seconds left. Undo puts
them back where they were, because the list rides along on the undo stack
rather than being worked out again.

They outlive the session. [Saving the clip](#saving) writes them beside the audio
as `clip.wav.labels.json`, **Save** under the list writes them alone, and
opening the clip again reads them straight back.
**Export…** writes an Audacity label track instead, three columns of plain
text that most audio programs read, or a `.json` file wherever you like.
**Import…** reads either back.
