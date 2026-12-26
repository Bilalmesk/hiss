"""Where audio comes from: a microphone, or a file when you are testing."""

from __future__ import annotations

import queue
import time
from pathlib import Path

import numpy as np

SAMPLE_RATE = 16000
CHUNK = 512  # 32 ms at 16 kHz, which is the window Silero VAD expects


class AudioSource:
    """A source of 16 kHz mono float32 audio, handed out in fixed chunks."""

    sample_rate = SAMPLE_RATE
    chunk = CHUNK
    description = "audio"

    def start(self) -> None:
        raise NotImplementedError

    def read(self) -> np.ndarray | None:
        """Next chunk, or None when the source has ended."""
        raise NotImplementedError

    def stop(self) -> None:
        raise NotImplementedError


class MicSource(AudioSource):
    """The real microphone, through PortAudio.

    The callback only copies audio into a queue; all the thinking happens in
    the reader thread, so a slow transcription can never stall the device.
    """

    def __init__(self, device: str = "default", max_seconds: float = 30.0):
        self.device = None if device in ("", "default") else device
        self.description = f"microphone ({device})"
        self._queue: queue.Queue[np.ndarray] = queue.Queue(maxsize=int(max_seconds * 50))
        self._stream = None
        self._leftover = np.zeros(0, dtype=np.float32)

    def start(self) -> None:
        try:
            import sounddevice as sd
        except Exception as exc:  # pragma: no cover - depends on the machine
            raise RuntimeError(
                "no audio backend: install sounddevice and PortAudio, "
                "or pass --mic <file.wav> to run from a recording"
            ) from exc
        device = self.device
        if isinstance(device, str) and device.isdigit():
            device = int(device)

        def callback(indata, frames, time_info, status):  # noqa: ANN001
            # Overflows under load are normal; dropping a block beats blocking.
            try:
                self._queue.put_nowait(indata[:, 0].copy())
            except queue.Full:
                pass

        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            blocksize=CHUNK,
            device=device,
            callback=callback,
        )
        self._stream.start()

    def read(self) -> np.ndarray | None:
        while True:
            try:
                block = self._queue.get(timeout=0.25)
                break
            except queue.Empty:
                if self._stream is None:
                    return None
                continue
        data = np.concatenate([self._leftover, block]) if self._leftover.size else block
        if data.size >= CHUNK:
            usable = (data.size // CHUNK) * CHUNK
            self._leftover = data[usable:]
            return data[:usable]
        self._leftover = data
        return self.read()

    def stop(self) -> None:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None


class FileSource(AudioSource):
    """A recording played back at real speed, so the pipeline sees a mic.

    This is how Hiss runs on a machine with no microphone: same code path,
    same timing, a file instead of a device.
    """

    def __init__(self, path: str | Path, realtime: bool = True):
        self.path = Path(path)
        self.realtime = realtime
        self.description = f"file ({self.path.name})"
        self._audio: np.ndarray | None = None
        self._pos = 0
        self._t0 = 0.0
        self._emitted = 0

    def _load(self) -> np.ndarray:
        if self._audio is not None:
            return self._audio
        try:
            from faster_whisper.audio import decode_audio

            audio = decode_audio(str(self.path), sampling_rate=SAMPLE_RATE)
        except Exception:
            import wave

            with wave.open(str(self.path), "rb") as handle:
                if handle.getframerate() != SAMPLE_RATE or handle.getnchannels() != 1:
                    raise RuntimeError(
                        f"{self.path.name}: needs a 16 kHz mono wav, or install PyAV for other formats"
                    )
                raw = handle.readframes(handle.getnframes())
                audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        self._audio = np.asarray(audio, dtype=np.float32).reshape(-1)
        return self._audio

    def start(self) -> None:
        self._load()
        self._t0 = time.monotonic()
        self._pos = 0
        self._emitted = 0

    def read(self) -> np.ndarray | None:
        audio = self._load()
        if self._pos >= audio.size:
            return None
        if self.realtime:
            # Hold the reader back so the file behaves like a live microphone.
            target = self._emitted * CHUNK / SAMPLE_RATE
            drift = target - (time.monotonic() - self._t0)
            if drift > 0:
                time.sleep(min(drift, 0.25))
        end = min(self._pos + CHUNK, audio.size)
        block = audio[self._pos:end]
        self._pos = end
        self._emitted += 1
        if block.size < CHUNK:
            block = np.pad(block, (0, CHUNK - block.size))
        return block

    def stop(self) -> None:
        self._pos = 0


def open_source(spec: str) -> AudioSource:
    """A device name, a device index, or a path to a recording."""
    candidate = Path(spec).expanduser()
    if spec not in ("", "default") and candidate.exists():
        return FileSource(candidate)
    return MicSource(spec)
