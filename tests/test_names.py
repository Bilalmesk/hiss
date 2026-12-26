"""The correction table, and the limits of what it is allowed to touch.

His app heard its own name as حسن. The fix is a small table applied to the
first word of a sentence, and the tests are as much about what it must leave
alone as about what it fixes: a correction that can rewrite any word is worse
than the mistake.
"""

from __future__ import annotations

from hiss.names import TABLE, correct


def test_the_apps_own_name_is_corrected():
    assert correct("حسن، افتح المتصفح") == ("حس، افتح المتصفح", True)
    assert correct("حسن") == ("حس", True)


def test_diacritics_and_punctuation_do_not_hide_it():
    assert correct("حَسَن. كيف حالك") == ("حس. كيف حالك", True)


def test_only_the_first_word_is_touched():
    text = "قلت لك أمس أن حسن جميل"
    assert correct(text) == (text, False)


def test_words_outside_the_table_are_never_changed():
    for text in ("مرحبا أنا هنا", "the weather is fine", "بغيت نمشي للدار"):
        assert correct(text) == (text, False)


def test_a_sentence_that_should_not_change_is_returned_untouched():
    assert correct("") == ("", False)
    assert correct("   ") == ("   ", False)


def test_his_projects_are_in_the_table():
    assert correct("uno open") == ("Uno open", True)
    assert correct("دستور افتح") == ("Dastur افتح", True)
    assert correct("مداد") == ("Midad", True)


def test_the_table_stays_small_and_deliberate():
    # A table that grows by accident is how a transcriber starts editing speech.
    assert len(TABLE) <= 20
