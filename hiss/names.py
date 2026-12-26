"""The words the models keep getting wrong, and the rule that fixes them.

Bilal heard his app call itself حسن. Whisper base says it, Cohere nano says it,
and neither engine's vocabulary flag changes it, so the correction belongs after
the model rather than inside it: a small table, applied to the first word of a
sentence, where a name actually starts a sentence.

The rule is deliberately narrow. It looks at the first word only, it only
replaces words that are in the table, and it leaves every other word exactly as
the model wrote it. A correction that can touch anything is a correction that
can quietly rewrite what he said.
"""

from __future__ import annotations

import re

from .audio.asr import strip_tashkeel

# What the models write -> what he means. Keys are compared after normalising
# diacritics, case and surrounding punctuation.
TABLE: dict[str, str] = {
    # The app's own name.
    "حسن": "حس",
    "حسنا": "حس",
    "hiss": "Hiss",
    "his": "Hiss",
    # His projects, in the spellings a model tends to produce.
    "uno": "Uno",
    "أونو": "Uno",
    "اونو": "Uno",
    "dastur": "Dastur",
    "دستور": "Dastur",
    "midad": "Midad",
    "مداد": "Midad",
    "halqa": "Halqa",
    "حلقة": "Halqa",
    "shotforge": "Shotforge",
    "sonicsticker": "Sonicsticker",
}

# Arabic punctuation lives inside the block \w keeps, so ، ؛ ؟ have to be
# named: otherwise "حسن،" never matches "حسن".
_PUNCTUATION = set(".,!?;:\"'()[]{}«»،؛؟…-–—\u060c\u061b\u061f\u06d4")


def _split_edges(word: str) -> tuple[str, str, str]:
    start = 0
    while start < len(word) and word[start] in _PUNCTUATION:
        start += 1
    end = len(word)
    while end > start and word[end - 1] in _PUNCTUATION:
        end -= 1
    return word[:start], word[start:end], word[end:]


def _key(word: str) -> str:
    return strip_tashkeel(word).strip().lower()


def correct(text: str) -> tuple[str, bool]:
    """Fix the first word if the table knows it. Returns (text, changed)."""
    if not text or not text.strip():
        return text, False
    match = re.match(r"^(\s*)(\S+)(.*)$", text, re.DOTALL)
    if not match:
        return text, False
    lead, word, rest = match.groups()
    prefix, core, suffix = _split_edges(word)
    if not core:
        return text, False
    replacement = TABLE.get(_key(core))
    if not replacement or replacement == core:
        return text, False
    return f"{lead}{prefix}{replacement}{suffix}{rest}", True
