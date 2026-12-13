import math
from dataclasses import dataclass, field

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

    def update(self, x: float) -> bool:
        if self.mean is None:
            self.mean = x
            self.n = 1
            return False
        std = max(math.sqrt(self.var), self.min_std)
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

    def update(self, values: dict) -> dict:
        flags = {}
        for metric, (lo, hi) in LIMITS.items():
            x = values[metric]
            ewma_hit = self.detectors[metric].update(x)
            flags[metric] = int(not (lo <= x <= hi) or ewma_hit)
        return flags
