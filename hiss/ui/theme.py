"""Colours and fonts. Dark, quiet, and legible in both scripts."""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QFontDatabase

BG = QColor("#0b0e13")
PANEL = QColor("#121821")
PANEL_SOFT = QColor("#0f141c")
LINE = QColor("#1f2937")
TEXT = QColor("#e6edf3")
MUTED = QColor("#7c8899")
ACCENT = QColor("#4fd1c5")
ACCENT_DIM = QColor("#1f6f68")
WARN = QColor("#f0a35e")
BOX = QColor("#4fd1c5")

# Arabic at the same pixel size is the smaller of the two to read. Measured
# rather than felt: at 15 px the hamza on the first word of "سأكتب" disappears
# into the letter before it, and the mark is there when magnified - the glyph is
# fine, the size is not. Two pixels is the difference between reading a sentence
# and decoding it, so every Arabic string in the interface gets it, in one place
# rather than per dialog.
ARABIC_BONUS = 2

LATIN_STACK = ["Segoe UI", "Inter", "Noto Sans", "DejaVu Sans"]
ARABIC_STACK = ["Segoe UI", "Noto Sans Arabic", "Noto Naskh Arabic", "Amiri", "DejaVu Sans"]


def _installed(families: list[str]) -> list[str]:
    available = set(QFontDatabase.families())
    chosen = [f for f in families if f in available]
    return chosen or families[-1:]


def latin_font(size: int, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    font = QFont()
    font.setFamilies(_installed(LATIN_STACK))
    font.setPixelSize(size)
    font.setWeight(weight)
    return font


def arabic_font(size: int, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    font = QFont()
    font.setFamilies(_installed(ARABIC_STACK))
    font.setPixelSize(size)
    font.setWeight(weight)
    return font


# Every block that carries Arabic: the main block, the supplement, and the two
# presentation-forms ranges, because a window title from another program can
# arrive with pre-shaped letters in it.
ARABIC_RANGES = (
    ("\u0600", "\u06ff"),
    ("\u0750", "\u077f"),
    ("\ufb50", "\ufdff"),
    ("\ufe70", "\ufeff"),
)


def has_arabic(text: str) -> bool:
    """Is this string written in Arabic? Decides the font, not the setting."""
    return any(low <= ch <= high for ch in text or "" for low, high in ARABIC_RANGES)


def content_font(text: str, size: int, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    """The font for a string, chosen by the script the string is in.

    A widget does not know what language its text will be: a window title from
    his own screen, a control name, a model's answer. Choosing by content means
    an Arabic value inside an English interface still gets the Arabic face and
    the Arabic size, which is the case that was wrong before.
    """
    if has_arabic(text):
        return arabic_font(size + ARABIC_BONUS, weight)
    return latin_font(size, weight)


def text_font(language: str | None, size: int, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    """The font for a known language, with the Arabic size bonus."""
    if (language or "").lower().startswith("ar"):
        return arabic_font(size + ARABIC_BONUS, weight)
    return latin_font(size, weight)


def mono_font(size: int) -> QFont:
    font = QFont()
    font.setFamilies(_installed(["JetBrains Mono", "Cascadia Mono", "Consolas", "DejaVu Sans Mono"]))
    font.setPixelSize(size)
    return font


STYLESHEET = f"""
QWidget {{
    background: {BG.name()};
    color: {TEXT.name()};
}}
QFrame#panel {{
    background: {PANEL.name()};
    border: 1px solid {LINE.name()};
    border-radius: 14px;
}}
QLabel#paneTitle {{
    color: {TEXT.name()};
}}
QLabel#paneSub {{
    color: {MUTED.name()};
}}
QLabel#meta {{
    color: {MUTED.name()};
}}
QTreeWidget {{
    background: transparent;
    border: none;
    outline: 0;
}}
QTreeWidget::item {{
    padding: 3px 2px;
    color: {TEXT.name()};
}}
QTreeWidget::item:selected {{
    background: {ACCENT_DIM.name()};
    color: {TEXT.name()};
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {LINE.name()};
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QTextBrowser {{
    background: transparent;
    border: none;
}}
"""
