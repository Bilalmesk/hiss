"""Settings that survive a restart.

Everything a person can choose in the window lives in one JSON file in the
user's own data folder, written the moment it changes. A setting that looks
chosen and is gone next launch is worse than no setting at all, so this is
deliberately boring: read once, write on every change, and fall back to the
defaults if the file is unreadable rather than refusing to start.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from .config import Settings

FILENAME = "settings.json"


@dataclass
class Stored:
    """The subset of Settings a person can change, plus where it is written."""

    model: str = "base"
    engine: str = "auto"          # auto | whisper | midad
    language: str = "auto"        # auto | ar | ar-darija | fr | en | ...
    mic: str = "default"
    camera: str = "0"
    ui_lang: str = "auto"
    wake: bool = False
    hotwords: list[str] = field(default_factory=list)
    models_dir: str = ""
    screen: str = "auto"
    remote_ears: bool = False
    remote_eyes: bool = False

    @classmethod
    def from_settings(cls, settings: Settings) -> "Stored":
        return cls(
            model=settings.asr_model,
            engine=settings.engine,
            language=settings.asr_language or "auto",
            mic=settings.mic,
            camera=settings.camera,
            ui_lang=settings.ui_lang,
            wake=settings.wake,
            models_dir=str(settings.models_dir),
            screen=settings.screen,
            remote_ears=settings.remote_ears,
            remote_eyes=settings.remote_eyes,
        )

    def apply_to(self, settings: Settings) -> Settings:
        settings.asr_model = self.model
        settings.engine = self.engine
        settings.asr_language = None if self.language in ("", "auto") else self.language
        settings.mic = self.mic
        settings.camera = self.camera
        settings.ui_lang = self.ui_lang
        settings.wake = self.wake
        settings.screen = self.screen
        settings.remote_ears = self.remote_ears
        settings.remote_eyes = self.remote_eyes
        if self.models_dir:
            settings.home = Path(self.models_dir).expanduser().parent
        return settings


class SettingsStore:
    def __init__(self, home: Path):
        self.home = Path(home)
        self.path = self.home / FILENAME
        self._values: Stored | None = None

    def load(self) -> Stored:
        if self._values is not None:
            return self._values
        values = Stored()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            known = {f.name for f in fields(Stored)}
            values = Stored(**{key: value for key, value in raw.items() if key in known})
        except FileNotFoundError:
            pass
        except Exception:
            # A corrupt file must not stop the app from opening; the defaults
            # are usable and the next save rewrites it.
            pass
        self._values = values
        return values

    def save(self, values: Stored) -> None:
        self._values = values
        self.home.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.part")
        tmp.write_text(json.dumps(asdict(values), ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def update(self, **changes) -> Stored:
        values = self.load()
        for key, value in changes.items():
            if hasattr(values, key):
                setattr(values, key, value)
        self.save(values)
        return values
