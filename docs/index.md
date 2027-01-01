---
description: >-
  KudioStudio goes through a folder of recordings and says which ones have a
  problem and at what second, lets you hear it with a click, and opens the
  file for editing.
hide:
  - navigation
---

# KudioStudio

![KudioStudio](assets/banner.webp)

KudioStudio goes through a folder of recordings and says which ones have a
problem and at what second. Click a line to hear it.

It is for folders too large to listen to from end to end, such as a day of
recordings or the clips a model is to be trained on. The files are only read.
Whatever could not be checked is listed with the reason, so that nothing is
taken for good because nobody mentioned it.

![The results: what was found on the left, the second it was found at on the right](images/main.png){ .shot }

## Install

```bash
pip install kudiostudio
kudiostudio
```

It needs Python 3.10 or newer. [Getting started](getting-started.md) lists the
extras and what Linux needs, and walks through checking a folder and then
working on one file.

## Checking a folder

1. Drop the folder on the window. The folders inside it are read too.
2. Press **Start checking**. Four of the checks are ticked. The others are
   in the same list, and a click on one shows its settings.
3. Click a line of the list, and press ++arrow-down++ for the next. Each one
   plays from a second before the place to 15 seconds after it, or until you
   press ++space++. A change part of the way through plays from three seconds
   before.

| Check | What it finds | Ticked at first |
|---|---|---|
| [Level and quality](checks.md#level-and-quality) | clipping, a level that is far too low, a high band that is missing, too few bits, mostly silence | yes |
| [Background noise](checks.md#background-noise) | recordings in which the voice is not far over the noise, and by how much it is |  |
| [Dropouts and silent channels](checks.md#dropouts-and-silent-channels) | gaps of zeros, a value that got stuck, a channel with nothing in it, sound that stops before the end | yes |
| [Changes part of the way through](checks.md#changes-part-of-the-way-through) | the moment from which the background is louder or quieter and stays that way, as when the gain was turned |  |
| [Recording format](checks.md#recording-format) | files whose channels, sample rate, sample format or length differ from what you fill in |  |
| [Steady tones and hum](checks.md#steady-tones-and-hum) | mains hum, a whine or a whistle, with its frequency | yes |
| [Possible speech](checks.md#possible-speech) | where somebody may be talking, for you to listen to |  |
| [Do neighbouring files join](checks.md#do-neighbouring-files-join) | a long recording cut into files that do not carry on from one another |  |
| [Repeated passages](checks.md#repeated-passages) | copies of whole files, and passages that are there twice | yes |
| [Unlike the other files](checks.md#unlike-the-other-files) | files that are much louder, quieter or noisier than the rest of the folder, or have another spectrum |  |
| [Changed since the list](checks.md#changed-since-the-list) | files that are not what they were when a SHA256 list was made |  |

**Possible speech** only points at places to listen to. I set the limits on
clean and noisy recordings of speech (824 of each, from the VoiceBank-DEMAND
test set) and on faults I made by program, not on faults of real recorders.
[The checks](checks.md) has what each check misses and what it reports
when nothing is wrong.

The results can be saved as CSV files: one with a line per finding, one with
the figures of every recording and one with those of each folder. A SHA256 list
can be saved too, to see later whether a file has changed. [Checking
recordings](panels/survey.md) goes through all of the page.

## Once something is found

**Edit this file** opens the recording at that place on the **Edit one file**
page. The panels there run documented functions of
[kudio](https://pypi.org/project/kudio/), my Python toolkit for speech audio,
and each one shows the call its controls make. An edit records the exact call,
with the seed a random effect drew and the full path of any file it reads, so
what you settle on carries over to code.

![One file: the waveform, the spectrogram and the tools](images/edit.png){ .shot }

| Panel | What it is for | kudio behind it |
|---|---|---|
| [Inspect](panels/inspect.md) | the analysis view's settings, the selection, and the Levels readout | `STFT`, `melspectrogram`, `mfcc`, `audio_report`, `loudness_over_time`, `true_peak` |
| [Metrics](panels/metrics.md) | what is wrong with a recording when there is no reference, and scores when there is | `audio_report`, `tonal_lines`, `srmr`, `wada_snr`, `dnsmos`, `find_delay`, `eval_metrics`, `pesq`, `snr`, `si_sdr`, `segmental_snr`, `llr`, `itakura_saito`, `cepstral_distance`, `wss`, `fw_segmental_snr`, `lsd`, `composite`, `ncm`, `csii` |
| [Pitch](panels/pitch.md) | the f0 contour over the spectrogram, and the voiced spans as markers | `f0` |
| [Effects](panels/effects.md) | one effect at a time on the selection or the whole clip, heard before it is applied | `kudio.effects`, `rir`, `apply_rir`, `rt60` |
| [Enhance](panels/enhance.md) | seven statistical denoisers over four noise estimators, `trad_enhance`, a wavelet filter, and learned models | `spectral_enhance`, `trad_enhance`, `wavelet_low_pass_filter`, kudioenhance |
| [Compare](panels/compare.md) | the seven statistical denoisers, the four noise estimators or the whole grid on the same clip, ranked, with a learned model as one more row if you give it one; each row is a click from your ears | `compare_enhancers` |
| [Record](panels/record.md) | a fixed-length take, or one that runs until you stop it, drawn as it arrives | `record`, `StreamRecorder`, `SpectrogramStream`, `StreamEnhancer` |
| [Synthesize](panels/synthesize.md) | a noisy dataset from a clean folder and a noise folder, rooms and phone lines included | `Synthesizer` |
| [Manifest](panels/manifest.md) | that dataset read back: missing files, and the noise × SNR coverage | `load_manifest` |
| [Batch](panels/batch.md) | a whole folder converted, normalised, denoised or given a reverberant copy, with a report of the files that missed | `convert_folder`, `enhance_folder`, `rir`, `apply_rir` |

## Where to go next

<div class="grid cards" markdown>

-   __[Getting started](getting-started.md)__

    ---

    Installing, the extras, the command line, and a first session: a folder
    checked, then one file.

-   __[Checking recordings](panels/survey.md)__

    ---

    Choosing the checks, going through what was found, the table and the
    charts, and saving the results.

-   __[The checks](checks.md)__

    ---

    What each one finds, what gets past it, and what its limits were set on.

-   __[The window](window.md)__

    ---

    What each part of the window is, how to select, zoom and play, and every
    shortcut.

-   __[Editing and markers](editing.md)__

    ---

    Cut and paste with a crossfade at every join, A/B against the original,
    markers that outlive the session, and your edits written out as a script.

-   __[Panels](panels/inspect.md)__

    ---

    One page per tool on the rail, with every control and what it calls.

-   __[Writing a panel](plugins.md)__

    ---

    A tool of your own on the rail, from a package of its own.

-   __[Troubleshooting](troubleshooting.md)__

    ---

    What it means when the window, the sound or a panel does not do what
    you expected, and what to do about it.

</div>

## Related projects

[kudio](https://pypi.org/project/kudio/)
:   The toolkit underneath: files, features, effects, rooms and channels,
    dataset synthesis, denoising, metrics and recording. Its own guide is at
    [recklight.github.io/Kudio](https://recklight.github.io/Kudio/).

[kudioenhance](https://pypi.org/project/kudioenhance/)
:   Trains the learned denoisers that the Enhance and Compare panels load.
