---
description: >-
  The checks of KudioStudio, one by one: what each of them finds in a
  recording, what it lets through, what it reports that is nothing wrong, and
  what its limits were set on.
---

# The checks

This page says what each check looks for, what gets past it, and what it can
report when nothing is wrong. Choosing a folder and working through the
results is on [Checking recordings](panels/survey.md).

The files are only read. A check says what it measured and at what second;
whether that spoils the recording is for you to hear.

## What a result means

| Result | When |
|---|---|
| **Not usable** | the file will not open, breaks off, has no sound in it, is not in the format you filled in, or differs from its sum in a SHA256 list |
| **Worth a look** | something was found; click the line and listen to it |
| **Cannot tell** | a check ran and could not decide, because the file is too short or too quiet, for one. It has not passed |
| **Passed** | every check that ran had an answer, and nothing was found. Where only one of the things that a check looks for could not be told, there is a note, and the file passes all the same. The figures are in the table, and the notes are under the last line of the list, which opens |
| **Not checked** | nothing looked at this file. The line says why |

A file goes by the worst of what was found in it. A **note** is less than any of
these: it is listed with the file and does not keep it from passing, since a
machine is meant to hum and an MP3 is meant to have no high band.

I decided what counts as what by asking whether anyone would still have to
listen. If your project sees it otherwise, click the check, and on the right
choose for each finding whether it makes a file not usable or worth a look, or
is only a note. One that cannot tell stays that. The results follow at once,
with nothing to run again.

### Not checked

A file that nobody mentions passes for a good one, so what was left out has a
list of its own at the end, and each line says why:

- *Stopped before this file's turn.* You pressed **Stop**.
- *None of the chosen checks applies to this file.* With only **Do neighbouring
  files join** ticked, the first file of a folder has none before it.
- *.m4a files are not looked at.* In a folder only WAV, FLAC, OGG, MP3 and AIFF
  are read, and this one is something else.
- *Not found*, *This folder would not open* or *No recordings were found here.*
  What was chosen is not where it was, or cannot be read.

A pass says only that the checks you ticked found nothing. What the others would
have found has not been looked for, and the page does not mention it.

## The file itself

This is always looked at, whichever checks are ticked.

| Finding | Result |
|---|---|
| **Will not open**, **Nothing in it**, **Damaged part-way**, **Damaged samples** | Not usable |
| **Silent throughout**: every sample is zero. **Stuck throughout**: one value from end to end | Not usable |
| **Shorter than it says**, **Longer than it says**, **Does not say how long it is** | Worth a look. A recorder that lost power leaves files like these, and another program may read them differently |
| **Not what its name says**: a `.wav` that holds an MP3 | Worth a look |
| **Only ffmpeg could read it** | Worth a look |
| **Not read this time**: open in another program, on a drive that came loose | Cannot tell. Nothing is said against the file |
| **Too large to read**, **Sample rate out of range**, which is under 1,000 Hz or over 2,000,000 Hz | Cannot tell |

An OGG that was cut short opens and reads to its new end like any other. Only
its length gives it away: tick **Recording format** and fill in the shortest
length.

## Level and quality

Ticked at first. Each channel is looked at for what can go wrong in one
channel, and the loudest one for the rest; **Every channel in full (slower)**
does all of it for each.

| Finding | Limit | Result |
|---|---|---|
| **Clipped** | 3 samples in a row at full scale, or 2 or 1 if you set it so | Worth a look |
| **Clipped, then turned down** | two tops or more are cut off flat at the highest level of the channel, and that is under full scale. Not listed for a channel that is **Clipped** | Worth a look |
| **Over full scale** | it goes over 0 dBFS and is not flattened yet, as only a floating-point file or a compressed one such as MP3 or OGG can | Worth a look |
| **Right under full scale** | the peak is over −0.5 dBFS | Note |
| **Very quiet** | the peak is under −30 dBFS | Worth a look |
| **Quiet but for a few moments** | the peak is higher, and the loudest twentieth of the file is under −50 dBFS | Worth a look |
| **Off centre** | the average is over 1% of full scale | Worth a look |
| **The two channels cancel** | one is most of the other upside down | Worth a look |
| **One recording in both channels** | of a file with two: nothing is left of the second once the first is taken off it, lined up and at its level. Left over may be what is 40 dB under it, or the rounding to 16 bits. The line says how much louder (+) or quieter (−) the second is, how many samples later (+) or earlier (−), up to 512, and whether it is upside down | Note |
| **High band missing** | nothing above a frequency that the sample rate has room for | Worth a look |
| **High band left out by the format** | the same in an MP3, OGG or M4A, at a frequency that is usual for them | Note |
| **High band made up** | above some frequency there is only a mirror image of what is under it | Worth a look |
| **Too few bits** | the samples use fewer than 16 in a file that can hold them; one that is stored in 8 bits, μ-law or A-law is not listed | Worth a look |
| **Mostly silence** | over 60% of the time is 40 dB under the loud moments | Worth a look |
| **Loud and quiet alike** | less than 10 dB between them | Note |

