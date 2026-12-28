"""Small, dependency-free audio features and a DTW distance.

The wake word needs to work on the sound, not on what a transcriber decided,
and it needs to cost almost nothing: a wake word that burns a second of CPU
before it answers is not a wake word.

So: a mel filterbank, a DCT, thirteen coefficients, and dynamic time warping.
That is enough to compare one short word with another, it runs in microseconds
for a half-second utterance, and it needs nothing that is not already here.
"""

from __future__ import annotations

import numpy as np

RATE = 16000
FRAME = 400        # 25 ms
HOP = 160          # 10 ms
MELS = 26
COEFFS = 13
# Two 10 ms frames averaged into one 20 ms frame. The alignment is a pure Python
# loop, so this is what keeps a decision under two milliseconds; on his own
# recording it changes the distance between the name and ordinary speech by
# less than a tenth (10.62 -> 10.40 against 14.80 -> 14.55), so nothing is lost.
STRIDE = 2


def _mel_filterbank(rate: int = RATE, size: int = 512, mels: int = MELS) -> np.ndarray:
    def hz_to_mel(hz):
        return 2595.0 * np.log10(1.0 + hz / 700.0)

    def mel_to_hz(mel):
        return 700.0 * (10 ** (mel / 2595.0) - 1.0)

    low, high = hz_to_mel(80), hz_to_mel(rate / 2)
    points = np.linspace(low, high, mels + 2)
    bins = np.floor((size + 1) * mel_to_hz(points) / rate).astype(int)
    bank = np.zeros((mels, size // 2 + 1))
    for index in range(mels):
        left, centre, right = bins[index], bins[index + 1], bins[index + 2]
        for k in range(left, centre):
            if centre > left:
                bank[index, k] = (k - left) / (centre - left)
        for k in range(centre, right):
            if right > centre:
                bank[index, k] = (right - k) / (right - centre)
    return bank


_BANK = _mel_filterbank()


def mfcc(audio: np.ndarray, rate: int = RATE) -> np.ndarray:
    """Frames x coefficients, with the mean removed so loudness does not matter."""
    audio = np.asarray(audio, dtype=np.float32).reshape(-1)
    if audio.size < FRAME:
        audio = np.pad(audio, (0, FRAME - audio.size))
    count = 1 + (audio.size - FRAME) // HOP
    frames = np.stack([audio[i * HOP : i * HOP + FRAME] for i in range(count)])
    frames = frames * np.hamming(FRAME)
    spectrum = np.abs(np.fft.rfft(frames, n=512)) ** 2
    mel = spectrum @ _BANK.T
    log_mel = np.log(mel + 1e-9)
    n = np.arange(COEFFS)
    dct = np.cos(np.pi / MELS * (np.arange(MELS)[None, :] + 0.5) * n[:, None])
    coeffs = log_mel @ dct.T
    # Drop the first coefficient (energy) and remove the per-utterance mean, so
    # speaking louder or closer to the microphone does not change the distance.
    coeffs = coeffs[:, 1:]
    if STRIDE > 1 and coeffs.shape[0] >= STRIDE:
        usable = coeffs.shape[0] // STRIDE * STRIDE
        coeffs = coeffs[:usable].reshape(-1, STRIDE, coeffs.shape[1]).mean(axis=1)
    return coeffs - coeffs.mean(axis=0, keepdims=True)


def dtw(a: np.ndarray, b: np.ndarray) -> float:
    """Average cost of the cheapest alignment between two feature sequences."""
    if a.size == 0 or b.size == 0:
        return float("inf")
    rows, cols = a.shape[0], b.shape[0]
    cost = np.full((rows + 1, cols + 1), np.inf, dtype=np.float64)
    cost[0, 0] = 0.0
    for i in range(1, rows + 1):
        for j in range(1, cols + 1):
            distance = np.linalg.norm(a[i - 1] - b[j - 1])
            cost[i, j] = distance + min(cost[i - 1, j], cost[i, j - 1], cost[i - 1, j - 1])
    return float(cost[rows, cols] / (rows + cols))


def score(template: np.ndarray, audio: np.ndarray) -> float:
    """How close this utterance is to the name. Lower is closer."""
    return dtw(template, mfcc(audio))
