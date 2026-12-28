"""Acting on the PC, with a fake screen.

The interesting behaviour is not "did it call the API" but the three rules: the
control has to be cited from the tree, the result is checked afterwards, and an
irreversible action cannot run without approval. All three are tested here with
no Windows and no Notepad, so they stay true when the platform code changes.
"""

from __future__ import annotations

from hiss.actions import (
    Action,
    Actor,
    Approval,
    Safety,
    find_control,
    plan_action,
    verify,
)
from hiss.screen.tree import Control, Snapshot


def screen(window: str, names: list[str]) -> Snapshot:
    return Snapshot(
        window=window,
        controls=[Control(depth=0, name=name, role="Button") for name in names],
        backend="fake",
    )


class FakeDriver:
    def __init__(self, screens: list[Snapshot]):
        self.screens = screens
        self.index = 0
        self.typed: list[str] = []
        self.clicked: list[str] = []

    def snapshot(self) -> Snapshot:
        shot = self.screens[min(self.index, len(self.screens) - 1)]
        self.index += 1
        return shot

    def focus_window(self, title: str) -> bool:
        return True

    def open_app(self, name: str) -> bool:
        return True

    def click(self, control) -> bool:
        self.clicked.append(control.name)
        return True

    def type_text(self, text: str) -> bool:
        self.typed.append(text)
        return True


def test_the_control_is_found_by_name():
    snapshot = screen("Untitled - Notepad", ["Save", "Text editor", "Close"])
    assert find_control(snapshot, "save").name == "Save"
    assert find_control(snapshot, "text edit").name == "Text editor"


def test_two_candidates_is_the_same_as_none():
    # No exact match, two partial ones: the plan cannot say which it meant.
    snapshot = screen("Mail", ["Send all", "Send later"])
    assert find_control(snapshot, "send") is None
    assert find_control(snapshot, "") is None


def test_an_exact_name_wins_over_a_longer_one():
    snapshot = screen("Mail", ["Send", "Send later"])
    assert find_control(snapshot, "send").name == "Send"


def test_clicking_something_that_is_not_there_is_refused_not_guessed():
    driver = FakeDriver([screen("Notepad", ["Save"])])
    actor = Actor(driver)
    result = actor.run(Action("click_control", target="Delete"))
    assert result.ok is False
    assert "could not find" in result.message
    assert driver.clicked == []


def test_a_click_that_changes_nothing_is_reported_as_a_failure():
    driver = FakeDriver([screen("Notepad", ["Save"]), screen("Notepad", ["Save"])])
    actor = Actor(driver, Approval(lambda plan: True))
    result = actor.run(Action("click_control", target="Save"))
    assert result.ok is False
    assert "did not change" in result.message


def test_a_click_that_changes_the_screen_passes():
    driver = FakeDriver([screen("Notepad", ["Save"]), screen("Saved", ["OK"])])
    actor = Actor(driver, Approval(lambda plan: True))
    result = actor.run(Action("click_control", target="Save"))
    assert result.ok is True
    assert driver.clicked == ["Save"]


def test_typing_is_checked_against_the_window():
    driver = FakeDriver([screen("Notepad", ["Text editor"]), screen("Notepad", ["Text editor", "hello حس"])])
    actor = Actor(driver, Approval(lambda plan: True))
    assert actor.run(Action("type_text", text="hello حس")).ok is True

    driver = FakeDriver([screen("Notepad", ["Text editor"]), screen("Notepad", ["Text editor"])])
    result = Actor(driver, Approval(lambda plan: True)).run(Action("type_text", text="hello"))
    assert result.ok is False
    assert "not in the window" in result.message


def test_focusing_a_window_is_verified_by_its_title():
    driver = FakeDriver([screen("Mail", ["Inbox"]), screen("Untitled - Notepad", ["Text editor"])])
    assert Actor(driver).run(Action("focus_window", target="Notepad")).ok is True

    driver = FakeDriver([screen("Mail", ["Inbox"]), screen("Mail", ["Inbox"])])
    result = Actor(driver).run(Action("focus_window", target="Notepad"))
    assert result.ok is False
    assert "did not change" in result.message


def test_typing_is_reversible_only_when_an_undo_exists():
    no_undo = plan_action(Action("type_text", text="hello"), screen("Notepad", []), undo_available=False)
    assert no_undo.safety == Safety.IRREVERSIBLE
    assert "cannot undo" in no_undo.reason

    with_undo = plan_action(Action("type_text", text="hello"), screen("Notepad", []), undo_available=True)
    assert with_undo.safety == Safety.REVERSIBLE
    assert "Ctrl+Z" in with_undo.reason


def test_every_click_asks_and_says_why():
    plain = plan_action(Action("click_control", target="Save"), screen("Notepad", ["Save"]))
    assert plain.safety == Safety.IRREVERSIBLE
    assert "cannot be undone" in plain.reason

    destructive = plan_action(Action("click_control", target="Delete"), screen("Notepad", ["Delete"]))
    assert destructive.safety == Safety.IRREVERSIBLE
    assert "destroys" in destructive.reason

    arabic = plan_action(Action("click_control", target="\u062d\u0630\u0641"), screen("Notepad", ["\u062d\u0630\u0641"]))
    assert arabic.safety == Safety.IRREVERSIBLE


def test_a_nameless_control_is_the_cautious_class():
    snapshot = Snapshot(window="Dialog", controls=[Control(depth=0, name="", role="Button")], backend="fake")
    # An unnamed control cannot even be cited, so it is never found, never clicked.
    plan = plan_action(Action("click_control", target=""), snapshot)
    assert plan.control is None
    assert "could not be found" in plan.expectation


