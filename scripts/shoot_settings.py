#!/usr/bin/env python3
"""Render the settings window to a PNG, without a display.

    python scripts/shoot_settings.py --out docs/settings-ar.png --lang ar

The settings window is where he goes when something is wrong, so it is the one
surface that must not be in a language he did not choose. This grabs the real
dialog with the real strings, tab by tab.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QTabWidget  # noqa: E402

from hiss.config import Settings, default_home  # noqa: E402
from hiss.settings_store import SettingsStore  # noqa: E402
from hiss.ui.settings_dialog import SettingsDialog  # noqa: E402
from hiss.ui.strings import Text  # noqa: E402
from hiss.ui.theme import STYLESHEET  # noqa: E402

TABS = {"ears": 0, "models": 1, "devices": 2, "remote": 3}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="docs/settings.png")
    parser.add_argument("--lang", default="ar")
    parser.add_argument("--tab", default="ears", choices=sorted(TABS))
    parser.add_argument("--size", default="820x620")
    args = parser.parse_args()

    home = default_home()
    settings = Settings(home=home)
    store = SettingsStore(home)
    width, height = (int(value) for value in args.size.split("x"))

    app = QApplication(sys.argv[:1])
    app.setStyleSheet(STYLESHEET)
    dialog = SettingsDialog(settings, store, Text(args.lang))
    tabs = dialog.findChild(QTabWidget)
    if tabs is not None:
        tabs.setCurrentIndex(TABS[args.tab])
    dialog.resize(width, height)
    dialog.show()
    app.processEvents()
    target = Path(args.out)
    target.parent.mkdir(parents=True, exist_ok=True)
    image = dialog.grab()
    image.save(str(target))
    print(f"saved {target} ({image.width()}x{image.height()})")
    dialog.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
