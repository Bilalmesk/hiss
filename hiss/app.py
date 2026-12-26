"""Start Hiss."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import Settings
from .settings_store import SettingsStore
from .ui.strings import Text, pick


def parse_args(argv: list[str] | None = None) -> tuple[Settings, SettingsStore, dict]:
    parser = argparse.ArgumentParser(
        prog="hiss",
        description="Hiss: a local assistant with ears and eyes. No cloud, no account, no key.",
    )
    parser.add_argument("--mic", default=None, help="microphone name/index, or a recording to play instead")
    parser.add_argument("--camera", default=None, help="camera index, or a video file to play instead")
    parser.add_argument("--screen", default=None, choices=["auto", "off"], help="read the focused window")
    parser.add_argument("--model", default=None, help="tiny, base, small, medium or cohere-nano")
    parser.add_argument("--engine", default=None, choices=["auto", "whisper", "midad"], help="which speech engine")
    parser.add_argument("--language", default=None, help="ar, ar-darija, fr, en, or auto")
    parser.add_argument("--compute", default=None, help="auto, int8, float16 or float32")
    parser.add_argument("--ui-lang", default=None, choices=["auto", "en", "ar"], help="interface language")
    parser.add_argument("--wake", action="store_true", default=None, help="only answer sentences that start with حس")
    parser.add_argument("--home", default=None, help="where models and settings live")
    args = parser.parse_args(argv)

    settings = Settings()
    if args.home:
        settings.home = Path(args.home).expanduser()
    store = SettingsStore(settings.home)
    store.load().apply_to(settings)

    # A flag on the command line beats a stored choice, and only the flags that
    # were actually given are applied: everything else keeps what he chose in
    # the window last time.
    explicit = {
        "mic": args.mic,
        "camera": args.camera,
        "screen": args.screen,
        "asr_model": args.model,
        "engine": args.engine,
        "asr_language": args.language,
        "asr_compute": args.compute,
        "ui_lang": args.ui_lang,
        "wake": args.wake,
    }
    for key, value in explicit.items():
        if value is not None:
            setattr(settings, key, value)
    settings.ensure_dirs()
    return settings, store, explicit


def main(argv: list[str] | None = None) -> int:
    settings, store, _ = parse_args(argv)
    text = Text(pick(settings.ui_lang))

    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from .ui.theme import STYLESHEET
    from .ui.window import MainWindow

    app = QApplication(sys.argv[:1])
    app.setApplicationName("Hiss")
    app.setStyleSheet(STYLESHEET)
    if text.rtl:
        app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    window = MainWindow(settings, text, store=store)
    window.show()
    return app.exec()
