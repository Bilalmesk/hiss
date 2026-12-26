"""The mouth: Piper, on this machine, in Arabic.

Piper is the same family of choice as the ears: small, fast, MIT, runs on a CPU
and needs no account. The voice is fetched once into the models folder and then
it is offline like everything else.

Two honest notes that belong in the code rather than in a promise:

- The Arabic voice is a Jordanian one trained on formal Arabic. It reads فصحى
  well and الدارجة poorly, which is the same split the ears have.
- Synthesis blocks for a moment per sentence. That is fine for answering him;
  it would not be fine for reading a book aloud, and that is not what this is.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

VOICES: dict[str, dict[str, str]] = {
    "ar": {
        "name": "ar_JO-kareem-medium",
        "files": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ar/ar_JO/kareem/medium/",
        "licence": "MIT (Piper voices)",
        "about": "Arabic, formal: reads فصحى well and الدارجة poorly.",
    },
    "en": {
        "name": "en_US-amy-medium",
        "files": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium/",
        "licence": "MIT (Piper voices)",
        "about": "English, American.",
    },
}

# What it says when it hears its name, before it knows what he wants.
ACKNOWLEDGEMENT = {
    "ar": "نعم؟",
    "en": "Yes?",
}


@dataclass
class Spoken:
    text: str
    seconds: float
    sample_rate: int
    samples: int


def voice_files(language: str) -> tuple[str, str]:
    """The .onnx and the .onnx.json for a language."""
    entry = VOICES.get(language, VOICES["ar"])
    base = entry["files"]
    return f"{base}{entry['name']}.onnx", f"{base}{entry['name']}.onnx.json"


def ensure_voice(language: str, models_dir: Path, on_progress=None) -> Path:
    """Fetch the voice once, into the same folder as the other models."""
    import urllib.request

    models_dir = Path(models_dir)
    models_dir.mkdir(parents=True, exist_ok=True)
    model_url, config_url = voice_files(language)
    model_path = models_dir / Path(model_url).name
    config_path = models_dir / Path(config_url).name
    for url, target in ((model_url, model_path), (config_url, config_path)):
        if target.exists() and target.stat().st_size > 0:
            continue
        part = target.with_suffix(target.suffix + ".part")
        with urllib.request.urlopen(url, timeout=120) as response:
            total = int(response.headers.get("Content-Length") or 0)
            done = 0
            with open(part, "wb") as handle:
                while True:
                    chunk = response.read(1 << 20)
                    if not chunk:
                        break
                    handle.write(chunk)
                    done += len(chunk)
                    if on_progress and total:
                        on_progress(int(done * 100 / total), f"{done // (1 << 20)} of {total // (1 << 20)} MB")
        part.replace(target)
    return model_path


class Voice:
    """Piper, loaded once, used for short replies."""

    def __init__(self, model_path: Path, language: str = "ar"):
        from piper import PiperVoice

        self.language = language
        self.model_path = Path(model_path)
        self.voice = PiperVoice.load(str(self.model_path))

    def say(self, text: str) -> tuple[np.ndarray, int]:
        """Audio and its sample rate, ready to hand to the speaker."""
        chunks = list(self.voice.synthesize(text))
        if not chunks:
            return np.zeros(0, dtype=np.float32), 22050
        rate = int(getattr(chunks[0], "sample_rate", 22050) or 22050)
        audio = np.concatenate([np.asarray(chunk.audio_float_array, dtype=np.float32) for chunk in chunks])
        return audio, rate

    def speak(self, text: str, device: str | None = None) -> Spoken:
        """Say it out loud. Blocking, because a reply is short."""
        started = time.monotonic()
        audio, rate = self.say(text)
        if audio.size:
            try:
                import sounddevice as sd

                sd.play(audio, rate, device=device)
                sd.wait()
            except Exception:
                # No audio device: the reply is still returned, so a caller can
                # show it rather than pretend it was heard.
                pass
        return Spoken(text=text, seconds=time.monotonic() - started, sample_rate=rate, samples=int(audio.size))
