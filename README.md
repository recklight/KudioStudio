# KudioStudio

![KudioStudio](https://raw.githubusercontent.com/recklight/KudioStudio/master/docs/assets/banner.webp)

**English** | [繁體中文](https://github.com/recklight/KudioStudio/blob/master/README.zh-TW.md)

[![PyPI](https://img.shields.io/pypi/v/kudiostudio.svg)](https://pypi.org/project/kudiostudio/)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![GUI](https://img.shields.io/badge/GUI-pywebview-1fc6f0.svg)](https://pywebview.flowrl.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/recklight/KudioStudio/blob/master/LICENSE.txt)
[![kudio](https://img.shields.io/pypi/v/kudio.svg?label=kudio)](https://pypi.org/project/kudio/)

KudioStudio goes through a folder of recordings and says which ones have a
problem and at what second. Click a line to hear it.

It is for folders too large to listen to from end to end, such as a day of
recordings or the clips a model is to be trained on. The files are only read.
Whatever could not be checked is listed with the reason, so that nothing is
taken for good because nobody mentioned it.

**The user guide is at [recklight.github.io/KudioStudio](https://recklight.github.io/KudioStudio/)**.

![The results: what was found on the left, the second it was found at on the right](https://raw.githubusercontent.com/recklight/KudioStudio/master/docs/images/main.png)

## Install

```bash
pip install kudiostudio
kudiostudio
```

KudioStudio needs Python 3.10 or newer and kudio 5.5.0 or newer, which pip
installs with it. The window is drawn by the web view the system already has,
through [pywebview](https://pywebview.flowrl.com/): WebView2 on Windows 10 and
11, WebKit on macOS. KudioStudio has not been tested on macOS. Linux needs GTK
or Qt for pywebview and PortAudio's library for sound; without a web view, the
same page opens in the default browser. [Getting
started](https://recklight.github.io/KudioStudio/getting-started/) has the
details.

The heavy parts are extras:

| Extra | Adds |
|---|---|
| `pip install "kudio[pesq]"` | PESQ, and CSIG, CBAK and COVL, which are built on it. It builds from source and needs a C compiler, so it is in neither `[eval]` nor `[all]` |
| `pip install "kudiostudio[dnsmos]"` | DNSMOS opinion scores (the weights are not bundled) |
| `pip install "kudiostudio[enhance]"` | learned denoising on PyTorch, through [kudioenhance](https://pypi.org/project/kudioenhance/) |
| `pip install "kudiostudio[all]"` | all of the above except PESQ |

```bash
kudiostudio clip.wav           # open a file on start-up
kudiostudio manifest.json      # a corpus manifest opens in the Manifest panel
kudiostudio --browser          # the same page in the default browser
kudiostudio --lang zh_TW       # the interface in Traditional Chinese
```

## Checking a folder

1. Drop the folder on the window. The folders inside it are read too.
2. Press **Start checking**. Four of the checks are ticked. The others are
   in the same list, and a click on one shows its settings.
3. Click a line of the list, and press the down arrow for the next. Each one
   plays from a second before the place to 15 seconds after it, or until you
   press Space. A change part of the way through plays from three seconds before.

| Check | What it finds | Ticked at first |
|---|---|---|
| [Level and quality](https://recklight.github.io/KudioStudio/checks/#level-and-quality) | clipping, a level that is far too low, a high band that is missing, too few bits, mostly silence | yes |
| [Background noise](https://recklight.github.io/KudioStudio/checks/#background-noise) | recordings in which the voice is not far over the noise, and by how much it is |  |
| [Dropouts and silent channels](https://recklight.github.io/KudioStudio/checks/#dropouts-and-silent-channels) | gaps of zeros, a value that got stuck, a channel with nothing in it, sound that stops before the end | yes |
| [Changes part of the way through](https://recklight.github.io/KudioStudio/checks/#changes-part-of-the-way-through) | the moment from which the background is louder or quieter and stays that way, as when the gain was turned |  |
| [Recording format](https://recklight.github.io/KudioStudio/checks/#recording-format) | files whose channels, sample rate, sample format or length differ from what you fill in |  |
| [Steady tones and hum](https://recklight.github.io/KudioStudio/checks/#steady-tones-and-hum) | mains hum, a whine or a whistle, with its frequency | yes |
| [Possible speech](https://recklight.github.io/KudioStudio/checks/#possible-speech) | where somebody may be talking, for you to listen to |  |
| [Do neighbouring files join](https://recklight.github.io/KudioStudio/checks/#do-neighbouring-files-join) | a long recording cut into files that do not carry on from one another |  |
| [Repeated passages](https://recklight.github.io/KudioStudio/checks/#repeated-passages) | copies of whole files, and passages that are there twice | yes |
| [Unlike the other files](https://recklight.github.io/KudioStudio/checks/#unlike-the-other-files) | files that are much louder, quieter or noisier than the rest of the folder, or have another spectrum |  |
| [Changed since the list](https://recklight.github.io/KudioStudio/checks/#changed-since-the-list) | files that are not what they were when a SHA256 list was made |  |

**Possible speech** only points at places to listen to. I set the limits on
clean and noisy recordings of speech (824 of each, from the VoiceBank-DEMAND
test set) and on faults I made by program, not on faults of real recorders.
[The checks](https://recklight.github.io/KudioStudio/checks/) has what
each check misses and what it reports when nothing is wrong.

The results can be saved as CSV files: one with a line per finding, one with the
figures of every recording and one with those of each folder. A SHA256 list can
be saved too, to see later whether a file has changed.

## Once something is found

**Edit this file** opens the recording at that place on the **Edit one file**
page, which has the waveform, the spectrogram and these tools:

![One file: the waveform, the spectrogram and the tools](https://raw.githubusercontent.com/recklight/KudioStudio/master/docs/images/edit.png)

| Panel | What it is for |
|---|---|
| [Inspect](https://recklight.github.io/KudioStudio/panels/inspect/) | the analysis view (STFT, mel, MFCC), the selection, and the Levels readout with true peak and a loudness curve |
| [Metrics](https://recklight.github.io/KudioStudio/panels/metrics/) | what is wrong with a recording without a reference, and scores with one |
| [Pitch](https://recklight.github.io/KudioStudio/panels/pitch/) | the f0 contour over the spectrogram, and the voiced spans as markers |
| [Effects](https://recklight.github.io/KudioStudio/panels/effects/) | one kudio effect at a time on the selection or the whole clip, heard before it is applied |
| [Enhance](https://recklight.github.io/KudioStudio/panels/enhance/) | statistical denoisers and learned models |
| [Compare](https://recklight.github.io/KudioStudio/panels/compare/) | every denoiser on the same clip, ranked, each row a click from your ears |
| [Record](https://recklight.github.io/KudioStudio/panels/record/) | a fixed-length take, or one that runs until you stop it, drawn as it arrives |
| [Synthesize](https://recklight.github.io/KudioStudio/panels/synthesize/) | a noisy dataset from clean and noise folders, rooms and phone lines included |
| [Manifest](https://recklight.github.io/KudioStudio/panels/manifest/) | that dataset read back: missing files and the noise × SNR coverage |
| [Batch](https://recklight.github.io/KudioStudio/panels/batch/) | a whole folder converted, normalised or denoised, with the files that missed named |
| [Claude](https://recklight.github.io/KudioStudio/panels/ask-claude/) | the clip's figures read back in words by Claude, on your own API key, with next steps |

The panels run documented [`kudio`](https://pypi.org/project/kudio/) functions,
and each one shows the call its controls make. Around them: cut, copy and paste
with a crossfade at every join, A/B against the file as it was opened, markers
that outlive the session, and the whole edit history written out as a Python
script that makes the same samples ([Editing and
markers](https://recklight.github.io/KudioStudio/editing/)). The window's size,
its fonts and text colours, the bit depth Save As writes and a few more are in
**File → Settings…**
([Settings](https://recklight.github.io/KudioStudio/window/#settings)), and a
right click on either plot offers what can be done at that point ([The
right-click
menu](https://recklight.github.io/KudioStudio/window/#the-right-click-menu)).

## Plugins

Another package can add a panel of its own; [Writing a
panel](https://recklight.github.io/KudioStudio/plugins/) has how.

## Working on it

```bash
git clone https://github.com/recklight/KudioStudio.git
cd KudioStudio
pip install -e ".[dev]"
pytest -q
```

`tools/smoke.py` runs the end-to-end checks the unit tests cannot, and
`pip install -e ".[docs]"` then `mkdocs serve` builds the guide locally.

## Related

- **[kudio](https://pypi.org/project/kudio/)**: the audio toolkit underneath.
- **[kudioenhance](https://pypi.org/project/kudioenhance/)**: trains the
  denoising models this app loads.

## Licence

MIT, see [LICENSE.txt](https://github.com/recklight/KudioStudio/blob/master/LICENSE.txt).
