"""Speech to text, with Whisper through faster-whisper (MIT, CTranslate2).

Whisper is the one component taken nearly as-is: it is good, it handles
Arabic properly, and in int8 on a CPU it is fast enough to feel live. What
Hiss adds around it is the part Whisper does not do: deciding where one
utterance ends.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

SAMPLE_RATE = 16000

# Arabic diacritics (tashkeel) and the Quranic marks. Whisper writes them;
# people mostly do not read them, and they make a live transcript look noisy.
_TASHKEEL = "\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed"


def strip_tashkeel(text: str) -> str:
    import re

    return re.sub(f"[{_TASHKEEL}]", "", text)


@dataclass
class Transcript:
    text: str
    language: str
    seconds: float
    audio_seconds: float


class Whisper:
    def __init__(
        self,
        model_size: str = "small",
        compute: str = "auto",
        language: str | None = None,
        threads: int = 0,
        beam_size: int = 1,
    ):
        from faster_whisper import WhisperModel

        self.language = language
        self.beam_size = beam_size
        device, compute_type = self._pick_device(compute)
        self.device = device
        self.compute_type = compute_type
        self.model = WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
            cpu_threads=threads or 0,
        )
        self.model_size = model_size

    @staticmethod
    def _pick_device(compute: str) -> tuple[str, str]:
        """A GPU if CTranslate2 can actually see one, otherwise CPU int8."""
        if compute not in ("auto", "", None):
            device = "cuda" if compute in ("float16", "int8_float16") else "cpu"
            return device, compute
        try:
            import ctranslate2

            if ctranslate2.get_cuda_device_count() > 0:
                return "cuda", "float16"
        except Exception:
            pass
        return "cpu", "int8"

    def transcribe(
        self,
        audio: np.ndarray,
        language: str | None = None,
        beam_size: int | None = None,
    ) -> Transcript:
        audio = np.asarray(audio, dtype=np.float32).reshape(-1)
        if audio.size < SAMPLE_RATE // 10:
            return Transcript("", language or "und", 0.0, audio.size / SAMPLE_RATE)
        started = time.monotonic()
        segments, info = self.model.transcribe(
            audio,
            language=language or self.language,
            beam_size=beam_size or self.beam_size,
            vad_filter=False,
            condition_on_previous_text=False,
            without_timestamps=True,
            temperature=0.0,
        )
        text = " ".join(segment.text.strip() for segment in segments).strip()
        return Transcript(
            text=text,
            language=getattr(info, "language", None) or language or "und",
            seconds=time.monotonic() - started,
            audio_seconds=audio.size / SAMPLE_RATE,
        )
