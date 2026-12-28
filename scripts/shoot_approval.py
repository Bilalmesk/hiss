#!/usr/bin/env python3
"""Render the approval dialog to a PNG, without a display.

    python scripts/shoot_approval.py --out docs/approval-ar.png --lang ar

The dialog is the one screen where the wording is the feature, so it is worth
looking at rather than describing: this grabs the real widget with the real
strings, in the language it will speak.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from hiss.actions import Action, plan_action  # noqa: E402
from hiss.screen.tree import Control, Snapshot  # noqa: E402
from hiss.ui.approval_dialog import ApprovalDialog  # noqa: E402
from hiss.ui.theme import STYLESHEET  # noqa: E402

SCENES = {
    "click": lambda: plan_action(
        Action("click_control", target="Save"),
        Snapshot(
            window="Untitled - Notepad",
            controls=[Control(depth=0, name="Save", role="Button"), Control(depth=0, name="Delete", role="Button")],
        ),
    ),
    "type": lambda: plan_action(
        Action("type_text", text="صباح الخير، هذا نص كتبته أنا."),
        Snapshot(window="Untitled - Notepad", controls=[Control(depth=0, name="Text Editor", role="Edit")]),
    ),
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="docs/approval.png")
    parser.add_argument("--lang", default="ar")
    parser.add_argument("--scene", default="click", choices=sorted(SCENES))
    args = parser.parse_args()

    app = QApplication(sys.argv[:1])
    app.setStyleSheet(STYLESHEET)
    dialog = ApprovalDialog(SCENES[args.scene](), None, args.lang)
    dialog.show()
    app.processEvents()
    dialog.adjustSize()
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
