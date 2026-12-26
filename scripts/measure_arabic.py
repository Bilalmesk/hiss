#!/usr/bin/env python3
"""Measure what each Arabic setting buys, on one clip, against a reference.

    python scripts/measure_arabic.py --audio demo.wav --reference "..." --model base

Prints the character error rate for each configuration, so an improvement is a
number rather than a claim.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hiss.audio.asr import (  # noqa: E402
    Whisper,
    bias_prompt,
    load_hotwords,
    normalise_digits,
    strip_tashkeel,
)


def cer(reference: str, hypothesis: str) -> float:
    reference = " ".join(reference.split())
    hypothesis = " ".join(hypothesis.split())
    if not reference:
        return 0.0 if not hypothesis else 1.0
    previous = list(range(len(hypothesis) + 1))
    for i, ref_char in enumerate(reference, 1):
        current = [i]
        for j, hyp_char in enumerate(hypothesis, 1):
            current.append(
                min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ref_char != hyp_char))
            )
        previous = current
    return previous[-1] / len(reference)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--model", default="base")
    parser.add_argument("--language", default="ar")
    parser.add_argument("--hotwords", default=str(Path(__file__).resolve().parent.parent / "hiss" / "hotwords.txt"))
    args = parser.parse_args()

    from faster_whisper.audio import decode_audio

    audio = decode_audio(args.audio, sampling_rate=16000)
    words = load_hotwords(args.hotwords)

    configs = [
        ("plain", None, lambda t: t),
        ("bias list", bias_prompt(words, args.language), lambda t: t),
        ("bias + no tashkeel", bias_prompt(words, args.language), strip_tashkeel),
        ("bias + tashkeel + western digits", bias_prompt(words, args.language), lambda t: normalise_digits(strip_tashkeel(t))),
    ]

    baseline = None
    for label, prompt, clean in configs:
        model = Whisper(args.model, language=args.language, initial_prompt=prompt)
        result = model.transcribe(audio)
        text = clean(result.text).strip()
        score = cer(args.reference, text)
        baseline = score if baseline is None else baseline
        delta = "" if baseline == score else f"  ({100 * (baseline - score) / baseline:+.0f}% vs plain)"
        print(f"{label:34s} CER {score:5.1%}  {result.seconds:5.2f}s{delta}")
        print(f"    {text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
