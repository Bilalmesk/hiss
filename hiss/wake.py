"""The wake word: حس.

Two ways to hear a wake word, and the honest one is written down here.

The acoustic way (a small always-on model that fires before Whisper runs) needs
a model trained on his own pronunciation, and that is a training run, not an
afternoon. The way that works today, and the one this file implements, listens
to what Whisper already transcribed: every finished utterance is checked for
the name, and if it is there, the rest of the sentence is the command. It costs
nothing extra, it uses the same ears, and it gets his pronunciation right for
exactly the reason the transcript does.

What it cannot do is hear the name in speech Whisper has not transcribed yet,
so there is no instant "yes?" before the sentence finishes. That is the reason
to train the acoustic model later, not a reason to fake it now.
"""

from __future__ import annotations

import re
import unicodedata

from .audio.asr import strip_tashkeel

# How the name arrives from Whisper in practice. حس is the app's name; hiss and
# his are what an English-leaning model writes; هس is how it lands when the
# vowel is short. Deliberately not حسن: that is his name being misheard, and
# waking on it would mean waking whenever someone says his name.
DEFAULT_WAKE_WORDS = ("حس", "هس", "هيس", "hiss", "his")

_ARABIC_DIACRITICS = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]")
# Arabic punctuation lives inside the block a naive \w test keeps, so ، ؛ ؟
# would end up glued to the name and "حس،" would never match "حس".
_ARABIC_PUNCTUATION = re.compile("[\u060c\u061b\u061f\u066a-\u066d\u06d4]")
_PUNCTUATION = re.compile(r"[^\w\s\u0600-\u06ff]+", re.UNICODE)


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "")
    text = _ARABIC_DIACRITICS.sub("", text)
    text = _ARABIC_PUNCTUATION.sub(" ", text)
    text = _PUNCTUATION.sub(" ", text)
    return " ".join(text.split()).lower()


def tokens(text: str) -> list[str]:
    return normalise(text).split()


class WakeWord:
    """Finds the name at the start of an utterance and returns the command."""

    def __init__(self, words: tuple[str, ...] | list[str] = DEFAULT_WAKE_WORDS):
        self.words = tuple(normalise(word) for word in words if word.strip())

    def match(self, text: str) -> str | None:
        """The command after the name, or None if the name is not there.

        The name has to be a word of its own: أحس ("I feel") must not wake it,
        which is why this compares whole tokens rather than substrings.
        """
        words = tokens(text)
        if not words:
            return None
        for index, word in enumerate(words[:3]):  # the name comes first, near enough
            if word in self.words:
                rest = words[index + 1 :]
                return " ".join(rest)
        return None

    def hears_name(self, text: str) -> bool:
        return self.match(text) is not None
