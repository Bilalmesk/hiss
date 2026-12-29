"""The acoustic wake word, tested without his voice.

His recording is not in this repository and never will be, so these tests use
synthetic tones and noise: enough to prove the machinery is sound (features,
alignment, threshold, the gate in the pipeline, the calibration file). They
cannot prove the threshold is right for his voice. That number came from his
recording and the README says so.
"""

from __future__ import annotations

import numpy as np
import pytest

from hiss.audio.ears import EarsPipeline, Heard, Sink
from hiss.audio.features import COEFFS, dtw, mfcc, score
from hiss.config import Settings
from hiss.wake_acoustic import AcousticWake, calibrate, load, pick_threshold, save


def tone(frequency: float, seconds: float = 0.5, rate: int = 16000) -> np.ndarray:
    t = np.arange(int(seconds * rate)) / rate
    return (0.3 * np.sin(2 * np.pi * frequency * t)).astype(np.float32)


def sweep(start: float, end: float, seconds: float = 0.5, rate: int = 16000) -> np.ndarray:
    t = np.arange(int(seconds * rate)) / rate
    f = np.linspace(start, end, t.size)
    return (0.3 * np.sin(2 * np.pi * np.cumsum(f) / rate)).astype(np.float32)


def test_features_shape_and_mean_removal():
    features = mfcc(tone(440))
    assert features.ndim == 2
    assert features.shape[1] == COEFFS - 1
    assert features.shape[0] > 20
    # Loudness is removed per utterance, so a quiet copy must match a loud one.
    quiet = mfcc(tone(440) * 0.1)
    assert np.allclose(features, quiet, atol=1e-2)


def test_features_survive_a_very_short_clip():
    assert mfcc(tone(440, seconds=0.005)).shape[0] >= 1


def test_dtw_is_zero_for_the_same_sound_and_positive_otherwise():
    a = mfcc(tone(440))
    assert dtw(a, a) == pytest.approx(0.0, abs=1e-6)
    assert dtw(mfcc(tone(440)), mfcc(tone(1800))) > 0.5


def test_score_prefers_the_same_word():
    template = mfcc(sweep(300, 1200))
    same = score(template, sweep(300, 1200))
    other = score(template, tone(3000))
    assert same < other


def test_acoustic_wake_fires_on_the_name_and_not_on_other_sounds():
    wake = calibrate([sweep(300, 1200), sweep(310, 1180), sweep(295, 1210)], threshold=None)
    positives = [wake.score(sweep(300, 1200)), wake.score(sweep(320, 1190))]
    negatives = [wake.score(tone(3000)), wake.score(tone(200, seconds=1.5))]
    wake.threshold = (max(positives) + min(negatives)) / 2
    assert all(wake.is_wake(clip) for clip in [sweep(300, 1200), sweep(320, 1190)])
    assert not any(wake.is_wake(clip) for clip in [tone(3000), tone(200, seconds=1.5)])


def test_only_the_opening_of_a_long_utterance_is_compared():
    """The name and the command with no pause arrive as one utterance, and the
    part that has to sound like the name is its beginning."""
    from hiss.wake_acoustic import PREFIX_SECONDS, score_probe

    templates = [mfcc(sweep(300, 1200))]
    one_breath = np.concatenate([sweep(300, 1200, seconds=0.6), tone(3000, seconds=2.0)])
    opening = one_breath[: int(PREFIX_SECONDS * 16000)]
    assert score_probe(templates, one_breath) == pytest.approx(score_probe(templates, opening))


def test_threshold_is_closer_to_the_negative_than_the_middle():
    """A missed name is worse than a false wake, so the line leans towards the name."""
    threshold = pick_threshold(10.0, 14.0)
    assert 10.0 < threshold < 14.0
    assert threshold > 12.0, "leaning towards the name means above the midpoint"


def test_empty_wake_never_fires():
    assert AcousticWake(templates=[]).score(tone(440)) == float("inf")
    assert not AcousticWake(templates=[]).is_wake(tone(440))


def test_calibration_round_trips_through_his_data_folder(tmp_path):
    wake = calibrate([sweep(300, 1200), sweep(320, 1180)], threshold=9.5)
    path = save(tmp_path, wake)
    assert path.name == "wake_calibration.json"
    again = load(tmp_path)
    assert again is not None
    assert again.threshold == pytest.approx(9.5)
    assert len(again.templates) == 2
    assert again.score(sweep(300, 1200)) == pytest.approx(wake.score(sweep(300, 1200)), abs=1e-3)