Two of them cannot always be told, and then the file has a note with the reason,
which does not keep it from passing. Whether it was turned down after it clipped
does not show in a channel that peaks under −40 dBFS. In 8 bits, μ-law or A-law
round tops are flat as well, for want of levels, and so they can be in a faint
16-bit recording that was made louder after it was saved. A clipped one is mostly
found there, but when none is listed, that does not mean there are none. Two
channels are not compared when both are under −70 dBFS RMS or shorter than 4,096
samples.

A missing high band does not show in a file of fewer than 2,048 samples. That one
says **Too short to tell** and does not pass.

**What gets past it.** A recording that was clipped, turned down and then saved
as an MP3, filtered or brought to another sample rate: its tops are not flat any
more. One of which a stretch was made louder after it was clipped, and a deep
sound that was turned down a lot. Two channels that were one, where one of them
went through an effect or a compressed format by itself, or is half a sample late.

**What can be fine.** An old recording made at 8 kHz and saved at 16 kHz has no
high band, and it may be all there ever was. Music that a limiter pressed against
one level has flat tops though nothing clipped, and so has a square wave. A voice
in the very middle of a stereo mix is the same in both channels, and so is a hum
that two microphones picked up, where it is 40 dB over the rest. A steady machine
is as loud in its quiet moments as in its loud ones, so **Loud and quiet alike**
is only a note.

## Background noise

Not ticked at first. It is for recordings in which somebody talks. The pauses
between the words have the background in them, and the check says how far the
voice is over that.

| Finding | Limit | Result |
|---|---|---|
| **Noisy** | the voice is less than 12 dB over the background; you set how many | Worth a look |
| **Noisy, mostly low** | the same, and at least half of the noise is under 300 Hz, as in a car or beside a road | Worth a look |
| **Cannot tell how noisy** | there is no clear voice, and the whole recording is less than 9 dB over its background, which is 3 dB less than the limit you set | Cannot tell |
| **No pause to measure the noise in** | it is too short, has no pause, or has pauses that are all zeros, and the whole recording is less than 9 dB over its quietest tenth | Cannot tell |
| **Voice over the background not measured** | there is no figure for the voice either, but the whole recording is 9 dB or more over its background, or over its quietest tenth where that is not known. The line says why there is none: the recording is too short, has no pause, has pauses that are all zeros, or has no clear voice | Note |

The two that cannot tell are what very loud noise comes to. Where it is as loud as
the voice, the voice cannot be made out, and there is no figure to give. So look at
them as well as at the noisy ones. In the last three the loudest twentieth of the
recording does not count, or a single knock would pass for a voice. I mixed noise
into clean sentences, and this is what became of them:

| The voice over the noise | Noisy | Cannot tell | Passed, with the note or without |
|---|---|---|---|
| no noise added | 0.3% | 0.2% | 99.5% |
| 15 dB | 0.6% | 1.4% | 98% |
| 10 dB | 44% | 21% | 36% |
| 5 dB | 51% | 42% | 7% |
| 0 dB | 26% | 72% | 2% |

The figure is one to go by from 5 to 20 dB. Outside of that the table has
`< 5` and `> 20`, and the line never says less than 5.

**What gets past it.**

- Noise that comes and goes while nobody talks. The louder part of it is taken
  for a voice, and the background then reads too low: by 4 to 8 dB on average and
  up to 11, and in one stretch of 10 seconds from an office by 24.
- Noise that begins part of the way through, for the same reason. **Changes part
  of the way through** has that one.
- Now and then a noisy file of three or four seconds or less. There is so little to
  go by that the figure can be far off. Of single sentences of 2 to 4 seconds, from
  four talkers that I had not used for the limits, 57% had a figure. 94% of those were
  within 5 dB of the noise I had mixed in, and all the others read too high: one of 2.3
  seconds, with the voice 8 dB over the noise, was read as 27, and that passes.
- A noisy file among those that pass with the note that the voice was not measured.
  Of 100 clean sentences from those four talkers 35 had that note, and so had 9 of 100
  with noise 5 dB under the voice.
