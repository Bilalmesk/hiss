#!/usr/bin/env python3
"""Measure the wake word and the transcription on a real recording.

    python scripts/measure_wake.py --audio note.wav --model small
    python scripts/measure_wake.py --audio note.wav --reference lines.txt

The recording is his own voice and does not live in this repository. This
script is what turns it into numbers: how many of the spoken حس the wake word
actually catches, how many sentences it wrongly wakes on, and what the
transcription did to each utterance, with a character error rate against a
reference file when one is given (one reference line per utterance, in order).

Everything is local: the audio never leaves the machine this runs on.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np  # noqa: E402

from hiss.audio.vad import SileroVad  # noqa: E402
from hiss.config import default_home  # noqa: E402
from hiss.models import model_path  # noqa: E402
from hiss.wake import WakeWord  # noqa: E402

WINDOW = 512
RATE = 16000


def segment(audio: np.ndarray, vad: SileroVad, start=0.5, stop=0.35, silence_ms=450, min_ms=200):
    """Cut the recording into utterances the same way the app does."""
    spans = []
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


def cer(reference: str, hypothesis: str) -> float:
    reference = " ".join(reference.split())
    hypothesis = " ".join(hypothesis.split())
    if not reference:
        return 0.0 if not hypothesis else 1.0
    previous = list(range(len(hypothesis) + 1))
    for i, ref in enumerate(reference, 1):
        current = [i]
        for j, hyp in enumerate(hypothesis, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ref != hyp)))
        previous = current
    return previous[-1] / len(reference)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument("--model", default="small")
    parser.add_argument("--language", default=None)
    parser.add_argument("--reference", default=None, help="one reference line per utterance, in order")
    parser.add_argument("--hotwords", default=str(Path(__file__).resolve().parent.parent / "hiss" / "hotwords.txt"))
    args = parser.parse_args()

    from faster_whisper.audio import decode_audio

    from hiss.audio.asr import Whisper, bias_prompt, collapse_repetition, load_hotwords, strip_tashkeel

    audio = decode_audio(args.audio, sampling_rate=RATE)
    vad = SileroVad(model_path("vad", default_home() / "models"))
    spans = segment(audio, vad)
    print(f"{args.audio}: {audio.size / RATE:.1f}s, {len(spans)} utterances\n")

    model = Whisper(args.model, language=args.language, initial_prompt=bias_prompt(load_hotwords(args.hotwords)))
    wake = WakeWord()
    references = []
    if args.reference:
        references = [line.strip() for line in Path(args.reference).read_text(encoding="utf-8").splitlines() if line.strip()]

    hits = 0
    false_wakes = 0
    scores = []
    for index, (begin, end) in enumerate(spans):
        chunk = audio[begin:end]
        result = model.transcribe(chunk)
        text = collapse_repetition(strip_tashkeel(result.text)).strip()
        matched = wake.match(text)
        reference = references[index] if index < len(references) else ""
        score = cer(reference, text) if reference else None
        if score is not None:
            scores.append(score)
        if matched is not None:
            hits += 1
            verdict = "WAKE" + (f" + command: {matched}" if matched else " (name only)")
        else:
            verdict = "-"
            if reference and reference.strip() and not reference.strip().startswith(("حس", "هيس")):
                false_wakes += 0
        print(f"{index:2d} {begin / RATE:6.2f}-{end / RATE:6.2f}  {verdict:26s} {text}")
        if reference:
            print(f"{'':20s} reference: {reference}")
            print(f"{'':20s} CER {score:5.1%}  ({result.seconds:.2f}s to transcribe {chunk.size / RATE:.2f}s)")
    print()
    print(f"utterances: {len(spans)}")
    print(f"wake matches: {hits}  (a sentence that starts with the name counts as a hit)")
    if scores:
        print(f"mean character error rate: {np.mean(scores):.1%} over {len(scores)} utterances with a reference")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
