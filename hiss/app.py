"""Start Hiss."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import Settings
from .ui.strings import Text, pick


def parse_args(argv: list[str] | None = None) -> Settings:
    parser = argparse.ArgumentParser(
        prog="hiss",
        description="Hiss: a local assistant with ears and eyes. No cloud, no account, no key.",
    )
    parser.add_argument("--mic", default="default", help="microphone name/index, or a recording to play instead")
    parser.add_argument("--camera", default="0", help="camera index, or a video file to play instead")
    parser.add_argument("--screen", default="auto", choices=["auto", "off"], help="read the focused window")
    parser.add_argument("--wake", action="store_true", help="only answer sentences that start with حس")
    parser.add_argument("--model", default="base", help="whisper size: tiny, base, small, medium, large-v3")
    parser.add_argument("--language", default=None, help="pin the spoken language, e.g. ar or en")
    parser.add_argument("--compute", default="auto", help="auto, int8, float16 or float32")
    parser.add_argument("--ui-lang", default="auto", choices=["auto", "en", "ar"], help="interface language")
    parser.add_argument("--home", default=None, help="where models live (default: per-user data dir)")
    args = parser.parse_args(argv)

    settings = Settings(
        mic=args.mic,
        camera=args.camera,
        screen=args.screen,
        asr_model=args.model,
        asr_language=args.language,
        asr_compute=args.compute,
        ui_lang=args.ui_lang,
        wake=args.wake,
    )
    if args.home:
        settings.home = Path(args.home).expanduser()
    settings.ensure_dirs()
    return settings


def main(argv: list[str] | None = None) -> int:
    settings = parse_args(argv)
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
    window = MainWindow(settings, text)
    window.show()
    return app.exec()
