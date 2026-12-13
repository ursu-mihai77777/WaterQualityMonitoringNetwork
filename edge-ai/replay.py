import argparse
import csv
import os
from collections import defaultdict

from baseline import METRICS
from detector import EdgeDetector

DEFAULT_MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "model")


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def main():
    ap = argparse.ArgumentParser(description="ruleaza detectorul edge pe un csv offline")
    ap.add_argument("input")
    ap.add_argument("--out", default=None)
    ap.add_argument("--model-dir", default=DEFAULT_MODEL_DIR)
    ap.add_argument("--no-ae", action="store_true")
    ap.add_argument("--ae-backend", default=None)
    ap.add_argument("--ae-gate", type=float, default=2.0)
    ap.add_argument("--flat-n", type=int, default=4)
    args = ap.parse_args()

    det = EdgeDetector(args.model_dir, use_ae=not args.no_ae, ae_backend=args.ae_backend,
                       ae_gate=args.ae_gate, flat_n=args.flat_n)
    print(det.describe())

    counts = defaultdict(lambda: [0, 0, 0, 0])
    per_event = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    writer = None
    out_f = None
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        out_f = open(args.out, "w", newline="")

    with open(args.input, newline="") as f:
        for row in csv.DictReader(f):
            values = {m: float(row[m]) for m in METRICS}
            res = det.process(row["node"], int(row["seq"]), int(row["ts"]), values)
            label, event = int(row["label"]), row["event"]
            for method in ("ewma", "ae_raw", "ae", "flat", "anomaly"):
                pred = res[method]
                c = counts[method]
                c[0 if pred and label else 1 if pred and not label else 2 if label else 3] += 1
                per_event[method][event][0] += pred
                per_event[method][event][1] += 1
            if out_f:
                rec = {"node": row["node"], "event": event, "label": label, **res}
                if writer is None:
                    writer = csv.DictWriter(out_f, fieldnames=list(rec.keys()) + ["ae_score"], extrasaction="ignore")
                    writer.writeheader()
                writer.writerow(rec)
    if out_f:
        out_f.close()

    names = {"ewma": "Praguri + EWMA", "ae_raw": "AE brut", "ae": "AE cu poarta", "flat": "Flatline", "anomaly": "Final (OR)"}
    print(f"{'metoda':<16}{'P':>7}{'R':>7}{'F1':>7}{'FPR':>8}")
    for method, (tp, fp, fn, tn) in counts.items():
        p, r, f1 = prf(tp, fp, fn)
        fpr = fp / (fp + tn) if fp + tn else 0.0
        print(f"{names[method]:<16}{p:7.3f}{r:7.3f}{f1:7.3f}{fpr:8.4f}")
    events = sorted(per_event["anomaly"])
    print("\nrata de detectie pe eveniment (pentru normal = rata de alarme false)")
    print(f"{'eveniment':<15}" + "".join(f"{names[m]:>17}" for m in names) + f"{'n':>8}")
    for e in events:
        print(f"{e:<15}" + "".join(f"{per_event[m][e][0] / per_event[m][e][1]:17.3f}" for m in names)
              + f"{per_event['anomaly'][e][1]:8d}")


if __name__ == "__main__":
    main()
