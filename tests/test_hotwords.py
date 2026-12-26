"""The bias list has to contain the app's own name.

Bilal heard Hiss call itself حسن. That is the most embarrassing thing this
transcript can do, so the word list is not allowed to quietly lose حس in a
later edit: the first line is the app's own name, in both scripts, and this
test is what keeps it there.
"""

from __future__ import annotations

from pathlib import Path

from hiss.audio.asr import bias_prompt, load_hotwords

HOTWORDS = Path(__file__).resolve().parent.parent / "hiss" / "hotwords.txt"


def test_the_apps_own_name_comes_first():
    words = load_hotwords(HOTWORDS)
    assert words, "the bias list is empty"
    assert words[0] == "حس", f"the first word must be حس, not {words[0]!r}"


def test_the_apps_own_name_is_in_both_scripts():
    words = load_hotwords(HOTWORDS)
    assert "حس" in words and "Hiss" in words


def test_his_names_and_projects_are_there():
    words = load_hotwords(HOTWORDS)
    for expected in ("Bilal", "Meskine", "Uno", "Dastur", "Midad", "Halqa"):
        assert expected in words, f"{expected} is missing from the bias list"


def test_comments_and_blank_lines_are_not_words():
    words = load_hotwords(HOTWORDS)
    assert all(word.strip() == word and word for word in words)
    assert not any(word.startswith("#") for word in words)


def test_the_prompt_is_built_for_arabic():
    prompt = bias_prompt(["حس", "Hiss"])
    assert prompt == "حس، Hiss"
    assert bias_prompt([]) is None
