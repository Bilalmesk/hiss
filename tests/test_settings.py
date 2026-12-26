"""What he chooses has to survive a restart, and the labels have to be honest.

His complaint was that there was nothing to choose. A settings window that
forgets, or that offers الدارجة without saying it is experimental, is the same
complaint in a new place.
"""

from __future__ import annotations

import json

from hiss import engines
from hiss.config import Settings
from hiss.settings_store import SettingsStore, Stored


def test_a_choice_survives_a_restart(tmp_path):
    store = SettingsStore(tmp_path)
    store.save(Stored(model="small", language="ar-darija", mic="Mic 2", camera="1", wake=True))
    reopened = SettingsStore(tmp_path).load()
    assert reopened.model == "small"
    assert reopened.language == "ar-darija"
    assert reopened.mic == "Mic 2"
    assert reopened.camera == "1"
    assert reopened.wake is True


def test_auto_language_means_let_the_model_decide(tmp_path):
    settings = Settings()
    Stored(language="auto").apply_to(settings)
    assert settings.asr_language is None


def test_a_corrupt_file_does_not_stop_the_app(tmp_path):
    (tmp_path / "settings.json").write_text("{not json", encoding="utf-8")
    values = SettingsStore(tmp_path).load()
    assert values.model == "base"
    store = SettingsStore(tmp_path)
    store.save(values)
    assert json.loads((tmp_path / "settings.json").read_text())["model"] == "base"


def test_unknown_keys_are_ignored(tmp_path):
    (tmp_path / "settings.json").write_text(json.dumps({"model": "tiny", "nonsense": 1}), encoding="utf-8")
    assert SettingsStore(tmp_path).load().model == "tiny"


def test_dialect_is_labelled_experimental_and_maps_to_arabic():
    assert engines.is_experimental("ar-darija") is True
    assert engines.is_experimental("ar") is False
    assert engines.whisper_language("ar-darija") == "ar"
    assert "experimental" in engines.language_note("ar-darija")


def test_every_model_states_a_permissive_licence():
    for name in engines.ORDER:
        choice = engines.CATALOG[name]
        assert choice.licence
        for bad in ("AGPL", "GPL-3", "SSPL", "noncommercial"):
            assert bad.lower() not in choice.licence.lower(), f"{name} is {choice.licence}"


def test_the_arabic_model_is_the_one_that_uses_the_other_engine():
    assert engines.CATALOG["cohere-nano"].engine == "midad"
    assert engines.CATALOG["cohere-nano"].url.startswith("https://")


def test_an_unknown_model_falls_back_to_whisper():
    ok, detail = engines.engine_available("whisper")
    assert ok and "faster-whisper" in detail


def test_darija_primes_the_model_without_pretending_to_be_a_model():
    from hiss.engines import DARIJA_PROMPT, initial_prompt_for

    prompt = initial_prompt_for("ar-darija", ["حس"])
    assert DARIJA_PROMPT in prompt
    assert "حس" in prompt
    assert initial_prompt_for("ar", ["حس"]) == "حس"
    assert initial_prompt_for("auto", []) is None


def test_the_engine_output_is_parsed_into_words():
    from hiss.engines import _words_from_output

    output = """
  [   0.00 ->    2.00] مرحبا انا حسن
words: 3
  [   0.24 ->    1.01] مرحبا
  [   1.13 ->    1.47] انا
  [   1.47 ->    1.85] حسن
"""
    # The segment line repeats the sentence, so taking every bracketed line
    # would double the text. Only the words block counts.
    assert _words_from_output(output) == "مرحبا انا حسن"


def test_plain_text_output_is_not_lost():
    from hiss.engines import _words_from_output

    assert _words_from_output("مرحبا انا حس") == "مرحبا انا حس"
