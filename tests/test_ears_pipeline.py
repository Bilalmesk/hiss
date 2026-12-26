"""The ear loop, with a fake voice detector and a fake Whisper.

This is the part of Hiss that decides where a sentence starts and ends, so it
is worth testing without a microphone, a model or a display.
"""

from __future__ import annotations

import numpy as np

from hiss.audio.asr import Transcript
from hiss.audio.capture import CHUNK
from hiss.audio.ears import EarsPipeline, Sink
from hiss.config import Settings


class FakeVad:
    def __init__(self, probabilities):
        self.probabilities = list(probabilities)
        self.index = 0

    def __call__(self, chunk):
        value = self.probabilities[self.index] if self.index < len(self.probabilities) else 0.0
        self.index += 1
        return value


class FakeAsr:
    def __init__(self, text="مرحبا، أنا حس", language="ar"):
        self.text = text
        self.language = language
        self.calls: list[int] = []

    def transcribe(self, audio, language=None, beam_size=None):
        self.calls.append(int(np.asarray(audio).size))
        return Transcript(self.text, self.language, 0.01, np.asarray(audio).size / 16000)


class Clock:
    """Real seconds, one 32 ms chunk at a time, so rate limits can be tested."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        self.now += CHUNK / 16000
        return self.now


def build(probabilities, partial_ms=100000, silence_ms=600, min_speech_ms=250):
    settings = Settings(partial_ms=partial_ms, silence_ms=silence_ms, min_speech_ms=min_speech_ms)
    finals = []
    partials = []
    states = []
    sink = Sink(
        on_state=states.append,
        on_partial=lambda text, language: partials.append(text),
        on_final=finals.append,
    )
    asr = FakeAsr()
    pipeline = EarsPipeline(FakeVad(probabilities), asr, settings, sink, clock=Clock())
    return pipeline, asr, finals, partials, states


def feed(pipeline, count):
    for _ in range(count):
        pipeline.feed(np.zeros(CHUNK, dtype=np.float32))


def test_one_utterance_between_silences():
    # 10 quiet chunks, 30 voiced, then 25 quiet (enough to close the sentence).
    probabilities = [0.0] * 10 + [0.9] * 30 + [0.0] * 25
    pipeline, asr, finals, partials, states = build(probabilities)
    feed(pipeline, len(probabilities))

    assert len(finals) == 1
    heard = finals[0]
    assert heard.text == "مرحبا، أنا حس"
    assert heard.language == "ar"
    # 30 voiced + 4 preroll + a short quiet tail kept for the ending.
    assert 1.1 < heard.audio_seconds < 1.6
    assert "speaking" in states and "thinking" in states
    assert partials == []


def test_a_cough_is_not_a_sentence():
    probabilities = [0.0] * 5 + [0.9] * 3 + [0.0] * 30
    pipeline, asr, finals, _, _ = build(probabilities)
    feed(pipeline, len(probabilities))
    assert finals == []
    assert asr.calls == []


def test_live_partial_appears_while_speaking():
    probabilities = [0.9] * 120 + [0.0] * 25
    pipeline, asr, finals, partials, _ = build(probabilities, partial_ms=300)
    feed(pipeline, 60)
    assert partials, "a partial should appear before the sentence ends"
    assert finals == []
    feed(pipeline, len(probabilities) - 60)
    assert len(finals) == 1
    assert finals[0].text == "مرحبا، أنا حس"


def test_flush_finishes_an_open_sentence():
    probabilities = [0.9] * 40
    pipeline, _, finals, _, _ = build(probabilities)
    feed(pipeline, 40)
    assert finals == []
    pipeline.flush()
    assert len(finals) == 1
