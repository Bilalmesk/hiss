"""The acoustic wake word: the name heard in the sound, not in a transcript.

The measurement that made this necessary: three sayings of his own name came
back from whisper as "Peace" three times out of three without a word list, and
one of three was still lost with one. A wake word built on a transcript is a
wake word built on a guess.

What this is, said plainly: a nearest-neighbour comparison against his own
recordings of the name, with a threshold tuned on them. Three samples, one
person, one microphone, one room. It separates his name from everything else he
said in that recording with a clean margin, and that is all it has been shown to
do. It is not a trained model and it is not claimed to generalise; what makes it
better than the transcript version is that it reads the sound itself and costs
about a millisecond.

Nothing derived from his voice is in the repository. The calibration - a
threshold and a small set of coefficient frames - is written into his own data
folder by `scripts/calibrate_wake.py`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .audio.features import mfcc, score

FILENAME = "wake_calibration.json"
DEFAULT_THRESHOLD = 13.5

# How much of an utterance is compared. The name takes about six tenths of a
# second; a person who says "حس افتح المتصفح" without pausing gets one utterance
# instead of two, and comparing only its first nine tenths is what lets the
# command through. Measured on his recording: the name scores 7.96 to 10.40,
# the same name followed by a sentence scores 12.86, and the nearest thing that
# is not the name scores 14.58.
PREFIX_SECONDS = 0.9


def score_probe(templates: list[np.ndarray], audio: np.ndarray) -> float:
    """Distance from the opening of this utterance to the nearest template."""
    if not templates:
        return float("inf")
    audio = np.asarray(audio, dtype=np.float32).reshape(-1)
    limit = int(PREFIX_SECONDS * 16000)
    if audio.size > limit:
        audio = audio[:limit]
    return min(score(template, audio) for template in templates)


@dataclass
class AcousticWake:
    templates: list[np.ndarray]
    threshold: float = DEFAULT_THRESHOLD

    def score(self, audio: np.ndarray) -> float:
        """How close this utterance is to the name. Lower is closer."""
        return score_probe(self.templates, audio)

    def is_wake(self, audio: np.ndarray) -> bool:
        return self.score(audio) <= self.threshold

    def to_json(self) -> dict:
        return {
            "threshold": self.threshold,
            "templates": [[[round(float(v), 5) for v in frame] for frame in template] for template in self.templates],
            "note": "tuned on one person's voice; regenerate with scripts/calibrate_wake.py",
        }

    @classmethod
    def from_json(cls, payload: dict) -> "AcousticWake":
        templates = [np.asarray(template, dtype=np.float32) for template in payload.get("templates", [])]
        threshold = float(payload.get("threshold", DEFAULT_THRESHOLD))
        return cls(templates=templates, threshold=threshold)


def load(home: Path) -> AcousticWake | None:
    path = Path(home) / FILENAME
    if not path.exists():
        return None
    try:
        return AcousticWake.from_json(json.loads(path.read_text(encoding="utf-8")))
    except Exception:
        # A broken calibration means "no acoustic wake word", not a crash.
        return None


def save(home: Path, wake: AcousticWake) -> Path:
    path = Path(home) / FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(wake.to_json(), ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def pick_threshold(worst_name: float, nearest_other: float) -> float:
    """Three quarters of the way from his name to the nearest thing that is not.

    Deliberately high. A missed name is the failure he would feel every time he
    speaks; a false wake is the one he would find funny once. The cost is margin
    against ordinary speech, and on his recording there is 4.2 of it to spend.
    """
    if nearest_other == float("inf"):
        return round(worst_name * 1.3, 3)
    return round(worst_name + 0.75 * (nearest_other - worst_name), 3)


def calibrate(clips: list[np.ndarray], threshold: float | None = None) -> AcousticWake:
    """Build the templates from his recordings of the name.

    Each clip is kept as its own template rather than averaged into one: three
    samples of a short word differ in length and timing, and the nearest of them
    is a fairer comparison than a mean that exists in neither.
    """
    templates = [mfcc(clip) for clip in clips if np.asarray(clip).size > 0]
    return AcousticWake(templates=templates, threshold=threshold or DEFAULT_THRESHOLD)


@dataclass
class CalibrationReport:
    """What happened when his recording was measured, in numbers he can read."""

    names: list[int]
    lengths: list[float]
    worst_name: float
    nearest_other: float
    threshold: float
    caught: int
    total_names: int
    false_wakes: int
    total_others: int

    @property
    def clean(self) -> bool:
        return self.caught == self.total_names and self.false_wakes == 0

    @property
    def margin(self) -> float:
        return self.nearest_other - self.worst_name


def calibrate_recording(
    audio: np.ndarray,
    vad,
    max_name_seconds: float = 1.2,
    max_names: int = 3,
) -> tuple["AcousticWake", CalibrationReport]:
    """Cut a recording into utterances, take the short ones at the start as the
    name, and measure the line against everything else he said.

    The clip describes itself: the sayings of the name come first, each on its
    own, and whatever he says afterwards is the negative class. No labelling, no
    second file, and the same counting as the measurement scripts so the numbers
    can be compared.
    """
    from .audio.segment import segment

    spans = segment(audio, vad)
    if not spans:
        raise ValueError("no speech found in this recording")
    clips = [audio[begin:end] for begin, end in spans]
    lengths = [(end - begin) / 16000 for begin, end in spans]
    names = [index for index, seconds in enumerate(lengths) if seconds <= max_name_seconds][:max_names]
    if len(names) < 2:
        raise ValueError("the name needs to be said at least twice at the start of the recording")

    templates = [mfcc(clips[index]) for index in names]
    worst_name = 0.0
    for index in names:
        others = [template for other, template in zip(names, templates) if other != index]
        worst_name = max(worst_name, score_probe(others, clips[index]))

    others = [index for index in range(len(clips)) if index not in names]
    nearest_other = min((score_probe(templates, clips[index]) for index in others), default=float("inf"))

    threshold = pick_threshold(worst_name, nearest_other)
    wake = AcousticWake(templates=templates, threshold=threshold)
    # Count with the threshold actually chosen, not with the leave-one-out
    # templates: what he will live with is the file this writes.
    caught = sum(1 for index in names if wake.is_wake(clips[index]))
    false_wakes = sum(1 for index in others if wake.is_wake(clips[index]))
    report = CalibrationReport(
        names=names,
        lengths=lengths,
        worst_name=worst_name,
        nearest_other=nearest_other,
        threshold=threshold,
        caught=caught,
        total_names=len(names),
        false_wakes=false_wakes,
        total_others=len(others),
    )
    return wake, report
