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


def test_hearing_only_the_name_asks_it_to_answer(tmp_path):
    """The first turn of the loop: it hears حس, so it says نعم؟"""
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from hiss.audio.ears import Heard
    from hiss.config import Settings
    from hiss.ui.workers import EarsWorker

    QApplication.instance() or QApplication([])
    # A temporary data folder: no acoustic calibration, so this is the
    # transcript path on its own.
    worker = EarsWorker(Settings(wake=True, home=tmp_path))
    woke: list[int] = []
    finals: list[str] = []
    worker.woke.connect(lambda: woke.append(1))
    worker.final.connect(lambda text, language, seconds: finals.append(text))

    worker._heard(Heard("حس", "ar", 1.0, 0.1))
    assert woke == [1], "hearing the name alone should make it answer"
    assert finals == ["حس"], "the transcript still shows what he said"

    worker._heard(Heard("حس افتح المتصفح", "ar", 1.5, 0.1))
    assert len(finals) == 2, "a command is a command, not an acknowledgement"
    assert woke == [1], "a command does not make it say نعم؟"

    worker._heard(Heard("الجو بارد اليوم", "ar", 1.5, 0.1))
    assert len(finals) == 2, "a sentence without the name is not for it"


def test_his_own_pronunciation_wakes_it():
    """He says هيس, which is how it comes back from his voice."""
    assert WakeWord().match("هيس وش اخبارك") == "وش اخبارك"
