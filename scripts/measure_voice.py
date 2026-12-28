#!/usr/bin/env python3
"""Measure the voice, because "it works" is not a report.

    python scripts/measure_voice.py

Three numbers matter for a thing that answers you out loud:

- how long after a sentence is decided before sound starts (the wait he feels)
- how long the whole reply takes against how long it lasts (the ratio that says
  whether the machine keeps up, and whether it would ever keep up with a book)
- what it costs while it is not speaking (a voice that idles at a core is a
  voice he turns off)

Timing is synthesis only. This machine has no audio device, so playback is not
in these numbers; the wait before sound is the first chunk, which is what a
speaker would start playing.
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hiss.voice import ACKNOWLEDGEMENT, Voice  # noqa: E402

REPLIES = [
    ("the acknowledgement", ACKNOWLEDGEMENT["ar"]),
    ("one short sentence", "فتحت المتصفح، وقرأت الشاشة."),
    (
        "three sentences",
        "فتحت المتصفح وقرأت الشاشة. أمامك ثلاث نوافذ مفتوحة، وأنا لا أرى فيها شيئا يحتاج منك قرارا. "
        "إن أردت أن أكتب في الحقل الأول، قل لي ماذا أكتب.",
    ),
]


def rss_mb() -> float:
    try:
        with open("/proc/self/status", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / 1024
    except OSError:
        pass
    return 0.0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=None, help="path to a piper .onnx voice")
    parser.add_argument("--language", default="ar")
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args()

    from hiss.config import default_home

    model = Path(args.model) if args.model else None
    if model is None:
        candidates = sorted((default_home() / "models").glob(f"{args.language}_*.onnx"))
        if not candidates:
            print("no voice model in the data folder: run scripts/fetch_models.py")
            return 1
        model = candidates[0]

    before = rss_mb()
    started = time.perf_counter()
    voice = Voice(model, language=args.language)
    load_seconds = time.perf_counter() - started
    after = rss_mb()
    print(f"voice: {model.name}")
    print(f"load: {load_seconds * 1000:.0f} ms, memory {before:.0f} MB -> {after:.0f} MB\n")

    print(f"{'what':22s} {'first chunk':>12s} {'total':>9s} {'audio':>7s} {'kept up':>8s} {'idle CPU':>9s}")
    for label, text in REPLIES:
        firsts, totals, audios = [], [], []
        for _ in range(args.runs):
            cpu_before = time.process_time()
            wall = time.perf_counter()
            first = None
            audio = 0.0
            rate = 22050
            for chunk in voice.voice.synthesize(text):
                if first is None:
                    first = time.perf_counter() - wall
                piece = getattr(chunk, "audio_float_array", None)
                if piece is not None:
                    rate = int(getattr(chunk, "sample_rate", rate) or rate)
                    audio += len(piece) / rate
            total = time.perf_counter() - wall
            idle = time.process_time() - cpu_before
            firsts.append((first or total) * 1000)
            totals.append(total * 1000)
            audios.append(audio)
            idle_cpu = max(0.0, idle - 0.0)
        first_ms = statistics.median(firsts)
        total_ms = statistics.median(totals)
        audio_s = statistics.median(audios)
        ratio = audio_s / (total_ms / 1000) if total_ms else 0.0
        print(
            f"{label:22s} {first_ms:9.0f} ms {total_ms:6.0f} ms {audio_s:5.2f} s {ratio:7.1f}x "
            f"{(idle_cpu * 1000):7.0f} ms"
        )

    # What he waits for when it answers its name: nothing, if it was kept.
    ack = ACKNOWLEDGEMENT[args.language]
    replays = []
    for _ in range(20):
        started = time.perf_counter()
        voice.say(ack)
        replays.append((time.perf_counter() - started) * 1000)
    print(f"\n{ack!r} replayed from memory: {statistics.median(replays):.2f} ms")

    # Idle: what it costs to sit loaded and say nothing.
    cpu = time.process_time()
    wall = time.perf_counter()
    time.sleep(1.0)
    print(
        f"\nidle: {(time.process_time() - cpu) * 1000:.1f} ms of CPU over "
        f"{(time.perf_counter() - wall) * 1000:.0f} ms of wall time, {rss_mb():.0f} MB resident"
    )
    print("\nSynthesis only: this machine has no speaker, so playback is not measured here.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
