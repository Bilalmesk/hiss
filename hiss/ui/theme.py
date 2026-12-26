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
