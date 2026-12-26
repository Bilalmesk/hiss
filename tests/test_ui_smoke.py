"""The window builds, takes data from all three senses, and paints.

Runs offscreen so it works on a build machine with no display, and so a
regression in the panes is caught before a screenshot is taken.
"""

from __future__ import annotations

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from hiss.config import Settings  # noqa: E402
from hiss.screen.tree import Control, Snapshot  # noqa: E402
from hiss.ui.strings import Text  # noqa: E402
from hiss.ui.window import MainWindow  # noqa: E402
from hiss.vision.detector import Box  # noqa: E402


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    yield instance


def test_window_shows_all_three_senses(app, tmp_path):
    window = MainWindow(Settings(home=tmp_path), Text("en"), autostart=False)
    window.resize(1320, 820)

    window.transcript.add_final("مرحبا، أنا حس. أسمعك الآن.", "ar", 2.4)
    window.transcript.set_partial("وأرى ما على", "ar")
    window.transcript.set_state("speaking")
    window.transcript.set_level(0.6)

    window.screen.set_snapshot(
        Snapshot(
            window="Untitled - Notepad",
            controls=[Control(depth=0, name="Text editor", role="Document", w=800, h=600)],
            backend="uia",
        )
    )

    frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    frame[:, :] = (40, 60, 80)
    image = QImage(frame.data, 1280, 720, frame.strides[0], QImage.Format.Format_BGR888).copy()
    window.room.set_frame(image, [Box("person", 0.91, 100, 80, 240, 480)])
    window.room.set_stats(24.5, 1)

    window.show()
    app.processEvents()
    shot = window.grab()
    assert shot.width() >= 1200 and shot.height() >= 700
    assert len(window.transcript._lines) == 1
    assert window.screen.tree.topLevelItemCount() == 1
    window.close()


def test_the_second_pass_replaces_only_the_last_line(app, tmp_path):
    window = MainWindow(Settings(home=tmp_path), Text("en"), autostart=False)
    window.transcript.add_final("ما حب أن أنا حسن", "ar", 2.0)
    window.transcript.add_final("هذه أول جملة", "ar", 1.5)
    window.transcript.replace_last("هذه أول جملة يسمعها")
    lines = window.transcript._lines
    assert lines[0]["text"] == "ما حب أن أنا حسن", "the earlier line must not change"
    assert lines[1]["text"] == "هذه أول جملة يسمعها"
    assert lines[1]["revised"] is True
    window.close()


def test_arabic_ui_is_right_to_left():
    assert Text("ar").rtl is True
    assert Text("ar")["ears"] == "الأذن"
    assert Text("en").rtl is False