- People who talk in the background. They count as the voice.
- One noisy microphone among several. The average of the channels is looked at,
  or the loudest one when hardly anything is left in the average.

**What can be fine.** A room with an echo. What rings on after each word is in
the pauses, so it counts as background. And a recording of a machine or of any
other steady sound: nothing stands out in it, so every file of such a folder says
that it cannot tell. Leave the check out there.

## Dropouts and silent channels

Ticked at first. A microphone always hisses, so a value that does not change
for 20 ms usually means that no samples arrived.

| Finding | Limit | Result |
|---|---|---|
| **Gap** | zeros for 0.02 s or longer; you set the shortest | Worth a look |
| **Stuck** | the same for a value other than zero | Worth a look |
| **Short blank at the start or end** | up to 2 s | Note |
| **Long blank at the start or end** | over 2 s | Worth a look |
| **Blank pauses** | pauses of up to 10 s that are all zeros, as noise reduction leaves them | Note |
| **Too quiet to tell** | a value that stays as long, where the sound beside it is so faint that it hardly moves either | Cannot tell |
| **Dead channel** | its value never changes | Worth a look |
| **Channel far too quiet** | 40 dB under the median of the others; you set how far | Worth a look |
| **Goes quiet before the end** | 40 dB under what it held before, for the last 10 s or more | Worth a look |

**What gets past it.**

- A gap shorter than the setting. A recorder can lose as little as 10 ms; set
  **Shortest gap** to 0.01 to find those, and expect more lines that are
  nothing.
- A gap that falls into a blank pause. It is counted with the pauses.
- A short gap in an MP3 or OGG, where the format lets the sound run into it.
- A hole that was filled with a copy of the sound before it, or a file that was
  saved with dither afterwards. There is no run of equal samples left.
- Samples that were lost without leaving a hole. The two sides are simply
  closer together.

**What can be fine.** Silence that was put in on purpose is a gap like any
other. So can be the pauses of a recording whose noise reduction was light, or
whose noise gate closed in only some of them: in the same 111 s of speech, a
gate set in different ways left 1 to 17 gaps, and light noise reduction 3.

## Changes part of the way through

Not ticked at first. Someone turned the gain, went on with another microphone or
switched a fan on, and from there on the recording is a different one. It shows
in the quiet moments, which stay where they are while people take turns to talk.

| Finding | Limit | Result |
|---|---|---|
| **Background gets louder**, **Background gets quieter** | the quiet moments of the two minutes after it are 5 dB or more from those of the two minutes before it | Worth a look |
| **Voice at another level** | the same, where the background has no figure or is as it was, and the voice is not | Worth a look |
| **Quiet moments at another level** | the same, where neither shows it: each has no figure, or differs by less than 1 dB | Worth a look |
| **Too short to look for a change** | there are less than 40 s with any sound in them | Note |

The line says from when on and by how much, and plays from three seconds before
it, so that both sides can be heard. A file that is too short passes by the other
checks. With this one alone ticked it is **Not checked**.

**What gets past it.**

- About half of the small changes of the gain in a meeting. I turned two recorded
  meetings up or down part of the way through: of 240 changes of 6 dB it found 118,
  and of 120 of 12 dB it found 114. Noise that came on is found more often, 101 of
  120 times when it made the background 6 dB louder.
- One that is taken back, or followed by another, within two minutes or so, and
  one that comes slowly.
- One too near the start or the end: what is left there has to last 9 seconds or more
  where it is the quieter side, and 17 where it is the louder.
- One microphone of several that changes by itself, when the average of the
  channels hardly moves.

**What can be fine.** A window that was opened is a change too. In a recording
whose pauses are all zeros there is only the voice to go by, and then a second
talker who is quieter than the first is listed. In two other meetings, which I had
not used for the limits, 4 were listed in 6.1 hours over all their microphones, with
nothing put in.

## Recording format

Not ticked at first, because it has nothing to go by until you fill in at
least one of them: the number of channels, the sample rate, the sample format,
the shortest and the longest length. Whatever differs is **Not usable**.

The length is that of the sound that could be read, not of what the header
says, and is held against yours to a hundredth of a second. An OGG that was cut
short shows here and nowhere else.

## Steady tones and hum

Ticked at first. Mains hum, a whine or a whistle: a line in the spectrum that
stands 20 dB over what is around it and goes on for 3 seconds, or all through a
file that is shorter. It is only a note, since a machine or an instrument is
meant to have them. Below 20 Hz, and in files under a second, nothing is said.

