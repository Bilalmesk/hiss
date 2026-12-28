"""Which speech engine runs, and where its models come from.

This is taken from Midad, Bilal's own transcriber, because it is the part of
that app he trusts: a small catalog of models with their real sizes and what
each is actually good at, the Arabic one measured against whisper on the same
clips, and a downloader that shows real megabytes.

What came across from Midad, and what did not:

- The catalog, the sizes, the notes and the Arabic engine choice: taken, because
  they were measured on his machine and the numbers are in docs/measurements.md
  there (whisper base 35.7% word error on Arabic against 0.0% for Cohere nano).
- The downloader with byte counts: the same idea, rewritten here for urllib and
  progress callbacks rather than copied, because Hiss has no HTTP server.
- whisper.cpp and transcribe.cpp as *binaries*: not taken as the only path.
  Hiss keeps faster-whisper for the whisper models, which needs no build step
  and no extra 250 MB, and calls transcribe-cli when it is present for Arabic.
  The engine that ran is always shown, so a fallback is never silent.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .audio.asr import Transcript

COHERE_FILE = "cohere-transcribe-2.0-nano-Q8_0.gguf"
COHERE_URL = (
    "https://huggingface.co/handy-computer/cohere-transcribe-2.0-nano-gguf/resolve/main/"
    + COHERE_FILE
)


@dataclass(frozen=True)
class ModelChoice:
    name: str
    size_mb: int
    engine: str          # whisper | midad
    licence: str
    note: str
    url: str = ""

    @property
    def filename(self) -> str:
        return COHERE_FILE if self.engine == "midad" else f"ggml-{self.name}.bin"


CATALOG: dict[str, ModelChoice] = {
    "cohere-nano": ModelChoice(
        name="cohere-nano",
        size_mb=528,
        engine="midad",
        licence="Apache-2.0",
        note="Arabic: the one to use. 14 languages including Arabic, English, French.",
        url=COHERE_URL,
    ),
    "tiny": ModelChoice("tiny", 78, "whisper", "MIT", "Fastest and least accurate: quick drafts, and it is rough on Arabic."),
    "base": ModelChoice(
        "base", 148, "whisper", "MIT",
        "The default, because it keeps up with speech on a slow machine. On our Arabic clip it made "
        "23.8% character errors, where small made 4.8%: it drops names and runs words together.",
    ),
    "small": ModelChoice(
        "small", 466, "whisper", "MIT",
        "Arabic that reads right: 4.8% character errors on the same clip, at about real time on one core.",
    ),
    "medium": ModelChoice("medium", 1536, "whisper", "MIT", "Best quality, and slow on an older machine."),
}

ORDER = ["cohere-nano", "tiny", "base", "small", "medium"]

# The same notes in Arabic. These are the sentences he reads while choosing a
# model, so they are not "data about the model" that can stay in English: they
# are the reason for the choice. The measured numbers stay as numbers.
NOTE_AR = {
    "cohere-nano": "العربية: هذا هو الذي يُستعمل. 14 لغة منها العربية والإنجليزية والفرنسية.",
    "tiny": "الأسرع والأقل دقة: مسودات سريعة، وهو خشن على العربية.",
    "base": (
        "الافتراضي، لأنه يواكب الكلام على جهاز بطيء. على مقطعنا العربي أخطأ في 23.8% من الحروف، "
        "بينما small أخطأ في 4.8%: يُسقط الأسماء ويدمج الكلمات."
    ),
    "small": "عربية تُقرأ صحيحة: 4.8% أخطاء حروف على المقطع نفسه، وفي نحو الزمن الحقيقي على نواة واحدة.",
    "medium": "أفضل جودة، وبطيء على جهاز قديم.",
}

LABEL_AR = {
    "auto": "اكتشف اللغة تلقائيًا",
    "ar": "العربية",
    "ar-darija": "الدارجة المغربية · Moroccan Arabic",
    "fr": "الفرنسية",
    "en": "الإنجليزية",
    "es": "الإسبانية",
    "ar-msa": "العربية الفصحى · Arabic, formal",
}

NOTE_LANGUAGE_AR = {
    "auto": "",
    "ar": "يعمل اليوم",
    "ar-darija": "تجريبي: 30-60% خطأ في الكلمات كما هو",
    "fr": "يعمل",
    "en": "يعمل",
    "es": "يعمل",
    "ar-msa": "يعمل، وهو ما يجيده المحرك العربي أكثر",
}


def model_note(choice: "ModelChoice", lang: str = "en") -> str:
    """The note under a model, in the language of the window."""
    if lang == "ar":
        return NOTE_AR.get(choice.name, choice.note)
    return choice.note


def language_label_ar(code: str) -> str:
    return LABEL_AR.get(code, code)


def language_note_ar(code: str) -> str:
    return NOTE_LANGUAGE_AR.get(code, "")

# What each language choice actually means. The honest column is the point:
# Moroccan Arabic off the shelf is not the same promise as MSA, and a selector
# that hides that is worse than one that says so.
LANGUAGES: list[tuple[str, str, str]] = [
    ("auto", "Detect automatically", ""),
    ("ar", "Arabic", "works today"),
    ("ar-darija", "Moroccan Arabic · الدارجة", "experimental: 30-60% word error off the shelf"),
    ("fr", "French", "works"),
    ("en", "English", "works"),
    ("es", "Spanish", "works"),
    ("ar-msa", "Arabic, formal · الفصحى", "works, and it is what the Arabic engine is best at"),
]


def language_label(code: str) -> str:
    for value, label, note in LANGUAGES:
        if value == code:
            return label
    return code


def language_note(code: str) -> str:
    for value, label, note in LANGUAGES:
        if value == code:
            return note
    return ""


def whisper_language(code: str | None) -> str | None:
    """What to tell the model. Dialect and formal Arabic are both just Arabic."""
    if not code or code == "auto":
        return None
    if code.startswith("ar"):
        return "ar"
    return code


def is_experimental(code: str | None) -> bool:
    return bool(code) and code in ("ar-darija",)


# Moroccan Arabic, used only as a hint to the model that the speaker is not
# speaking formal Arabic. It is not a dialect model and it does not make one:
# it nudges the vocabulary towards darija words. Unmeasured until there is a
# recording of him actually speaking it.
DARIJA_PROMPT = "هاد الكلام بالدارجة المغربية. كيف داير الحال؟ بغيت نمشي، واش عندك شي حاجة."


def initial_prompt_for(language: str | None, hotwords: list[str] | None = None) -> str | None:
    """What to tell the model before it listens: his words, and the dialect."""
    from .audio.asr import bias_prompt

    parts = []
    if language == "ar-darija":
        parts.append(DARIJA_PROMPT)
    bias = bias_prompt(hotwords or [])
    if bias:
        parts.append(bias)
    return " ".join(parts) if parts else None


def find_transcribe_cli() -> Path | None:
    """The Arabic engine, if it is on this machine.

    Midad ships it inside its own install, so an explicit path or a copy on PATH
    is enough; Hiss does not build C++ to start.
    """
    override = os.environ.get("HISS_TRANSCRIBE_CLI")
    if override and Path(override).exists():
        return Path(override)
    found = shutil.which("transcribe-cli")
    if found:
        return Path(found)
    candidates = []
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA", "")
        candidates += [
            Path(local) / "Programs" / "Midad" / "transcribe-cli.exe",
            Path(local) / "Midad" / "transcribe-cli.exe",
            Path("C:/Program Files/Midad/transcribe-cli.exe"),
        ]
    else:
        candidates += [Path("/usr/local/bin/transcribe-cli"), Path("/usr/bin/transcribe-cli")]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def engine_available(engine: str) -> tuple[bool, str]:
    if engine == "midad":
        cli = find_transcribe_cli()
        if cli is None:
            return False, (
                "the Arabic engine is not on this machine: install Midad, put transcribe-cli "
                "on PATH, or set HISS_TRANSCRIBE_CLI to it"
            )
        return True, str(cli)
    return True, "built in (faster-whisper)"


class CohereEngine:
    """Cohere Transcribe 2.0 nano through transcribe-cli, for Arabic."""

    def __init__(
        self,
        cli: Path,
        model_path: Path,
        threads: int = 0,
        language: str | None = None,
        hotwords: list[str] | None = None,
        prompt: str | None = None,
    ):
        self.cli = Path(cli)
        self.model_path = Path(model_path)
        self.threads = threads or max(1, min(8, os.cpu_count() or 1))
        self.language = language
        self.hotwords = list(hotwords or [])
        self.prompt = prompt

    def transcribe(self, audio: np.ndarray, language: str | None = None, beam_size: int | None = None) -> Transcript:
        audio = np.asarray(audio, dtype=np.float32).reshape(-1)
        started = time.monotonic()
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as handle:
            wav_path = Path(handle.name)
        try:
            with wave.open(str(wav_path), "wb") as out:
                out.setnchannels(1)
                out.setsampwidth(2)
                out.setframerate(16000)
                out.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
            args = [
                str(self.cli),
                "-m",
                str(self.model_path),
                "--timestamps",
                "word",
                "--threads",
                str(self.threads),
                "-q",
            ]
            chosen = whisper_language(language or self.language)
            if chosen:
                args += ["-l", chosen]
            # The same bias list the whisper path uses, in the form this engine
            # takes: custom terms, most important first.
            if self.hotwords:
                args += ["--vocabulary", ",".join(self.hotwords[:24])]
            if self.prompt:
                args += ["--prompt", self.prompt]
            args.append(str(wav_path))
            result = subprocess.run(args, capture_output=True, text=True, timeout=120)
            if result.returncode != 0:
                raise RuntimeError((result.stderr or "transcribe-cli failed").strip()[:400])
            text = _words_from_output(result.stdout)
        finally:
            wav_path.unlink(missing_ok=True)
        return Transcript(
            text=text,
            language=whisper_language(language or self.language) or "ar",
            seconds=time.monotonic() - started,
            audio_seconds=audio.size / 16000,
        )


def whisper_cache_dirs(name: str) -> list[Path]:
    """Where faster-whisper keeps a model, which is not our models folder."""
    home = Path.home()
    roots = [home / ".cache" / "huggingface" / "hub"]
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA")
        if local:
            roots.append(Path(local) / "huggingface" / "hub")
    return [root / f"models--Systran--faster-whisper-{name}" for root in roots]


def model_present(choice: ModelChoice, models_dir: Path) -> bool:
    """Whether the model is on this machine, wherever it lives.

    Whisper models are fetched by faster-whisper into its own cache, so saying
    "not downloaded" because our folder is empty would be a lie in the one
    place a person looks to decide what to download.
    """
    local = Path(models_dir) / choice.filename
    if local.exists() and local.stat().st_size > 0:
        return True
    if choice.engine == "whisper":
        return any(path.exists() for path in whisper_cache_dirs(choice.name))
    return False


def ensure_model(choice: ModelChoice, models_dir: Path, on_progress=None) -> Path:
    """Fetch a model the catalog names, with real megabytes rather than a spinner."""
    import urllib.request

    models_dir = Path(models_dir)
    models_dir.mkdir(parents=True, exist_ok=True)
    target = models_dir / choice.filename
    if target.exists() and target.stat().st_size > 1024:
        return target
    if not choice.url:
        raise RuntimeError(f"{choice.name} has no download URL; it comes from the whisper package")
    part = target.with_suffix(target.suffix + ".part")
    total = 0
    with urllib.request.urlopen(choice.url, timeout=120) as response:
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
    if total and part.stat().st_size != total:
        raise RuntimeError("the model download was incomplete")
    part.replace(target)
    return target


def _words_from_output(output: str) -> str:
    """transcribe-cli prints [start -> end] word lines; keep the words."""
    import re

    pattern = re.compile(r"^\s*\[\s*([0-9]+(?:\.[0-9]+)?)\s*->\s*([0-9]+(?:\.[0-9]+)?)\]\s*(.+?)\s*$")
    lines = output.splitlines()
    # The segment line and the word lines look the same; the "words: N" marker
    # says where the per-word block starts, and only that block is wanted or
    # every sentence would be doubled.
    marker = next((i for i, line in enumerate(lines) if line.strip().lower().startswith("words:")), None)
    block = lines[marker + 1 :] if marker is not None else lines
    words = [match.group(3) for line in block if (match := pattern.match(line))]
    if words:
        return " ".join(words).strip()
    if marker is not None:
        header = [match.group(3) for line in lines[:marker] if (match := pattern.match(line))]
        if header:
            return header[0].strip()
    return output.strip()
