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
    # The decision, not what the machine has installed: CI has no Noto Sans
    # Arabic, so the stack falls back to DejaVu Sans there. What the code
    # decides is which stack it asks for, so that is what is checked.
    assert any("Arabic" in name or "Naskh" in name for name in theme.ARABIC_STACK)
    assert not any("Arabic" in name or "Naskh" in name for name in theme.LATIN_STACK)
    assert arabic_in_arabic.families() == theme.arabic_font(13).families()
    assert arabic.families() == theme.latin_font(11).families()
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


def test_the_settings_window_says_everything_in_both_languages():
    """A key present in one language and missing in the other is a bug, not a gap."""
    from hiss.ui.settings_text import NOTICE, SETTINGS

    english = SETTINGS["en"]
    arabic = SETTINGS["ar"]
    assert set(english) == set(arabic), set(english) ^ set(arabic)
    for key, value in english.items():
        assert arabic[key].strip(), f"ar is empty for {key}"
    assert NOTICE["ar"] != NOTICE["en"]
    assert "خارجي" in NOTICE["ar"]


def test_the_settings_window_builds_in_arabic_without_english_leftovers():
    app = QApplication.instance() or QApplication([])
    from PySide6.QtWidgets import QLabel, QTabWidget

    from hiss.config import Settings, default_home
    from hiss.settings_store import SettingsStore
    from hiss.ui.settings_dialog import SettingsDialog
    from hiss.ui.strings import Text

    home = default_home()
    dialog = SettingsDialog(Settings(home=home), SettingsStore(home), Text("ar"))
    tabs = dialog.findChild(QTabWidget)
    assert [tabs.tabText(i) for i in range(tabs.count())] == ["الأذن", "النماذج", "الأجهزة", "الخدمة الخارجية"]
    assert str(dialog.layoutDirection()).endswith("RightToLeft")
    labels = [label.text() for label in dialog.findChildren(QLabel) if label.text()]
    for word in ("النموذج", "المحرك", "اللغة", "كلمة التنبيه"):
        assert word in labels, f"{word} is missing from the Arabic settings window"
    dialog.close()
    del app


def test_a_note_with_no_pixel_size_is_not_drawn_one_pixel_tall():
    """A stylesheet font has size -1, and -1 + the bonus is a one-pixel line."""
    app = QApplication.instance() or QApplication([])

    from hiss.config import Settings, default_home
    from hiss.settings_store import SettingsStore
    from hiss.ui.settings_dialog import SettingsDialog
    from hiss.ui.strings import Text

    home = default_home()
    dialog = SettingsDialog(Settings(home=home), SettingsStore(home), Text("ar"))
    dialog._note(dialog.model_note, "ملاحظة")
    assert dialog.model_note.font().pixelSize() > 8, "the note was drawn at a size nobody can read"
    dialog.close()
    del app


def test_the_arabic_that_was_read_and_corrected_stays_corrected():
    """Three corrections that came from reading the render, not from a test.

    They are here so the next edit cannot quietly bring back a word that means
    the opposite, or a verb that says the audio is being thrown away.
    """
    from hiss.ui.settings_text import NOTICE, SETTINGS

    arabic = SETTINGS["ar"]
    assert "فرّغ" not in arabic["remote_ears"], "فرغ is emptying a container, not sending audio"
    assert arabic["remote_ears"].startswith("يُرسَل الصوت")
    assert "بلا مفتاح" in arabic["no_key"], "the double negative read as the opposite of what it means"
    assert "قرار يخصه" in NOTICE["ar"], "the provider's decision is his own"
    # The notice says أعلاه with its alef; it was read once as أعله, so the
    # letters are pinned here rather than the string.
    fragment = NOTICE["ar"][NOTICE["ar"].index("بالمفتاح") :][:14]
    assert [hex(ord(c)) for c in fragment][9:14] == ["0x623", "0x639", "0x644", "0x627", "0x647"]


def test_a_backend_note_is_a_sentence_for_him_and_a_record_for_later():
    """Two readers, two lines, and neither is a summary of the other."""
    from hiss.ui import backend_notes

    note = backend_notes.describe("no_a11y", "no accessibility service on this machine", "ar")
    assert note.sentence == "لا توجد خدمة وصول على هذا الجهاز، فلا أستطيع قراءة الشاشة."
    assert note.original == "no accessibility service on this machine", "the backend's words are kept exactly"
    assert "accessibility" not in note.sentence

    english = backend_notes.describe("no_a11y", "no accessibility service on this machine", "en")
    assert "accessibility" in english.sentence

    # An unknown code still shows the backend's own words rather than nothing.
    unknown = backend_notes.describe("something_new", "a brand new failure", "ar")
    assert unknown.sentence == "a brand new failure"
    assert unknown.original == "a brand new failure"


def test_the_screen_pane_shows_the_sentence_and_keeps_the_record():
    app = QApplication.instance() or QApplication([])
    from hiss.screen.tree import Snapshot
    from hiss.ui.panes import ScreenPane
    from hiss.ui.strings import Text

    pane = ScreenPane(Text("ar"))
    pane.set_snapshot(Snapshot(backend="none", note="no accessibility service on this machine", code="no_a11y"))
    assert "خدمة وصول" in pane.window_label.text()
    assert pane.diagnostics.isVisibleTo(pane), "the backend's own words are kept under the sentence"
    assert "no accessibility service on this machine" in pane.diagnostics.text()
    assert pane.diagnostics.text().startswith("قال النظام")
    del app


def test_a_real_window_title_replaces_the_note_and_hides_the_record():
    app = QApplication.instance() or QApplication([])
    from hiss.screen.tree import Snapshot
    from hiss.ui.panes import ScreenPane
    from hiss.ui.strings import Text

    pane = ScreenPane(Text("ar"))
    pane.set_snapshot(Snapshot(backend="none", note="no accessibility service on this machine", code="no_a11y"))
    pane.set_snapshot(Snapshot(backend="atspi", window="ملف جديد - Notepad", code=""))
    assert pane.window_label.text() == "ملف جديد - Notepad"
    assert not pane.diagnostics.isVisibleTo(pane)
    del app
