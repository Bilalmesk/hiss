"""The approval dialog, which is the thing that decides whether he trusts it.

It shows exactly what will happen and exactly what will be sent, in the words
the action will use, and it is reachable only from the code that is about to
act. Any keypress or a click outside cancels: a dialog that waits for a
deliberate No is a dialog that gets a Yes by accident.

It speaks his language rather than the app's: the question names the control and
the window, the reason names the uncertainty rather than the mechanism, and the
yes carries the verb of the question. See approval_text.py for the words and why
they are what they are.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from ..actions import Plan
from . import approval_text, theme


class ApprovalDialog(QDialog):
    def __init__(self, plan: Plan, parent=None, lang: str = "en"):
        super().__init__(parent)
        self.lang = lang
        self.setWindowTitle(approval_text._sentence(lang, "title"))
        self.setModal(True)
        self.setFixedWidth(560)
        if lang == "ar":
            self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        def wrap(label: QLabel) -> QLabel:
            """A line of text that wraps instead of being cut off.

            Arabic sits in a taller line than Latin at the same pixel size -
            Noto Sans Arabic measures 32 px at 15 px where Noto Sans measures 20
            - which is the font leaving room for its own ascenders, not a layout
            gap. The spacing is set for the Arabic case and reads as generous in
            English rather than broken in either.
            """
            label.setWordWrap(True)
            return label

        def font(size: int, weight=QFont.Weight.Normal):
            # The Arabic size bonus lives in one place, so a dialog cannot
            # quietly pick its own scale.
            return theme.text_font(lang, size, weight)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(9)
        # A fixed width, so the wrapped labels are measured at the width they
        # are drawn at. Without it they reserve a line they never use and the
        # dialog has a hole in it.

        headline = wrap(QLabel(approval_text.question(lang, plan)))
        # Arabic at the same pixel size is the smaller of the two to read: at
        # 15 px the hamza on the first word of "سأكتب" disappears into the
        # letter before it. Two pixels buys legibility where it matters most,
        # which is the first word of the sentence he has to decide about.
        headline.setFont(font(15, QFont.Weight.DemiBold))
        root.addWidget(headline)

        why = approval_text.reason(lang, plan)
        if why:
            reason = wrap(QLabel(why))
            reason.setFont(font(12))
            reason.setStyleSheet(f"color: {theme.WARN.name()};")
            root.addWidget(reason)

        expectation = wrap(
            QLabel(approval_text._sentence(lang, "expected", expectation=approval_text.expectation(lang, plan)))
        )
        expectation.setObjectName("meta")
        expectation.setFont(font(11))
        root.addWidget(expectation)

        if approval_text.shows_payload(plan):
            # The reason above already says the undo story; this label is here
            # for the words themselves, and a dialog that says "cannot be
            # undone" twice reads as nervous.
            what = wrap(QLabel(approval_text._sentence(lang, "payload_type")))
            what.setObjectName("meta")
            what.setFont(font(11))
            root.addWidget(what)
            payload = QLabel(plan.payload)
            payload.setFont(theme.mono_font(12))
            payload.setWordWrap(True)
            payload.setStyleSheet(
                f"background: #0f141c; border: 1px solid {theme.LINE.name()}; border-radius: 8px; padding: 10px;"
            )
            root.addWidget(payload)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        no = QPushButton(approval_text._sentence(lang, "not_now"))
        no.setFont(font(12, QFont.Weight.DemiBold))
        no.clicked.connect(self.reject)
        yes_button = QPushButton(approval_text.yes(lang, plan))
        yes_button.setFont(font(12, QFont.Weight.DemiBold))
        yes_button.setDefault(True)
        yes_button.clicked.connect(self.accept)
        buttons.addWidget(no)
        buttons.addWidget(yes_button)
        root.addLayout(buttons)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        # Escape cancels. Everything else goes to the focused button, so the
        # only way to say yes is to press the button that says yes.
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)
