import os
import time

from baseline import METRICS, BaselineDetector

DEFAULT_AE_GATE = float(os.environ.get("EDGE_AE_GATE", "2.0"))
DEFAULT_FLAT_N = int(os.environ.get("EDGE_FLAT_N", "4"))


class FlatlineDetector:
    def __init__(self, n: int):
        self.n = n
        self.last = {}
        self.count = {}

    def update(self, values: dict) -> list:
        hits = []
        for m in METRICS:
            x = values[m]
            self.count[m] = self.count.get(m, 0) + 1 if self.last.get(m) == x else 1
            self.last[m] = x
            if self.n and self.count[m] >= self.n:
                hits.append(m)
        return hits


class EdgeDetector:
    def __init__(self, model_dir: str | None = None, use_ae: bool = True, ae_backend: str | None = None,
                 ae_gate: float = DEFAULT_AE_GATE, flat_n: int = DEFAULT_FLAT_N):
        self.ae = None
        if use_ae and model_dir and os.path.exists(os.path.join(model_dir, "model_config.json")):
            from edge_model import EdgeAnomalyModel
            self.ae = EdgeAnomalyModel(model_dir, backend=ae_backend)
        self.ae_gate = ae_gate
        self.flat_n = flat_n
        self.baselines: dict[str, BaselineDetector] = {}
        self.flatlines: dict[str, FlatlineDetector] = {}

    @property
    def ae_backend(self) -> str:
        return self.ae.backend if self.ae else "dezactivat"

    def describe(self) -> str:
        return f"autoencoder: {self.ae_backend}, poarta z: {self.ae_gate or 'dezactivata'}, flatline: {self.flat_n or 'dezactivat'}"

    def reset(self, node: str):
        self.baselines.pop(node, None)
        self.flatlines.pop(node, None)
        if self.ae:
            self.ae.buffers.pop(node, None)

    def process(self, node: str, seq: int, ts: int, values: dict) -> dict:
        t0 = time.perf_counter()
        b = self.baselines.setdefault(node, BaselineDetector()).evaluate(values)
        flat_metrics = self.flatlines.setdefault(node, FlatlineDetector(self.flat_n)).update(values)
        t1 = time.perf_counter()

        ae_score, ae_raw, ae_metric = None, 0, ""
        if self.ae:
            ae_score, ae_raw = self.ae.update(node, values["ph"], values["temperature"], values["turbidity"])
            if ae_raw:
                ae_metric = METRICS[int(self.ae.last_feature_error.argmax())]
        t2 = time.perf_counter()

        z_max = max(abs(b[m]["z"]) for m in METRICS)
        ae_flag = int(ae_raw and (not self.ae_gate or z_max >= self.ae_gate))
        baseline_metrics = [m for m in METRICS if b[m]["threshold"] or b[m]["ewma"]]
        ewma_flag = int(bool(baseline_metrics))
        flat_flag = int(bool(flat_metrics))

        metrics = list(baseline_metrics)
        for m in ([ae_metric] if ae_flag else []) + flat_metrics:
            if m and m not in metrics:
                metrics.append(m)
        methods = [name for name, flag in (("ewma", ewma_flag), ("ae", ae_flag), ("flat", flat_flag)) if flag]

        out = {
            "seq": seq,
            "ts": ts,
            "ewma": ewma_flag,
            "ae": ae_flag,
            "ae_raw": int(ae_raw),
            "flat": flat_flag,
            "anomaly": int(ewma_flag or ae_flag or flat_flag),
            "methods": ",".join(methods),
            "metrics": ",".join(metrics),
            "baseline_us": round((t1 - t0) * 1e6, 1),
            "ae_us": round((t2 - t1) * 1e6, 1),
            "z_max": round(z_max, 3),
        }
        for m in METRICS:
            out[f"z_{m}"] = round(b[m]["z"], 3)
        if ae_score is not None:
            out["ae_score"] = round(float(ae_score), 4)
        return out
