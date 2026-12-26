"""Voice activity detection, with Silero's ONNX model (MIT).

The question this answers is not "is there noise" but "did a person start and
stop talking", so the caller can cut clean utterances for Whisper instead of
sending it silence.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

SAMPLE_RATE = 16000
WINDOW = 512  # 32 ms
CONTEXT = 64  # the model wants 64 samples of what came just before each window


class SileroVad:
    def __init__(self, model_path: str | Path, threads: int = 1):
        import onnxruntime as ort

        options = ort.SessionOptions()
        options.intra_op_num_threads = max(1, threads)
        options.inter_op_num_threads = 1
        options.log_severity_level = 3
        self.session = ort.InferenceSession(
            str(model_path),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        self._inputs = {i.name for i in self.session.get_inputs()}
        if "state" not in self._inputs:
            raise RuntimeError(
                "this silero_vad.onnx is not the v5 model Hiss expects "
                "(no recurrent state input); delete it from the models folder and restart"
            )
        self.reset()

    def reset(self) -> None:
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros(CONTEXT, dtype=np.float32)
        self._sr = np.array(SAMPLE_RATE, dtype=np.int64)

    def __call__(self, chunk: np.ndarray) -> float:
        """Speech probability for one 512-sample chunk."""
        if chunk.size != WINDOW:
            chunk = np.pad(chunk, (0, max(0, WINDOW - chunk.size)))[:WINDOW]
        # 576 samples: the last 64 of the previous window, then this one.
        audio = np.concatenate([self._context, chunk.astype(np.float32)]).reshape(1, -1)
        outputs = self.session.run(None, {"input": audio, "state": self._state, "sr": self._sr})
        self._state = outputs[1]
        self._context = audio[0, -CONTEXT:].copy()
        return float(np.asarray(outputs[0]).reshape(-1)[0])
