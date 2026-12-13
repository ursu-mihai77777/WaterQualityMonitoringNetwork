import math
from dataclasses import dataclass, field

METRICS = ("ph", "temperature", "turbidity")

LIMITS = {
    "ph": (6.5, 8.5),
    "temperature": (2.0, 30.0),
    "turbidity": (0.0, 50.0),
}


@dataclass
class EwmaDetector:
    alpha: float = 0.05
    k: float = 4.0
    warmup: int = 20
    min_std: float = 0.05
    mean: float | None = None
    var: float = 0.0
    n: int = 0
    last_z: float = 0.0

    def update(self, x: float) -> bool:
        if self.mean is None:
            self.mean = x
            self.n = 1
            self.last_z = 0.0
            return False
        std = max(math.sqrt(self.var), self.min_std)
        self.last_z = (x - self.mean) / std
        is_anomaly = self.n >= self.warmup and abs(x - self.mean) > self.k * std
        if not is_anomaly:
            diff = x - self.mean
            self.mean += self.alpha * diff
            self.var = (1 - self.alpha) * (self.var + self.alpha * diff * diff)
            self.n += 1
        return is_anomaly


@dataclass
class BaselineDetector:
    detectors: dict = field(default_factory=lambda: {
        "ph": EwmaDetector(min_std=0.05),
        "temperature": EwmaDetector(min_std=0.15),
        "turbidity": EwmaDetector(min_std=0.8),
    })

    def evaluate(self, values: dict) -> dict:
        out = {}
        for metric in METRICS:
            lo, hi = LIMITS[metric]
            x = values[metric]
            ewma_hit = self.detectors[metric].update(x)
            out[metric] = {
                "threshold": int(not (lo <= x <= hi)),
                "ewma": int(ewma_hit),
                "z": self.detectors[metric].last_z,
            }
        return out

    def update(self, values: dict) -> dict:
        return {m: int(r["threshold"] or r["ewma"]) for m, r in self.evaluate(values).items()}
