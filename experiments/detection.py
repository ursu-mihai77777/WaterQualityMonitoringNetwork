import argparse
import os
import time

import numpy as np
import pandas as pd

from common import (FIGURES, INTERVAL_S, MODEL_DIR, RESULTS, SERIES, SIM_STEP_S, EdgeDetector, event_metrics,
                    events_table, generate, md_table, reading_metrics, recovery_mask, run_detector, save_json,
                    style, variants)

GATES = [0, 1.0, 1.5, 2.0, 2.5, 3.0]
FLATS = [0, 3, 4, 5, 6, 8, 10, 15]
EVENT_ORDER = ["acid", "base", "mud", "hot", "slow_ph_drift", "spike", "stuck"]
FINAL = "Final: OR + poartă z + flatline"


def scored(seeds, nodes, steps):
    out = []
    for s in seeds:
        t0 = time.time()
        df = run_detector(generate(s, nodes, steps))
        print(f"seed {s}: {len(df)} citiri, {df['label'].sum()} anomale, backend {df['backend'].iat[0]}, {time.time() - t0:.1f}s")
        out.append(df)
    return out


def tune(val):
    rows = []
    for g in GATES:
        for n in FLATS:
            scores = []
            for df in val:
                pred = variants(df, g, n)[FINAL]
                m = reading_metrics(pred, df)
                _, fpd = event_metrics(pred, df, events_table(df))
                scores.append({**m, "false_alarms_1k": fpd})
            r = pd.DataFrame(scores).mean().to_dict()
            rows.append({"gate": g, "flat_n": n, **r})
    t = pd.DataFrame(rows)
    best = t.sort_values(["f1", "fpr"], ascending=[False, True]).iloc[0]
    return t, float(best["gate"]), int(best["flat_n"])


def evaluate(test, gate, flat_n):
    per_seed, per_event = [], []
    for df in test:
        rec = recovery_mask(df)
        ev = events_table(df)
        for name, pred in variants(df, gate, flat_n).items():
            m = reading_metrics(pred, df, rec)
            e, fpd = event_metrics(pred, df, ev)
            per_seed.append({"seed": df["seed"].iat[0], "method": name, **m,
                             "event_recall": float(e["detected"].mean()), "false_alarms_1k": fpd})
            y = df["label"].to_numpy().astype(bool)
            p = pred.to_numpy()
            for evname, grp in e.groupby("event"):
                mask = df["event"].to_numpy() == evname
                per_event.append({"seed": df["seed"].iat[0], "method": name, "event": evname,
                                  "events": len(grp), "detected": int(grp["detected"].sum()),
                                  "reading_recall": float((p & mask & y).sum() / (mask & y).sum()),
                                  "delays": grp["delay_readings"].dropna().tolist()})
    return pd.DataFrame(per_seed), pd.DataFrame(per_event)


def summarize(per_seed, per_event, methods):
    cols = ["precision", "recall", "f1", "fpr", "fpr_far", "fpr_recovery", "event_recall", "false_alarms_1k"]
    agg = per_seed.groupby("method", sort=False)[cols].agg(["mean", "std"])
    table = pd.DataFrame({"Metoda": methods})
    for c in cols:
        table[c] = [f"{agg.loc[m, (c, 'mean')]:.3f} ± {agg.loc[m, (c, 'std')]:.3f}" for m in methods]

    ev_rows, lat_rows = [], []
    for (method, evname), g in per_event.groupby(["method", "event"], sort=False):
        delays = [d for ds in g["delays"] for d in ds]
        ev_rows.append({"method": method, "event": evname, "events": int(g["events"].sum()),
                        "detected": int(g["detected"].sum()),
                        "event_recall": g["detected"].sum() / g["events"].sum(),
                        "reading_recall": float(g["reading_recall"].mean())})
        if delays:
            d = np.array(delays, dtype=float)
            lat_rows.append({"method": method, "event": evname, "n": len(d),
                             "median_readings": float(np.median(d)), "p95_readings": float(np.percentile(d, 95)),
                             "max_readings": float(d.max()),
                             "median_s_live": float(np.median(d)) * INTERVAL_S,
                             "median_min_sim": float(np.median(d)) * SIM_STEP_S / 60})
    return table, pd.DataFrame(ev_rows), pd.DataFrame(lat_rows), per_event


def verify_live_path(df, gate, flat_n):
    det = EdgeDetector(MODEL_DIR, ae_gate=gate, flat_n=flat_n)
    live = [det.process(n, s, 0, {"ph": a, "temperature": b, "turbidity": c})["anomaly"]
            for n, s, a, b, c in df[["node", "seq", "ph", "temperature", "turbidity"]].itertuples(index=False)]
    post = variants(df, gate, flat_n)[FINAL].astype(int).to_numpy()
    return float((np.array(live) == post).mean())


