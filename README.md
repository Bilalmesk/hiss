# حس · Hiss

A local assistant with ears, eyes, hands and a voice. It runs on your own
machine, hears you through your microphone, reads the window you are working
in, watches your camera, answers out loud, and can do five small things on your
PC. No cloud, no account, no API key.

![Hiss running: an Arabic transcript on the left, the focused window's controls and the camera on the right](docs/hiss.png)

## What it does today

**Ears.** The microphone goes through voice activity detection (Silero VAD,
MIT) and into Whisper through faster-whisper. You speak, a guess appears while
you are still talking, and a finished sentence lands when you stop. Arabic
works: detected, transcribed, displayed right to left, with the vowel marks
stripped because people read without them.

**Two passes.** The live line runs on the fast model. The moment you stop, the
same sentence is re-run through the accurate one and the line quietly corrects
itself, marked "corrected". Only the last line is replaced; everything above it
stays. If the second engine is missing, slow, or returns nothing sensible, the
first pass stands.

**Eyes on the screen.** The focused window's UI Automation tree, read exactly:
every control with its name, its role and its rectangle. No model, no OCR, no
guessing.

**Eyes on the room.** The camera, with boxes from YOLOX-s (Apache-2.0), on the
CPU.

**Hands.** Five actions, and no more: focus a window, open an app, read the
screen, click a control by name, type into a field. Every action cites the
control from the tree that was read; if it cannot find it, it says so. Every
action states what should happen and the screen is checked afterwards, so a
click that changed nothing is a failure rather than an assumption.

**A voice.** Piper (MIT), local, Arabic. When it hears its name and nothing
else, it says نعم؟.

**The wake word.** حس, heard in the transcript. The name has to be a whole
word: أحس and حسن do not wake it.

## Settings, in the window

Everything is in the Settings button, in four tabs, and it persists in
`settings.json` in your data folder:

- **Ears**: the model, the engine, the language, the wake word, and the words
  it should hear (editable there, saved to `hotwords.txt`).
- **Models**: every model with its real size, its licence, whether it is on
  this machine, a download with megabytes and a percentage, and a remove.
- **Devices**: microphone, camera, and where the models live.
- **Remote**: an optional OpenAI-compatible endpoint, with the key rules below.

## The models, and their licences

A public repo that ships a copyleft weight file changes the terms of the whole
project without anyone noticing, so every model is named here and the tests
refuse anything that is not permissive.

| What | Model | Licence | Source |
| --- | --- | --- | --- |
| Voice activity | Silero VAD v5 | MIT | [snakers4/silero-vad](https://github.com/snakers4/silero-vad) |
| Speech to text | Whisper (via faster-whisper) | MIT | [OpenAI Whisper](https://github.com/openai/whisper), [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) |
| Arabic speech | Cohere Transcribe 2.0 nano | Apache-2.0 | [handy-computer/transcribe.cpp](https://github.com/handy-computer/transcribe.cpp) |
| Object detection | YOLOX-s | Apache-2.0 | [Megvii-BaseDetection/YOLOX](https://github.com/Megvii-BaseDetection/YOLOX) |
| Voice | Piper (ar_JO-kareem, en_US-amy) | MIT | [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices) |
| Screen tree | UI Automation via `uiautomation` | Apache-2.0 | [yinkaisheng/Python-UIAutomation-for-Windows](https://github.com/yinkaisheng/Python-UIAutomation-for-Windows) |

YOLOv8 and YOLOv5 from Ultralytics are AGPL-3.0 and are deliberately not used.

The model catalog, the sizes and the Arabic engine choice are taken from
[Midad](https://github.com/Bilalmesk/midad), whose `docs/measurements.md` has
the numbers behind them.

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

### Engines, on the same 5.7 s clip

| Engine | Character error rate | Speed on this machine (one core) |
| --- | --- | --- |
| whisper `base` | 23.8% | 5.7x real time |
| whisper `small` | 4.8% | 1.0x real time |
| Cohere nano (transcribe-cli) | 4.8% | 0.9x real time |

Cohere nano matches `small` here and was far ahead of it on Midad's own clips,
but it is not faster on this machine, so `base` stays the default for the live
line and Cohere is the choice when Arabic quality matters more than latency.

**Moroccan Arabic is labelled experimental**, with the 30-60% word error figure
in the language list rather than hidden. It primes the model with a short
darija sentence, which nudges vocabulary and does not make a dialect model
exist. It is unmeasured until there is a recording of him speaking it.

## Measured on his own voice

Bilal recorded 41 seconds: حس three times, then natural Darija about his studies.
The recording is his voice, so it is not in this repository and never will be;
`scripts/measure_wake.py` is what turns it into numbers on the machine that has
it.

**The wake word, at the transcript level.** Twelve utterances were cut by the
same voice detector the app uses, and each was transcribed and passed to the
wake-word matcher:

| Run | Name caught | False wakes |
| --- | --- | --- |
| whisper `base`, no bias list | 0 of 3 | 0 of 9 |
| whisper `base`, with the bias list | 2 of 3 | 0 of 9 |
| whisper `small`, with the bias list | 1 of 3 | 0 of 9 |

Two things follow, and both are uncomfortable. Without the bias list the three
sayings of his own name come back as "Peace." every time; with it, two of three
become "Hiss". So the word list is doing the work, and it is not enough: one in
three is missed, and a wake word that misses one in three is a wake word he
stops trusting. That is the measurement that justifies a trained acoustic
model, which needs his voice, not a borrowed word.

**Darija, on the same recording.** Whisper `base` and `small` both fall apart:
repetition loops (one segment produced "مداد" forty times, another "أوه" sixty),
one segment came back in Spanish, and the sentence about vocational training
arrived as "كان قرف تسكويل مهاني تخلصها العام" against "أنا كنقرا في التكوين
المهني". Cohere nano on the same segments:

- "واش شفيها كي راكم دايرين لاباس بخير الحمد لله معاكم بلال من المغرب" for
  "هيس وش اخبارك؟ خير الحمد لله، معكم بلال من المغرب"
- "ونتخرج ون وندير نقدر نكمل باش ندخل السيكل دانجينيور ولا شي حاجه بحال هاكا"
  for the sentence about finishing the extra year to reach the engineering track

That is a different league: it is the dialect as spoken, not a translation of it,
and it is the argument for making Cohere nano the Arabic default on a machine
fast enough to run it live.

Two fixes came straight out of this recording: هيس is now a wake word, because
that is how his pronunciation comes back, and a repetition guard cuts a word the
model looped on, since forty copies say no more than four.

## Acting on the PC

The three rules, in code with tests:

1. **Every action cites the control** it acts on, taken from the tree that was
   read. No coordinates, no invented elements. Two candidates for a name is the
   same as none, and the answer is "I could not find it".
2. **Every action states what it expects**, and the screen is read again
   afterwards. A plan that did not do what it said stops there.
3. **Approval ships with the first action.** Safe actions are silent (focus,
   open, read). Typing runs with the Ctrl+Z undo it can actually deliver.
   Everything else asks, with the reason: a destructive name, an unnamed
   control, or simply that a click cannot be undone. Approval is a UI event, not
   something a model can call, and it is bound to the payload, so a changed
   payload asks again.

A test runs a plan made only of safe actions and fails if a dialog ever opens,
so the "press yes without reading" reflex cannot come back when a class is
added.

## The remote model, and the key

Optional, off unless configured, and never a silent fallback: no key means
everything stays local.

- The key is stored in `secrets.json`, readable only by him (mode bits on POSIX,
  the profile's ACL plus an `icacls` rule on Windows).
- The interface only ever shows a mask, never the key.
- Every error path is redacted before it is allowed out, and a test fails if a
  key appears in a log line or an error string.
- The panel says, where the switch is, that anything sent to a remote model
  leaves this computer.

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows;  source .venv/bin/activate elsewhere
pip install -r requirements.txt
python run.py
```

The first run downloads the models it needs into your per-user data folder
(`%LOCALAPPDATA%\Hiss` on Windows, `~/.local/share/hiss` elsewhere), plus the
Whisper weights. After that it is offline.

```bash
python run.py --model small        # better Arabic, slower
python run.py --language ar        # stop guessing the language
python run.py --wake               # only answer sentences that start with حس
python run.py --ui-lang ar         # interface in Arabic, right to left
python run.py --mic talk.m4a --camera clip.mp4   # a recording instead of devices
```

`--mic` and `--camera` take a device or a file. The file path exists so Hiss can
be developed and tested on a machine with no microphone and no camera;
everything downstream is the same code.

## Tests

```bash
python scripts/fetch_models.py     # once, for the model-backed tests
pytest
```

- Fast tests, no models and no devices: utterance cutting, two-pass correction,
  the detector's grid decoding, the name table, the risk classes, the key rules,
  the window painted offscreen.
- Model tests: VAD on silence and speech, a person found in a real frame, Arabic
  transcribed back, the voice synthesizing its acknowledgement.
- Windows only, in CI: the focused window's control tree, and a Notepad round
  trip that opens it, types into it, reads the text back and closes it.

## Getting off Python

Python is right for the models and wrong for the thing you double-click. The
plan to move to a native Windows shell with the same ONNX files, an installer
and no console window is in [docs/leaving-python.md](docs/leaving-python.md),
with the parity harness as a deliverable rather than a step.

## What is deliberately not here yet

- An acoustic wake word: the current one listens to the transcript, so it cannot
  answer before the sentence ends. A trained model needs recordings of him
  saying his own name.
- Moroccan Arabic as a real dialect model, as opposed to a label and a hint.
- Anything that leaves the machine by default.

MIT licensed. Built for Bilal Meskine.
