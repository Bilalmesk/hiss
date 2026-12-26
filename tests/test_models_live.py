"""The real models, on real media, when this machine has them.

Skipped rather than failed on a machine with no models and no media, so the
fast tests stay honest about what they prove.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pytest

from hiss.config import default_home
from hiss.models import model_path

MODELS_DIR = Path(os.environ.get("HISS_MODELS", default_home() / "models"))
MEDIA = Path(os.environ.get("HISS_TEST_MEDIA", "/workspace/hiss-media/ar.wav"))


def have(key: str) -> bool:
    return model_path(key, MODELS_DIR).exists()


@pytest.mark.skipif(not have("detector"), reason="detector model not downloaded")
def test_detector_finds_a_person_in_a_real_frame():
    import cv2

    from hiss.vision.detector import Detector

    clip = Path(os.environ.get("HISS_TEST_VIDEO", "/workspace/hiss-media/people-detection.mp4"))
    if not clip.exists():
        pytest.skip("no sample clip on this machine")
    capture = cv2.VideoCapture(str(clip))
    detector = Detector(model_path("detector", MODELS_DIR), input_size=640, conf=0.35)
    found = []
    frames = 0
    # The clip opens on an empty hallway, so look through it rather than at frame 0.
    while frames < 60 and not found:
        ok, frame = capture.read()
        if not ok:
            break
        frames += 1
        if frames % 10 == 0:
            found = [box for box in detector.detect(frame) if box.label == "person"]
    capture.release()
    assert found, "no person found anywhere in a clip of people walking"
    assert all(0 <= box.x <= frame.shape[1] for box in found[:5])


@pytest.mark.skipif(not have("vad"), reason="vad model not downloaded")
def test_vad_is_quiet_on_silence_and_loud_on_speech():
    from hiss.audio.vad import SileroVad

    vad = SileroVad(model_path("vad", MODELS_DIR))
    silence = np.zeros(512, dtype=np.float32)
    assert vad(silence) < 0.1

    if not MEDIA.exists():
        pytest.skip("no speech sample on this machine")
    from faster_whisper.audio import decode_audio

    audio = decode_audio(str(MEDIA), sampling_rate=16000)
    vad.reset()
    probs = [vad(audio[i : i + 512]) for i in range(0, min(audio.size, 16000 * 6), 512)]
    assert max(probs) > 0.5, "the detector never heard speech in a speech recording"


@pytest.mark.skipif(not MEDIA.exists(), reason="no test media")
def test_arabic_transcription_round_trip():
    from faster_whisper.audio import decode_audio

    from hiss.audio.asr import Whisper

    audio = decode_audio(str(MEDIA), sampling_rate=16000)
    result = Whisper(model_size=os.environ.get("HISS_TEST_ASR", "small")).transcribe(audio)
    assert result.text.strip()
    assert result.language == "ar"
