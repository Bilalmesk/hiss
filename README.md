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
screen, click a control by name, type into a field - in English or in Arabic
(ركّز، افتح، اقرأ، اضغط، اكتب). Every action cites the
control from the tree that was read; if it cannot find it, it says so. Every
action states what should happen and the screen is checked afterwards, so a
click that changed nothing is a failure rather than an assumption.

**A voice.** Piper (MIT), local, Arabic. When it hears its name and nothing
else, it says نعم؟, and that line is made once when the voice loads and kept in
memory, so answering its name costs nothing. The model loads once for the whole
run, and a reply is played as it is made rather than after the last word is
ready.

**The wake word.** حس, heard in the sound itself. An utterance is compared with
his own recordings of the name before anything is transcribed: about seven
milliseconds, and speech that is not the name is never written down. The name
has to be a whole word, so أحس and حسن do not wake it. With no calibration on
the machine it falls back to reading the transcript, which is honest about being
the weaker test.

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

**The wake word, on the sound instead of the transcript.** `scripts/measure_acoustic_wake.py`
compares each utterance's mel-cepstrum with the other two recordings of the name
(leave one out, so nothing is scored against itself) and aligns them in time:

| Utterance | Score (lower is closer to the name) |
| --- | --- |
| حس, first | 7.96 |
| حس, second | 7.96 |
| حس, third | 10.40 |
| the nearest thing that is not the name (a 0.67 s remark) | 14.58 |
| the other eight utterances (2.6 s to 6.2 s of Darija) | 16.5 to 19.1 |

At the threshold the calibration sets, 13.54, all three are caught and none of
the nine is: 3 of 3 against the transcript's 2 of 3, with the same zero false
wakes. The number is set three quarters of the way from his name towards the
nearest other thing he said, which is deliberately generous: the name and the
command with no pause between them arrives as one utterance, and it scores 11.1
to 12.9 when spliced from his own clips. A missed name is the failure he would
feel every time he speaks.

The cost, measured on this machine: **6.7 ms** for one decision including the
features, against **712 ms** for whisper `base` on the same 0.64 s clip. The
gate runs before the model, so a sentence that is not for Hiss costs the model
nothing at all.

`scripts/calibrate_wake.py --audio <recording>` writes that threshold and the
templates into the data folder, not into this repository: the audio is his, and
so is anything that could be played back. What is here is the method and the
numbers.

**He can do it himself, without a command line.** Settings → Ears →
«عاير من تسجيل...» takes a recording, measures it in the app, and says what it
found: how many sayings of the name it caught, how many other utterances it
fired on, the threshold, and the two distances it was chosen between. The clip
describes itself - say حس three times at the start, each on its own, then talk
normally - so there is nothing to label and no second file. Measured on his own
41-second note through that button: 0.8 s, 3 of 3 caught, 0 of 9 false wakes,
threshold 13.54.

**What this is not.** Three samples of one word from one person on one
microphone in one room. It is a threshold tuned on his voice, not a model, and
it has not been shown to generalise: a different microphone, a cold, or a room
with more noise in it may move the line. When it does, the answer is to
re-record and re-run the calibration, which takes a minute, rather than to trust
the number more than it deserves.

**The voice, measured.** `scripts/measure_voice.py`, Arabic `kareem-medium`,
one core. **These are synthesis-side numbers.** This machine has no speaker, so
the time from a decision to the first sound he actually hears also includes his
sound card's buffer, and nobody has measured that. It is the one number here
that is still a guess, and it stays a guess until he runs it on his own PC:

| | first sound | everything made | how long it lasts | kept up |
| the acknowledgement نعم؟ | 55 ms | 55 ms | 0.74 s | 13.6x |
| one short sentence | 224 ms | 224 ms | 3.54 s | 15.8x |
| three sentences | 230 ms | 1077 ms | 16.9 s | 15.7x |

Replaying نعم؟ from memory: **0.00 ms**. Loading the voice: **0.9 s** including
making that line, once per run. Idle: **0 ms of CPU** over a second of wall
time, 338 MB resident.

