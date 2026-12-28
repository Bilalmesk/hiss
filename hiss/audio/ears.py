"""The ear loop: audio in, utterances out.

Kept free of Qt on purpose. The window drives it through callbacks, tests
drive it by feeding chunks, and neither one needs a display.
"""

from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass, field

import numpy as np

from ..config import Settings
from .asr import collapse_repetition, normalise_digits, strip_tashkeel
from .capture import CHUNK, SAMPLE_RATE, AudioSource
from .vad import SileroVad


@dataclass
class Heard:
    text: str
    language: str
    audio_seconds: float
    transcribe_seconds: float


@dataclass
class Sink:
    """What the pipeline tells the outside world. Overridden by the window."""

    on_level: object = None
    on_state: object = None
    on_partial: object = None
    on_final: object = None
    on_revise: object = None
    on_error: object = None

    def level(self, value: float) -> None:
        if self.on_level:
            self.on_level(value)

    def state(self, value: str) -> None:
        if self.on_state:
            self.on_state(value)

    def partial(self, text: str, language: str) -> None:
        if self.on_partial:
            self.on_partial(text, language)

    def final(self, heard: Heard) -> None:
        if self.on_final:
            self.on_final(heard)

    def revise(self, text: str) -> None:
        if self.on_revise:
            self.on_revise(text)

    def error(self, message: str) -> None:
        if self.on_error:
            self.on_error(message)


class EarsPipeline:
    """Turns a stream of 32 ms chunks into finished, punctuated utterances."""

    def __init__(self, vad: SileroVad, asr, settings: Settings, sink: Sink, clock=None, executor=None, gate=None):
        self.vad = vad
        self.asr = asr
        self.executor = executor
        # The wake word, decided on the sound before any transcription runs.
        # Without it every utterance is transcribed, which is what the app does
        # when the name is off.
        self.gate = gate
        self.settings = settings
        self.sink = sink
        self.clock = clock or time.monotonic
        self._utterance: list[np.ndarray] = []
        self._preroll: list[np.ndarray] = []
        self._in_speech = False
        self._silence = 0
        self._speech_chunks = 0
        self._last_partial = 0.0
        self._last_partial_at = 0.0
        self._partial_interval = 0.6  # grows if transcription cannot keep up

    @property
    def speaking(self) -> bool:
        return self._in_speech

    def feed(self, chunk: np.ndarray) -> None:
        chunk = np.asarray(chunk, dtype=np.float32).reshape(-1)
        if chunk.size != CHUNK:
            return
        level = float(np.sqrt(np.mean(np.square(chunk))) if chunk.size else 0.0)
        self.sink.level(min(1.0, level * 8.0))
        probability = self.vad(chunk)

        if not self._in_speech:
            self._preroll.append(chunk)
            if len(self._preroll) > 4:  # keep 128 ms of lead-in
                self._preroll.pop(0)
            if probability >= self.settings.vad_start:
                self._in_speech = True
                self._utterance = list(self._preroll)
                self._preroll = []
                self._silence = 0
                self._speech_chunks = 1
                self._last_partial = 0.0
                self._last_partial_at = self.clock()
                self.sink.state("speaking")
            return

        self._utterance.append(chunk)
        if probability < self.settings.vad_stop:
            self._silence += 1
        else:
            self._silence = 0
            self._speech_chunks += 1

        if self._silence * 1000 * CHUNK / SAMPLE_RATE >= self.settings.silence_ms:
            self._finish()
            return
        self._maybe_partial()

    def _current_audio(self, window: float | None = None) -> np.ndarray:
        if not self._utterance:
            return np.zeros(0, dtype=np.float32)
        audio = np.concatenate(self._utterance)
        if window:
            limit = int(window * SAMPLE_RATE)
            if audio.size > limit:
                audio = audio[-limit:]
        return audio

    def _maybe_partial(self) -> None:
        if self.asr is None or self.gate is not None:
            # With the acoustic wake word on, a live guess would mean
            # transcribing speech that may not be for him at all: the whole
            # point is not to. He gets the answer when the sentence ends.
            return
        audio = self._current_audio()
        seconds = audio.size / SAMPLE_RATE
        if seconds * 1000 < self.settings.partial_ms:
            return
        now = self.clock()
        if now - self._last_partial_at < self._partial_interval:
            return
        if abs(seconds - self._last_partial) < 0.25:
            return
        self._last_partial = seconds
        self._last_partial_at = now
        if self.executor is not None:
            self.executor.partial(self._current_audio(self.settings.partial_window_s))
            self._partial_interval = max(self._partial_interval, 0.6)
            self.sink.state("speaking")
            return
        self.sink.state("hearing")
        started = self.clock()
        try:
            result = self.asr.transcribe(self._current_audio(self.settings.partial_window_s))
        except Exception as exc:  # pragma: no cover - model trouble
            self.sink.error(f"transcription failed: {exc}")
            return
        cost = self.clock() - started
        # A guess that costs more than it is worth stops being live: wait longer
        # between guesses rather than fall further behind the microphone.
        self._partial_interval = min(6.0, max(0.6, cost * 1.5))
        text = self._clean(result.text)
        if text:
            self.sink.partial(text, result.language)
        self.sink.state("speaking")

    def _finish(self) -> None:
        # Drop the quiet tail that closed the sentence: Whisper invents words
        # in silence, and an invented word is worse than a clipped ending.
        if self._silence > 6 and len(self._utterance) > self._silence:
            self._utterance = self._utterance[: len(self._utterance) - self._silence + 6]
        audio = self._current_audio()
        seconds = audio.size / SAMPLE_RATE
        voiced_seconds = self._speech_chunks * CHUNK / SAMPLE_RATE
        self._in_speech = False
        self._utterance = []
        self._preroll = []
        self._silence = 0
        if voiced_seconds * 1000 < self.settings.min_speech_ms:
            self.sink.state("listening")
            return
        if self.gate is not None and not self.gate(audio):
            # Not the name. Nothing is transcribed, so nothing is written down.
            self.sink.state("listening")
            return
        if self.executor is not None:
            self.sink.state("thinking")
            self.executor.final(audio)
            return
        if self.asr is None:
            self.sink.state("listening")
            return
        self.sink.state("thinking")
        try:
            result = self.asr.transcribe(audio)
        except Exception as exc:  # pragma: no cover - model trouble
            self.sink.error(f"transcription failed: {exc}")
            self.sink.state("listening")
            return
        text = self._clean(result.text)
        if text:
            self.sink.final(
                Heard(
                    text=text,
                    language=result.language,
                    audio_seconds=result.audio_seconds,
                    transcribe_seconds=result.seconds,
                )
            )
        self.sink.state("listening")

    def _clean(self, text: str) -> str:
        if not text:
            return ""
        if self.settings.strip_tashkeel:
            text = strip_tashkeel(text)
        text = normalise_digits(text, self.settings.arabic_digits)
        text = collapse_repetition(text)
        return text.strip()

    def flush(self) -> None:
        if self._in_speech:
            self._finish()


