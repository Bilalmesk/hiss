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


def test_the_acknowledgement_is_made_once_and_kept():
    """نعم؟ is the line it says most; it should not be synthesised every time."""
    pytest.importorskip("piper")
    if not VOICE_FILE.exists():
        pytest.skip("no voice model on this machine")

    import time

    from hiss.voice import Voice

    voice = Voice(VOICE_FILE, language="ar")
    assert voice.kept(ACKNOWLEDGEMENT["ar"]), "the acknowledgement was not made at load"
    fresh, _ = voice._synthesise(ACKNOWLEDGEMENT["ar"])
    started = time.perf_counter()
    kept, _ = voice.say(ACKNOWLEDGEMENT["ar"])
    replay = time.perf_counter() - started
    # Piper is not deterministic: the same line comes back a few hundred samples
    # apart from one run to the next. Keeping one copy also means the
    # acknowledgement always sounds the same, which is worth having.
    assert kept.size > 8000, "the kept line is empty"
    assert abs(kept.size - fresh.size) < 0.2 * fresh.size, "the kept line is not the line it would have made"
    assert replay < 0.01, f"replaying the acknowledgement took {replay * 1000:.0f} ms"


def test_sound_starts_before_the_sentence_is_finished():
    """A long reply is played as it is made, not after the last word."""
    pytest.importorskip("piper")
    if not VOICE_FILE.exists():
        pytest.skip("no voice model on this machine")

    import time

    from hiss.voice import Voice

    voice = Voice(VOICE_FILE, language="ar", warm=False)
    text = "فتحت المتصفح وقرأت الشاشة. أمامك ثلاث نوافذ مفتوحة. قل لي ماذا أكتب في الحقل الأول."
    started = time.perf_counter()
    first = None
    total = 0
    for audio, rate in voice.stream(text):
        if first is None:
            first = time.perf_counter() - started
        total += audio.size / rate
    whole = time.perf_counter() - started
    assert first is not None and total > 0
    assert first < whole, "the first chunk arrived only when everything was ready"
    assert total > 2.0, f"three sentences came out as {total:.2f} s of audio"


def test_the_mouth_loads_the_voice_once_for_every_reply():
    """Loading is the slow part: 655 ms and 105 MB, per reply, if done per reply."""
    import threading
    import time

    from hiss.ui import workers

    loads: list[int] = []
    said: list[str] = []

    class FakeVoice:
        def __init__(self, path, language="ar", warm=True):
            loads.append(1)

        def speak(self, text, device=None):
            said.append(text)

            class Spoken:
                seconds = 0.0

            return Spoken()

    class FakeVoiceModule:
        Voice = FakeVoice

        @staticmethod
        def ensure_voice(language, models_dir):
            return Path("/nowhere/voice.onnx")

    import hiss.voice as real

    original = real.Voice, real.ensure_voice
    real.Voice, real.ensure_voice = FakeVoice, FakeVoiceModule.ensure_voice
    try:
        mouth = workers.Mouth(Path("/nowhere"), "ar")
        thread = threading.Thread(target=mouth.run, daemon=True)
        thread.start()
        for _ in range(50):
            if mouth.loaded():
                break
            time.sleep(0.01)
        mouth.say("نعم؟")
        mouth.say("فتحت المتصفح")
        for _ in range(50):
            if len(said) == 2:
                break
            time.sleep(0.01)
        mouth.stop()
        thread.join(timeout=2)
    finally:
        real.Voice, real.ensure_voice = original

    assert loads == [1], f"the voice was loaded {len(loads)} times for two replies"
    assert said == ["نعم؟", "فتحت المتصفح"]
