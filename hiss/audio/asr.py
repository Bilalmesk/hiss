"""Speech to text, with Whisper through faster-whisper (MIT, CTranslate2).

Whisper is the one component taken nearly as-is: it is good, it handles
Arabic properly, and in int8 on a CPU it is fast enough to feel live. What
Hiss adds around it is the part Whisper does not do: deciding where one
utterance ends.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SAMPLE_RATE = 16000

# Arabic diacritics (tashkeel) and the Quranic marks. Whisper writes them;
# people mostly do not read them, and they make a live transcript look noisy.
_TASHKEEL = "\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed"


def strip_tashkeel(text: str) -> str:
    import re

    return re.sub(f"[{_TASHKEEL}]", "", text)


_ARABIC_INDIC = "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"
_EXTENDED_INDIC = "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9"
_DIGITS = {ord(ch): str(index) for index, ch in enumerate(_ARABIC_INDIC)}
_DIGITS.update({ord(ch): str(index) for index, ch in enumerate(_EXTENDED_INDIC)})


def collapse_repetition(text: str, limit: int = 4) -> str:
    """Cut a word that the model repeated far too many times.

    Whisper loops on Darija: one real recording produced "مداد" forty times and
    another "أوه" sixty. A loop is never what was said, and one repeated word
    says as much as forty, so the run is cut at the limit.
    """
    words = text.split()
    if len(words) < limit * 2:
        return text
    out: list[str] = []
    index = 0
    while index < len(words):
        run = 1
        while index + run < len(words) and words[index + run] == words[index]:
            run += 1
        if run > limit:
            out.extend(words[index : index + limit])
            index += run
            continue
        out.extend(words[index : index + run])
        index += run
    return " ".join(out)


def normalise_digits(text: str, style: str = "western") -> str:
    """Whisper mixes ٠١٢ and 012 in one line; pick one and keep it."""
    if style == "arabic":
        return text.translate({ord(str(index)): ch for index, ch in enumerate(_ARABIC_INDIC)})
    return text.translate(_DIGITS)


def load_hotwords(path: str | Path) -> list[str]:
    """Names and words to bias the transcription towards, one per line."""
    file = Path(path)
    if not file.exists():
        return []
    words = []
    for line in file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            words.append(line)
    return words


def bias_prompt(words: list[str], language: str | None = None) -> str | None:
    """Whisper treats this as text it heard just before, which biases its ears."""
    if not words:
        return None
    joiner = "، " if (language or "").startswith("ar") or any("\u0600" <= w[0] <= "\u06ff" for w in words) else ", "
    return joiner.join(words)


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
        initial_prompt: str | None = None,
    ):
        from faster_whisper import WhisperModel

        self.language = language
        self.beam_size = beam_size
        self.initial_prompt = initial_prompt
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
            initial_prompt=self.initial_prompt,
        )
        text = " ".join(segment.text.strip() for segment in segments).strip()
        return Transcript(
            text=text,
            language=getattr(info, "language", None) or language or "und",
            seconds=time.monotonic() - started,
            audio_seconds=audio.size / SAMPLE_RATE,
        )
