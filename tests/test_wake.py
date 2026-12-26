"""The wake word has to be the app's own name, and only its name.

Bilal says حس. Whisper writes it as حس, or as hiss when it leans English, and
sometimes drops the vowel to هس. All three have to wake it. أحس ("I feel") and
حسن (his own name) must not: waking on those means it wakes up mid-sentence
and every time someone says his name.
"""

from __future__ import annotations

from hiss.wake import WakeWord


def test_the_name_in_arabic_wakes_it():
    wake = WakeWord()
    assert wake.match("حس") == ""
    assert wake.match("حس، افتح المتصفح") == "افتح المتصفح"


def test_diacritics_do_not_matter():
    wake = WakeWord()
    assert wake.match("حِسّ افتح المتصفح") == "افتح المتصفح"


def test_the_latin_spellings_wake_it():
    wake = WakeWord()
    assert wake.match("Hiss, open the browser") == "open the browser"
    assert wake.match("hiss") == ""


def test_a_short_vowel_wakes_it():
    assert WakeWord().match("هس افتح") == "افتح"


def test_feeling_is_not_the_name():
    wake = WakeWord()
    assert wake.match("أحس أن الجو بارد") is None
    assert wake.match("ما أحس بشي") is None


def test_his_own_name_does_not_wake_it():
    wake = WakeWord()
    assert wake.match("حسن، كيف حالك") is None


def test_the_name_later_in_a_sentence_does_not_wake_it():
    wake = WakeWord()
    assert wake.match("قلت لك أمس أن حس جميل") is None


def test_empty_input_is_not_a_wake():
    wake = WakeWord()
    assert wake.match("") is None
    assert wake.match("   ") is None
