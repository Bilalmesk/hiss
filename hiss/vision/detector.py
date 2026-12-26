"""Object detection with YOLOX-s, exported to ONNX (Apache-2.0).

Why YOLOX and not YOLOv8: the Ultralytics weights are AGPL-3.0, which on a
public repo would drag the licence of everything it touches along with it.
YOLOX comes from Megvii under Apache-2.0 and does the same job at the same
speed. The model is 35 MB and runs on a CPU at a usable frame rate.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

COCO_CLASSES = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck",
    "boat", "traffic light", "fire hydrant", "stop sign", "parking meter", "bench",
    "bird", "cat", "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra",
    "giraffe", "backpack", "umbrella", "handbag", "tie", "suitcase", "frisbee",
    "skis", "snowboard", "sports ball", "kite", "baseball bat", "baseball glove",
    "skateboard", "surfboard", "tennis racket", "bottle", "wine glass", "cup",
    "fork", "knife", "spoon", "bowl", "banana", "apple", "sandwich", "orange",
    "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch",
    "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse",
    "remote", "keyboard", "cell phone", "microwave", "oven", "toaster", "sink",
    "refrigerator", "book", "clock", "vase", "scissors", "teddy bear",
    "hair drier", "toothbrush",
]

# The ONNX in Megvii's 0.1.1rc0 release is exported with decode_in_inference
# on: its 8400 rows already hold boxes in input pixels, so there are no grids
# and strides to apply here. tests/test_detector.py pins this: if the release
# is ever re-exported the other way, the person-on-a-frame test goes red
# instead of Hiss drawing boxes in the wrong place.
DECODED_IN_INFERENCE = False


@dataclass
class Box:
    label: str
    score: float
    x: float
    y: float
    w: float
    h: float

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h


class Detector:
    def __init__(
        self,
        model_path: str | Path,
        input_size: int = 640,
        conf: float = 0.35,
        iou: float = 0.45,
        threads: int = 0,
    ):
        import onnxruntime as ort

        options = ort.SessionOptions()
        if threads:
            options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        options.log_severity_level = 3
        self.session = ort.InferenceSession(
            str(model_path),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        self.input_name = self.session.get_inputs()[0].name
        self.input_size = input_size
        self.conf = conf
        self.iou = iou

    def _preprocess(self, frame: np.ndarray) -> tuple[np.ndarray, float]:
        import cv2

        height, width = frame.shape[:2]
        ratio = min(self.input_size / height, self.input_size / width)
        new_w, new_h = int(round(width * ratio)), int(round(height * ratio))
        resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        canvas = np.full((self.input_size, self.input_size, 3), 114, dtype=np.uint8)
        canvas[:new_h, :new_w] = resized
        # YOLOX takes BGR in 0..255, not normalised, laid out NCHW.
        tensor = canvas.astype(np.float32).transpose(2, 0, 1)[None]
        return tensor, ratio

    def detect(self, frame: np.ndarray) -> list[Box]:
        if frame is None or frame.size == 0:
            return []
        tensor, ratio = self._preprocess(frame)
        output = self.session.run(None, {self.input_name: tensor})[0]
        return self.decode(output, ratio)

    def decode(self, output: np.ndarray, ratio: float) -> list[Box]:
        """Turn the raw network output into boxes in the original frame."""
        rows = np.asarray(output).reshape(-1, 85)
        scores_all = rows[:, 4:5] * rows[:, 5:]
        keep = scores_all.max(axis=1) > self.conf
        if not keep.any():
            return []
        rows = rows[keep]
        scores_all = scores_all[keep]
        class_ids = scores_all.argmax(axis=1)
        scores = scores_all[np.arange(len(rows)), class_ids]

        if DECODED_IN_INFERENCE:
            cx, cy, w, h = rows[:, 0], rows[:, 1], rows[:, 2], rows[:, 3]
        else:
            strides, grids = _grids(self.input_size)
            strides = strides[keep]
            grids = grids[keep]
            cx = (rows[:, 0] + grids[:, 0]) * strides
            cy = (rows[:, 1] + grids[:, 1]) * strides
            w = np.exp(rows[:, 2]) * strides
            h = np.exp(rows[:, 3]) * strides

        x1 = (cx - w / 2) / ratio
        y1 = (cy - h / 2) / ratio
        x2 = (cx + w / 2) / ratio
        y2 = (cy + h / 2) / ratio
        boxes = np.stack([x1, y1, x2, y2], axis=1)

        results: list[Box] = []
        for class_id in np.unique(class_ids):
            mask = class_ids == class_id
            kept = _nms(boxes[mask], scores[mask], self.iou)
            for index in kept:
                box = boxes[mask][index]
                results.append(
                    Box(
                        label=COCO_CLASSES[int(class_id)] if int(class_id) < len(COCO_CLASSES) else str(class_id),
                        score=float(scores[mask][index]),
                        x=float(box[0]),
                        y=float(box[1]),
                        w=float(box[2] - box[0]),
                        h=float(box[3] - box[1]),
                    )
                )
        results.sort(key=lambda b: b.score, reverse=True)
        return results


def _grids(input_size: int) -> tuple[np.ndarray, np.ndarray]:
    """The anchor grid YOLOX's head is laid out on, stride by stride."""
    grids = []
    stride_values = []
    for stride in (8, 16, 32):
        cells = int(input_size) // stride
        xv, yv = np.meshgrid(np.arange(cells), np.arange(cells))
        grids.append(np.stack((xv, yv), 2).reshape(1, -1, 2))
        stride_values.append(np.full((1, cells * cells, 1), stride, dtype=np.float32))
    return (
        np.concatenate(stride_values, axis=1).reshape(-1),
        np.concatenate(grids, axis=1).reshape(-1, 2).astype(np.float32),
    )


def _nms(boxes: np.ndarray, scores: np.ndarray, iou_threshold: float) -> list[int]:
    if len(boxes) == 0:
        return []
    order = scores.argsort()[::-1]
    areas = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
    keep: list[int] = []
    while order.size:
        current = order[0]
        keep.append(int(current))
        if order.size == 1:
            break
        rest = order[1:]
        xx1 = np.maximum(boxes[current, 0], boxes[rest, 0])
        yy1 = np.maximum(boxes[current, 1], boxes[rest, 1])
        xx2 = np.minimum(boxes[current, 2], boxes[rest, 2])
        yy2 = np.minimum(boxes[current, 3], boxes[rest, 3])
        inter = np.maximum(0.0, xx2 - xx1) * np.maximum(0.0, yy2 - yy1)
        union = areas[current] + areas[rest] - inter
        order = rest[inter / np.maximum(union, 1e-6) <= iou_threshold]
    return keep