Two of those numbers are the reason the code looks the way it does. Loading
takes 0.9 s, and it used to happen per reply, so every answer he heard began
with most of a second of silence; the voice is now loaded once, in the
background at startup. And making a sentence takes a fifth of a second while
saying it takes three and a half, so audio is streamed to the speaker chunk by
chunk: the first sound arrives at 230 ms instead of after a second.

**The limit he will notice first.** The voice reads فصحى well and الدارجة
poorly, the same split the ears have - and الدارجة is what he actually speaks.
So the thing he would most want to hear back, his own dialect, is the thing this
voice is worst at. It is here rather than in a footnote because it is the first
thing he will notice, and it is not fixed by anything in this repository: it
needs a voice trained on Moroccan Arabic, and the Piper catalogue lists three
Arabic voices, all of them Jordanian formal Arabic.

Synthesis is also not deterministic: the same line comes back a few hundred
samples apart from one run to the next. That is a second reason to keep the
acknowledgement rather than remake it, and it means the line he hears is always
the same line.

### Arabic at the size it is read

![the window in Arabic](docs/hiss-ar.png)

Arabic is not English at the same pixel size. Noto Sans Arabic measures 32 px of
line height at 15 px where Noto Sans measures 20, and at 15 px the hamza on the
first word of "سأكتب" disappears into the letter before it - the mark is there
when magnified, so the glyph is fine and the size is not.

So the size is decided in one place, `theme.ARABIC_BONUS` (2 px), applied by two
rules: `text_font(language, size)` where the language is known, and
`content_font(text, size)` where it is not - a window title from his own screen,
a control name, a model's answer. Choosing by the script of the string rather
than by the setting is what fixes the case that was actually wrong: an Arabic
value inside an English interface used to get the Latin face at the Latin size.

The audit that produced this found the fonts swapped in the panes: the Arabic
title was drawn in the Latin face at 13 px while the English subtitle was drawn
in the Arabic face. The transcript was already right, at 19 px, which is why it
is the one surface that did not change.

![the settings window in Arabic](docs/settings-ar.png)

The settings window and the provider panel inside it are in both languages now,
including the model notes and the language list, because those are the sentences
he reads while choosing. The model names, sizes, licences and the provider's own
error text stay as they are: a fact about the thing, or an error he might paste
into a support thread, is worse translated than left alone.

**Two readers, two lines.** When the screen backend cannot read the screen, the
pane says what happened in his language and keeps the backend's exact words
underneath, labelled, as the record:

> لا توجد خدمة وصول على هذا الجهاز، فلا أستطيع قراءة الشاشة.
> قال النظام: no accessibility service on this machine

The sentence is for him and the original is for whoever reads the record later,
and neither is a summary of the other - a paraphrase of a backend error is a
paraphrase of the one fact a person might need to act on. A code travels with
the snapshot (`no_a11y`, `no_uia`, `no_window`, `no_control`, `read_failed`) so
the interface can say it without parsing English, and an unknown code falls back
to the backend's own words rather than to silence.

## Acting on the PC

The three rules, in code with tests:

1. **Every action cites the control** it acts on, taken from the tree that was
   read. No coordinates, no invented elements. Two candidates for a name is the
   same as none, and the answer is "I could not find it".
2. **Every action states what it expects**, and the screen is read again
   afterwards. A plan that did not do what it said stops there.
3. **Approval ships with the first action.** Safe actions are silent (focus,
   open, read). Typing runs with the Ctrl+Z undo it can actually deliver.
   Everything else asks, with the reason. Approval is a UI event, not something
   a model can call, and it is bound to the payload, so a changed payload asks
   again.

![the approval dialog in Arabic](docs/approval-ar.png)

**The three sentences** are the whole interface for that feature, so they are
written rather than generated, in both languages:

