import os
import time

from baseline import METRICS, BaselineDetector


class EdgeDetector:
    def __init__(self, model_dir: str | None = None, use_ae: bool = True, ae_backend: str | None = None):
        self.ae = None
        if use_ae and model_dir and os.path.exists(os.path.join(model_dir, "model_config.json")):
            from edge_model import EdgeAnomalyModel
            self.ae = EdgeAnomalyModel(model_dir, backend=ae_backend)
        self.baselines: dict[str, BaselineDetector] = {}

    @property
    def ae_backend(self) -> str:
        return self.ae.backend if self.ae else "dezactivat"

    def reset(self, node: str):
        self.baselines.pop(node, None)
        if self.ae:
            self.ae.buffers.pop(node, None)

    def process(self, node: str, seq: int, ts: int, values: dict) -> dict:
        t0 = time.perf_counter()
        baseline = self.baselines.setdefault(node, BaselineDetector())
        b = baseline.evaluate(values)
        t1 = time.perf_counter()

        ae_score, ae_flag, ae_metric = None, 0, ""
        if self.ae:
            ae_score, ae_flag = self.ae.update(node, values["ph"], values["temperature"], values["turbidity"])
            if ae_flag:
                ae_metric = METRICS[int(self.ae.last_feature_error.argmax())]
        t2 = time.perf_counter()

        baseline_metrics = [m for m in METRICS if b[m]["threshold"] or b[m]["ewma"]]
        ewma_flag = int(bool(baseline_metrics))
        metrics = list(baseline_metrics)
        if ae_metric and ae_metric not in metrics:
            metrics.append(ae_metric)
        methods = [name for name, flag in (("ewma", ewma_flag), ("ae", ae_flag)) if flag]

        out = {
            "seq": seq,
            "ts": ts,
            "ewma": ewma_flag,
            "ae": int(ae_flag),
            "anomaly": int(ewma_flag or ae_flag),
            "methods": ",".join(methods),
            "metrics": ",".join(metrics),
            "baseline_us": round((t1 - t0) * 1e6, 1),
            "ae_us": round((t2 - t1) * 1e6, 1),
        }
        for m in METRICS:
            out[f"z_{m}"] = round(b[m]["z"], 3)
        if ae_score is not None:
            out["ae_score"] = round(float(ae_score), 4)
        return out
