"""The models Hiss downloads, where they come from, and what licence each one is.

Every entry names its licence on purpose. A public repo that ships an AGPL
weight file is a licence problem nobody sees until it is expensive, so the
rule here is: permissive only, and say which.
"""

from __future__ import annotations

import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ModelSpec:
    filename: str
    url: str
    licence: str
    source: str
    about: str


MODELS: dict[str, ModelSpec] = {
    "vad": ModelSpec(
        filename="silero_vad.onnx",
        url="https://github.com/snakers4/silero-vad/raw/master/src/silero_vad/data/silero_vad.onnx",
        licence="MIT",
        source="snakers4/silero-vad",
        about="Voice activity detection: is this 32 ms of audio a voice or not.",
    ),
    "detector": ModelSpec(
        filename="yolox_s.onnx",
        url="https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_s.onnx",
        licence="Apache-2.0",
        source="Megvii-BaseDetection/YOLOX",
        about="Object detection on the camera: 80 everyday classes.",
    ),
}

# Whisper weights are fetched by faster-whisper itself, from Hugging Face,
# on first use. They are MIT (OpenAI Whisper) converted to CTranslate2.


def model_path(key: str, models_dir: Path) -> Path:
    return models_dir / MODELS[key].filename


def ensure(key: str, models_dir: Path, quiet: bool = False) -> Path:
    """Return the local path of a model, downloading it once if needed."""
    spec = MODELS[key]
    dest = model_path(key, models_dir)
    if dest.exists() and dest.stat().st_size > 1024:
        return dest
    models_dir.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    if not quiet:
        print(f"hiss: fetching {spec.filename} ({spec.about}) from {spec.source}", file=sys.stderr)
    with urllib.request.urlopen(spec.url, timeout=120) as response:
        total = int(response.headers.get("Content-Length") or 0)
        done = 0
        with open(tmp, "wb") as handle:
            while True:
                chunk = response.read(1 << 20)
                if not chunk:
                    break
                handle.write(chunk)
                done += len(chunk)
                if not quiet and total:
                    pct = 100 * done / total
                    print(f"\rhiss: {spec.filename} {pct:5.1f}%", end="", file=sys.stderr)
    if not quiet:
        print("", file=sys.stderr)
    tmp.replace(dest)
    return dest
