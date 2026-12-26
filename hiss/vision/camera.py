"""The camera, or a video file standing in for one."""

from __future__ import annotations

from pathlib import Path

import numpy as np


class Camera:
    def __init__(self, spec: str = "0", width: int = 1280, height: int = 720):
        self.spec = spec
        self.width = width
        self.height = height
        self._capture = None
        self.description = f"camera {spec}"

    def open(self) -> None:
        import cv2

        candidate = Path(str(self.spec)).expanduser()
        if str(self.spec) not in ("", "0", "1") and candidate.exists():
            target: object = str(candidate)
            self.description = f"video ({candidate.name})"
        else:
            try:
                target = int(str(self.spec))
            except ValueError:
                target = str(self.spec)
            self.description = f"camera {target}"
        capture = cv2.VideoCapture(target)
        if not capture.isOpened():
            raise RuntimeError(f"cannot open {self.description}")
        if isinstance(target, int):
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self._capture = capture

    def read(self) -> np.ndarray | None:
        if self._capture is None:
            return None
        ok, frame = self._capture.read()
        if not ok:
            return None
        return frame

    def rewind(self) -> None:
        """A file loops; a camera never needs this."""
        if self._capture is not None and not str(self.spec).isdigit():
            import cv2

            self._capture.set(cv2.CAP_PROP_POS_FRAMES, 0)

    def close(self) -> None:
        if self._capture is not None:
            self._capture.release()
            self._capture = None