**What gets past it.** A hum that is far under the voice. With one mixed in
10 dB under the speech, the check named it in 61 of 69 short files at 50 Hz and
in 43 at 60 Hz; at 20 dB under, in 4 of 69 at 50 Hz. A motor that swells and
fades by more than half can be missed in a file of a few seconds.

**What can be fine.** Of 824 clean recordings of speech, 4 had a note, for
something at 22 to 50 Hz. With background noise, 35 of 824 had one.

The columns **Lines** and **Comb** of the table have every line that stands
out, whether it lasts or not. The pitch of a voice is in there too.

## Possible speech

Not ticked at first: it runs the detector twice on every file, and it is
slower. It is there to pick out recordings to listen to. A voice is there once
you have heard one, and not before.

A detector calls some share of any recording speech. So each stretch of up to a
minute is also scrambled, every bin of its spectrum with a random phase, which
keeps the spectrum and loses how the sound rises and falls. Where the share of
the recording is more than 10 points over that of its copy, the file is listed.
The play button has the second it starts at, and the picture shades the stretch.
When all of the file sounds like that, there is no second, and it plays from the
beginning.

**What can be fine.** Whatever comes and goes: knocks, steps, a machine that
cycles on and off.

**What gets past it.** Whispers, a voice under a louder background, a held note,
a voice that fills a whole stretch without a pause, which in a file of up to a
minute is all of it, and a few words that fall across two of the stretches.

**Judged by** offers Silero VAD beside kudio's own rules when the silero-vad
package is installed:

```bash
pip install silero-vad
```

It is MIT-licensed and has its model in the package, so nothing more is fetched
when it runs. It brings PyTorch with it, a large download, which is why
KudioStudio neither needs nor installs it.

`kudio.speech_ratio` goes by rule: it counts the frames of 100–4000 Hz that
stand a set number of decibels over the clip's own floor and are not as flat as
noise. Silero VAD is a neural network trained on speech. For that the recording
is brought to 16 kHz, limited to the same band and scaled to an RMS of 0.05, so
that a distant voice reaches it as loud as a near one. What either gives is a
share to hold against that of the copy.

## Do neighbouring files join

Not ticked at first: it is for one recording that was cut into files, as a
recorder does that begins a new file every hour. Recordings made one at a time
do not join anyway. Leave it off for a folder of those: files with running
numbers or times in their names are marked as not carrying on, and the others
become *Cannot tell*.

Two files are compared when they follow each other in one folder and their
names differ only by the last number, or by the time in them. The step from the
end of the first to the start of the second is held against the sound on either
side. Over twice what that would give, the line says **Does not carry on**.
**Begins with a repeat** means that the second file opens with samples the first
one ended on. Each file is compared with the one before it, so this begins with
the second: the first has none before it.

A file with no such name before or after it is *Cannot tell* and not *Passed*,
and its line says that there was nothing to compare it with. With no other check
ticked nothing else was looked at in such a file, and it is under *Not
checked*. A single file on its own has nothing to be compared with either: the
check does not run, and the top of the results says so, not the file.

What is found at a seam is on the line of the later file. When that one could not
be read its own line says so, and the file before it is not marked for it.

**What gets past it.** Most of it, so a pass is no proof that nothing is
missing. With 9 ms gone at 16 kHz it showed in fewer than three of ten seams in
speech, and in none in white noise. A whole file that is missing in between
shows no better, and a number left out of the names is not mentioned.

**What can be fine.** Little: of 6,000 cuts through speech with nothing lost,
none was listed.

## Repeated passages

Ticked at first. It works on a single file too, and finds what is there twice,
sample for sample: a file that is a copy of another, whatever it is called and
also when one is a WAV and the other a FLAC; a passage that is in two files; a
passage that comes back in the same one. **Hear the other file** plays the
other place.

A copy of a whole file is found however short it is. A passage has to be as
long as **Shortest passage**, which is 0.5 s at first.

**What gets past it.** A copy that was made louder or quieter, resampled, or
saved as MP3. A passage that repeats in only some of the channels. Passages in
a recording so quiet that most of its samples are zero. An MP3, OGG or M4A of
more than 100,000,000 samples, 35 minutes at 48 kHz, is compared only as a
whole, and has a note that says so. A WAV or FLAC of any length is looked
through if its header has the right length, which one that lost power may not.

**What can be fine.** A signal that a program made can repeat to the sample. No
microphone does that: of 824 clean and 824 noisy recordings of speech, none was
listed.

## Unlike the other files

