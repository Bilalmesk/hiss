"""Whisper loops on Darija, and a loop is never what was said.

Two real recordings produced "مداد" forty times and "أوه" sixty. One repeated
word says as much as forty, so the run is cut, and normal speech is left alone.
"""

from __future__ import annotations

from hiss.audio.asr import collapse_repetition


def test_a_loop_is_cut_but_kept_as_a_word():
    text = "أنا " + " ".join(["مداد"] * 40)
    cleaned = collapse_repetition(text)
    assert cleaned.count("مداد") == 4
    assert cleaned.startswith("أنا")


def test_a_few_repeats_are_left_alone():
    text = "لا لا لا هذا خطأ"
    assert collapse_repetition(text) == text


def test_normal_speech_is_untouched():
    text = "هذه أول جملة يسمعها حس على هذا الجهاز"
    assert collapse_repetition(text) == text


def test_short_text_is_returned_as_it_is():
    assert collapse_repetition("حس") == "حس"
    assert collapse_repetition("") == ""
