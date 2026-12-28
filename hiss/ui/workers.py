"""The three loops, each on its own thread, each reporting through signals.

Nothing here draws anything. The window owns the widgets; these own the work,
so a slow transcription or a heavy frame never freezes the interface. That is
the difference between a demo and something you leave open.
"""

from __future__ import annotations

import queue
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtGui import QImage

from ..audio.asr import Whisper, bias_prompt, load_hotwords
from ..audio.capture import open_source
from ..audio.ears import AsyncTranscriber, Ears, EarsPipeline, Sink
from ..audio.vad import SileroVad
from ..config import Settings
from ..engines import CATALOG, CohereEngine, engine_available, ensure_model, initial_prompt_for
from ..remote import RemoteEars, RemoteModel
from ..secrets import SecretStore
from ..models import ensure
from ..screen import reader
from ..names import correct as correct_names
from ..wake import WakeWord
from ..wake_acoustic import load as load_acoustic
from ..vision.camera import Camera
from ..vision.detector import Detector


def to_qimage(frame: np.ndarray) -> QImage:
    height, width = frame.shape[:2]
    return QImage(frame.data, width, height, frame.strides[0], QImage.Format.Format_BGR888).copy()


def remote_ears_for(settings) -> RemoteEars | None:
    """The remote ears, if he switched them on and a key is actually configured."""
    if not getattr(settings, "remote_ears", False):
        return None
    secret = SecretStore(settings.home).get("openai")
    if secret is None:
        return None
    remote = RemoteModel(secret)
    if not remote.configured:
        return None
    return RemoteEars(remote, settings.asr_language)


class EarsWorker(QObject):
    level = Signal(float)
    state = Signal(str)
    partial = Signal(str, str)
    final = Signal(str, str, float)
    revised = Signal(str)
    woke = Signal()
    failed = Signal(str)

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self._ears: Ears | None = None
        self._pipeline: EarsPipeline | None = None
        self._wake = WakeWord() if settings.wake else None
        self._acoustic = None
        if settings.wake:
            self._acoustic = load_acoustic(settings.home)

    def _engine(self, role: str = "fast"):
        """The engine the chosen model needs, and never a silent substitution."""
        if self.settings.remote_ears:
            remote = remote_ears_for(self.settings)
            if remote is not None:
                return remote
            self.failed.emit(
                "the remote model is switched on for transcription but no key is configured: staying local"
            )
        model = self.settings.asr_model
        if role == "fast" and self.settings.two_pass and self.settings.partial_model:
            model = self.settings.partial_model
        choice = CATALOG.get(model)
        wanted = self.settings.engine
        if wanted == "auto" and choice is not None:
            wanted = choice.engine
        if wanted == "midad" and choice is not None and choice.engine == "midad":
            ok, detail = engine_available("midad")
            if ok:
                path = ensure_model(choice, self.settings.models_dir)
                return CohereEngine(
                    Path(detail),
                    path,
                    language=self.settings.asr_language,
                    hotwords=self._hotwords(),
                    prompt=None if self.settings.asr_language != "ar-darija" else initial_prompt_for("ar-darija"),
                )
            self.failed.emit(f"{detail}. Falling back to whisper, which is not as good on Arabic.")
        return Whisper(
            model_size=model,
            compute=self.settings.asr_compute,
            language=self.settings.asr_language,
            initial_prompt=initial_prompt_for(self.settings.asr_language, self._hotwords()),
        )

    def _accurate_engine(self, fast):
        """The second pass: the chosen model, if it is not the one already running."""
        if not self.settings.two_pass:
            return None
        try:
            engine = self._engine(role="accurate")
        except Exception:
            return None
        if engine is None or engine is fast:
            return None
        return engine

    def _heard(self, heard) -> None:
        """Only sentences that start with the name reach the transcript."""
        text = heard.text
        if self._wake is not None:
            command = self._wake.match(text)
            if command is not None:
                if not command.strip():
                    # He said the name and nothing else: answer him, and leave
                    # what he said in the transcript.
                    self.woke.emit()
                else:
                    text = command
            elif self._acoustic is not None:
                # The sound already carried the name; the transcriber's
                # spelling of it is not the test any more. What is left is the
                # command, unless the whole utterance was one short word, which
                # is the name again.
                if len(text.split()) <= 1 and len(text.strip()) <= 6:
                    self.woke.emit()
                    self.state.emit("listening")
                    return
            else:
                self.state.emit("listening")
                return
        if not text.strip():
            self.state.emit("listening")
            return
        text, _ = correct_names(text)
        self.final.emit(text, heard.language, heard.audio_seconds)

    def _revised(self, text: str) -> None:
        text, _ = correct_names(text)
        self.revised.emit(text)

    def _hotwords(self) -> list[str]:
        path = self.settings.hotwords_file or str(Path(__file__).resolve().parent.parent / "hotwords.txt")
        return load_hotwords(path)

    def run(self) -> None:
        try:
            self.state.emit("listening")
            vad = SileroVad(ensure("vad", self.settings.models_dir))
            asr = self._engine()
            source = open_source(self.settings.mic)
            sink = Sink(
                on_level=self.level.emit,
                on_state=self.state.emit,
                on_partial=lambda text, language: self.partial.emit(text, language),
                on_final=self._heard,
                on_revise=self._revised,
                on_error=self.failed.emit,
            )
            if self._wake is not None and self._acoustic is None:
                self.failed.emit(
                    "wake word is listening to the transcript: no acoustic calibration yet "
                    "(scripts/calibrate_wake.py --audio <recording>)"
                )
            pipeline = EarsPipeline(
                vad, asr, self.settings, sink, gate=self._acoustic.is_wake if self._acoustic else None
            )
            pipeline.executor = AsyncTranscriber(
                asr, sink, clean=pipeline._clean, accurate=self._accurate_engine(asr)
            )
            self._pipeline = pipeline
            self._ears = Ears(source, pipeline)
            self._ears.run()
            pipeline.executor.stop()
        except Exception as exc:
            self.failed.emit(str(exc))
            self.state.emit("stopped")

    def stop(self) -> None:
        if self._ears is not None:
            self._ears.stop()
        if self._pipeline is not None and self._pipeline.executor is not None:
            self._pipeline.executor.stop()


