"""Arabic is not English at the same size, and the difference lives in one place.

The finding behind these tests: at 15 px the hamza on the first word of "سأكتب"
disappeared into the letter before it, which made the first word of an approval
question easy to misread. The glyph was fine - magnified, the mark is there - so
the fix was size, and doing it per dialog would have left the same problem in
every other Arabic string in the app. So the scale is here, and these tests keep
it from being re-decided widget by widget.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from hiss.ui import theme  # noqa: E402


def test_arabic_gets_more_pixels_than_latin():
    app = QApplication.instance() or QApplication([])
    arabic = theme.text_font("ar", 15)
    latin = theme.text_font("en", 15)
    assert arabic.pixelSize() == 15 + theme.ARABIC_BONUS
    assert latin.pixelSize() == 15
    assert theme.ARABIC_BONUS >= 2, "two pixels is what made سأكتب readable at a glance"
    del app


def test_a_font_follows_the_script_of_the_string_not_the_setting():
    """A window title from his own screen can be Arabic inside an English UI."""
    app = QApplication.instance() or QApplication([])
    arabic = theme.content_font("Untitled - Notepad", 11)
    arabic_in_arabic = theme.content_font("ملف جديد - Notepad", 11)
    assert arabic.pixelSize() == 11
    assert arabic_in_arabic.pixelSize() == 11 + theme.ARABIC_BONUS
    assert "Arabic" in arabic_in_arabic.family() or "Naskh" in arabic_in_arabic.family()
    del app


def test_has_arabic_sees_the_scripts_that_matter():
    assert theme.has_arabic("حس")
    assert theme.has_arabic("Untitled - ملاحظات")
    assert theme.has_arabic("ﻻ")  # presentation form
    assert not theme.has_arabic("Untitled - Notepad")
    assert not theme.has_arabic("")
    assert not theme.has_arabic("Café")  # accented Latin is still Latin


def test_the_panes_pick_their_font_from_what_they_show():
    app = QApplication.instance() or QApplication([])
    from hiss.ui.panes import Pane
    from hiss.ui.strings import Text

    arabic = Pane("الأذن", "Ears", Text("ar"))
    english = Pane("Ears", "أذن", Text("en"))
    assert arabic.title_label.font().pixelSize() == 13 + theme.ARABIC_BONUS
    assert arabic.sub_label.font().pixelSize() == 12
    assert english.title_label.font().pixelSize() == 13
    assert english.sub_label.font().pixelSize() == 12 + theme.ARABIC_BONUS
    del app


def test_the_approval_question_is_bigger_in_arabic():
    app = QApplication.instance() or QApplication([])
    from PySide6.QtWidgets import QLabel

    from hiss.actions import Action, plan_action
    from hiss.screen.tree import Control, Snapshot
    from hiss.ui.approval_dialog import ApprovalDialog

    plan = plan_action(
        Action("click_control", target="Save"),
        Snapshot(window="Untitled - Notepad", controls=[Control(depth=0, name="Save", role="Button")]),
    )
    sizes = {}
    for lang in ("ar", "en"):
        dialog = ApprovalDialog(plan, None, lang)
        headline = dialog.findChildren(QLabel)[0]
        sizes[lang] = headline.font().pixelSize()
        dialog.close()
    assert sizes["ar"] == sizes["en"] + theme.ARABIC_BONUS
    del app


def test_the_window_labels_that_carry_arabic_are_in_his_language():
    """The buttons he presses are his language; the verbs it parses are not."""
    app = QApplication.instance() or QApplication([])
    from hiss.ui.strings import STRINGS

    for lang in ("ar", "en"):
        for key in ("settings", "do_it", "action_placeholder"):
            assert STRINGS[lang].get(key), f"{lang} is missing {key}"
    assert STRINGS["ar"]["do_it"] != STRINGS["en"]["do_it"]
    assert "focus" in STRINGS["en"]["action_placeholder"]
    del app
