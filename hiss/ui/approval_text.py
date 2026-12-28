"""The approval step, in his two languages: three sentences and no more.

The question, the done, and the could-not-find. Each one names the control,
because a sentence that names the mechanism ("a click cannot be undone")
describes the app's insides while the person is trying to decide about their own
screen. The yes button carries the verb of the question: Press it, Type it, Open
it, Bring it forward - never a generic one, which would put the mechanism back
in the sentence.

Formal Arabic, not الدارجة, and that is a decision with a reason: the voice is
trained on فصحى and reads الدارجة poorly, which is measured. A Darija line would
read well and sound wrong, which is the worst of both. It changes the day there
is a voice that can carry the dialect.
"""

from __future__ import annotations

APPROVAL = {
    "en": {
        "title": "Confirm",
        "press": "Press \u201c{name}\u201d in {where}",
        "press_no_where": "Press \u201c{name}\u201d",
        "type": "Type this into {where}:",
        "type_no_where": "Type this into the window in front:",
        "open_app": "Open {app}",
        "focus": "Bring \u201c{window}\u201d to the front",
        "why_destructive": "The button is called \u201c{name}\u201d, and that removes something.",
        "why_unnamed": "This control has no name, so I cannot tell what it does.",
        "why_unknown": "I do not know what this does, and a click cannot be undone.",
        "why_undo": "You can undo this with Ctrl+Z.",
        "why_no_undo": "I cannot undo typing here, so I am asking first.",
        "expected": "Expected afterwards: {expectation}",
        "expected_click": "the screen changes after pressing \u201c{name}\u201d",
        "expected_type": "the text appears in the window",
        "expected_open": "a {app} window is in front",
        "expected_focus": "the window title contains \u201c{window}\u201d",
        "expected_read": "the window's controls are read",
        "cannot_undo": "This cannot be undone. Exactly this will be used:",
        "can_undo": "You can undo this. Exactly what will be used:",
        "not_now": "Not now",
        "yes_press": "Press it",
        "yes_type": "Type it",
        "yes_open": "Open it",
        "yes_focus": "Bring it forward",
        "done_press": "Done: pressed \u201c{name}\u201d in {where}.",
        "done_press_no_where": "Done: pressed \u201c{name}\u201d.",
        "done_type": "Done: typed into {where}.",
        "done_open": "Done: opened {app}.",
        "done_focus": "Done: brought \u201c{window}\u201d to the front.",
        "not_found": "I could not find \u201c{name}\u201d in {where}.",
        "not_found_no_where": "I could not find \u201c{name}\u201d in the window in front.",
        "no_change": "I pressed \u201c{name}\u201d, but the screen did not change.",
        "failed": "It did not happen: {reason}.",
    },
    "ar": {
        "title": "تأكيد",
        "press": "سأضغط «{name}» في {where}",
        "press_no_where": "سأضغط «{name}»",
        "type": "سأكتب هذا النص في {where}:",
        "type_no_where": "سأكتب هذا النص في النافذة التي أمامك:",
        "open_app": "سأفتح {app}",
        "focus": "سأجلب «{window}» إلى الأمام",
        "why_destructive": "الزر اسمه «{name}»، وهذا يزيل شيئًا.",
        "why_unnamed": "هذا العنصر بلا اسم، فلا أعرف ماذا يفعل.",
        "why_unknown": "لا أعرف ماذا يفعل هذا، ولا يمكن التراجع عن الضغط.",
        "why_undo": "يمكنك التراجع عن هذا بـ Ctrl+Z.",
        "why_no_undo": "لا أستطيع التراجع عن الكتابة هنا، لذلك أسأل أولًا.",
        "expected": "المتوقع بعد ذلك: {expectation}",
        "expected_click": "أن تتغير الشاشة بعد الضغط على «{name}»",
        "expected_type": "أن يظهر النص في النافذة",
        "expected_open": "أن تكون نافذة {app} في المقدمة",
        "expected_focus": "أن يحتوي عنوان النافذة «{window}»",
        "expected_read": "أن تُقرأ عناصر النافذة",
        "cannot_undo": "لا يمكن التراجع عن هذا. هذا بالضبط ما سيُستخدم:",
        "can_undo": "يمكنك التراجع عن هذا. هذا بالضبط ما سيُستخدم:",
        "not_now": "ليس الآن",
        "yes_press": "اضغطه",
        "yes_type": "اكتبه",
        "yes_open": "افتحه",
        "yes_focus": "قدّمه",
        "done_press": "تم: ضغطت «{name}» في {where}.",
        "done_press_no_where": "تم: ضغطت «{name}».",
        "done_type": "تم: كتبت في {where}.",
        "done_open": "تم: فتحت {app}.",
        "done_focus": "تم: جلبت «{window}» إلى الأمام.",
        "not_found": "لم أجد «{name}» في {where}.",
        "not_found_no_where": "لم أجد «{name}» في النافذة التي أمامك.",
        "no_change": "ضغطت «{name}»، لكن الشاشة لم تتغير.",
        "failed": "لم يحدث: {reason}.",
    },
}


