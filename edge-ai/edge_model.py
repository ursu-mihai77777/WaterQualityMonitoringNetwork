import json
import os
import warnings
from collections import deque

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
warnings.filterwarnings("ignore", message=".*tf.lite.Interpreter is deprecated.*")

import numpy as np

FEATURES = ["ph", "temp", "ntu"]


def make_windows(df_values: np.ndarray, window: int) -> np.ndarray:
    n, f = df_values.shape
    if n < window:
        return np.empty((0, window * f), dtype=np.float32)
    idx = np.arange(window)[None, :] + np.arange(n - window + 1)[:, None]
    return df_values[idx].reshape(-1, window * f).astype(np.float32)


def normalize_windows(windows: np.ndarray, std: np.ndarray) -> np.ndarray:
    f = len(std)
    z = windows.reshape(len(windows), -1, f)
    z = (z - z.mean(axis=1, keepdims=True)) / std
    return z.reshape(len(windows), -1).astype(np.float32)


def _load_interpreter(path):
    for mod, attr in (("ai_edge_litert.interpreter", "Interpreter"),
                      ("tflite_runtime.interpreter", "Interpreter")):
        try:
            m = __import__(mod, fromlist=[attr])
            return getattr(m, attr)(model_path=path), mod
        except Exception:
            pass
    try:
        import tensorflow as tf
        return tf.lite.Interpreter(model_path=path), "tensorflow"
    except Exception:
        return None, None


class EdgeAnomalyModel:
    def __init__(self, model_dir: str, backend: str | None = None):
        with open(os.path.join(model_dir, "model_config.json")) as f:
            self.cfg = json.load(f)
        self.window = self.cfg["window"]
        self.std = np.array(self.cfg["std"], dtype=np.float32)
        self.threshold = float(self.cfg["threshold"])
        self.buffers: dict[str, deque] = {}

        tfl_path = os.path.join(model_dir, self.cfg["tflite_file"])
        self.interpreter, self.backend = (None, None) if backend == "numpy" else _load_interpreter(tfl_path)
        if self.interpreter is not None:
            self.interpreter.allocate_tensors()
            self.inp = self.interpreter.get_input_details()[0]
            self.out = self.interpreter.get_output_details()[0]
        else:
            w = np.load(os.path.join(model_dir, self.cfg["float_weights_file"]))
            self.layers = [(w[f"W{i}"], w[f"b{i}"]) for i in range(len(w.files) // 2)]
            self.backend = "numpy (fallback float)"

    def _reconstruct(self, x: np.ndarray) -> np.ndarray:
        if self.interpreter is None:
            h = x[None, :]
            for i, (W, b) in enumerate(self.layers):
                h = h @ W + b
                if i < len(self.layers) - 1:
                    h = np.maximum(h, 0.0)
            return h[0]
        xin = x[None, :].astype(np.float32)
        if self.inp["dtype"] == np.int8:
            s, z = self.inp["quantization"]
            xin = np.clip(np.round(xin / s + z), -128, 127).astype(np.int8)
        self.interpreter.set_tensor(self.inp["index"], xin)
        self.interpreter.invoke()
        y = self.interpreter.get_tensor(self.out["index"])
        if self.out["dtype"] == np.int8:
            s, z = self.out["quantization"]
            y = (y.astype(np.float32) - z) * s
        return y[0]

    def score_window(self, raw_window: np.ndarray) -> float:
        x = normalize_windows(raw_window[None, ...], self.std)[0]
        rec = self._reconstruct(x)
        sq = (x - rec) ** 2
        self.last_feature_error = sq.reshape(-1, len(self.std)).mean(axis=0)
        return float(np.mean(sq)) / self.threshold

    def update(self, node: str, ph: float, temp: float, ntu: float):
        buf = self.buffers.setdefault(node, deque(maxlen=self.window))
        buf.append((ph, temp, ntu))
        if len(buf) < self.window:
            return None, 0
        score = self.score_window(np.array(buf, dtype=np.float32))
        return score, int(score > 1.0)
