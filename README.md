# حس · Hiss

A local assistant with ears and eyes. It runs on your own machine, hears you
through your microphone, sees your screen and your room, and needs no cloud,
no account and no API key.

This is the first slice: **the senses**. It hears, it reads the focused window,
it watches the camera. The wake word, the voice and acting on your PC come next,
in that order, and only once these three are solid.

![Hiss running: an Arabic transcript on the left, the focused window's controls and the camera on the right](docs/hiss.png)

## What works today

**Ears.** The microphone goes through voice activity detection (Silero VAD,
MIT) and into Whisper through faster-whisper. You speak, a guess appears while
you are still talking, and a finished sentence lands when you stop. Arabic
works out of the box: it is detected, transcribed, and displayed right to
left. Nothing leaves the machine.

**Eyes on the screen.** The focused window's UI Automation tree, read exactly:
every control with its name, its role and its rectangle. No model, no OCR, no
guessing, which is what makes it usable later for pressing the right button.
This is the Windows sense.

**Eyes on the room.** The camera, live, with boxes drawn around what the app
recognises: YOLOX-s (Apache-2.0) exported to ONNX, 80 everyday classes, on the
CPU.

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows;  source .venv/bin/activate elsewhere
pip install -r requirements.txt
python run.py
```

The first run downloads about 200 MB of models into your per-user data folder
(`%LOCALAPPDATA%\Hiss\models` on Windows, `~/.local/share/hiss/models`
elsewhere), plus the Whisper weights. After that it is offline.

Options that matter:

```bash
python run.py --model small        # better Arabic, slower (default: base)
python run.py --language ar        # stop guessing the language
python run.py --camera 1           # a second camera
python run.py --ui-lang ar         # interface in Arabic, right to left
python run.py --mic talk.m4a --camera clip.mp4   # a recording instead of devices
```

`--mic` and `--camera` take a device or a file. The file path exists so Hiss
can be developed and tested on a machine with no microphone and no camera;
everything downstream is the same code.

## The models, and their licences

A public repo that ships a copyleft weight file changes the terms of the whole
project without anyone noticing, so every model is named here and
`tests/test_models.py` refuses anything that is not permissive.

| What | Model | Licence | Source |
| --- | --- | --- | --- |
| Voice activity | Silero VAD v5 | MIT | [snakers4/silero-vad](https://github.com/snakers4/silero-vad) |
| Speech to text | Whisper (via faster-whisper) | MIT | [OpenAI Whisper](https://github.com/openai/whisper), [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) |
| Object detection | YOLOX-s | Apache-2.0 | [Megvii-BaseDetection/YOLOX](https://github.com/Megvii-BaseDetection/YOLOX) |
| Screen tree | UI Automation (Windows), via `uiautomation` | Apache-2.0 | [yinkaisheng/Python-UIAutomation-for-Windows](https://github.com/yinkaisheng/Python-UIAutomation-for-Windows) |

YOLOv8 and YOLOv5 from Ultralytics are AGPL-3.0 and are deliberately not used.

## How it is put together

```
hiss/audio/     microphone -> Silero VAD -> Whisper -> utterances
hiss/vision/    camera -> YOLOX -> boxes
hiss/screen/    focused window -> UI Automation tree (Windows), AT-SPI (Linux)
hiss/ui/        one window, three panes, each sense on its own thread
```

Three threads, one window. A slow transcription or a heavy frame never freezes
the interface, and every pane degrades honestly: if the camera is missing, that
pane says so instead of showing a still frame.

Choices worth knowing:

- **Utterance boundaries come from VAD, not from Whisper.** Whisper alone
  invents words in silence; cutting on voice activity and dropping the quiet
  tail is what keeps the transcript clean.
- **Live guesses back off.** If a partial transcription costs more than it is
  worth on your machine, Hiss waits longer between guesses rather than falling
  behind the microphone.
- **Arabic is not a translation pass.** The interface has an Arabic mode, the
  transcript is right-to-left, Arabic diacritics are stripped because people
  read without them, and the model default was chosen with Arabic in mind.

## Tests

```bash
python scripts/fetch_models.py     # once, for the model-backed tests
pytest
```

- Fast tests (no models, no devices): the utterance cutting, the detector's
  grid decoding, the window snapshot model, and the whole window painted
  offscreen.
- Model tests: VAD on silence and on speech, a real person found in a real
  frame, an Arabic sentence transcribed back.
- `tests/test_screen_windows.py` runs on Windows only, in CI: it opens Notepad,
  reads the focused window, and insists on named controls. The screen sense is
  the one part that cannot be checked on a build machine.

## Settings

Everything is in the window's Settings button now, not in flags: the model
(with its real size, licence and whether it is already downloaded), the engine,
the language, the microphone, the camera, the models folder, the wake word, and
the words it should hear (editable there, saved to `hotwords.txt`). Choices are
written to `settings.json` in your data folder and read back at launch. A flag
on the command line still beats a stored choice.

The model catalog and the Arabic engine choice are taken from
[Midad](https://github.com/Bilalmesk/midad), whose `docs/measurements.md` has
the numbers behind them.

### Arabic engines, measured here

Same 5.7 s clip, same reference, text normalised before scoring, one core:

| Engine | Character error rate | Speed on this machine |
| --- | --- | --- |
| whisper `base` | 23.8% | 5.7x real time |
| whisper `small` | 4.8% | 1.0x real time |
| Cohere nano (transcribe-cli) | 4.8% | 0.9x real time |

Cohere nano matches `small` on this clip and was far ahead of it on Midad's own
clips, but it is not faster here, so `base` stays the default for live use and
Cohere nano is the choice when Arabic quality matters more than latency. The
engine that ran is always shown.

## Arabic, measured

`scripts/measure_arabic.py` scores settings against a reference transcript
instead of claiming an improvement. On one 17 s clip, Whisper base, this
machine:

| Setting | Character error rate |
| --- | --- |
| plain | 15.6% |
| + bias list (`hiss/hotwords.txt`) | 13.9% |
| + bias list, diacritics stripped | 13.9% |
| + bias list, diacritics stripped, Western digits | 13.9% |

The bias list is a file of names and project words he can edit; it is passed to
Whisper as an `initial_prompt`, so it nudges what the model hears without
forcing it. It buys about 11% relative on this clip. The name in the same clip
came out as حسن with base and as حس with small: that is the model, not the
audio, and no bias list fixes a word the model is not hearing.

## Getting off Python

Python is right for the models and wrong for the thing you double-click. The
plan to move to a native Windows shell with the same ONNX files, an installer
and no console window is in [docs/leaving-python.md](docs/leaving-python.md).

## What is deliberately not here yet

- No wake word, no spoken replies, no acting on your PC. Each of those is easy
  to fake in a demo and hard to make trustworthy, and they come after the
  senses are solid.
- No home automation, no browser control, no cloud fallback.

MIT licensed. Built for Bilal Meskine.
