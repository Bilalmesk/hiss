"""Acting on his PC, and the three rules that make it trustable.

Five actions and no more in v1: focus a window, open an app, read the screen and
say what is on it, click a control by name, type into a field.

The rules, which are the whole reason this file exists:

1. Every action cites the control it acts on, taken from the screen tree that
   was actually read. There are no coordinates here and nothing is invented; if
   the control is not in the tree, the answer is "I could not find it".
2. Every action states what it expects to happen, and the result is checked
   against the screen afterwards. A plan that did not do what it said stops.
3. Approval ships with the first action, and it is a UI event rather than
   something the model can call. It is bound to the exact payload, so a changed
   payload asks again, and an irreversible action shows the exact words.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from dataclasses import dataclass
from typing import Callable, Protocol

from .screen.tree import Control, Snapshot


# A click is reversible unless the control's own name says it leaves the machine
# or destroys something. Typing is always reversible: text can be undone, and a
# dialog that calls typing irreversible teaches him to press yes without reading.
DESTRUCTIVE = (
    "delete",
    "remove",
    "erase",
    "format",
    "uninstall",
    "send",
    "submit",
    "buy",
    "pay",
    "purchase",
    "confirm order",
    "transfer",
    "\u062d\u0630\u0641",
    "\u0625\u0631\u0633\u0627\u0644",
    "\u0627\u0634\u062a\u0631",
    "\u062f\u0641\u0639",
)


def classify_click(name: str) -> tuple[str, str, str]:
    """A click asks first, and the interface says why.

    There is no undo for a click: the control's name is all there is to go on,
    and a name can be wrong (Save that overwrites a file), missing (an unnamed
    icon on a dialog) or in a language not listed here. So the cautious class
    is the default, not the convenient one, and each case carries its reason.
    """
    lowered = (name or "").strip().lower()
    if not lowered:
        return (
            Safety.IRREVERSIBLE,
            "this control has no name, so I cannot tell what it does",
            "unnamed",
        )
    for word in DESTRUCTIVE:
        if word in lowered:
            return (
                Safety.IRREVERSIBLE,
                f"the control is called \u201c{name}\u201d, which destroys something",
                "destructive",
            )
    # The reason is the uncertainty, not only the lack of an undo: it is asking
    # because it does not know what this control does. "A click cannot be
    # undone" is true and is not why.
    return (
        Safety.IRREVERSIBLE,
        "I do not know what this does, and a click cannot be undone",
        "unknown",
    )


class Safety:
    SAFE = "safe"                  # runs, and is listed in the transcript
    REVERSIBLE = "reversible"      # runs, and offers an undo
    IRREVERSIBLE = "irreversible"  # stops, and shows exactly what will happen


@dataclass(frozen=True)
class Action:
    kind: str                      # focus_window | open_app | read_screen | click_control | type_text
    target: str = ""               # a window title, an app, or the name of a control
    text: str = ""                 # what to type

    def describe(self) -> str:
        if self.kind == "focus_window":
            return f"Focus the window \u201c{self.target}\u201d"
        if self.kind == "open_app":
            return f"Open {self.target}"
        if self.kind == "read_screen":
            return "Read the focused window and say what is on it"
        if self.kind == "click_control":
            return f"Click the control \u201c{self.target}\u201d"
        if self.kind == "type_text":
            return f"Type \u201c{self.text}\u201d"
        return f"{self.kind} {self.target}"


@dataclass
class Plan:
    action: Action
    expectation: str
    safety: str = Safety.SAFE
    control: Control | None = None
    payload: str = ""
    reason: str = ""
    # A code for the same reason, so the interface can say it in his language
    # instead of translating an English sentence at the last moment.
    reason_code: str = ""
    # Where it looked, which is half of what a "could not find" has to say.
    where: str = ""

    def fingerprint(self) -> str:
        body = json.dumps(
            {
                "kind": self.action.kind,
                "target": self.action.target,
                "text": self.action.text,
                "payload": self.payload,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        return hashlib.sha256(body.encode("utf-8")).hexdigest()


@dataclass
class Result:
    ok: bool
    message: str
    detail: str = ""
    # What happened, as a code the interface can say in either language.
    code: str = ""
    where: str = ""
    target: str = ""


class Driver(Protocol):
    def snapshot(self) -> Snapshot: ...
    def focus_window(self, title: str) -> bool: ...
    def open_app(self, name: str) -> bool: ...
    def click(self, control: Control) -> bool: ...
    def type_text(self, text: str) -> bool: ...


def find_control(snapshot: Snapshot, name: str) -> Control | None:
    """The control the plan cites, by name, from the tree that was read.

    Exact match first, then a single unambiguous substring match. Two candidates
    is the same as none: guessing which button was meant is how an assistant
    clicks Delete when it meant Save.
    """
    wanted = (name or "").strip().lower()
    if not wanted:
        return None
    exact = [c for c in snapshot.controls if c.name.strip().lower() == wanted]
    if len(exact) == 1:
        return exact[0]
    partial = [c for c in snapshot.controls if wanted in c.name.strip().lower()]
    if len(partial) == 1:
        return partial[0]
    return None


def plan_action(action: Action, snapshot: Snapshot, undo_available: bool = False) -> Plan:
    """Turn an action into a plan: what will be done, and what should follow."""
    if action.kind == "focus_window":
        return Plan(action, f"the window title contains \u201c{action.target}\u201d", Safety.SAFE,
                    payload=action.target, where=snapshot.window or "")
    if action.kind == "open_app":
        return Plan(action, f"a window belonging to {action.target} is focused", Safety.SAFE,
                    payload=action.target, where=snapshot.window or "")
    if action.kind == "read_screen":
        return Plan(action, "the focused window's controls are read", Safety.SAFE)
    if action.kind == "click_control":
        control = find_control(snapshot, action.target)
        if control is None:
            return Plan(
                action,
                "the control could not be found",
                Safety.SAFE,
                control=None,
                where=snapshot.window or "",
            )
        safety, reason, code = classify_click(control.name)
        return Plan(
            action,
            f"the screen changes after clicking \u201c{control.name}\u201d",
            safety,
            control=control,
            payload=f"{control.name}|{control.role}",
            reason=reason,
            reason_code=code,
            where=snapshot.window or "",
        )
    if action.kind == "type_text":
        # Reversible only because there is a real undo: Ctrl+Z in the same
        # window, checked afterwards. If the driver cannot undo, it is not
        # reversible and it asks like everything else.
        if undo_available:
            return Plan(action, "the typed text appears in the focused window", Safety.REVERSIBLE,
                        payload=action.text, reason="you can undo this with Ctrl+Z",
                        reason_code="undo", where=snapshot.window or "")
        return Plan(action, "the typed text appears in the focused window", Safety.IRREVERSIBLE,
                    payload=action.text, reason="this driver cannot undo typing, so I am asking first",
                    reason_code="no_undo", where=snapshot.window or "")
    return Plan(action, "unknown action", Safety.IRREVERSIBLE)


def verify(plan: Plan, before: Snapshot, after: Snapshot) -> tuple[bool, str]:
    """Did what the plan said would happen, happen?"""
    kind = plan.action.kind
    if kind == "focus_window":
        ok = plan.action.target.lower() in (after.window or "").lower()
        return ok, "" if ok else "the window did not change"
    if kind == "open_app":
        ok = (after.window or "") != (before.window or "") or plan.action.target.lower() in (after.window or "").lower()
        return ok, "" if ok else "no new window appeared"
    if kind == "read_screen":
        return True, ""
    if kind == "click_control":
        changed = (after.window or "") != (before.window or "") or len(after.controls) != len(before.controls)
        return changed, "" if changed else "the screen did not change after the click"
    if kind == "type_text":
        text = plan.action.text.strip()
        if not text:
            return False, "nothing to type"
        haystack = " ".join(c.name for c in after.controls) + " " + (after.window or "")
        return (text in haystack), "" if text in haystack else "the text is not in the window"
    return False, "unknown action"


_VERBS = {
    "focus": "focus_window",
    "open": "open_app",
    "read": "read_screen",
    "click": "click_control",
    "type": "type_text",
}

# The same five verbs in Arabic, because a man who speaks الدارجة reaches for
# اكتب before he reaches for type. A hint in Arabic that only taught words the
# parser did not understand would be worse than an English hint: it would make
# the app look broken in the one place he is learning to talk to it.
_ARABIC_VERBS = {
    # The five actions in the words he would actually use. Formal Arabic where
    # the formal word is what people say too (افتح، قرا، كتب، ضغط، جيب), and
    # Darija where it is not (شوف، دق).
    "ركز": "focus_window",
    "جيب": "focus_window",
    "هات": "focus_window",
    "افتح": "open_app",
    "فتح": "open_app",
    "اقرا": "read_screen",
    "قرا": "read_screen",
    "شوف": "read_screen",
    "اضغط": "click_control",
    "ضغط": "click_control",
    "انقر": "click_control",
    # Judgement, not evidence: "دق على" is common for pressing a button and it
    # names one thing we can do, but this one was added on a judgement call
    # rather than on a measurement. If a press ever goes somewhere he did not
    # mean, read this comment first.
    "دق": "click_control",
    "اكتب": "type_text",
    "كتب": "type_text",
}

# Deliberately absent, with the reason, because the next person who thinks the
# parser should be more helpful will otherwise add them:
#   دير ("do") - the commonest verb in the language, and it names no action we
#                can perform. Mapping it to the nearest one is the guess this
#                whole design exists to prevent.
#   حط ("put") - "حط هذا النص" is typing and "حط النافذة هنا" is moving a
#                window, which we cannot do. Same three words.
#   سير ("go") - names nothing here.
#   حل - right for a door or a bottle, not for opening an app.
#   كليكي - borrowed from French, and not what a man says when he tells an
#                assistant to press Save.
# An unknown verb returns None; a test keeps it that way.

# What Arabic puts between a verb and its object, and what a person types by
# habit: "اضغط على Save", "ركّز على Notepad".
_ARABIC_PARTICLES = ("على", "في", "الى")


def _fold_arabic(text: str) -> str:
    """One spelling per letter, so ركّز and ركز and رَكّز are the same verb."""
    from .audio.asr import strip_tashkeel

    text = strip_tashkeel(text or "")
    table = {
        "\u0623": "\u0627",  # أ
        "\u0625": "\u0627",  # إ
        "\u0622": "\u0627",  # آ
        "\u0649": "\u064a",  # ى
        "\u0629": "\u0647",  # ة
        "\u0640": "",        # ـ
    }
    return "".join(table.get(ch, ch) for ch in text)


def parse(text: str) -> Action | None:
    """The five actions, in the words a person would type.

    Deliberately not a natural-language parser: v1 understands five verbs and
    says so. A half-understood sentence is exactly the kind of guess that makes
    an assistant dangerous.
    """
    text = (text or "").strip()
    if not text:
        return None
    verb, _, rest = text.partition(" ")
    verb = verb.lower()
    rest = rest.strip()
    kind = _VERBS.get(verb)
    if kind is None:
        folded = _fold_arabic(verb)
        kind = _ARABIC_VERBS.get(folded)
        if kind is None:
            return None
        # "اضغط على Save" is how a person says it. Typing is the exception:
        # there the rest is the exact text, and stripping a word out of it would
        # change what he asked to be written.
        if kind != "type_text":
            head, _, tail = rest.partition(" ")
            if _fold_arabic(head) in {_fold_arabic(word) for word in _ARABIC_PARTICLES}:
                rest = tail.strip()
    if kind == "read_screen":
        return Action(kind)
    if kind == "type_text":
        return Action(kind, text=rest) if rest else None
    return Action(kind, target=rest) if rest else None


class Approval:
    """Approval as a UI event, bound to the exact payload.

    The callback is the window's dialog. Nothing here is reachable by a model:
    it is only called by code that is about to act.
    """

    def __init__(self, ask: Callable[[Plan], bool] | None = None):
        self.ask = ask
        self._approved: set[str] = set()

    def request(self, plan: Plan) -> bool:
        if plan.safety == Safety.SAFE:
            return True
        if plan.safety == Safety.REVERSIBLE and self.ask is None:
            return True
        fingerprint = plan.fingerprint()
        if fingerprint in self._approved:
            return True
        if self.ask is None:
            return False
        allowed = bool(self.ask(plan))
        if allowed:
            self._approved.add(fingerprint)
        return allowed


class Actor:
    """Runs one plan at a time, and stops when the screen disagrees with it."""

    def __init__(self, driver: Driver, approval: Approval | None = None):
        self.driver = driver
        self.approval = approval or Approval()
        self.log: list[str] = []
        # The plan the last run was made from, so the interface can say where
        # it looked when it could not find something.
        self.last_plan: Plan | None = None

    def run(self, action: Action) -> Result:
        before = self.driver.snapshot()
        plan = plan_action(action, before, undo_available=hasattr(self.driver, "undo"))
        self.last_plan = plan
        if action.kind == "click_control" and plan.control is None:
            return Result(
                False,
                f"I could not find \u201c{action.target}\u201d in the window",
                code="not_found",
                where=plan.where,
                target=action.target,
            )
        if not self.approval.request(plan):
            return Result(False, f"not approved: {action.describe()}")
        try:
            done = self._perform(action, plan)
        except Exception as exc:  # pragma: no cover - platform trouble
            return Result(False, f"{action.describe()} failed: {exc}")
        if not done:
            return Result(False, f"{action.describe()} did not happen")
        after = self.driver.snapshot()
        if action.kind == "type_text" and hasattr(self.driver, "text_in_window"):
            # A document's text is in its value, not in the name of a control.
            typed = action.text.strip()
            readable = self.driver.text_in_window() or ""
            ok = bool(typed) and typed in readable
            reason = "" if ok else "the text is not in the window"
        else:
            ok, reason = verify(plan, before, after)
        self.log.append(f"{action.describe()} -> {'ok' if ok else 'unexpected: ' + reason}")
        if not ok:
            # It acted and the screen did not agree. Saying which control it
            # pressed and that nothing changed is the whole useful report.
            code = "no_change" if action.kind == "click_control" else "failed"
            return Result(
                False,
                f"{action.describe()}: {reason}",
                detail=reason,
                code=code,
                where=plan.where,
                target=(plan.control.name if plan.control is not None else action.target),
            )
        return Result(
            True,
            f"{action.describe()}: done",
            detail=plan.reason,
            code="done",
            where=plan.where,
            target=(plan.control.name if plan.control is not None else action.target),
        )

    def _perform(self, action: Action, plan: Plan) -> bool:
        if action.kind == "focus_window":
            return self.driver.focus_window(action.target)
        if action.kind == "open_app":
            return self.driver.open_app(action.target)
        if action.kind == "read_screen":
            return True
        if action.kind == "click_control":
            return self.driver.click(plan.control)
        if action.kind == "type_text":
            return self.driver.type_text(action.text)
        return False


class WindowsDriver:
    """The real one, through UI Automation: the same tree the screen pane reads.

    `window` pins the driver to one window by title. Left empty it follows the
    focused window, which is what the app does; pinned, it is what a test needs
    on a machine where something else owns the focus.
    """

    def __init__(self, window: str | None = None):
        self.window = window

    def snapshot(self) -> Snapshot:
        from .screen import reader

        return reader.read(window=self.window)

    def focus_window(self, title: str) -> bool:
        import uiautomation as auto

        window = auto.WindowControl(searchDepth=1, SubName=title)
        if not window.Exists(0.6, 0.3):
            return False
        window.SetActive()
        window.SetFocus()
        return True

    def open_app(self, name: str) -> bool:
        if not name.strip():
            return False
        try:
            if sys.platform == "win32":
                subprocess.Popen(f'start "" "{name}"', shell=True)
            else:
                subprocess.Popen([name])
            return True
        except Exception:
            return False

    def _element(self, name: str):
        """The element behind a control, found by name inside the window."""
        import uiautomation as auto

        root = auto.WindowControl(searchDepth=1, SubName=self.window) if self.window else None
        if root is not None and not root.Exists(0.5, 0.2):
            return None
        search = root if root is not None else auto.GetFocusedControl().GetTopLevelControl()
        if search is None:
            return None
        element = search.Control(searchFromControl=search, Name=name)
        return element if element.Exists(0.5, 0.2) else None

    def click(self, control: Control | None) -> bool:
        if control is None:
            return False
        element = self._element(control.name)
        if element is None:
            return False
        element.Click(simulateMove=False)
        return True

    def type_text(self, text: str) -> bool:
        """Type into the window this driver is pointed at, not wherever focus is."""
        import uiautomation as auto

        if self.window:
            root = auto.WindowControl(searchDepth=1, SubName=self.window)
            if not root.Exists(0.5, 0.2):
                return False
            root.SendKeys(text, waitTime=0.02)
            return True
        auto.SendKeys(text, waitTime=0.02)
        return True

    def undo(self) -> bool:
        """Ctrl+Z in the window this driver is pointed at, so reversible is real."""
        import uiautomation as auto

        if self.window:
            root = auto.WindowControl(searchDepth=1, SubName=self.window)
            if not root.Exists(0.5, 0.2):
                return False
            root.SendKeys("{Ctrl}z", waitTime=0.05)
            return True
        auto.SendKeys("{Ctrl}z", waitTime=0.05)
        return True

    def text_in_window(self) -> str:
        """Everything readable in the window: control names and their values."""
        import uiautomation as auto

        root = auto.WindowControl(searchDepth=1, SubName=self.window) if self.window else None
        if root is None or not root.Exists(0.5, 0.2):
            return ""
        parts = []
        for control in root.GetChildren():
            try:
                parts.append(control.Name or "")
            except Exception:
                continue
            try:
                value = control.GetValuePattern().Value
                if value:
                    parts.append(value)
            except Exception:
                pass
        return " ".join(parts)
