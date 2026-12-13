import json
import os
import random
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "simulator"))
sys.path.insert(0, os.path.join(ROOT, "edge-ai"))

from node_model import ALL_EVENTS, METRICS, VirtualNode
from detector import EdgeDetector

MODEL_DIR = os.path.join(ROOT, "model")
RESULTS = os.path.join(ROOT, "experiments", "results")
FIGURES = os.path.join(ROOT, "docs", "figures")
INTERVAL_S = 5
SIM_STEP_S = 60
READINGS_PER_DAY = 24 * 3600 // INTERVAL_S
RECOVERY = 20

EVENT_NAMES = {
    "acid": "acid", "base": "base", "mud": "mud", "hot": "hot",
    "slow_ph_drift": "slow_ph_drift", "stuck": "stuck", "spike": "spike",
}

os.makedirs(RESULTS, exist_ok=True)
os.makedirs(FIGURES, exist_ok=True)


def generate(seed, nodes=5, steps=5000, prob=0.01, events=ALL_EVENTS):
    rows = []
    for i in range(nodes):
        name = f"node{i + 1}"
        model = VirtualNode.create(name, random.Random(f"{seed}-{name}"), events)
        t = 1767225600.0
        for seq in range(steps):
            t += SIM_STEP_S
            model.maybe_start_event(prob)
            r = model.read(t)
            rows.append((name, seq, r["ph"], r["temperature"], r["turbidity"], r["event"], r["label"]))
    df = pd.DataFrame(rows, columns=["node", "seq", "ph", "temperature", "turbidity", "event", "label"])
    df["seed"] = seed
    return df


def run_detector(df, backend=None):
    det = EdgeDetector(MODEL_DIR, ae_backend=backend, ae_gate=0, flat_n=0)
    out = {k: [] for k in ("ewma", "ae_raw", "ae_score", "z_max", "ae_us", "baseline_us")}
    for node, seq, ph, temp, ntu in df[["node", "seq", "ph", "temperature", "turbidity"]].itertuples(index=False):
        r = det.process(node, seq, 0, {"ph": ph, "temperature": temp, "turbidity": ntu})
        for k in out:
            out[k].append(r.get(k, np.nan))
    res = df.copy()
    for k, v in out.items():
        res[k] = v
    res["backend"] = det.ae_backend
    return res


def flatline(df, n):
    if not n:
        return pd.Series(False, index=df.index)
    hit = pd.Series(False, index=df.index)
    for m in METRICS:
        x = df[m]
        new_run = (x != x.groupby(df["node"]).shift()) | (df["node"] != df["node"].shift())
        run_id = new_run.cumsum()
        run_len = df.groupby(run_id).cumcount() + 1
        hit |= run_len >= n
    return hit


def variants(df, gate=1.5, flat_n=6):
    ewma = df["ewma"].astype(bool)
    ae_raw = df["ae_raw"].astype(bool)
    ae_gated = ae_raw & (df["z_max"] >= gate) if gate else ae_raw
    flat = flatline(df, flat_n)
    return {
        "Praguri + EWMA": ewma,
        "Autoencoder (brut)": ae_raw,
        "OR inițial (EWMA + AE)": ewma | ae_raw,
        "Autoencoder + poartă z": ae_gated,
        "OR + poartă z": ewma | ae_gated,
        "Final: OR + poartă z + flatline": ewma | ae_gated | flat,
    }


def recovery_mask(df):
    since = np.full(len(df), 10 ** 9)
    last_node, counter = None, 10 ** 9
    labels = df["label"].to_numpy()
    nodes = df["node"].to_numpy()
    for i in range(len(df)):
        if nodes[i] != last_node:
            last_node, counter = nodes[i], 10 ** 9
        counter = 0 if labels[i] else counter + 1
        since[i] = counter
    return (labels == 0) & (since <= RECOVERY)


def reading_metrics(pred, df, rec_mask=None):
    y = df["label"].to_numpy().astype(bool)
    p = pred.to_numpy()
    tp, fp = int((p & y).sum()), int((p & ~y).sum())
    fn, tn = int((~p & y).sum()), int((~p & ~y).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    out = {"precision": precision, "recall": recall, "f1": f1, "fpr": fp / (fp + tn) if fp + tn else 0.0}
    if rec_mask is not None:
        far = ~y & ~rec_mask
        out["fpr_far"] = float((p & far).sum() / far.sum())
        out["fpr_recovery"] = float((p & rec_mask).sum() / rec_mask.sum()) if rec_mask.sum() else 0.0
    return out


def events_table(df):
    rows = []
    for node, g in df.groupby("node", sort=False):
        lab = g["label"].to_numpy()
        ev = g["event"].to_numpy()
        idx = g.index.to_numpy()
        start = None
        for i in range(len(g) + 1):
            on = i < len(g) and lab[i] == 1
            if on and (start is None or ev[i] != ev[start]):
                if start is not None:
                    rows.append((node, ev[start], idx[start], idx[i - 1]))
                start = i
            elif not on and start is not None:
                rows.append((node, ev[start], idx[start], idx[i - 1]))
                start = None
    return pd.DataFrame(rows, columns=["node", "event", "start", "end"])


def event_metrics(pred, df, events):
    p = pred.to_numpy()
    pos = {ix: k for k, ix in enumerate(df.index)}
    detected, delays = [], []
    for _, e in events.iterrows():
        a, b = pos[e["start"]], pos[e["end"]]
        hits = np.flatnonzero(p[a:b + 1])
        detected.append(len(hits) > 0)
        delays.append(int(hits[0]) if len(hits) else np.nan)
    ev = events.copy()
    ev["detected"] = detected
    ev["delay_readings"] = delays
    y = df["label"].to_numpy().astype(bool)
    nodes = df["node"].to_numpy()
    episodes, in_ep = 0, False
    for i in range(len(p)):
        if i and nodes[i] != nodes[i - 1]:
            in_ep = False
        fa = p[i] and not y[i]
        if fa and not in_ep:
            episodes += 1
        in_ep = fa
    false_per_1k = episodes / len(df) * 1000
    return ev, false_per_1k


def save_json(name, obj):
    with open(os.path.join(RESULTS, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)


def md_table(df, floatfmt=3):
    cols = list(df.columns)
    lines = ["| " + " | ".join(str(c) for c in cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            cells.append(f"{v:.{floatfmt}f}" if isinstance(v, (float, np.floating)) and not pd.isna(v) else ("–" if pd.isna(v) else str(v)))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"


def style():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "figure.dpi": 150, "savefig.dpi": 200, "font.size": 9, "axes.titlesize": 10,
        "axes.edgecolor": INK2, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
        "text.color": INK, "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "legend.frameon": False, "lines.linewidth": 2, "savefig.bbox": "tight",
    })
    return plt
