# Getting Hiss off Python

Python is the right language to get the models right and the wrong one for
something you double-click. This is the plan to leave it, written down now
rather than discovered later, because a project that starts in Python and has
no exit ends up shipping a console window.

## What is true today

The first slice is Python: PySide6 for the window, ONNX Runtime for Silero VAD
and YOLOX, CTranslate2 for Whisper, `uiautomation` for the screen tree. It runs,
it is tested, and none of that work is thrown away. What gets thrown away is
the *packaging*, not the models or the design.

The important part already holds: every sense is behind a small interface.

| Sense | Interface | Implementation today |
| --- | --- | --- |
| Ears | `AudioSource` -> 32 ms chunks, `SileroVad(chunk) -> float`, `asr.transcribe(audio) -> Transcript` | sounddevice, ONNX Runtime, CTranslate2 |
| Screen | `read() -> Snapshot(window, controls[])` | UI Automation via `uiautomation` |
| Room | `Camera.read() -> frame`, `detector.detect(frame) -> Box[]` | OpenCV, ONNX Runtime |

Those four signatures are the contract. Everything above them (the window, the
utterance cutting, the bias list, the tests) is portable.

## The two ways out

**A. Bundle the Python.** PyInstaller or Nuitka, `--noconsole`, one folder or
one exe. A day of work, and it ships.

- Cost: 60-120 MB, 2-4 s cold start, and a real risk of antivirus false
  positives on unsigned PyInstaller output. The window still needs Qt.
- Verdict: fine as an interim installer for him to try, wrong as the end state.

**B. Native shell, same models.** A real Windows executable that loads the same
`.onnx` files.

- Shell: Rust + WebView2, the shape Dastur and Uno already use on his machine,
  so the installer, the tray behaviour, the frameless window and the CI that
  builds and launches it are solved problems here rather than new ones.
- Speech in: Whisper compiled to native (whisper.cpp, MIT) or sherpa-onnx
  (Apache-2.0), both of which run the same weights on the CPU without
  CTranslate2's Python wheel.
- VAD and detection: ONNX Runtime through the `ort` crate, the same two model
  files, byte for byte.
- Screen tree: `IUIAutomation` through the `windows` crate, which is the same
  COM interface `uiautomation` wraps, without the Python.
- Verdict: this is the destination.

## The order, and why

1. **Now: freeze the interfaces.** Keep the four signatures above and the
   `Snapshot` / `Box` / `Transcript` shapes exactly as they are, and make sure
   every test goes through them rather than through a Python detail. That is
   what makes step 3 a port rather than a rewrite.
2. **Next: an interim installer.** PyInstaller with `--noconsole`, a WiX
   bootstrapper like Uno's, models downloaded on first run. He can install it
   and use it while the native port happens. This is deliberately throwaway.
3. **The port.** Engine first, window second. The engine is a local process
   behind a small protocol (a pipe, not a port), so the UI can be swapped
   underneath it. Python stays in the repo as the reference implementation.
4. **Parity, then delete.** The parity harness (below) feeds the same audio and
   video into both engines and compares transcripts (character error rate) and
   boxes (IoU). The native build replaces the Python one on the day it wins on
   both, not before.

## The parity harness is a deliverable, not a step

"The native engine matches the reference on these clips" is the sentence that
lets the Python be deleted with confidence, and it is the sentence someone will
ask for a year from now. So it is a thing that exists in the repo, not a phase
in a list.

- A folder of clips with their reference transcripts and boxes: the Arabic
  sentences used today, a noisy one, a quiet one, English, and a few frames with
  known objects. Short, checked in, licensed for it.
- `scripts/parity.py` runs both engines over the folder and prints one table:
  character error rate per clip for each engine, mean IoU for the boxes, and the
  wall-clock time for both.
- A failure threshold written down: transcripts within one character of the
  reference engine on average, boxes within a few pixels, no clip where the
  native engine is worse by more than the noise between two runs of the
  reference itself.
- It runs in CI on Windows from the day the native engine can build, and it is
  the gate for deleting the Python. The existing Python tests stay as the
  reference's own suite; the parity harness is what compares the two.

## What "done" means

- One `.exe` installer, no Python on the machine, no console window, launches in
  under a second, sits in the tray.
- The same model files, downloaded once into the user's data folder.
- The parity harness green: same clips in, transcripts within one character of
  each other, boxes within a few pixels.
- Code signed, because an unsigned installer for something that listens to a
  microphone will be flagged, and he should not have to click through a warning
  for his own app.

## What is deliberately not in this plan

- A cloud fallback, an account, or a subscription. Hiss runs here or it does
  not run.
- Moving inference to a GPU as a requirement. It should use one if it is there,
  and work without one.
