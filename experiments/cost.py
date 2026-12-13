import os
import resource
import time

import numpy as np

from common import FIGURES, MODEL_DIR, RESULTS, SERIES, generate, md_table, save_json, style
from baseline import BaselineDetector
from edge_model import EdgeAnomalyModel, make_windows

N = 20000
INTERVAL_S = 5


def rss_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def timeit(fn, items, warm=200):
    for x in items[:warm]:
        fn(x)
    out = np.empty(len(items))
    for i, x in enumerate(items):
        t0 = time.perf_counter()
        fn(x)
        out[i] = (time.perf_counter() - t0) * 1e6
    return out


def main():
    import pandas as pd
    df = generate(7, nodes=1, steps=N + 30)
    values = df[["ph", "temperature", "turbidity"]].to_numpy(dtype=np.float32)
    readings = [{"ph": a, "temperature": b, "turbidity": c} for a, b, c in values[:N]]

    rss0 = rss_mb()
    base = BaselineDetector()
    t_base = timeit(base.evaluate, readings)

    rss1 = rss_mb()
    int8 = EdgeAnomalyModel(MODEL_DIR)
    rss2 = rss_mb()
    flt = EdgeAnomalyModel(MODEL_DIR, backend="numpy")
    wins = list(make_windows(values, int8.window)[:N].reshape(-1, int8.window, 3))
    t_int8 = timeit(int8.score_window, wins)
    t_float = timeit(flt.score_window, wins)

    agree = np.mean([(int8.score_window(w) > 1) == (flt.score_window(w) > 1) for w in wins[:5000]])
    tfl = os.path.join(MODEL_DIR, int8.cfg["tflite_file"])
    npz = os.path.join(MODEL_DIR, int8.cfg["float_weights_file"])
    params = sum(W.size + b.size for W, b in flt.layers)

    rows = []
    for name, t in (("Praguri + EWMA (3 metrici)", t_base), ("Autoencoder int8 (LiteRT)" if "litert" in int8.backend else "Autoencoder int8", t_int8),
                    ("Autoencoder float (numpy)", t_float)):
        rows.append({"componentă": name, "median_us": float(np.median(t)), "p95_us": float(np.percentile(t, 95)),
                     "p99_us": float(np.percentile(t, 99)), "mean_us": float(t.mean())})
    tab = pd.DataFrame(rows)

    per_reading = float(t_base.mean() + t_int8.mean())
    per_s = 1e6 / per_reading
    nodes_core = per_s * INTERVAL_S
    summary = {
        "n": N, "backend_int8": int8.backend, "params": int(params),
        "tflite_kb": os.path.getsize(tfl) / 1024, "float_npz_kb": os.path.getsize(npz) / 1024,
        "rss_start_mb": rss0, "rss_after_baseline_mb": rss1, "rss_after_int8_mb": rss2, "rss_end_mb": rss_mb(),
        "int8_vs_float_agreement": float(agree), "per_reading_us": per_reading, "readings_per_s_core": per_s,
        "nodes_per_core_at_5s": nodes_core, "nodes_per_core_rpi_x10_slower": nodes_core / 10,
        "timings": rows,
    }
    save_json("e5_cost.json", summary)
    tab.to_csv(os.path.join(RESULTS, "e5_cost.csv"), index=False)

    plt = style()
    fig, ax = plt.subplots(figsize=(7.2, 2.0))
    y = np.arange(len(rows))[::-1]
    ax.barh(y, tab["median_us"], height=0.55, color=[SERIES[0], SERIES[1], SERIES[2]])
    ax.errorbar(tab["median_us"], y, xerr=[np.zeros(len(rows)), tab["p95_us"] - tab["median_us"]],
                fmt="none", ecolor="#666666", elinewidth=1, capsize=3)
    for yi, (m, p) in zip(y, zip(tab["median_us"], tab["p95_us"])):
        ax.text(p * 1.05 + 1, yi, f"{m:.0f} µs (p95 {p:.0f})", va="center", fontsize=8)
    ax.set_yticks(y, tab["componentă"])
    ax.set_xlabel("Timp de calcul per citire [µs] (median, bară = p95)")
    ax.set_xlim(0, tab["p95_us"].max() * 1.6)
    ax.set_title("E5. Costul detecției pe gateway (container Docker, laptop)")
    ax.grid(axis="y", visible=False)
    fig.savefig(os.path.join(FIGURES, "fig_e5_cost.png"))
    plt.close(fig)

    md = ["# E5 — costul detecției la edge (generat de experiments/cost.py)", "",
          f"{N} citiri / ferestre, un nod, după 200 de rulări de încălzire.", "", md_table(tab, 1), "",
          f"- parametri autoencoder: {params}; fișier int8: {summary['tflite_kb']:.1f} KB; ponderi float: {summary['float_npz_kb']:.1f} KB",
          f"- memorie proces (max RSS): {rss0:.0f} MB start → {rss1:.0f} MB după baseline → {rss2:.0f} MB după încărcare LiteRT int8",
          f"- acord decizie int8 vs float: {agree * 100:.2f}%",
          f"- cost total per citire (baseline + AE int8, medie): {per_reading:.0f} µs → {per_s:.0f} citiri/s pe un nucleu",
          f"- la o citire / 5 s per nod: ~{nodes_core:.0f} noduri pe un nucleu; estimare conservatoare Raspberry Pi (×10 mai lent): ~{nodes_core / 10:.0f} noduri", ""]
    with open(os.path.join(RESULTS, "cost.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