def plot_methods(per_seed, methods):
    plt = style()
    agg = per_seed.groupby("method", sort=False).agg(["mean", "std"])
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.8), sharey=True)
    y = np.arange(len(methods))[::-1]
    for ax, col, title in ((axes[0], "f1", "F1 (citiri)"), (axes[1], "fpr", "Rata alarme false (citiri normale)")):
        mean = [agg.loc[m, (col, "mean")] for m in methods]
        std = [agg.loc[m, (col, "std")] for m in methods]
        colors = [SERIES[0] if m != FINAL else SERIES[1] for m in methods]
        ax.barh(y, mean, xerr=std, height=0.6, color=colors, error_kw={"elinewidth": 1, "ecolor": "#666666"})
        for yi, v in zip(y, mean):
            ax.text(v + (0.02 if col == "f1" else 0.004), yi, f"{v:.3f}", va="center", fontsize=8)
        ax.set_title(title)
        ax.grid(axis="y", visible=False)
    axes[0].set_xlim(0, 1.15)
    axes[1].set_xlim(0, max(agg[("fpr", "mean")]) * 1.35)
    axes[0].set_yticks(y, methods)
    fig.suptitle("E1. Detecție pe seed-uri de test (medie ± abatere standard, 5 seed-uri)", fontsize=10, y=1.06)
    fig.savefig(os.path.join(FIGURES, "fig_e1_methods.png"))
    plt.close(fig)


def plot_events(ev, methods):
    plt = style()
    show = [m for m in methods if m in ("Praguri + EWMA", "Autoencoder + poartă z", FINAL)]
    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    w = 0.26
    x = np.arange(len(EVENT_ORDER))
    for i, m in enumerate(show):
        vals = [ev[(ev["method"] == m) & (ev["event"] == e)]["reading_recall"].mean() for e in EVENT_ORDER]
        ax.bar(x + (i - 1) * w, vals, width=w - 0.03, color=SERIES[[0, 2, 1][i]], label=m)
    ax.set_xticks(x, EVENT_ORDER)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Recall pe citiri")
    ax.set_title("E1. Recall pe tip de eveniment (seed-uri de test)")
    ax.grid(axis="x", visible=False)
    ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.12), fontsize=8)
    fig.savefig(os.path.join(FIGURES, "fig_e1_events.png"))
    plt.close(fig)


def plot_latency(per_event):
    plt = style()
    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    data = []
    for e in EVENT_ORDER:
        g = per_event[(per_event["method"] == FINAL) & (per_event["event"] == e)]
        data.append([d * INTERVAL_S for ds in g["delays"] for d in ds] or [np.nan])
    ax.boxplot(data, tick_labels=EVENT_ORDER, widths=0.5, showfliers=True,
               medianprops={"color": SERIES[1], "linewidth": 2},
               boxprops={"color": "#666666"}, whiskerprops={"color": "#666666"}, capprops={"color": "#666666"},
               flierprops={"marker": "o", "markersize": 3, "markerfacecolor": SERIES[0], "markeredgecolor": "none"})
    ax.set_ylabel("Întârziere [s] (citire la 5 s)")
    ax.set_title("E2. Latența de detecție de la începutul evenimentului (metoda finală)")
    ax.grid(axis="x", visible=False)
    fig.savefig(os.path.join(FIGURES, "fig_e2_latency.png"))
    plt.close(fig)