def _sentence(lang: str, key: str, **fields) -> str:
    table = APPROVAL.get(lang) or APPROVAL["en"]
    template = table.get(key) or APPROVAL["en"].get(key, key)
    try:
        return template.format(**fields)
    except (KeyError, IndexError):
        return template


def _control_name(plan) -> str:
    if getattr(plan, "control", None) is not None:
        return plan.control.name
    return getattr(plan.action, "target", "")


def question(lang: str, plan) -> str:
    """What will happen, naming the control and the window it is in."""
    kind = plan.action.kind
    where = getattr(plan, "where", "") or ""
    if kind == "click_control":
        name = _control_name(plan)
        return _sentence(lang, "press", name=name, where=where) if where else _sentence(
            lang, "press_no_where", name=name
        )
    if kind == "type_text":
        return _sentence(lang, "type", where=where) if where else _sentence(lang, "type_no_where")
    if kind == "open_app":
        return _sentence(lang, "open_app", app=plan.action.target)
    if kind == "focus_window":
        return _sentence(lang, "focus", window=plan.action.target)
    return plan.action.describe()


def expectation(lang: str, plan) -> str:
    """What should be true afterwards, in his words rather than the plan's."""
    kind = plan.action.kind
    if kind == "click_control":
        return _sentence(lang, "expected_click", name=_control_name(plan))
    if kind == "type_text":
        return _sentence(lang, "expected_type")
    if kind == "open_app":
        return _sentence(lang, "expected_open", app=plan.action.target)
    if kind == "focus_window":
        return _sentence(lang, "expected_focus", window=plan.action.target)
    if kind == "read_screen":
        return _sentence(lang, "expected_read")
    return plan.expectation


def shows_payload(plan) -> bool:
    """Only typing has something worth showing word for word.

    For a click the question already names the control; the plan's payload is an
    internal fingerprint, and showing "Save|Button" to a person is the mechanism
    leaking into the sentence.
    """
    return plan.action.kind == "type_text" and bool(plan.payload)


def reason(lang: str, plan) -> str:
    """Why it is asking: the uncertainty and the stakes, in one line."""
    code = getattr(plan, "reason_code", "") or ""
    key = {
        "destructive": "why_destructive",
        "unnamed": "why_unnamed",
        "unknown": "why_unknown",
        "undo": "why_undo",
        "no_undo": "why_no_undo",
    }.get(code)
    if key is None:
        return getattr(plan, "reason", "")
    return _sentence(lang, key, name=_control_name(plan))


def yes(lang: str, plan) -> str:
    """The yes carries the verb of the question, never a generic one."""
    key = {
        "click_control": "yes_press",
        "type_text": "yes_type",
        "open_app": "yes_open",
        "focus_window": "yes_focus",
    }.get(plan.action.kind, "yes_press")
    return _sentence(lang, key)


def outcome(lang: str, result, plan=None) -> str:
    """What it says afterwards: the done, the could-not-find, or the no-change."""
    code = getattr(result, "code", "") or ""
    where = getattr(result, "where", "") or ""
    name = getattr(result, "target", "") or ""
    kind = getattr(getattr(plan, "action", None), "kind", "") or getattr(result, "kind", "")
    if code == "not_found":
        return _sentence(lang, "not_found", name=name, where=where) if where else _sentence(
            lang, "not_found_no_where", name=name
        )
    if code == "no_change":
        return _sentence(lang, "no_change", name=name)
    if code == "done":
        if kind == "click_control":
            return _sentence(lang, "done_press", name=name, where=where) if where else _sentence(
                lang, "done_press_no_where", name=name
            )
        if kind == "type_text":
            return _sentence(lang, "done_type", where=where)
        if kind == "open_app":
            return _sentence(lang, "done_open", app=name)
        if kind == "focus_window":
            return _sentence(lang, "done_focus", window=name)
    if code == "failed":
        return _sentence(lang, "failed", reason=getattr(result, "detail", "") or getattr(result, "message", ""))
    return getattr(result, "message", "")


def speakable(lang: str, result, plan=None) -> str | None:
    """The line to say out loud, or None when there is nothing worth saying.

    Reading the screen is answered by the screen's contents, not by a sentence,
    so that one stays silent. Everything else gets said, including a safe action
    that ran without asking: silence would leave him wondering whether it heard
    him at all.
    """
    kind = getattr(getattr(plan, "action", None), "kind", "")
    if kind not in ("click_control", "type_text", "open_app", "focus_window"):
        return None
    code = getattr(result, "code", "") or ""
    if code not in ("done", "not_found", "no_change"):
        return None
    sentence = outcome(lang, result, plan)
    return sentence or None
