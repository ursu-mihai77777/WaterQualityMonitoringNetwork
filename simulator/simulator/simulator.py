"""
Simulator de noduri senzor pentru Water Quality Monitoring Network (Pasul 0).

Fiecare nod virtual:
  - genereaza pH, temperatura si turbiditate realiste (ciclu zi/noapte, zgomot, drift lent);
  - injecteaza din cand in cand anomalii (acid, baza, noroi, apa calda, drift lent de pH);
  - ruleaza local detectorul "edge" (praguri fixe + EWMA cu adaptare la drift),
    exact logica pe care o vei porta mai tarziu pe ESP32;
  - publica JSON pe MQTT:  water/<nod>/telemetry
  - salveaza totul in CSV (cu eticheta reala "label"), util pentru antrenarea modelului TinyML.

Rulare:
    pip install -r requirements.txt
    python simulator.py                       # 2 noduri, o citire la 2 s
    python simulator.py --nodes 3 --interval 1
    python simulator.py --speed 60            # timp accelerat (1 s real = 60 s simulat)
    python simulator.py --no-model            # doar baseline (praguri + EWMA)

Daca exista ../model/model_config.json, fiecare nod ruleaza si autoencoderul TinyML
(edge_model.py). Mesajul MQTT contine atunci:
    anomaly_ewma  - decizia pragurilor + EWMA
    anomaly_ml    - decizia autoencoderului
    ml_score      - eroare / prag  (>1 = anomalie)
    anomaly       - decizia finala a nodului = anomaly_ewma OR anomaly_ml
"""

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


# ---------------------------------------------------------------------------
# Detectorul edge: praguri fixe + EWMA (medie si varianta exponentiala)
# ---------------------------------------------------------------------------
@dataclass
class EwmaDetector:
    alpha: float = 0.05        # cat de repede urmareste baseline-ul (drift lent)
    k: float = 4.0             # cate deviatii standard inseamna anomalie
    warmup: int = 20           # nr. de citiri inainte sa decida
    min_std: float = 0.05      # prag minim de std (evita alarme din zgomot foarte mic)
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


# ---------------------------------------------------------------------------
# Nod senzor virtual
# ---------------------------------------------------------------------------
@dataclass
class VirtualNode:
    name: str
    base_ph: float
    base_temp: float
    base_ntu: float
    ph_drift: float = 0.0                 # drift lent al sondei (deriva normala)
    event: str | None = None              # anomalia activa
    event_left: int = 0                   # cate citiri mai dureaza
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
    ap.add_argument("--csv", default="data/live_readings.csv")
    ap.add_argument("--model-dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "model"))
    ap.add_argument("--no-model", action="store_true", help="nu rula autoencoderul")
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

    ml = None
    if not args.no_model and os.path.exists(os.path.join(args.model_dir, "model_config.json")):
        from edge_model import EdgeAnomalyModel
        ml = EdgeAnomalyModel(args.model_dir)
        print(f"Autoencoder TinyML incarcat ({ml.backend}), fereastra = {ml.window} citiri")
    else:
        print("Fara model TinyML - doar praguri + EWMA")

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="wq-simulator")
    client.connect(args.host, args.port, keepalive=60)
    client.loop_start()
    print(f"Conectat la MQTT {args.host}:{args.port}. Ctrl+C pentru oprire.")

    os.makedirs(os.path.dirname(args.csv) or ".", exist_ok=True)
    new_file = not os.path.exists(args.csv)
    f = open(args.csv, "a", newline="")
    writer = csv.writer(f)
    if new_file:
        writer.writerow(["timestamp", "node", "ph", "temp", "ntu", "anomaly", "anomaly_ewma",
                         "anomaly_ml", "ml_score", "anomaly_ph", "anomaly_temp", "anomaly_ntu",
                         "label", "event"])

    sim_t = time.time()
    try:
        while True:
            sim_t += args.interval * args.speed
            for node in nodes:
                node.maybe_start_event(args.anomaly_prob)
                r = node.read(sim_t)
                r["anomaly_ewma"] = r["anomaly"]
                score, ml_flag = (None, 0)
                if ml is not None:
                    score, ml_flag = ml.update(node.name, r["ph"], r["temp"], r["ntu"])
                r["anomaly_ml"] = ml_flag
                r["anomaly"] = int(r["anomaly_ewma"] or ml_flag)
                payload = {k: v for k, v in r.items() if k != "event"}
                if score is not None:
                    payload["ml_score"] = round(score, 3)
                client.publish(f"water/{node.name}/telemetry", json.dumps(payload))

                ts = datetime.now(timezone.utc).isoformat()
                writer.writerow([ts, node.name, r["ph"], r["temp"], r["ntu"], r["anomaly"],
                                 r["anomaly_ewma"], r["anomaly_ml"],
                                 "" if score is None else round(score, 3),
                                 r["anomaly_ph"], r["anomaly_temp"], r["anomaly_ntu"],
                                 r["label"], r["event"]])
                who = [n for n, f in (("EWMA", r["anomaly_ewma"]), ("ML", r["anomaly_ml"])) if f]
                mark = f"  <-- ANOMALIE ({'+'.join(who)})" if who else ""
                sc = "  ml=--  " if score is None else f"  ml={score:5.2f}"
                print(f"{node.name}: pH={r['ph']:.2f}  T={r['temp']:.1f}°C  "
                      f"NTU={r['ntu']:5.1f}{sc}  [{r['event']}]{mark}")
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
