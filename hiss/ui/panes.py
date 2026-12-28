"""The three panes: what I hear, what is on the screen, what is in the room."""

from __future__ import annotations

import html

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QFrame,
    QPushButton,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import backend_notes, theme
from .camera_view import CameraView


def is_arabic(text: str) -> bool:
    return theme.has_arabic(text)


class LevelBar(QWidget):
    """A small live meter, so it is obvious the microphone is open."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._level = 0.0
        self.setFixedSize(92, 22)

    def set_level(self, level: float) -> None:
        self._level = max(0.0, min(1.0, level))
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bars = 14
        gap = 2.0
        width = (self.width() - gap * (bars - 1)) / bars
        for index in range(bars):
            threshold = (index + 1) / bars
            height = self.height() * (0.25 + 0.75 * threshold)
            x = index * (width + gap)
            y = (self.height() - height) / 2
            active = self._level >= threshold * 0.9
            colour = theme.ACCENT if active else theme.LINE
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(colour))
            painter.drawRoundedRect(QRectF(x, y, width, height), 2, 2)


class Chip(QLabel):
    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setFont(theme.content_font(text, 11, QFont.Weight.DemiBold))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_state("idle")

    def set_state(self, state: str) -> None:
        palette = {
            "listening": (theme.ACCENT, "#0d2b28"),
            "speaking": (theme.ACCENT, "#123833"),
            "hearing": (theme.ACCENT, "#123833"),
            "thinking": (theme.WARN, "#2e2113"),
            "idle": (theme.MUTED, "#141a22"),
            "stopped": (theme.MUTED, "#141a22"),
            "error": (QColor("#f2777a"), "#2c1416"),
        }
        colour, background = palette.get(state, palette["idle"])
        self.setStyleSheet(
            f"color: {colour.name()}; background: {background}; border-radius: 8px; padding: 3px 9px;"
        )


class Pane(QFrame):
    def __init__(self, title: str, subtitle: str, text, parent=None):
        super().__init__(parent)
        self.setObjectName("panel")
        self.text = text
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 13, 16, 14)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(8)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("paneTitle")
        self.title_label.setFont(theme.content_font(title, 13, QFont.Weight.DemiBold))
        self.sub_label = QLabel(subtitle)
        self.sub_label.setObjectName("paneSub")
        self.sub_label.setFont(theme.content_font(subtitle, 12))
        header.addWidget(self.title_label)
        header.addWidget(self.sub_label)
        header.addStretch(1)
        self.header = header
        layout.addLayout(header)
        self.body = layout

    def add_header_widget(self, widget: QWidget) -> None:
        self.header.addWidget(widget)


class TranscriptPane(Pane):
    def __init__(self, text, parent=None):
        super().__init__(text["ears"], text["ears_ar"], text, parent)
        self._chip = Chip(text["listening"])
        self._level = LevelBar()
        self.add_header_widget(self._level)
        self.add_header_widget(self._chip)

        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(False)
        self.view.setFrameShape(QFrame.Shape.NoFrame)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.view.document().setDocumentMargin(2)
        self.body.addWidget(self.view, 1)

        self.partial = QLabel("")
        self.partial.setWordWrap(True)
        self.partial.setFont(theme.text_font(text.lang, 15))
        self.partial.setStyleSheet(f"color: {theme.MUTED.name()};")
        self.body.addWidget(self.partial, 0)

        self._meta = QLabel(text["transcript_empty"])
        self._meta.setObjectName("meta")
        self._meta.setFont(theme.content_font(text["transcript_empty"], 11))
        self.body.addWidget(self._meta, 0)
        self._lines: list[dict] = []

    def set_level(self, value: float) -> None:
        self._level.set_level(value)

    def set_state(self, state: str) -> None:
        self._chip.setText(self.text.get(state, state))
        self._chip.setFont(theme.content_font(self._chip.text(), 11, QFont.Weight.DemiBold))
        self._chip.set_state(state)

    def set_partial(self, value: str, language: str) -> None:
        self.partial.setText(value)
        # The live line is whatever he is saying, so its script decides the
        # font: an Arabic sentence must not be drawn in the Latin face.
        self.partial.setFont(theme.content_font(value or "ا", 15))

    def add_final(self, value: str, language: str, audio_seconds: float = 0.0) -> None:
        self._lines.append({"text": value, "lang": language, "seconds": audio_seconds, "revised": False})
        self.partial.setText("")
        self._render()

    def replace_last(self, value: str) -> None:
        """The second pass corrects the line it already showed, and only that one.

        Everything above stays exactly as it was, so the transcript does not
        jump around while he is reading it.
        """
        if not self._lines:
            return
        self._lines[-1] = {**self._lines[-1], "text": value, "revised": True}
        self._render()

    def _render(self) -> None:
        blocks = []
        for line in self._lines:
            arabic = is_arabic(line["text"])
            direction = "rtl" if arabic else "ltr"
            family = "Noto Sans Arabic, Segoe UI, sans-serif" if arabic else "Segoe UI, Inter, sans-serif"
            tag = (line["lang"] or "").upper()
            if line.get("seconds"):
                tag += f" · {line['seconds']:.1f}s"
            if line.get("revised"):
                tag += " · corrected"
            blocks.append(
                f'<div dir="{direction}" style="margin: 0 0 4px 0; font-family: {family}; '
                f'font-size: 19px; line-height: 160%; color: {theme.TEXT.name()};">'
                f"{html.escape(line['text'])}</div>"
                f'<div dir="{direction}" style="margin: 0 0 14px 0; font-size: 10px; '
                f'color: {theme.MUTED.name()};">{html.escape(tag)}</div>'
            )
        self.view.setHtml("".join(blocks))
        self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())
        count = len(self._lines)
        self._meta.setText(f"{count} {self.text['words']}" if count != 1 else f"1 {self.text['word']}")
        self._meta.setFont(theme.content_font(self._meta.text(), 11))


class ScreenPane(Pane):
    def __init__(self, text, parent=None):
        super().__init__(text["screen"], text["screen_ar"], text, parent)
        self._count = QLabel("")
        self._count.setObjectName("meta")
        self._count.setFont(theme.text_font(text.lang, 11))
        self.add_header_widget(self._count)

        self.window_label = QLabel(text["screen_empty"])
        self.window_label.setObjectName("meta")
        self.window_label.setFont(theme.text_font(text.lang, 11))
        self.window_label.setWordWrap(True)
        self.body.addWidget(self.window_label)

        # The backend's own words, kept for whoever reads the record later. It
        # is not a translation of the line above and the line above is not a
        # summary of it: one is for him, the other is the fact.
        self.diagnostics = QLabel("")
        self.diagnostics.setObjectName("meta")
        self.diagnostics.setFont(theme.text_font(text.lang, 10))
        self.diagnostics.setWordWrap(True)
        self.diagnostics.setVisible(False)
        self.body.addWidget(self.diagnostics)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(2)
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(False)
        self.tree.setIndentation(12)
        self.tree.setUniformRowHeights(True)
        self.tree.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tree.setColumnWidth(0, 108)
        self.tree.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.body.addWidget(self.tree, 1)

    def set_snapshot(self, snapshot) -> None:
        self.tree.clear()
        if snapshot.window:
            self.window_label.setText(snapshot.window)
            self.diagnostics.setVisible(False)
        elif snapshot.note:
            note = backend_notes.describe(
                getattr(snapshot, "code", ""), snapshot.note, getattr(self.text, "lang", "en")
            )
            self.window_label.setText(note.sentence)
            if note.has_original and note.original != note.sentence:
                self.diagnostics.setText(
                    f"{backend_notes.label(getattr(self.text, 'lang', 'en'))}: {note.original}"
                )
                self.diagnostics.setVisible(True)
            else:
                self.diagnostics.setVisible(False)
        # A window title comes from his own screen and may be in either script.
        self.window_label.setFont(theme.content_font(self.window_label.text(), 11))
        self.diagnostics.setFont(theme.content_font(self.diagnostics.text() or "ا", 10))
        items = []
        for control in snapshot.controls:
            item = QTreeWidgetItem([control.role, control.label])
            item.setFont(0, theme.content_font(control.role, 10))
            item.setForeground(0, QColor(theme.MUTED))
            item.setFont(1, theme.content_font(control.name, 12))
            if not control.enabled:
                item.setForeground(1, QColor(theme.MUTED))
            items.append(item)
        if items:
            self.tree.addTopLevelItems(items)
        elif snapshot.note and not getattr(snapshot, "code", "") and snapshot.note != self.window_label.text():
            placeholder = QTreeWidgetItem(["", snapshot.note])
            placeholder.setForeground(1, QColor(theme.MUTED))
            self.tree.addTopLevelItem(placeholder)
        self._count.setText(f"{len(snapshot.controls)} {self.text['controls']}")
        self._count.setFont(theme.content_font(self._count.text(), 11))


class RoomPane(Pane):
    def __init__(self, text, parent=None):
        super().__init__(text["room"], text["room_ar"], text, parent)
        self._stats = QLabel("")
        self._stats.setObjectName("meta")
        self._stats.setFont(theme.text_font(text.lang, 11))
        self.add_header_widget(self._stats)
        self.ask = QPushButton("Ask the model about this frame")
        self.ask.setVisible(False)
        self.add_header_widget(self.ask)
        self.view = CameraView()
        self.view.set_placeholder(text["room_empty"])
        self.body.addWidget(self.view, 1)
        self.answer = QLabel("")
        self.answer.setWordWrap(True)
        self.answer.setObjectName("meta")
        self.answer.setFont(theme.text_font(text.lang, 11))
        self.body.addWidget(self.answer, 0)

    def set_frame(self, image, boxes) -> None:
        self.view.set_frame(image, boxes)

    def set_stats(self, fps: float, objects: int) -> None:
        self._stats.setText(f"{fps:4.1f} {self.text['fps']} · {objects} {self.text['objects']}")
        self._stats.setFont(theme.content_font(self._stats.text(), 11))

    def set_note(self, note: str) -> None:
        self.view.set_placeholder(note)