class Mouth(QObject):
    """The voice, loaded once and kept, because loading is the slow part.

    Measured on this machine: loading Piper takes 655 ms and 105 MB, making
    "نعم؟" takes 57 ms, and replaying it from memory takes nothing. Loading the
    model per reply meant every answer he heard began with two thirds of a
    second of silence, so the mouth is loaded in the background at startup, the
    acknowledgement is made then too, and a reply is spoken as it is made rather
    than after the last word is ready.
    """

    ready = Signal(float)
    spoke = Signal(str)
    failed = Signal(str)

    def __init__(self, models_dir, language: str = "ar"):
        super().__init__()
        self.models_dir = models_dir
        self.language = language
        self._voice = None
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._running = True

    def say(self, text: str) -> None:
        """Queue a line. Safe to call from the window's thread."""
        if text and self._running:
            self._queue.put(text)

    def stop(self) -> None:
        self._running = False
        self._queue.put(None)

    def loaded(self) -> bool:
        return self._voice is not None

    def run(self) -> None:
        try:
            from ..voice import Voice, ensure_voice

            path = ensure_voice(self.language, self.models_dir)
            started = time.monotonic()
            self._voice = Voice(path, language=self.language)
            self.ready.emit(time.monotonic() - started)
        except Exception as exc:
            self.failed.emit(f"voice: {exc}")
            return
        while self._running:
            text = self._queue.get()
            if text is None or not self._running:
                return
            try:
                self._voice.speak(text)
                self.spoke.emit(text)
            except Exception as exc:  # pragma: no cover - device trouble
                self.failed.emit(f"voice: {exc}")


class FrameWorker(QThread):
    """One frame to a vision model, off the interface thread.

    A remote call can take seconds or time out entirely; the camera must keep
    running and the window must keep breathing while it does.
    """

    answered = Signal(str)
    failed = Signal(str)

    def __init__(self, secret, png: bytes, question: str = "What is in this image?"):
        super().__init__()
        self.secret = secret
        self.png = png
        self.question = question

    def run(self) -> None:
        try:
            result = RemoteModel(self.secret).describe_image(self.png, self.question)
        except Exception as exc:
            self.failed.emit(str(exc))
            return
        if result.ok:
            self.answered.emit(result.text.strip())
        else:
            self.failed.emit(result.detail)


class RoomWorker(QObject):
    frame = Signal(QImage, object)
    stats = Signal(float, int)
    failed = Signal(str)

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self._running = True

    def stop(self) -> None:
        self._running = False

    def run(self) -> None:
        camera = Camera(self.settings.camera)
        try:
            camera.open()
        except Exception as exc:
            self.failed.emit(str(exc))
            return
        try:
            detector = Detector(
                ensure("detector", self.settings.models_dir),
                input_size=self.settings.detect_size,
                conf=self.settings.detect_conf,
                iou=self.settings.detect_iou,
            )
        except Exception as exc:
            self.failed.emit(f"detector: {exc}")
            camera.close()
            return

        boxes: list = []
        frames = 0
        started = time.monotonic()
        last_sent = 0.0
        while self._running:
            frame = camera.read()
            if frame is None:
                if self.settings.camera.isdigit():
                    time.sleep(0.05)
                    continue
                camera.rewind()
                time.sleep(0.02)
                continue
            try:
                boxes = detector.detect(frame)
            except Exception as exc:
                self.failed.emit(f"detector: {exc}")
                break
            now = time.monotonic()
            if now - last_sent >= 1 / 30:
                self.frame.emit(to_qimage(frame), boxes)
                frames += 1
                last_sent = now
            elapsed = now - started
            if elapsed >= 0.5:
                self.stats.emit(frames / elapsed, len(boxes))
                frames = 0
                started = now
        camera.close()


class ScreenWorker(QObject):
    snapshot = Signal(object)
    failed = Signal(str)

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self._running = True

    def stop(self) -> None:
        self._running = False

    def run(self) -> None:
        while self._running:
            try:
                snapshot = reader.read(
                    max_depth=self.settings.screen_max_depth,
                    max_controls=self.settings.screen_max_controls,
                )
                self.snapshot.emit(snapshot)
            except Exception as exc:
                self.failed.emit(str(exc))
                return
            time.sleep(max(0.1, self.settings.screen_poll_ms / 1000))
