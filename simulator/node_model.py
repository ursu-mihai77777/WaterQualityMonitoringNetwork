import math
import random
from dataclasses import dataclass

LEGACY_EVENTS = ("acid", "base", "mud", "hot", "slow_ph_drift")
ALL_EVENTS = LEGACY_EVENTS + ("stuck", "spike")
METRICS = ("ph", "temperature", "turbidity")


@dataclass
class VirtualNode:
    name: str
    base_ph: float
    base_temp: float
    base_ntu: float
    rng: object = random
    events: tuple = ALL_EVENTS
    ph_drift: float = 0.0
    event: str | None = None
    event_left: int = 0
    event_progress: int = 0
    fault_metric: str | None = None
    fault_value: float | None = None
    spike_delta: float = 0.0

    @classmethod
    def create(cls, name: str, rng, events: tuple = ALL_EVENTS):
        return cls(
            name=name,
            base_ph=rng.uniform(7.0, 7.6),
            base_temp=rng.uniform(16, 21),
            base_ntu=rng.uniform(2, 8),
            rng=rng,
            events=events,
        )

    def maybe_start_event(self, prob: float):
        if self.event is not None or self.rng.random() >= prob:
            return
        self.start_event(self.rng.choice(self.events))

    def start_event(self, event: str, duration: int | None = None):
        self.event = event
        self.event_progress = 0
        self.fault_value = None
        if event == "spike":
            self.event_left = duration or self.rng.randint(1, 3)
            self.fault_metric = self.rng.choice(METRICS)
            sign = self.rng.choice((-1, 1))
            magnitude = {"ph": (1.5, 3.0), "temperature": (5.0, 10.0), "turbidity": (30.0, 80.0)}[self.fault_metric]
            self.spike_delta = self.rng.uniform(*magnitude) * (1 if self.fault_metric == "turbidity" else sign)
        elif event == "stuck":
            self.event_left = duration or self.rng.randint(15, 40)
            self.fault_metric = self.rng.choice(METRICS)
        else:
            self.event_left = duration or self.rng.randint(15, 40)
            self.fault_metric = None

    def stop_event(self):
        self.event = None
        self.event_left = 0

    def read(self, sim_t: float) -> dict:
        rng = self.rng
        day = math.sin(2 * math.pi * (sim_t % 86400) / 86400)
        self.ph_drift += rng.gauss(0, 0.0005)

        values = {
            "ph": self.base_ph + 0.10 * day + self.ph_drift + rng.gauss(0, 0.02),
            "temperature": self.base_temp + 1.5 * day + rng.gauss(0, 0.05),
            "turbidity": max(0.0, self.base_ntu + rng.gauss(0, 0.3)),
        }

        event = self.event or "normal"
        if self.event:
            p = self.event_progress
            if self.event == "acid":
                values["ph"] -= 1.8
            elif self.event == "base":
                values["ph"] += 1.4
            elif self.event == "mud":
                values["turbidity"] += 60 + rng.gauss(0, 8)
            elif self.event == "hot":
                values["temperature"] += 8
            elif self.event == "slow_ph_drift":
                values["ph"] -= 0.04 * p
            elif self.event == "spike":
                values[self.fault_metric] = max(0.0, values[self.fault_metric] + self.spike_delta)
            elif self.event == "stuck":
                if self.fault_value is None:
                    self.fault_value = values[self.fault_metric]
                values[self.fault_metric] = self.fault_value
            self.event_progress += 1
            self.event_left -= 1
            if self.event_left <= 0:
                self.event = None

        return {
            "ph": round(values["ph"], 3),
            "temperature": round(values["temperature"], 2),
            "turbidity": round(values["turbidity"], 2),
            "event": event,
            "label": 0 if event == "normal" else 1,
        }
