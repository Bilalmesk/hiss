#!/usr/bin/env python3
"""Measure the acoustic wake word on a real recording, honestly.

    python scripts/measure_acoustic_wake.py --audio note.wav

Cuts the recording into utterances with the app's own detector, treats the name
utterances as the positive class, and does a leave-one-out comparison: for each
name utterance the templates are built from the *other* two, and every
utterance is then scored against them. Nothing is scored against a template
that saw it.

With three positives this is a threshold tuned on one person's voice, not a
model. Twelve utterances cannot prove it generalises; they can show where the
line sits between his name and everything else he said in the same room on the
same microphone, which is what the number below is.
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
from hiss.wake_acoustic import pick_threshold, score_probe  # noqa: E402
from scripts.measure_wake import segment  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument(
        "--names",
        default="auto",
        help="comma-separated utterance indices that are the name, or 'auto' for the short ones at the start",
    )
    parser.add_argument("--max-name-seconds", type=float, default=1.2)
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

    print(f"{args.audio}: {audio.size / 16000:.1f}s, {len(clips)} utterances")
    print(f"name utterances: {names} ({', '.join(f'{lengths[i]:.2f}s' for i in names)})\n")
    if len(names) < 2:
        print("need at least two name utterances to leave one out")
        return 1

    features = [mfcc(clip) for clip in clips]
    scores = np.full(len(clips), np.inf)
    for held_out in names:
        others = [index for index in names if index != held_out]
        scores[held_out] = score_probe([features[other] for other in others], clips[held_out])
    for index in range(len(clips)):
        if index not in names:
            scores[index] = score_probe([features[name] for name in names], clips[index])

    print("utterance   length   score   what it is")
    for index in sorted(range(len(clips)), key=lambda i: scores[i]):
        print(f"{index:9d} {lengths[index]:6.2f}s {scores[index]:7.3f}   {'NAME' if index in names else ''}")

    positives = sorted(scores[i] for i in names)
    negatives = sorted(scores[i] for i in range(len(clips)) if i not in names)
    print("\nthreshold sweep (lower score = closer to the name)")
    print("  threshold   names caught   false wakes")
    candidates = sorted(set(np.round(np.concatenate([positives, negatives]), 3)))
    for threshold in candidates:
        caught = int(sum(1 for value in positives if value <= threshold))
        false = int(sum(1 for value in negatives if value <= threshold))
        mark = "  <- every name, nothing else" if caught == len(positives) and false == 0 else ""
        print(f"  {threshold:9.3f}   {caught:2d} of {len(positives):2d}       {false:2d}{mark}")

    worst_name, nearest_other = max(positives), min(negatives)
    print(f"\nworst name {worst_name:.3f}, nearest ordinary utterance {nearest_other:.3f}")

    # The case the gate exists for: the name and the command with no pause
    # between them, which arrives as one utterance. Spliced from his own clips,
    # so it is an approximation of how that sounds, not a recording of it.
    if names and negatives:
        command = max(range(len(clips)), key=lambda i: lengths[i] if i not in names else 0)
        spliced = np.concatenate([clips[names[1] if len(names) > 1 else names[0]], clips[command]])
        spliced_score = score_probe([features[name] for name in names], spliced)
        print(f"name followed by a command, no pause (spliced, {lengths[command]:.1f}s after the name): {spliced_score:.3f}")

    if nearest_other > worst_name:
        threshold = pick_threshold(worst_name, nearest_other)
        print(f"\nthe calibration script would set {threshold:.3f}: every name caught, no false wake here.")
        print(f"margin: {nearest_other - worst_name:.3f} between the worst name and the nearest other utterance")
    else:
        print("\nno clean separation: at least one name scores no better than ordinary speech in this recording.")
    print("\nThis is a threshold on one person's voice, three samples, one microphone.")
    print("It is not a trained model and it has not been shown to generalise.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
