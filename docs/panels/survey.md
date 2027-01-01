---
description: >-
  Checking a folder of recordings with KudioStudio: choosing the folder and the
  checks, going through what was found line by line, the figures of every file,
  and saving the results.
---

# Checking recordings

![The results: what was found on the left, the second it was found at on the right](../images/main.png){ .shot }

**Check** is what the window opens on. It goes through a whole folder and says
which recordings have a problem and at what second, and a click lets you hear
it. The files are only read. Nothing in them is changed.

This page is about working with it. What each check finds, and what gets past
it, is on [The checks](../checks.md).

## Choosing the recordings

Drop a folder on the window, or press **Choose a folder…**. The folders inside
it are read too: every WAV, FLAC, OGG, MP3 and AIFF in them. Recordings in
other formats are counted under the name of the folder and listed as not
checked at the end, so that nobody takes them for good ones.

**Something else…**, or **Choose another…** once something is chosen, has the
rest:

- **The Files list**, which is what you have open on the **Edit one file** page.
- **The open file**, on its own.
- **Type a path or a pattern…**, for a path from somewhere else or a pattern such as
  `D:\rec\*_s1.wav`.

Under the name is how many recordings there are and how long they are together.
With too many files to add up in a second, the length is left out. What is
checked is the file on disk. An edit you have not saved is not in it.

**Open the files without checking** leaves the checks out and lists the folder on
the **Edit one file** page, to go through by ear, in the place of what was listed
there.

## Choosing the checks

![Before the run: the folder, the checks, and the settings of one of them](../images/check_setup.png){ .shot }

Four of them are ticked at first: **Level and quality**, **Dropouts and silent
channels**, **Steady tones and hum** and **Repeated passages**. Of the others,
**Possible speech** is slow, and so are the two that go by the background: with both
of them ticked as well, 200 sentences at 48 kHz took half as long again on my
computer, and four recordings of a meeting, 17 minutes each, 1.7 times as long.
**Recording format** needs the format filled in, **Changed since the list** needs a
SHA256 list, **Do neighbouring files join** is only for one recording that was cut
into many files, **Background noise** is for recordings of talk, **Changes part of
the way through** takes files of 40 seconds or more, and **Unlike the other files**
is for a folder whose files should sound alike.

Click a check, and the right side has what it finds and what gets past it, its
settings, and what each of its findings makes of a file. Only the box in front
of it ticks it or takes the tick away. A check that still needs something, such
as the SHA256 list, says so in its line and is left out until it has it. If it
is ticked all the same, the results name it at the top, with the reason. **The
file itself** has no box: whether a file opens, breaks off or has no sound at
all is always looked at. For that, every file is read from beginning to end
whatever is ticked.

The next time the window starts, the checks are ticked and set as they were in
your last run, and a line over them says so; **Back to the defaults** undoes
it. No path is kept with them. To keep a set for one kind of recording, or to
give it to someone else, **Save the set…** over the list writes it to a file and
**Open a set…** reads it. The folder and the place of the SHA256 list go into
the file only if you tick **Save the paths in the set too** beside them, since
they often have your name in them.

Under the checks, **Choose** beside the files to save has the results written to
a folder as soon as the run is over, for one that runs overnight. A run that you
stop is not saved by itself, and the top of the results says so: press **Save
the results…** for that. They can be saved afterwards just as well.

## While it runs

![While it runs](../images/check_running.png){ .shot }

The page says which file it has reached, how long it has taken and, after the
first five seconds, about how much longer it will take. That is worked out from
the number of files that are done, so a few long ones at the end make it wrong.

With SciPy 1.13 the four checks that are ticked at first take about three times
as long as with 1.15 or newer: on my computer, 8 seconds against 2.4 for the
same 100 files. Most of the difference is in **Level and quality**.

**Found so far** counts the files that are not usable and those worth a look.
It is not the final count: the checks that compare files with one another run
last.

**Stop** ends it after what is being read. What was finished by then is shown,
and the files it did not get to are listed as not checked. Stopped while the
files are still being listed it has no results and saves nothing, and the page
it was started from says so.

Three checks have a last step, once all the files have been read: **Repeated
passages** looks for the passages then, **Unlike the other files** has a median
to go by only then, and **Changed since the list** looks for what the list has
and the folder has not. After a stop, the top of the page names those whose last
step was not done, and nothing is said yet about files that are gone from the
folder. A file that was waiting for that step, with nothing else found in it, is
*Cannot tell* and not *Passed*, with the reason in its line.

Closing the window while it runs asks first and says which file it is at. Only
**Stop and quit** stops it, and what was found by then is lost.

