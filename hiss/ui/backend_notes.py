"""What the screen backend says when it cannot read the screen.

The platform's own words are English, and they are also the truth: "no
accessibility service on this machine" is a fact about the machine, and a
translation that replaces it would hide what the backend actually said. So the
reader gets a short sentence in his language, and the original is kept and shown
underneath in the diagnostics rather than dropped.
"""

from __future__ import annotations

from dataclasses import dataclass

SENTENCES = {
    "en": {
        "no_uia": "Windows accessibility is not available on this machine.",
        "no_a11y": "This machine has no accessibility service, so the screen cannot be read.",
        "no_window": "No window is focused.",
        "no_control": "The window is open, but nothing in it is focused.",
        "read_failed": "The window could not be read.",
    },
    "ar": {
        "no_uia": "خدمة الوصول في ويندوز غير متاحة على هذا الجهاز.",
        "no_a11y": "لا توجد خدمة وصول على هذا الجهاز، فلا أستطيع قراءة الشاشة.",
        "no_window": "لا توجد نافذة في المقدمة.",
        "no_control": "النافذة مفتوحة، لكن لا شيء فيها محدد.",
        "read_failed": "لم أستطع قراءة النافذة.",
    },
}

# What the diagnostics line calls the original, so it is obvious that the line
# below the sentence is the backend speaking rather than the app repeating.
LABEL = {"en": "backend said", "ar": "قال النظام"}


@dataclass(frozen=True)
class Note:
    sentence: str
    original: str

    @property
    def has_original(self) -> bool:
        return bool(self.original)


def describe(code: str, note: str, lang: str = "en") -> Note:
    """A sentence in his language, and the backend's own words kept beside it."""
    table = SENTENCES.get(lang) or SENTENCES["en"]
    sentence = table.get(code) or (note or "")
    original = note or ""
    if code and not sentence:
        sentence = original
    return Note(sentence=sentence, original=original)


def label(lang: str) -> str:
    return LABEL.get(lang, LABEL["en"])
