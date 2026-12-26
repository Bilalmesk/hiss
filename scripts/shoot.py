#!/usr/bin/env python3
"""Render the real window to a PNG, without a display.

Used to produce docs/hiss.png: same window, same workers, same models as
`python run.py`, just grabbed by Qt instead of by a screen capture. Point it at
files with --mic and --camera on a machine with no devices.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from hiss.app import parse_args  # noqa: E402
from hiss.ui.strings import Text, pick  # noqa: E402
from hiss.ui.theme import STYLESHEET  # noqa: E402
from hiss.ui.window import MainWindow  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="docs/hiss.png")
    parser.add_argument("--after", type=float, default=14.0, help="seconds to let the senses run")
    parser.add_argument("--size", default="1320x820")
    known, rest = parser.parse_known_args()
    settings = parse_args(rest)
    width, height = (int(value) for value in known.size.split("x"))

    app = QApplication(sys.argv[:1])
    app.setStyleSheet(STYLESHEET)
    text = Text(pick(settings.ui_lang))
    if text.rtl:
        from PySide6.QtCore import Qt

        app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

    window = MainWindow(settings, text)
    window.resize(width, height)
    window.show()

    def shoot() -> None:
        target = Path(known.out)
        target.parent.mkdir(parents=True, exist_ok=True)
        image = window.grab()
        image.save(str(target))
        print(f"saved {target} ({image.width()}x{image.height()})")
        for worker in window._workers:
            worker.stop()
        app.quit()

    QTimer.singleShot(int(known.after * 1000), shoot)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