def test_missing_or_broken_calibration_is_no_calibration(tmp_path):
    assert load(tmp_path) is None
    (tmp_path / "wake_calibration.json").write_text("{not json", encoding="utf-8")
    assert load(tmp_path) is None


class FakeVad:
    """Speech while there is energy, silence when the test feeds zeros."""

    def __call__(self, chunk):
        return 0.9 if float(np.sqrt(np.mean(np.square(chunk)))) > 0.01 else 0.0


class CountingAsr:
    def __init__(self):
        self.calls = 0

    def transcribe(self, audio):
        self.calls += 1

        class Result:
            text = "افتح المتصفح"
            language = "ar"
            audio_seconds = 0.5
            seconds = 0.01

        return Result()


def run_utterance(pipeline: EarsPipeline, chunk_size: int = 512, speech_chunks: int = 40, silence_chunks: int = 20):
    speech = np.full(chunk_size, 0.2, dtype=np.float32)
    quiet = np.zeros(chunk_size, dtype=np.float32)
    for _ in range(speech_chunks):
        pipeline.feed(speech)
    for _ in range(silence_chunks):
        pipeline.feed(quiet)


def make_pipeline(gate=None):
    settings = Settings(wake=True, partial_ms=10_000, min_speech_ms=100, silence_ms=200)
    asr = CountingAsr()
    finals: list[Heard] = []
    sink = Sink(on_final=finals.append)
    return EarsPipeline(FakeVad(), asr, settings, sink, gate=gate), asr, finals


def test_gate_closed_means_nothing_is_transcribed():
    pipeline, asr, finals = make_pipeline(gate=lambda audio: False)
    run_utterance(pipeline)
    assert asr.calls == 0
    assert finals == []


def test_gate_open_transcribes_the_sentence():
    pipeline, asr, finals = make_pipeline(gate=lambda audio: True)
    run_utterance(pipeline)
    assert asr.calls == 1
    assert finals and finals[0].text == "افتح المتصفح"


def test_no_gate_transcribes_everything():
    pipeline, asr, finals = make_pipeline(gate=None)
    run_utterance(pipeline)
    assert asr.calls == 1
    assert finals


def test_gate_sees_the_whole_utterance_not_a_fragment():
    seen: list[int] = []
    pipeline, _, _ = make_pipeline(gate=lambda audio: seen.append(audio.size) or True)
    run_utterance(pipeline)
    assert seen and seen[0] > 0
    assert seen[0] % 512 == 0


def test_calibration_from_a_recording_counts_like_the_scripts():
    """The clip describes itself: the name first, everything after is the negative class."""
    from hiss.wake_acoustic import calibrate_recording

    class Vad:
        """Speech while there is energy, silence in between."""

        def __call__(self, chunk):
            return 0.9 if float(np.sqrt(np.mean(np.square(chunk)))) > 0.01 else 0.0

    # 700 ms of silence: the cutter needs 450 ms to close an utterance, and a
    # test that runs at the edge of that measures the cutter, not the code.
    silence = np.zeros(int(0.7 * 16000), dtype=np.float32)
    parts = []
    for _ in range(3):
        parts.append(sweep(300, 1200, seconds=0.5))
        parts.append(silence)
    parts.append(tone(3000, seconds=1.2))
    parts.append(silence)
    parts.append(tone(1800, seconds=1.4))
    parts.append(silence)
    audio = np.concatenate(parts)

    wake, report = calibrate_recording(audio, Vad())
    assert report.names == [0, 1, 2], "the three short utterances at the start are the name"
    assert report.total_names == 3
    assert report.caught == 3
    assert report.total_others >= 2
    assert report.false_wakes == 0
    assert report.threshold >= report.worst_name
    assert len(wake.templates) == 3


def test_calibration_says_what_is_missing_instead_of_guessing():
    from hiss.wake_acoustic import calibrate_recording

    class Silent:
        def __call__(self, chunk):
            return 0.0

    with pytest.raises(ValueError):
        calibrate_recording(np.zeros(16000, dtype=np.float32), Silent())

    class Vad:
        def __call__(self, chunk):
            return 0.9 if float(np.sqrt(np.mean(np.square(chunk)))) > 0.01 else 0.0

    one = np.concatenate(
        [
            sweep(300, 1200, seconds=0.5),
            np.zeros(8000, dtype=np.float32),
            tone(3000, seconds=1.2),
            np.zeros(8000, dtype=np.float32),
        ]
    )
    with pytest.raises(ValueError):
        calibrate_recording(one, Vad())
