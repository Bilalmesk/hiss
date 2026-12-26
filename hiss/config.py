"""Where Hiss keeps its files, and the knobs for the two senses."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

APP_NAME = "Hiss"
APP_NAME_AR = "حس"


def default_home() -> Path:
    """Per-user data directory: models, settings, nothing else."""
    override = os.environ.get("HISS_HOME")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "Hiss"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "hiss"


@dataclass
class Settings:
    home: Path = field(default_factory=default_home)

    # Ears
    mic: str = "default"           # device name/index, or a path to an audio file
    asr_model: str = "base"        # tiny | base | small | medium | large-v3 | cohere-nano
    engine: str = "auto"           # auto | whisper | midad
    two_pass: bool = True          # live line on the fast model, corrected after
    partial_model: str = "base"    # the model behind the live line
    asr_language: str | None = None  # None lets Whisper decide, "ar"/"en" pin it
    asr_compute: str = "auto"      # auto | int8 | float16 | float32
    vad_start: float = 0.50        # speech starts above this probability
    vad_stop: float = 0.35         # ...and ends below this one
    silence_ms: int = 600          # this much quiet closes an utterance
    min_speech_ms: int = 250       # shorter than this is a cough, not a sentence
    partial_ms: int = 900          # start showing a live guess this early
    partial_window_s: float = 6.0  # never re-transcribe more than this much audio
    strip_tashkeel: bool = True    # Arabic reads better without the vowel marks
    arabic_digits: str = "western" # western (0123) or arabic (٠١٢٣)
    hotwords_file: str = ""        # names and words to bias towards; default file if empty

    # Eyes on the room
    camera: str = "0"              # device index, or a path to a video file
    detect_size: int = 640         # detector input, square
    detect_conf: float = 0.35
    detect_iou: float = 0.45
    detect_skip: int = 0           # 0 = detect every frame we can keep up with

    # Eyes on the screen
    screen: str = "auto"           # auto | off
    screen_poll_ms: int = 800
    screen_max_controls: int = 80
    screen_max_depth: int = 8

    # Remote model: off unless he turns it on, and never a silent fallback
    remote_ears: bool = False      # transcribe through the configured endpoint
    remote_eyes: bool = False      # describe frames through it

    # Wake word: حس, heard in the transcript rather than by a separate model
    wake: bool = False

    # Interface
    ui_lang: str = "auto"  # auto | en | ar

    @property
    def models_dir(self) -> Path:
        return self.home / "models"

    def ensure_dirs(self) -> None:
        self.models_dir.mkdir(parents=True, exist_ok=True)
