"""The detector's geometry, without needing the model or a camera.

YOLOX's head is laid out on a fixed grid (80x80, 40x40, 20x20 cells for a
640 input) and each row holds an offset inside its cell, not a finished box.
Getting that decode wrong is the classic way to draw boxes next to the object
instead of around it, so it is pinned here with rows shaped exactly like the
network's own output.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from hiss.vision.detector import COCO_CLASSES, Detector


def row_index(gx: int, gy: int, cells: int = 80, offset: int = 0) -> int:
    """Index of a cell in the concatenated 80x80 + 40x40 + 20x20 grid."""
    return offset + gy * cells + gx


def make_rows(entries):
    """entries: (index, tx, ty, w, h, objectness, class_score, class_id)."""
    rows = np.zeros((8400, 85), dtype=np.float32)
    for index, tx, ty, w, h, objectness, class_score, class_id in entries:
        rows[index, 0] = tx
        rows[index, 1] = ty
        rows[index, 2] = math.log(w / 8.0)   # stride 8 for the first grid
        rows[index, 3] = math.log(h / 8.0)
        rows[index, 4] = objectness
        rows[index, 5 + class_id] = class_score
    return rows


def detector():
    instance = Detector.__new__(Detector)
    instance.input_size = 640
    instance.conf = 0.35
    instance.iou = 0.45
    return instance


def test_box_is_scaled_back_to_the_frame():
    # Cell (40, 40) on the stride-8 grid, centre of the 640 input, 160x320 box.
    person = COCO_CLASSES.index("person")
    rows = make_rows([(row_index(40, 40), 0.0, 0.0, 160, 320, 1.0, 0.9, person)])
    boxes = detector().decode(rows, ratio=0.5)  # a 1280x1280 frame was letterboxed to 640
    assert len(boxes) == 1
    box = boxes[0]
    assert box.label == "person"
    assert box.x == pytest.approx(480) and box.y == pytest.approx(320)
    assert box.w == pytest.approx(320) and box.h == pytest.approx(640)
    assert abs(box.score - 0.9) < 1e-5


def test_overlapping_duplicates_are_merged():
    person = COCO_CLASSES.index("person")
    cup = COCO_CLASSES.index("cup")
    rows = make_rows(
        [
            (row_index(40, 40), 0.0, 0.0, 200, 400, 1.0, 0.90, person),
            (row_index(41, 40), 0.0, 0.0, 200, 400, 1.0, 0.80, person),
            (row_index(10, 10), 0.0, 0.0, 40, 40, 1.0, 0.70, cup),
        ]
    )
    labels = sorted(box.label for box in detector().decode(rows, ratio=1.0))
    assert labels == ["cup", "person"]


def test_weak_detections_are_dropped():
    person = COCO_CLASSES.index("person")
    rows = make_rows([(row_index(40, 40), 0.0, 0.0, 100, 100, 1.0, 0.10, person)])
    assert detector().decode(rows, ratio=1.0) == []


def test_nothing_detected_is_not_an_error():
    assert detector().decode(np.zeros((8400, 85), dtype=np.float32), ratio=1.0) == []


def test_grid_matches_the_network_head():
    from hiss.vision.detector import _grids

    strides, grids = _grids(640)
    assert strides.shape == (8400,) and grids.shape == (8400, 2)
    assert strides[0] == 8 and strides[-1] == 32
    assert tuple(grids[row_index(3, 5)]) == (3.0, 5.0)