def test_an_irreversible_action_needs_approval_and_a_changed_payload_asks_again():
    asked: list[str] = []

    def ask(plan) -> bool:
        asked.append(plan.payload)
        return True

    approval = Approval(ask)
    plan = plan_action(Action("type_text", text="delete everything"), screen("Notepad", []))
    assert approval.request(plan) is True
    assert approval.request(plan) is True, "the same payload is not asked twice"
    assert len(asked) == 1

    changed = plan_action(Action("type_text", text="delete something else"), screen("Notepad", []))
    assert approval.request(changed) is True
    assert len(asked) == 2, "a different payload has to be approved again"


def test_without_a_way_to_ask_an_irreversible_action_is_refused():
    approval = Approval(None)
    plan = plan_action(Action("type_text", text="format the drive"), screen("Notepad", []))
    plan.safety = Safety.IRREVERSIBLE
    assert approval.request(plan) is False


def test_safe_actions_do_not_ask():
    approval = Approval(lambda plan: False)
    assert approval.request(plan_action(Action("read_screen"), screen("Notepad", []))) is True


def test_a_plan_states_its_expectation():
    plan = plan_action(Action("focus_window", target="Notepad"), screen("Mail", []))
    assert "Notepad" in plan.expectation
    click = plan_action(Action("click_control", target="Save"), screen("Notepad", ["Save"]))
    assert click.control is not None and click.safety == Safety.IRREVERSIBLE
    assert click.reason


def test_verify_is_the_only_place_that_decides_success():
    before = screen("A", ["x"])
    after = screen("B", ["x", "y"])
    plan = plan_action(Action("focus_window", target="B"), before)
    assert verify(plan, before, after)[0] is True
    plan = plan_action(Action("focus_window", target="C"), before)
    assert verify(plan, before, after)[0] is False


def test_the_five_verbs_are_understood():
    from hiss.actions import parse

    assert parse("focus Notepad").kind == "focus_window"
    assert parse("focus Notepad").target == "Notepad"
    assert parse("open notepad").kind == "open_app"
    assert parse("read").kind == "read_screen"
    assert parse("click Save").kind == "click_control"
    assert parse("type hello حس").text == "hello حس"


def test_a_verb_without_a_target_is_not_guessed():
    from hiss.actions import parse

    assert parse("click") is None
    assert parse("type") is None
    assert parse("please do something clever") is None
    assert parse("") is None


def test_a_plan_of_safe_actions_never_opens_a_dialog():
    """The fatigue guard: if a new class starts asking, this fails."""
    asked: list[str] = []
    approval = Approval(lambda plan: (asked.append(plan.action.kind), True)[1])
    driver = FakeDriver(
        [
            screen("Mail", ["Inbox"]),
            screen("Untitled - Notepad", ["Text editor"]),
            screen("Untitled - Notepad", ["Text editor"]),
            screen("Untitled - Notepad", ["Text editor"]),
            screen("Untitled - Notepad", ["Text editor"]),
        ]
    )
    actor = Actor(driver, approval)
    assert actor.run(Action("focus_window", target="Notepad")).ok
    assert actor.run(Action("open_app", target="notepad")).ok
    assert actor.run(Action("read_screen")).ok
    assert asked == [], f"a safe action asked for approval: {asked}"


def test_the_five_verbs_work_in_arabic_too():
    """A hint in Arabic that taught words the parser did not know would be a lie."""
    from hiss.actions import parse

    assert parse("افتح notepad").kind == "open_app"
    assert parse("افتح notepad").target == "notepad"
    assert parse("اقرأ").kind == "read_screen"
    assert parse("اقرا").kind == "read_screen"
    assert parse("اضغط على Save").target == "Save", "على is what a person puts between the verb and the object"
    assert parse("اضغط Save").target == "Save"
    assert parse("ركّز على Notepad").target == "Notepad", "the shadda must not make it a different word"
    assert parse("ركز على Notepad").target == "Notepad"
    assert parse("اكتب مرحبا").kind == "type_text"
    assert parse("اكتب مرحبا").text == "مرحبا"


def test_typing_keeps_the_text_exactly_as_he_said_it():
    from hiss.actions import parse

    action = parse("اكتب في الحقل مرحبا")
    assert action.kind == "type_text"
    assert action.text == "في الحقل مرحبا", "the words to type are not a sentence to be parsed"


def test_an_arabic_word_it_does_not_know_is_not_guessed_at():
    from hiss.actions import parse

    assert parse("اشرب شاي") is None
    assert parse("نظم لي ملفاتي") is None


def test_the_darija_forms_that_were_agreed_are_understood():
    """The words he would actually say, not only the ones a textbook has."""
    from hiss.actions import parse

    assert parse("فتح notepad").kind == "open_app"
    assert parse("شوف الشاشة").kind == "read_screen"
    assert parse("ضغط على Save").target == "Save"
    assert parse("دق على Save").target == "Save", "دق على is the judgement call: it names one action"
    assert parse("جيب Notepad").target == "Notepad"
    assert parse("كتب مرحبا").text == "مرحبا"


def test_the_general_darija_verbs_are_refused_on_purpose():
    """دير and حط name no single action, so they must never reach one.

    This is a test rather than a preference because the helpful-looking change
    is to map them to the nearest action, and that is the change that presses
    something he did not ask for.
    """
    from hiss.actions import parse

    assert parse("دير شي حاجة") is None
    assert parse("حط هذا النص") is None, "putting text and moving a window are the same words"
    assert parse("سير للواجهة") is None
    assert parse("كليكي على Save") is None, "left out on purpose: not what he would say"
