"""The mouth: Piper, and what it can and cannot say.

The voice is verified by synthesizing real audio here rather than by trusting
the library: if the audio comes back empty, the voice does not exist no matter
what the settings say.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from hiss.voice import ACKNOWLEDGEMENT, VOICES, voice_files

VOICE_FILE = Path(os.environ.get("HISS_TEST_VOICE", "/workspace/hiss-media/ar_JO-kareem-medium.onnx"))


def test_every_voice_states_where_it_comes_from_and_its_licence():
    for language, entry in VOICES.items():
        assert entry["name"]
        assert entry["files"].startswith("https://")
        assert "MIT" in entry["licence"]
        onnx, config = voice_files(language)
        assert onnx.endswith(".onnx") and config.endswith(".onnx.json")


def test_the_acknowledgement_is_in_both_languages():
    assert ACKNOWLEDGEMENT["ar"] == "نعم؟"
    assert ACKNOWLEDGEMENT["en"] == "Yes?"


def test_the_voice_reads_the_acknowledgement_out_loud():
    pytest.importorskip("piper")
    if not VOICE_FILE.exists():
        pytest.skip("no voice model on this machine")

    from hiss.voice import Voice

    voice = Voice(VOICE_FILE, language="ar")
    audio, rate = voice.say(ACKNOWLEDGEMENT["ar"])
    assert rate > 8000
    assert audio.size > 8000, "the acknowledgement produced no audio"
    assert float(abs(audio).max()) > 0.01, "the acknowledgement is silent"
