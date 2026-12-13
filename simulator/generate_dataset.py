import argparse
import csv
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "edge-ai"))

from baseline import BaselineDetector
from node_model import LEGACY_EVENTS, VirtualNode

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
                rng=random,
                events=LEGACY_EVENTS,
            )
            baseline = BaselineDetector()
            t = random.uniform(0, 86400)
            for _ in range(steps):
                t += STEP_SECONDS
                node.maybe_start_event(anomaly_prob)
                r = node.read(t)
                flags = baseline.update(r)
                w.writerow([node.name, int(t), r["ph"], r["temperature"], r["turbidity"],
                            r["label"], r["event"], int(any(flags.values()))])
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
