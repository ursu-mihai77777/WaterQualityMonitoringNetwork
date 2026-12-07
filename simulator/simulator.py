

import argparse
import csv
import json
import math
import os
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

import paho.mqtt.client as mqtt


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
        # NU actualizam baseline-ul cu valori anomale (altfel "invata" anomalia)
        if not is_anomaly:
            diff = x - self.mean
            self.mean += self.alpha * diff
            self.var = (1 - self.alpha) * (self.var + self.alpha * diff * diff)
            self.n += 1
        return is_anomaly


# Praguri absolute (orientative, apa de suprafata / acvariu)
LIMITS = {
    "ph": (6.5, 8.5),
    "temp": (2.0, 30.0),
    "ntu": (0.0, 50.0),
}



@dataclass
class VirtualNode:
    name: str
    base_ph: float
    base_temp: float
    base_ntu: float
    ph_drift: float = 0.0                
    event: str | None = None              
    event_left: int = 0                  
    event_progress: int = 0
    detectors: dict = field(default_factory=lambda: {
        "ph": EwmaDetector(min_std=0.05),
        "temp": EwmaDetector(min_std=0.15),
        "ntu": EwmaDetector(min_std=0.8),
    })

    def maybe_start_event(self, prob: float):
        if self.event is None and random.random() < prob:
            self.event = random.choice(["acid", "base", "mud", "hot", "slow_ph_drift"])
            self.event_left = random.randint(15, 40)
            self.event_progress = 0

    def read(self, sim_t: float) -> dict:
        # ciclu zi/noapte (perioada 24h in timp simulat)
        day = math.sin(2 * math.pi * (sim_t % 86400) / 86400)
        self.ph_drift += random.gauss(0, 0.0005)          # deriva normala, foarte lenta

        ph = self.base_ph + 0.10 * day + self.ph_drift + random.gauss(0, 0.02)
        temp = self.base_temp + 1.5 * day + random.gauss(0, 0.05)
        ntu = max(0.0, self.base_ntu + random.gauss(0, 0.3))

        label = "normal"
        if self.event:
            label = self.event
            p = self.event_progress
            if self.event == "acid":            # oțet: pH scade brusc
                ph -= 1.8
            elif self.event == "base":          # bicarbonat: pH creste
                ph += 1.4
            elif self.event == "mud":           # pamant: turbiditate mare
                ntu += 60 + random.gauss(0, 8)
            elif self.event == "hot":           # apa calda
                temp += 8
            elif self.event == "slow_ph_drift": # poluare lenta
                ph -= 0.04 * p
            self.event_progress += 1
            self.event_left -= 1
            if self.event_left <= 0:
                self.event = None

        values = {"ph": round(ph, 3), "temp": round(temp, 2), "ntu": round(ntu, 2)}

        # detectia "edge"
        flags = {}
        for key, val in values.items():
            lo, hi = LIMITS[key]
            threshold_hit = not (lo <= val <= hi)
            ewma_hit = self.detectors[key].update(val)
            flags[key] = int(threshold_hit or ewma_hit)

        return {
            **values,
            "anomaly": int(any(flags.values())),
            "anomaly_ph": flags["ph"],
            "anomaly_temp": flags["temp"],
            "anomaly_ntu": flags["ntu"],
            "label": 0 if label == "normal" else 1,   # adevarul (ground truth), pt. evaluare
            "event": label,                            # doar in CSV
        }


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Simulator noduri calitatea apei")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--nodes", type=int, default=2)
    ap.add_argument("--interval", type=float, default=2.0, help="secunde reale intre citiri")
    ap.add_argument("--speed", type=float, default=30.0, help="factor de accelerare a timpului simulat")
    ap.add_argument("--anomaly-prob", type=float, default=0.01, help="probabilitatea de a porni o anomalie la fiecare citire")
    ap.add_argument("--csv", default="data/simulated_readings.csv")
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args()

    if args.seed is not None:
        random.seed(args.seed)

    nodes = [
        VirtualNode(
            name=f"node{i + 1}",
            base_ph=random.uniform(7.0, 7.6),
            base_temp=random.uniform(16, 21),
            base_ntu=random.uniform(2, 8),
        )
        for i in range(args.nodes)
    ]

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="wq-simulator")
    client.connect(args.host, args.port, keepalive=60)
    client.loop_start()
    

    os.makedirs(os.path.dirname(args.csv) or ".", exist_ok=True)
    new_file = not os.path.exists(args.csv)
    f = open(args.csv, "a", newline="")
    writer = csv.writer(f)
    if new_file:
        writer.writerow(["timestamp", "node", "ph", "temp", "ntu", "anomaly",
                         "anomaly_ph", "anomaly_temp", "anomaly_ntu", "label", "event"])

    sim_t = time.time()
    try:
        while True:
            sim_t += args.interval * args.speed
            for node in nodes:
                node.maybe_start_event(args.anomaly_prob)
                r = node.read(sim_t)
                payload = {k: v for k, v in r.items() if k != "event"}
                client.publish(f"water/{node.name}/telemetry", json.dumps(payload))

                ts = datetime.now(timezone.utc).isoformat()
                writer.writerow([ts, node.name, r["ph"], r["temp"], r["ntu"], r["anomaly"],
                                 r["anomaly_ph"], r["anomaly_temp"], r["anomaly_ntu"],
                                 r["label"], r["event"]])
                mark = "  <-- ANOMALIE" if r["anomaly"] else ""
                print(f"{node.name}: pH={r['ph']:.2f}  T={r['temp']:.1f}°C  "
                      f"NTU={r['ntu']:.1f}  [{r['event']}]{mark}")
            f.flush()
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nOprit.")
    finally:
        f.close()
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
