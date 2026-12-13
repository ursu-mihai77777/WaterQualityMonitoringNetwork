"""
Genereaza rapid (offline, fara MQTT) un set de date etichetat pentru antrenarea modelului.

    python generate_dataset.py                       # -> data/train.csv si data/test.csv
    python generate_dataset.py --nodes 12 --steps 6000

Fiecare nod are alt pH/temperatura/turbiditate de baza, ca modelul sa nu invete un singur rau.
Pasul de timp simulat = 60 s (la fel ca simulatorul live cu --interval 2 --speed 30).
Coloana "ewma_anomaly" = decizia detectorului de baza, pentru comparatie.
"""

import argparse
import csv
import os
import random

from simulator import VirtualNode

STEP_SECONDS = 60


def generate(path, nodes, steps, anomaly_prob, seed):
    random.seed(seed)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["node", "t", "ph", "temp", "ntu", "label", "event", "ewma_anomaly"])
        for i in range(nodes):
            node = VirtualNode(
                name=f"node{i + 1}",
                base_ph=random.uniform(6.9, 7.8),
                base_temp=random.uniform(10, 24),
                base_ntu=random.uniform(1, 10),
            )
            t = random.uniform(0, 86400)
            for _ in range(steps):
                t += STEP_SECONDS
                node.maybe_start_event(anomaly_prob)
                r = node.read(t)
                w.writerow([node.name, int(t), r["ph"], r["temp"], r["ntu"],
                            r["label"], r["event"], r["anomaly"]])
    print(f"scris: {path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--nodes", type=int, default=10)
    ap.add_argument("--steps", type=int, default=5000)
    ap.add_argument("--anomaly-prob", type=float, default=0.01)
    ap.add_argument("--out-dir", default="data")
    a = ap.parse_args()
    generate(os.path.join(a.out_dir, "train.csv"), a.nodes, a.steps, a.anomaly_prob, seed=1)
    generate(os.path.join(a.out_dir, "test.csv"), max(2, a.nodes // 2), a.steps, a.anomaly_prob, seed=2)