def plot_tuning(t, gate, flat_n):
    plt = style()
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.4))
    a = t[t["flat_n"] == flat_n]
    axes[0].plot(a["gate"], a["f1"], marker="o", color=SERIES[0], label="F1")
    axes[0].plot(a["gate"], a["recall"], marker="o", color=SERIES[2], label="Recall")
    axes[0].plot(a["gate"], a["precision"], marker="o", color=SERIES[1], label="Precizie")
    axes[0].axvline(gate, color="#666666", linestyle="--", linewidth=1)
    axes[0].set_xlabel(f"poarta z g (flatline N={flat_n})")
    axes[0].legend(fontsize=8)
    b = t[t["gate"] == gate]
    axes[1].plot(b["flat_n"], b["f1"], marker="o", color=SERIES[0], label="F1")
    axes[1].plot(b["flat_n"], b["recall"], marker="o", color=SERIES[2], label="Recall")
    axes[1].plot(b["flat_n"], b["precision"], marker="o", color=SERIES[1], label="Precizie")
    axes[1].axvline(flat_n, color="#666666", linestyle="--", linewidth=1)
    axes[1].set_xlabel(f"flatline N (g={gate})")
    for ax in axes:
        ax.set_ylim(0.5, 1.02)
    fig.suptitle("Calibrare pe seed-uri de validare (metoda finală)", fontsize=10)
    fig.savefig(os.path.join(FIGURES, "fig_e1_tuning.png"))
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--val-seeds", default="101,102,103")
    ap.add_argument("--test-seeds", default="1,2,3,4,5")
    ap.add_argument("--nodes", type=int, default=5)
    ap.add_argument("--steps", type=int, default=5000)
    args = ap.parse_args()
    val_seeds = [int(s) for s in args.val_seeds.split(",")]
    test_seeds = [int(s) for s in args.test_seeds.split(",")]

    print("validare")
    val = scored(val_seeds, args.nodes, args.steps)
    t, gate, flat_n = tune(val)
    t.to_csv(os.path.join(RESULTS, "e1_tuning.csv"), index=False)
    print(f"ales pe validare: poarta z = {gate}, flatline N = {flat_n}")

    print("test")
    test = scored(test_seeds, args.nodes, args.steps)
    per_seed, per_event = evaluate(test, gate, flat_n)
    methods = list(dict.fromkeys(per_seed["method"]))
    table, ev, lat, per_event = summarize(per_seed, per_event, methods)
    agreement = verify_live_path(test[0], gate, flat_n)
    print(f"cod live vs post-hoc: {agreement * 100:.3f}% acord")

    per_seed.to_csv(os.path.join(RESULTS, "e1_per_seed.csv"), index=False)
    ev.to_csv(os.path.join(RESULTS, "e1_events.csv"), index=False)
    lat.to_csv(os.path.join(RESULTS, "e2_latency.csv"), index=False)

    plot_methods(per_seed, methods)
    plot_events(ev, methods)
    plot_latency(per_event)
    plot_tuning(t, gate, flat_n)

    n_read = sum(len(d) for d in test)
    n_ev = int(sum(len(events_table(d)) for d in test))
    piv = ev.pivot(index="event", columns="method", values="reading_recall").reindex(EVENT_ORDER)[methods]
    piv.insert(0, "event", piv.index)
    evr = ev.pivot(index="event", columns="method", values="event_recall").reindex(EVENT_ORDER)[methods]
    evr.insert(0, "event", evr.index)
    latf = lat[lat["method"] == FINAL].set_index("event").reindex(EVENT_ORDER).reset_index()
    latf = latf[["event", "n", "median_readings", "p95_readings", "max_readings", "median_s_live", "median_min_sim"]]
    best = t.sort_values(["f1", "fpr"], ascending=[False, True]).head(8)

    md = [
        "# E1/E2 — detecție și latență (generat de experiments/detection.py)", "",
        f"Validare: seed-uri {val_seeds}; test: seed-uri {test_seeds}; {args.nodes} noduri × {args.steps} pași, "
        f"prob. eveniment 0.01, toate cele 7 tipuri. Test: {n_read} citiri, {n_ev} evenimente. "
        f"Backend AE: {test[0]['backend'].iat[0]}.", "",
        f"Parametri aleși pe validare (max F1, apoi min FPR): **poarta z g = {gate}**, **flatline N = {flat_n}**. "
        f"Acord cod live (EdgeDetector) vs evaluare post-hoc: {agreement * 100:.3f}%.", "",
        "## E1. Metrici pe citiri (medie ± std pe seed-urile de test)", "",
        "fpr_far = alarme false departe de evenimente; fpr_recovery = alarme false în primele 20 citiri după eveniment; "
        "event_recall = fracția de evenimente cu cel puțin o alarmă; false_alarms_1k = episoade de alarmă falsă la 1000 de citiri.", "",
        md_table(table), "",
        "## E1. Recall pe citiri, pe tip de eveniment", "", md_table(piv), "",
        "## E1. Evenimente detectate (cel puțin o alarmă), pe tip", "", md_table(evr), "",
        "## E2. Latența de detecție (metoda finală), de la prima citire anomală", "",
        "Întârzierea în citiri; median_s_live = la 5 s/citire (demo live); median_min_sim = în timp simulat (60 s/pas).", "",
        md_table(latf, 1), "",
        "## Calibrare (validare, top 8)", "", md_table(best), "",
    ]
    with open(os.path.join(RESULTS, "detection.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    save_json("detection_params.json", {"ae_gate": gate, "flat_n": flat_n, "val_seeds": val_seeds,
                                        "test_seeds": test_seeds, "agreement_live_posthoc": agreement,
                                        "alarm_fraction": float(np.mean([variants(d, gate, flat_n)[FINAL].mean() for d in test])),
                                        "label_fraction": float(np.mean([d["label"].mean() for d in test]))})
    print("\n".join(md))


if __name__ == "__main__":
    main()
