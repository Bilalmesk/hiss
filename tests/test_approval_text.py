"""The approval sentences: the whole interface for the one risky feature.

Three sentences - the question, the done, the could-not-find - in both
languages. These tests exist because the wording is the product here: a
sentence that names the mechanism instead of the control reads like a terminal,
and one that offers a generic yes puts the mechanism back in the sentence.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from hiss.actions import Action, Result, Safety, classify_click, plan_action  # noqa: E402
from hiss.screen.tree import Control, Snapshot  # noqa: E402
from hiss.ui import approval_text  # noqa: E402


def snapshot(window: str = "Untitled - Notepad") -> Snapshot:
    return Snapshot(
        window=window,
        controls=[
            Control(depth=0, name="Save", role="Button"),
            Control(depth=0, name="Delete", role="Button"),
            Control(depth=0, name="", role="Button"),
        ],
    )


def click_plan(name: str = "Save", window: str = "Untitled - Notepad"):
    return plan_action(Action("click_control", target=name), snapshot(window))


def test_the_question_names_the_control_and_the_window():
    plan = click_plan()
    assert approval_text.question("en", plan) == "Press \u201cSave\u201d in Untitled - Notepad"
    assert approval_text.question("ar", plan) == "سأضغط «Save» في Untitled - Notepad"


def test_a_click_it_does_not_understand_says_so_and_says_the_stakes():
    safety, reason, code = classify_click("Save")
    assert safety == Safety.IRREVERSIBLE
    assert code == "unknown"
    assert "do not know" in reason and "cannot be undone" in reason
    plan = click_plan()
    assert approval_text.reason("en", plan) == "I do not know what this does, and a click cannot be undone."
    assert approval_text.reason("ar", plan) == "لا أعرف ماذا يفعل هذا، ولا يمكن التراجع عن الضغط."


def test_a_destructive_name_says_what_it_does():
    plan = click_plan("Delete")
    assert plan.reason_code == "destructive"
    assert approval_text.reason("en", plan) == "The button is called \u201cDelete\u201d, and that removes something."
    assert "«Delete»" in approval_text.reason("ar", plan)


def test_the_yes_carries_the_verb_of_the_question():
    assert approval_text.yes("en", click_plan()) == "Press it"
    assert approval_text.yes("ar", click_plan()) == "اضغطه"
    typing = plan_action(Action("type_text", text="hello"), snapshot())
    assert approval_text.yes("en", typing) == "Type it"
    assert approval_text.yes("ar", typing) == "اكتبه"
    opening = plan_action(Action("open_app", target="Notepad"), snapshot())
    assert approval_text.yes("en", opening) == "Open it"
    assert approval_text.yes("ar", opening) == "افتحه"
    focusing = plan_action(Action("focus_window", target="Chrome"), snapshot())
    assert approval_text.yes("en", focusing) == "Bring it forward"
    assert approval_text.yes("ar", focusing) == "قدّمه"


def test_typing_says_which_window_the_text_goes_into():
    typing = plan_action(Action("type_text", text="hello"), snapshot("New message - WhatsApp"))
    assert approval_text.question("en", typing) == "Type this into New message - WhatsApp:"
    assert approval_text.question("ar", typing) == "سأكتب هذا النص في New message - WhatsApp:"


def test_done_says_what_it_did_and_where():
    plan = click_plan()
    result = Result(True, "done", code="done", where=plan.where, target="Save")
    assert approval_text.outcome("en", result, plan) == "Done: pressed \u201cSave\u201d in Untitled - Notepad."
    assert approval_text.outcome("ar", result, plan) == "تم: ضغطت «Save» في Untitled - Notepad."


def test_could_not_find_says_where_it_looked():
    plan = plan_action(Action("click_control", target="Export"), snapshot("Untitled - Notepad"))
    result = Result(False, "not found", code="not_found", where=plan.where, target="Export")
    assert approval_text.outcome("en", result, plan) == "I could not find \u201cExport\u201d in Untitled - Notepad."
    assert approval_text.outcome("ar", result, plan) == "لم أجد «Export» في Untitled - Notepad."


def test_pressed_but_nothing_changed_is_said_plainly():
    plan = click_plan()
    result = Result(False, "unchanged", code="no_change", where=plan.where, target="Save")
    assert approval_text.outcome("en", result, plan) == "I pressed \u201cSave\u201d, but the screen did not change."
    assert approval_text.outcome("ar", result, plan) == "ضغطت «Save»، لكن الشاشة لم تتغير."


def test_reading_the_screen_is_not_read_aloud():
    plan = plan_action(Action("read_screen"), snapshot())
    result = Result(True, "done", code="done")
    assert approval_text.speakable("ar", result, plan) is None
    assert approval_text.speakable("en", Result(True, "done", code="done"), click_plan()) is not None


def test_the_dialog_renders_in_his_language():
    from PySide6.QtWidgets import QApplication, QPushButton

    app = QApplication.instance() or QApplication([])
    from hiss.ui.approval_dialog import ApprovalDialog

    plan = click_plan()
    arabic = ApprovalDialog(plan, None, "ar")
    labels = [button.text() for button in arabic.findChildren(QPushButton)]
    assert "ليس الآن" in labels
    assert "اضغطه" in labels
    assert arabic.layoutDirection().name.lower().endswith("righttoleft") or str(arabic.layoutDirection()).endswith(
        "RightToLeft"
    )
    english = ApprovalDialog(plan, None, "en")
    labels = [button.text() for button in english.findChildren(QPushButton)]
    assert "Not now" in labels and "Press it" in labels
    arabic.close()
    english.close()
    del app


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_every_sentence_is_present_in_both_languages(lang):
    table = approval_text.APPROVAL[lang]
    for key, value in approval_text.APPROVAL["en"].items():
        assert table.get(key), f"{lang} is missing {key}"
        assert table[key] != value or lang == "en" or not value.isascii(), f"{lang} {key} was left in English"


def test_the_whole_round_trip_speaks_his_language():
    """An action through the actor, then the sentence he would hear.

    This is the path the window takes: run it, then say what happened. The
    sentences are checked against a real Result rather than a hand-made one, so
    a change in the actor cannot quietly leave the interface saying nothing.
    """
    from hiss.actions import Actor, Approval
    from tests.test_actions import FakeDriver, screen

    before = screen("Untitled - Notepad", ["Save", "Delete"])
    after = screen("Untitled - Notepad", ["Save", "Delete", "Saved"])
    driver = FakeDriver([before, after])
    actor = Actor(driver, Approval(lambda plan: True))

    result = actor.run(Action("click_control", target="Save"))
    assert result.ok and result.code == "done"
    assert approval_text.outcome("en", result, actor.last_plan) == (
        "Done: pressed \u201cSave\u201d in Untitled - Notepad."
    )
    assert approval_text.outcome("ar", result, actor.last_plan) == (
        "تم: ضغطت «Save» في Untitled - Notepad."
    )
    assert approval_text.speakable("ar", result, actor.last_plan)


def test_a_control_that_is_not_there_says_where_it_looked():
    from hiss.actions import Actor, Approval
    from tests.test_actions import FakeDriver, screen

    driver = FakeDriver([screen("Untitled - Notepad", ["Save"])])
    actor = Actor(driver, Approval(lambda plan: True))
    result = actor.run(Action("click_control", target="Export"))
    assert not result.ok and result.code == "not_found"
    assert approval_text.outcome("ar", result, actor.last_plan) == (
        "لم أجد «Export» في Untitled - Notepad."
    )


def test_a_click_that_changed_nothing_says_so():
    from hiss.actions import Actor, Approval
    from tests.test_actions import FakeDriver, screen

    same = screen("Untitled - Notepad", ["Save"])
    driver = FakeDriver([same, same])
    actor = Actor(driver, Approval(lambda plan: True))
    result = actor.run(Action("click_control", target="Save"))
    assert not result.ok and result.code == "no_change"
    assert approval_text.outcome("en", result, actor.last_plan) == (
        "I pressed \u201cSave\u201d, but the screen did not change."
    )
