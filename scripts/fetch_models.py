#!/usr/bin/env python3
"""Download the models Hiss uses, and print what licence each one carries."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hiss.config import default_home  # noqa: E402
from hiss.models import MODELS, ensure  # noqa: E402


def main() -> int:
    models_dir = default_home() / "models"
    for key, spec in MODELS.items():
        path = ensure(key, models_dir)
        print(f"{spec.filename:20s} {path.stat().st_size / 1e6:6.1f} MB  {spec.licence:12s} {spec.source}")
    print("\nWhisper weights are fetched by faster-whisper on first run (MIT, OpenAI Whisper).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