class AsyncTranscriber:
    """Whisper on its own thread, so listening never waits on writing.

    The audio loop must keep up with the microphone. If transcription ran
    inside it, every guess would cost the loop real time and the transcript
    would drift behind the voice. Here a finished sentence is always queued,
    and a live guess is only ever the newest one: if the model cannot keep up,
    old guesses are dropped instead of piling up.
    """

    def __init__(self, asr, sink: Sink, clean=None, on_cost=None, accurate=None):
        self.asr = asr
        self.accurate = accurate if accurate is not None and accurate is not asr else None
        self.sink = sink
        self.clean = clean or (lambda text: text)
        self.on_cost = on_cost
        self._lock = threading.Condition()
        self._partial: np.ndarray | None = None
        self._finals: queue.Queue[np.ndarray] = queue.Queue()
        self._stop = False
        self._thread = threading.Thread(target=self._loop, name="hiss-asr", daemon=True)
        self._thread.start()

    def partial(self, audio: np.ndarray) -> None:
        with self._lock:
            self._partial = np.asarray(audio, dtype=np.float32).copy()
            self._lock.notify()

    def final(self, audio: np.ndarray) -> None:
        self._finals.put(np.asarray(audio, dtype=np.float32).copy())

    def _second_pass(self, audio: np.ndarray, first: str) -> None:
        """Re-run the finished sentence through the accurate engine.

        The line has already appeared, so this only ever replaces it. If the
        accurate engine is missing, slow, or returns something that cannot be a
        sentence, the first pass stands: a correction must never empty a line
        that was right.
        """
        if self.accurate is None:
            return
        try:
            better = self.accurate.transcribe(audio)
        except Exception:
            return
        text = self.clean(better.text)
        if not text:
            return
        if len(text) < max(1, int(0.5 * len(first))):
            return
        if text == first:
            return
        self.sink.revise(text)

    def stop(self) -> None:
        self._stop = True
        with self._lock:
            self._lock.notify()

    def _loop(self) -> None:
        while not self._stop:
            try:
                audio = self._finals.get_nowait()
                kind = "final"
            except queue.Empty:
                with self._lock:
                    if self._partial is None:
                        self._lock.wait(0.2)
                        continue
                    audio, self._partial = self._partial, None
                kind = "partial"
            started = time.monotonic()
            try:
                result = self.asr.transcribe(audio)
            except Exception as exc:  # pragma: no cover - model trouble
                self.sink.error(f"transcription failed: {exc}")
                continue
            cost = time.monotonic() - started
            if self.on_cost is not None:
                self.on_cost(cost)
            text = self.clean(result.text)
            if kind == "final":
                if text:
                    self.sink.final(
                        Heard(
                            text=text,
                            language=result.language,
                            audio_seconds=result.audio_seconds,
                            transcribe_seconds=result.seconds,
                        )
                    )
                    self._second_pass(audio, text)
                self.sink.state("listening")
            elif text:
                self.sink.partial(text, result.language)


class Ears:
    """Runs a source through the pipeline, for as long as it lasts."""

    def __init__(self, source: AudioSource, pipeline: EarsPipeline):
        self.source = source
        self.pipeline = pipeline
        self._stop = False

    def stop(self) -> None:
        self._stop = True

    def run(self) -> None:
        self.source.start()
        try:
            while not self._stop:
                chunk = self.source.read()
                if chunk is None:
                    break
                self.pipeline.feed(chunk)
            self.pipeline.flush()
        finally:
            self.source.stop()
            self.pipeline.sink.state("stopped")