| | English | Arabic |
| the question | Press "Save" in Untitled - Notepad | سأضغط «Save» في Untitled - Notepad |
| why it asks (unknown control) | I do not know what this does, and a click cannot be undone. | لا أعرف ماذا يفعل هذا، ولا يمكن التراجع عن الضغط. |
| why it asks (destructive name) | The button is called "Delete", and that removes something. | الزر اسمه «حذف»، وهذا يزيل شيئًا. |
| the exact words, when typing | This will be typed: | هذا ما سيُكتب: |
| the yes | Press it / Type it / Open it / Bring it forward | اضغطه / اكتبه / افتحه / قدّمه |
| done | Done: pressed "Save" in Untitled - Notepad. | تم: ضغطت «Save» في Untitled - Notepad. |
| could not find it | I could not find "Export" in Untitled - Notepad. | لم أجد «Export» في Untitled - Notepad. |
| pressed, nothing changed | I pressed "Save", but the screen did not change. | ضغطت «Save»، لكن الشاشة لم تتغير. |

Five decisions in that table, each with its reason:

- **The question names the control and the window**, never the mechanism. "A
  click cannot be undone" describes the app's insides while the person is
  deciding about their own screen.
- **The reason names the uncertainty**: it is asking because it does not know
  what the control does, and the missing undo is the stakes rather than the
  reason.
- **The yes carries the verb of the question** - Press it, Type it, Open it,
  Bring it forward. A button that says "Press it" under a question about typing
  puts the mechanism back in the sentence.
- **It says the undo story once.** The reason above the words already says
  typing cannot be undone here, so the label over the words is there for the
  words: "This will be typed:". A dialog that says the same thing twice reads
  as nervous, and nervous is the wrong register for something he is meant to
  trust.
- **Arabic gets two more pixels than English** in the question, because at the
  same pixel size Arabic is the smaller of the two to read: at 15 px the hamza
  on the first word of "سأكتب" disappears into the letter before it.
- **The could-not-find says where it looked**, because that is what tells him
  whether the app looked in the wrong place or the button is genuinely gone. A
  failure that does not say where it looked is a failure he has to investigate.

**Formal Arabic in the interface and the voice; الدارجة only where he writes it
himself, until there is a voice that can carry the dialect.** That is a decision
with a measured reason rather than a taste: the voice reads فصحى well and
الدارجة poorly, so a Darija line would read well and sound wrong. It is written
down here so the next person does not relitigate it, and so it is obvious what
would change the answer.

An app name stays in Latin inside the Arabic sentence, because that is what he
sees on his own screen. Measured rather than assumed: the voice does pronounce
it - "سأفتح Notepad" phonemises to `n ˈəʊ t p a d` and runs 0.80 s longer than
"سأفتح" alone - so it is neither skipped nor spelled out letter by letter.
Whether it sounds right is his ears' question, not this machine's.

The sentence it says out loud is the same one it shows, including for a safe
action that ran without asking: silence would leave him wondering whether it
heard him at all.

`scripts/shoot_approval.py` renders the dialog offscreen, which is how the
screenshots above were made: `--lang ar|en`, `--scene click|type`.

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

## The Windows build

Every push builds a folder with `Hiss.exe` in it and attaches it to the CI run as
**Hiss-windows-x64.zip**. Unzip it anywhere and double-click `Hiss.exe`; there is
no installer and no Python on the machine. The first run fetches the models it
needs into `%LOCALAPPDATA%\Hiss`, and says so while it does.

Two things to know before the first click:

- **Windows will warn you.** The exe is not code-signed, so SmartScreen shows
  "Windows protected your PC". Press **More info**, then **Run anyway**. Signing
  costs money and is his decision, not a build flag; until then the warning is
  the honest state of things.
- **The first run needs a connection** for the models (about 40 MB) and the
  whisper weights. With no connection it opens anyway and says what it is
  missing, rather than sitting on a progress bar.

The build is a folder rather than a single file on purpose: a one-file build
unpacks itself to a temp directory on every launch, which turns the first start
into seconds of nothing happening on a project whose first rule is speed.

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
python run.py --wake               # only answer what starts with حس, on the sound if calibrated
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

- A wake word that generalises. What is here is a threshold tuned on three
  recordings of his own voice: it separates his name from the rest of that
  recording cleanly, and nothing more has been shown. A trained detector needs
  more recordings from him, and a second person to show it is not one voice's
  fingerprint.
- Moroccan Arabic as a real dialect model, as opposed to a label and a hint.
- Anything that leaves the machine by default.

MIT licensed. Built for Bilal Meskine.
