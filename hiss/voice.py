"""The mouth: Piper, on this machine, in Arabic.

Piper is the same family of choice as the ears: small, fast, MIT, runs on a CPU
and needs no account. The voice is fetched once into the models folder and then
it is offline like everything else.

Two honest notes that belong in the code rather than in a promise:

- The Arabic voice is a Jordanian one trained on formal Arabic. It reads فصحى
  well and الدارجة poorly, which is the same split the ears have.
- Synthesis runs at about fifteen times real time on one core, so a sentence
  takes a fifth of a second to make and three and a half seconds to say. What
  he waits for is the first sound, not the whole sentence, so audio is played
  as it is made rather than after the last word is ready.
- The acknowledgement is made once, at load, and kept in memory. "نعم؟" is the
  line it says most, and it should not cost a synthesis every time he says its
  name. Measured: 57 ms to make it, 0 ms to replay it.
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

    def __init__(self, model_path: Path, language: str = "ar", warm: bool = True):
        from piper import PiperVoice

        self.language = language
        self.model_path = Path(model_path)
        self.voice = PiperVoice.load(str(self.model_path))
        self._kept: dict[str, tuple[np.ndarray, int]] = {}
        if warm:
            self.keep(ACKNOWLEDGEMENT.get(language, ""))

    def keep(self, text: str) -> bool:
        """Make this line now and hold it, so saying it later costs nothing."""
        if not text:
            return False
        audio, rate = self._synthesise(text)
        if audio.size == 0:
            return False
        self._kept[text] = (audio, rate)
        return True

    def kept(self, text: str) -> bool:
        return text in self._kept

    def _synthesise(self, text: str) -> tuple[np.ndarray, int]:
        chunks = list(self.voice.synthesize(text))
        if not chunks:
            return np.zeros(0, dtype=np.float32), 22050
        rate = int(getattr(chunks[0], "sample_rate", 22050) or 22050)
        audio = np.concatenate([np.asarray(chunk.audio_float_array, dtype=np.float32) for chunk in chunks])
        return audio, rate

    def say(self, text: str) -> tuple[np.ndarray, int]:
        """Audio and its sample rate, ready to hand to the speaker."""
        if text in self._kept:
            return self._kept[text]
        return self._synthesise(text)

    def stream(self, text: str):
        """Chunks as they are made, so sound starts on the first sentence.

        A three-sentence reply takes about a second to make and sixteen seconds
        to say; waiting for all of it would put a second of silence between his
        question and the answer for no reason.
        """
        if text in self._kept:
            audio, rate = self._kept[text]
            if audio.size:
                yield audio, rate
            return
        for chunk in self.voice.synthesize(text):
            piece = getattr(chunk, "audio_float_array", None)
            if piece is None:
                continue
            rate = int(getattr(chunk, "sample_rate", 22050) or 22050)
            audio = np.asarray(piece, dtype=np.float32)
            if audio.size:
                yield audio, rate

    def speak(self, text: str, device: str | None = None) -> Spoken:
        """Say it out loud, starting on the first chunk. Blocking, because a reply is short."""
        started = time.monotonic()
        rate = 22050
        samples = 0
        try:
            import sounddevice as sd
        except Exception:
            sd = None
        if sd is None:
            # No audio device on this machine: make the audio anyway, so a
            # caller can show the reply rather than pretend it was heard.
            audio, rate = self.say(text)
            return Spoken(
                text=text, seconds=time.monotonic() - started, sample_rate=rate, samples=int(audio.size)
            )
        output = None
        try:
            for audio, rate in self.stream(text):
                if output is None:
                    output = sd.OutputStream(device=device, samplerate=rate, channels=1, dtype="float32")
                    output.start()
                output.write(audio.reshape(-1, 1))
                samples += int(audio.size)
        except Exception:
            # A device that vanished mid-sentence is not worth a crash; the
            # caller still learns what was said.
            pass
        finally:
            if output is not None:
                try:
                    output.stop()
                    output.close()
                except Exception:
                    pass
        return Spoken(text=text, seconds=time.monotonic() - started, sample_rate=rate, samples=samples)
