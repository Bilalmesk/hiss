#!/usr/bin/env python3
"""Calibrate the acoustic wake word on his own recordings of the name.

    python scripts/calibrate_wake.py --audio note.wav

Cuts the recording into utterances with the app's own detector, takes the short
ones at the start as the name, and writes a calibration into the user's data
folder. Nothing derived from the recording is written into this repository.

The threshold it picks is the midpoint between the worst name and the nearest
ordinary utterance in that recording, and the script prints both numbers so the
margin is visible rather than assumed.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402

from hiss.audio.features import mfcc  # noqa: E402
from hiss.audio.vad import SileroVad  # noqa: E402
from hiss.config import default_home  # noqa: E402
from hiss.models import model_path  # noqa: E402
from hiss.wake_acoustic import AcousticWake, pick_threshold, save, score_probe  # noqa: E402
from scripts.measure_wake import segment  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument("--names", default="auto", help="indices of the name utterances, or 'auto'")
    parser.add_argument("--max-name-seconds", type=float, default=1.2)
    parser.add_argument("--home", default=None, help="where to write the calibration")
    args = parser.parse_args()

    from faster_whisper.audio import decode_audio

    audio = decode_audio(args.audio, sampling_rate=16000)
    vad = SileroVad(model_path("vad", default_home() / "models"))
    spans = segment(audio, vad)
    clips = [audio[begin:end] for begin, end in spans]
    lengths = [(end - begin) / 16000 for begin, end in spans]

    if args.names == "auto":
        names = [index for index, seconds in enumerate(lengths) if seconds <= args.max_name_seconds][:3]
    else:
        names = [int(part) for part in args.names.split(",")]
    if not names:
        print("no name utterances found: pass --names with their indices")
        return 1

    name_clips = [clips[index] for index in names]
    templates = [mfcc(clip) for clip in name_clips]

    # Leave-one-out for the positives, all templates for the negatives: the
    # threshold has to separate his name from speech it has never seen.
    positive = []
    for held_out, template in zip(name_clips, templates):
        others = [other for other in templates if other is not template]
        if others:
            positive.append(score_probe(others, held_out))
    negative = [
        score_probe(templates, clip) for index, clip in enumerate(clips) if index not in names
    ]

    worst_name = max(positive) if positive else 0.0
    nearest_other = min(negative) if negative else float("inf")
    threshold = pick_threshold(worst_name, nearest_other)

    wake = AcousticWake(templates=templates, threshold=threshold)
    home = Path(args.home).expanduser() if args.home else default_home()
    path = save(home, wake)

    print(f"name utterances: {names} ({', '.join(f'{lengths[i]:.2f}s' for i in names)})")
    print(f"worst name score: {worst_name:.3f}")
    print(f"nearest ordinary utterance: {nearest_other:.3f}")
    print(f"threshold: {threshold:.3f}")
    if nearest_other <= worst_name:
        print("warning: no clean separation in this recording; the threshold will let one of them through")
    print(f"written to {path}")
    print("This is a threshold on one person's voice, not a trained model.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
