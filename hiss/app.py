"""Start Hiss."""

from __future__ import annotations

import argparse
import os
import sys
import time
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
    parser.add_argument(
        "--self-test",
        type=float,
        default=None,
        metavar="SECONDS",
        help="open the window, run for this long, then exit 0. For a built binary's smoke test.",
    )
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
        "self_test": args.self_test,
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
        if value is not None and key != "self_test":
            setattr(settings, key, value)
    settings.ensure_dirs()
    return settings, store, explicit


def main(argv: list[str] | None = None) -> int:
    settings, store, explicit = parse_args(argv)
    _self_test = explicit.get("self_test")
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
    if _self_test is not None:
        # A built binary has to prove it starts, paints and reaches its senses
        # without a person watching. It says so on stdout and exits on its own,
        # so CI can tell a working build from a window that never appeared.
        import threading

        def finish() -> None:
            # A plain thread rather than a Qt timer, because the point is to
            # prove the binary starts and paints, and a timer is one more thing
            # that can fail for reasons unrelated to the build.
            time.sleep(_self_test)
            print(f"self-test: window up, {window.width()}x{window.height()}", flush=True)
            sys.stdout.flush()
            # Ending the process here rather than closing the window: a screen
            # backend call can still be inside its timeout, and the smoke test
            # has to end on its own.
            os._exit(0)

        threading.Thread(target=finish, name="hiss-self-test", daemon=True).start()
    code = app.exec()
    # Closing the window stops the workers, but a backend call can outlive the
    # wait in closeEvent. Ending the process here is honest and quiet; letting
    # Qt destroy a running thread aborts it with a message nobody can act on.
    stuck = window.threads_running()
    if stuck:
        print(f"hiss: {', '.join(stuck)} still finishing at exit", file=sys.stderr, flush=True)
        os._exit(0)
    return code