Not ticked at first: it is for a folder whose files should sound alike, as the
sentences of one talker or a day at one machine do. The loudness, the noise, the
SNR and the shape of the spectrum of every file are held against the median of all
the files of the run, whichever folder they are in. The figures are those of two
other checks, so tick them as well: **Level and quality** has the loudness and the
spectrum, and **Background noise** has the noise and the SNR. Without one of the
two its figures are not compared. With several channels they are of the average, or
of the loudest channel when hardly anything is left in the average.

| Finding | Limit | Result |
|---|---|---|
| **Louder than the others**, **Quieter than the others** | 6 dB from the median | Note |
| **Much quieter than the others** | the same, for a file under -70 LUFS; by how much it is quieter cannot be measured | Note |
| **Noisier than the others**, **Less noise than the others** | 8 dB from the median. When the whole file is louder or quieter by about as much, only that is listed | Note |
| **A lower SNR than the others**, **A higher SNR than the others** | 8 dB from the median | Note |
| **Another spectrum than the others** | 7 dB on average (RMS) over the third octaves from 100 Hz to 16 kHz, once both are at one level | Note |

In a folder that varies a lot the limits are wider: the loudness and the SNR have
to be more than 3 standard deviations from the median, the noise more than 3.5, and
the spectrum more than 4 standard deviations over what is usual in the folder. The
standard deviation is worked out from the median absolute deviation, so a few odd
files do not widen it.

These are only notes, so the files are among those that passed. **Table** shows
the figures that are far from the median in a colour of their own, and the box
over it narrows it to **Unlike the other files**. If such a file should be
looked at in your project, choose so on the right, as for any other finding.

It takes at least 10 files whose sound can be read, and at least 8 that have the
figure. With fewer the top of the results says that nothing was compared and why.
Files without any sound do not count: [the file itself](#the-file-itself) says that.
A file that is too short for one of the figures, has no pause or no clear voice to
measure the noise and the SNR by, or has a lower sample rate than most, has a note
that says so.

**What gets past it.** A room: one sentence with a reverberation time of 0.6 s
among dry ones was listed 3% of the time. A small step: a file that was made 6 dB
louder was listed 54% of the time, and one that was made 10 dB louder or quieter
98%. Noise 15 dB under the voice, in one file among 40 clean ones, was listed 75% of
the time, and noise 10 dB under it 98%. And a folder in which 30% of the files or more are wrong, since the median
moves with them.

**What can be fine.** A file that was meant to be different. Two kinds of
recording in one run are held against each other as well, so check each kind on
its own. A file with one channel upside down and not as loud as the other is listed
as quieter than it sounds, since most of it is gone from the average. Of 1,040 clean sentences, taken as 26 folders of one talker each, 8 were
listed with all four figures compared. Five of them are of one talker, and by the
figures have more noise than the other sentences of that talker.

## Changed since the list

Not ticked at first, since it needs a list: the **SHA256 list** that was saved
here after an earlier run, or one from `sha256sum`. It tells whether a file is
still the one that the list was made of, byte for byte. What changed in it, it
does not say.

| Finding | Result |
|---|---|
| **Changed** | Not usable |
| **Not in the list**, **In the list and not here** | Worth a look |
| **May have changed**, **Several of that name**, **Lines not understood** | Cannot tell |
| **Under another name in the list**, **In the list and not chosen** | Note |

A list says that nothing changed since it was made. If a file was already
spoiled then, the list has the sum of the spoiled one.

## What the limits were set on

There is no standard to look most of these up in, so they are mine, and you
should know what I had to go by:

- **Speech**: the test set of VoiceBank-DEMAND, 824 short English sentences
  read by two people, clean and with background noise, and longer recordings
  put together from sentences of the same corpus. The limits of **Steady tones
  and hum** were both chosen and counted on it, so expect them to do a little
  worse on yours. Those of **Unlike the other files** are from 26 talkers of its
  training set, 40 sentences each, and were counted on the same ones. So was the
  limit of **Background noise**, on 2,600 clean sentences of those talkers and the
  same ones with the noises of the corpus.
- **Meetings**: two in English, with microphones on the table and on the heads of
  four people, for **Changes part of the way through**. What it lists with nothing
  put in was counted on two others.
- **Noise, hum, motors, clipping, gaps, lost samples and damaged files** were
  made by program, and mixed into that speech or saved on their own.
- **Not tried**: a recorder that really lost samples, a recording that really was
  clipped first and turned down later, a gain that really was turned while
  recording, a recorder that writes one microphone to both channels, a real motor, a language other than English, music.

Start with a folder whose recordings you know. If a limit that you can set is
wrong for them, set it, and **Save the set…** keeps it for the next folder.
