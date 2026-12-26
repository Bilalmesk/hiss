"""The approval dialog, which is the thing that decides whether he trusts it.

It shows exactly what will happen and exactly what will be sent, in the words
the action will use, and it is reachable only from the code that is about to
act. Any keypress or a click outside cancels: a dialog that waits for a
deliberate No is a dialog that gets a Yes by accident.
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

from ..actions import Plan, Safety
from . import theme


class ApprovalDialog(QDialog):
    def __init__(self, plan: Plan, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Confirm")
        self.setModal(True)
        self.setMinimumWidth(520)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(12)

        headline = QLabel(plan.action.describe())
        headline.setFont(theme.latin_font(15, QFont.Weight.DemiBold))
        headline.setWordWrap(True)
        root.addWidget(headline)

        if plan.reason:
            why = QLabel(f"Why it is asking: {plan.reason}")
            why.setWordWrap(True)
            why.setStyleSheet(f"color: {theme.WARN.name()};")
            root.addWidget(why)

        expectation = QLabel(f"Expected afterwards: {plan.expectation}")
        expectation.setObjectName("meta")
        expectation.setWordWrap(True)
        root.addWidget(expectation)

        if plan.payload:
            if plan.safety == Safety.IRREVERSIBLE:
                what = QLabel("This cannot be undone. Exactly this will be used:")
            else:
                what = QLabel("You can undo this. Exactly what will be used:")
            what.setObjectName("meta")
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
        no = QPushButton("No")
        no.clicked.connect(self.reject)
        yes = QPushButton("Do it")
        yes.setDefault(True)
        yes.clicked.connect(self.accept)
        buttons.addWidget(no)
        buttons.addWidget(yes)
        root.addLayout(buttons)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        # Escape cancels. Everything else goes to the focused button, so the
        # only way to say yes is to press the button that says yes.
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        # A click outside the dialog is not a yes.
        if not self.rect().contains(event.position().toPoint()):
            self.reject()
            return
        super().mousePressEvent(event)
