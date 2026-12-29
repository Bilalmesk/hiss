"""Cutting a recording into utterances the way the app cuts a live microphone.

Lifted out of the measurement script because the settings window now does this
too: he should be able to recalibrate the wake word from his own recording
without a command line, and two copies of a cutter would drift.
"""

from __future__ import annotations

import numpy as np

RATE = 16000
WINDOW = 512


def segment(
    audio: np.ndarray,
    vad,
    start: float = 0.5,
    stop: float = 0.35,
    silence_ms: int = 450,
    min_ms: int = 200,
) -> list[tuple[int, int]]:
    """(begin, end) sample pairs, using the same detector and thresholds as the app."""
    spans: list[tuple[int, int]] = []
    in_speech = False
    begin = 0
    quiet = 0
    voiced = 0
    for index in range(0, audio.size - WINDOW, WINDOW):
        probability = vad(audio[index : index + WINDOW])
        if not in_speech:
            if probability >= start:
                in_speech = True
                begin = index
                quiet = 0
                voiced = 1
            continue
        if probability < stop:
            quiet += 1
        else:
            quiet = 0
            voiced += 1
        if quiet * WINDOW * 1000 / RATE >= silence_ms:
            end = index - (quiet - 6) * WINDOW
            if (voiced * WINDOW * 1000 / RATE) >= min_ms:
                spans.append((begin, max(end, begin + WINDOW)))
            in_speech = False
    if in_speech:
        spans.append((begin, audio.size))
    return spans