You can go to **Edit one file** and work there in the meantime. The status bar
says when the check is done, with how many files are not usable and how many are
worth a look, and any that are not clear or were not checked. Or drop the next
folder on the window: it is listed while this one is checked.

## Going through what was found

The numbers at the top say how many files are not usable, worth a look, not
clear, not checked and passed. A click on one goes to the first of those files.

The list has the files with something found, the worst first, each with the
sentence that counts the most. Below them are two lines that open: the files
that were **not checked**, with the reason for each, and the ones that
**passed**. What is about the recordings as a whole comes first of all, as when
**Do neighbouring files join** is ticked and no two names follow each other.
The mark on the short line at the right of each is where in the file the place
is. A small window has no room for that.

Click a line. The picture on the right shows that place, shaded and with its
time, and it plays from a second before it to 15 seconds after it; a change part of
the way through plays from three seconds before. A click on
the same line stops it, and one more plays that place again; Space goes on from
where it stopped. Of a stretch longer than 30 seconds only the first 45 are
played. A finding about the whole file plays from the beginning, for a minute at
most. **Spectrogram** under the waveform puts the lower picture away,
for a taller waveform.

| Key | Action |
|---|---|
| ++arrow-down++ / ++arrow-up++ | The next line / the one before, and play it |
| ++space++ | Play / stop |
| ++arrow-left++ / ++arrow-right++ | Move the picture along the file |
| ++plus++ / ++minus++ | Zoom the picture in / out |
| ++esc++ | Back from the table or a chart to the list |
| ++ctrl+s++ | Save the results |

Without a mouse, ++tab++ comes to the list and then to the lines in it that open.

A line you have listened to says **Heard**, and one marked **Can't play** says
**Seen** once you have clicked it. The count under the list says how many of
the files with something found you have been through and how many are left. The
marks last until the next run, and are in none of the files that are saved.

**2 more places** opens the other findings of a file. Of one kind the first 100
in a file are kept, and the last line says how many more there were.

With more than one channel, a line begins with the channel it is about. One
without a channel is about the whole file, about several of its channels, or
about something that is only measured in the loudest one. Where the channels
cancel each other out, what is otherwise measured in their average is measured
in the loudest one, and the line names that, but for the lines of **Unlike the
other files**. The box beside the name of the file chooses which of them you see
and hear. When a finding is about two files, **Hear the other file** plays the same
passage there.

**Edit this file** opens the recording on the **Edit one file** page at that
place, with the stretch selected when it is one. A line at the top there says
which of the files it is, what was found and at what second, unless it is about
the whole file, and has the whole sentence as its tooltip. **Back to the check**
brings you back to the same line of the list. A file with nothing found in it,
opened from the table, has no such line.

If the file was changed after the check, a line over the picture says so. What
you see and hear is the file as it is now, so what the list says of it may not
be true any more.

**Put the … listed in the Files list** takes the files on show, in the order they
are in, to the **Edit one file** page, to go through one by one, in the place of
what was listed there. Over a chart the same button takes the files that are on
it.

**Change the checks** goes back to the page before the run with everything as it
was set. What a finding counts as can be changed there without running it again.
**Check another folder…** chooses the next one.

## The figures of every file

**Table** puts the figures in the place of the list, a line for each file. A
click on a heading sorts by it, and a second click turns the order round. Files
without a figure there stay at the end both ways.

![The table, sorted by the clipped samples](../images/survey_table.png){ .shot }

| Column | What it is |
|---|---|
| File | the name from the chosen folder on, with a mark for the result |
| Rate, Seconds | the sample rate and the length |
| Peak | the loudest sample of the average of the channels, in dBFS |
| Loudness | in LUFS, of the average of the channels, or of the loudest channel when hardly anything is left in the average; `< -70` is too quiet to measure, and `—` is a file shorter than 0.4 s |
| Spectrum diff | how far the shape of the spectrum is from the median of all the files, in dB, of the same channel as **Loudness**. `—` was not compared: the file is too short, has no sound or has a lower sample rate than most, or too few files have a spectrum |
| Clipped | samples in flat runs at full scale, in all channels together |
| Full scale | every sample at full scale, one by one, in the average of the channels; with only one channel clipped it can be 0, and **Clipped** has it |
| Flat tops | tops cut off flat under full scale, as in a recording that was clipped and then turned down, in all channels in which it can be told. `—` where one channel cannot be told and no other has any, and for a file that is **Clipped** in each of them |
| Grid bits | the spacing between sample values, as bits, in the average of the channels as well: an untouched 16-bit file has 16 with one channel and 17 with two that differ, and fewer when gain was raised after quantisation; [Metrics](metrics.md#inspect-this-audio) has the details |
| Band limit | where the content stops, in the average of the channels, and the rate the file was likely upsampled from; `none` when it reaches the top |
| Noise | what is left in the pauses, in dBFS, in the average of the channels, or in the loudest channel when hardly anything is left in the average; `—` where there is no pause to measure it in |
| SNR | how far the voice is over that, in dB; `< 5` and `> 20` where the figure is only a rough one, and `—` where no clear voice was made out |
| Lines, Comb | how many narrowband lines stand 20 dB over their surroundings, and the fundamental of the comb whose lines stand highest; in the average of the channels, or in the loudest channel when hardly anything is left in the average |
| Voice | the share of the file called speech, and the same share on its scrambled copy; of the same channel as **Lines** |
| Join | how the step into this file compares with what the sound on either side would give, in the average of the channels; `repeat` when it opens with samples the one before ended on |
| Findings | how many things were found in it, with the notes |

Only the columns of the checks that ran are there; **Loudness** and **Spectrum
diff** come with [Unlike the other files](../checks.md#unlike-the-other-files).
A line over the table then has the median of the files and how many are far from
it, or the reason why they were not compared. The figures that are far from it
have a colour of their own, and a click on one says by how much. When one of the files has
more than one channel, a line over the table says which columns are of the
average. Tick **Each channel on a line of its own** beside it, and every channel
of those files has a line under the one of its file, with its own peak,
clipped samples and flat tops. With **Every channel in full (slower)** ticked in
**Level and quality**, the line also has the samples at full scale, the bits and
the band limit. The other columns are blank there. The order, the box over the
table and the sound stay those of the files.

The box over the table narrows it to one result, one check or one kind
of finding, with the number of files beside each. A file that was not checked
has the reason in place of its figures. A click on a line shows and plays that
file, as in the list.

## Folder spectra

![Folder spectra](../images/survey_spectra.png){ .shot }

**Folder spectra** averages each folder's recordings into one spectrum and lays
them over each other: two classes of recording, two places, a machine on and
off. Each file's spectrum is a Welch average of 4096-sample Hann windows
overlapping by half, in power per hertz, so folders at different rates sit
at the same height for the same sound. It is of the average of the channels, or of
the loudest one when hardly anything is left in the average. Files shorter than
4096 samples are left out. It needs **Level and quality**.

- **average**: **mean power** lets the loud files weigh most, as they would
  in a model trained on the folder; **median of the takes** is the typical
  one, which one loud file cannot move.
- **subtract** takes one folder's spectrum from all the others, so the chart
  shows what each holds over it. Folders at another rate than the one taken
  away are left out, and the line under the chart says how many.
- **Log frequency axis** spreads the low octaves, as on the analysis image.

Point at the chart and the line under it reads every folder at that
frequency. Drag across it to zoom in, and double-click to see it all again. A
click on a folder's name in the legend hides it, and the axes fit what is
left.

## Timeline

![The timeline](../images/survey_timeline.png){ .shot }

**Timeline** puts every file at the time it began, a dot each, a colour for
each folder, with one value for each on the vertical axis. A recorder that
stopped, a setting that changed every few hundred files or a scene that changed
in the afternoon shows here and nowhere in the table.

- **value**: the RMS or peak level; the level in a band, in dBFS, from the
  file's spectrum, between the two frequencies **band from** and **band to**
  give (0 for the top); the number of narrowband lines; the comb's
  fundamental; the voice share over its copy's, in points; or the join, which
  here is held against the steps from sample to sample at the end of the file
  before, so its figures are not those of the table. Only those that the checks
  of this run measured are offered.
- **time from**: **the file name** reads the date and time in it;
  **when the file was written** takes the time the file was last changed,
  which is when the recording ended, less its length.
- **name pattern** is there when the time is from the file name, for names the
  default does not read. It is a regular expression whose groups are year,
  month, day, hour, minute and second, in that order, and milliseconds if there
  are any. Empty, it reads
  `20261120_093015`, `2026-11-20T09:30:15` and the like, with `.250` or
  `_250` after for milliseconds. Exactly three digits count as milliseconds,
  so a counter after the time (`_093015_0007`) is not read as a fraction of a
  second.

Press **Draw** after a change to **band from**, **band to** or **name pattern**.

A shaded stretch is a gap: within one folder, at least a whole file and at
least two seconds missing between the end of one and the start of the next. The
two seconds absorb names that give whole seconds only. A ringed dot is a file
with something found in it. The line under the chart counts the files, the gaps
and the longest of them, and the files whose time could not be read. A click on
a dot shows that file on the right and plays it; dragging and the legend work as
on the folder spectra.

## Saving the results

**Save the results…** (++ctrl+s++) asks what to write and into which folder. The
names are fixed, and a file that is there already is never written over: the
next ones get `_2`, `_3` and so on, all with the same number.

The next run takes the place of the results before it. When those took more than
a minute and have not been saved, **Start checking** asks first, and so does
closing the window. Closing it asks as well while the files are being saved: quit
then, and none of those is kept.

What is saved is what was found when the files were checked. If some of them
have changed since, or are not there any more, a line says how many and names
the first three. The SHA256 list has only files that are as they were then: one
that has changed, or that could not be read then or now, is left out, and a line
says so as well.

| Tick | Files | What is in them |
|---|---|---|
| **Figures of every file, and of each folder (CSV)** | `survey.csv`, `survey_folders.csv` | a line per file with every figure and its result, and in `not_run` the checks that have no answer for it, with the reason; a line per folder with how many files there are of each result. The files that were not checked are in both, and a folder that would not open has a line of its own |
| **Everything that was found (CSV)** | `survey_findings.csv` | a line per finding: the file, the result, the check, the channel, from when to when, the value and the limit, the other file if there is one, and the sentence. The files that were not checked are at the end, with the reason |
| **SHA256 list, to see later whether a file has changed** | `survey.sha256` | one sum per file, for [Changed since the list](../checks.md#changed-since-the-list) later, or for `sha256sum -c` |

The figures in `survey.csv` are of the average of the channels, and so is
`clipped`, unlike the column in the table. The loudness, the noise, the SNR, the
lines, the comb and the voice are those of the loudest channel when hardly anything
is left in the average.

Of a file with more than one channel, the figures of each are in the columns whose
names end in `_by_channel`, from the first channel on with a space between them.
`nan` is a channel without one, as when its band reaches the top, and `-inf` is
the peak and the level of a channel that is zero throughout. What begins with a
minus has one more space in front, or a spreadsheet would work it out as a
formula. **Level and quality** always gives the peak, the level, the clipped
samples and the flat tops of each channel, and with **Every channel in full
(slower)** ticked the samples at full scale, the bits and the band limit too. Of a
file with one channel these columns are blank, and `channels` says 1.

`flat_tops` counts those of the channels in which it can be told. When one cannot
be told and no other has any, it is `nan` and not 0. `first_flat_top` is the second
at which the first of them begins. In a file with two channels `same_channels` is
`True` when both are one recording. Then `same_gain_db` has by how much the second
is louder, `same_delay` by how many samples it is later, and `same_inverted`
whether it is upside down. A blank `same_channels` was not looked at or could not
be told, which is not `False`.

`lufs` is the loudness of the file, and `-inf` one that is too quiet to measure.
With **Unlike the other files** ticked, `unlike` names the figures that are far
from the median of the files: `loudness`, `floor` for the noise, `snr` and
`spectrum`. `loudness_off`, `floor_off` and `snr_off` have by how many dB each of
them is over the median, with a minus under it, and `spectrum_off` how far the
shape of the spectrum is from it. `spectrum_off_hz` is where that differs most, and
`spectrum_off_db` by how much. Where `lufs` is `-inf`, `loudness_off` counts from
-70 LUFS, and the file is further off than that. A file that is not compared by one
of them has `nan` there and the reason in `not_run`, and what was not measured at
all is blank.

`noise_dbfs` and `snr_db` are the columns **Noise** and **SNR** of the table, the
SNR as a number also where the table has `< 5` or `> 20`. `noise_low_dbfs`,
`noise_mid_dbfs` and `noise_high_dbfs` are what of the noise is under 300 Hz, from
there to 4,000 Hz, and over that, which is `nan` at a sample rate of 8 kHz or less.
Where there is no SNR, `noise_reason` says why: `too short`, `no pauses`,
`digital silence` in the pauses, or `no clear speech`.

`changes` counts the changes part of the way through, and is blank for a file that
was too short. `change_at` is when, `noise_before` and `noise_after` are the level of
the background on either side, and `voice_before` and `voice_after` that of the
voice. With more than one change each of them has as many figures, with a space
between them, and `nan` is one that could not be measured.

Times are in seconds from the start of the file, and channels count from 1. The
sentences are in the language of the window; the names of the checks and the
findings are the same in both. The CSV files open in a spreadsheet as they are.

Saved in the folder of the recordings or in one above it, the SHA256 list has
their names from its own folder on. Anywhere else they start from the folder that
was checked, and the page says so once it is saved. For `sha256sum -c`, save it
in the folder of the recordings and run it there.
