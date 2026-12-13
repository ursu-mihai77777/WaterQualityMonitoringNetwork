import os

import numpy as np
import pandas as pd

from common import FIGURES, RESULTS, SERIES, generate, run_detector, style, variants

W = 3.4


def arch(plt):
    from matplotlib.patches import FancyBboxPatch
    fig, ax = plt.subplots(figsize=(W, 2.1))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.2)
    ax.axis("off")

    def box(x, y, w, h, title, sub, color):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.15",
                                    fc=color, ec="#666666", lw=0.6))
        ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center", fontsize=5.8, weight="bold", color="#191919")
        ax.text(x + w / 2, y + h * 0.3, sub, ha="center", va="center", fontsize=4.6, color="#444444")

    def arrow(x0, y0, x1, y1):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0), arrowprops={"arrowstyle": "-|>", "lw": 0.7, "color": "#444444"})

    def note(x, y, text):
        ax.text(x, y, text, ha="center", va="center", fontsize=4.4, color="#444444")

    node, edge, store = "#dbe9fb", "#fde3d4", "#d6f3ec"
    box(0.1, 4.2, 1.9, 1.3, "Nod ESP32", "pH · NTU · T", node)
    box(0.1, 2.4, 1.9, 1.3, "Nod ESP32", "× N noduri", node)
    ax.add_patch(FancyBboxPatch((2.75, 0.3), 7.1, 5.6, boxstyle="round,pad=0.02,rounding_size=0.2",
                                fc="none", ec="#999999", lw=0.6, linestyle="--"))
    ax.text(2.9, 5.6, "Gateway edge (Raspberry Pi / Docker)", fontsize=5, color="#444444", va="center")
    box(3.1, 3.3, 2.0, 1.6, "Mosquitto", "TLS 8883 · ACL", edge)
    box(6.1, 3.3, 3.5, 1.6, "edge-ai", "EWMA · AE int8 · flatline", edge)
    box(3.1, 0.6, 2.0, 1.4, "Telegraf", "MQTT → DB", store)
    box(5.6, 0.6, 1.8, 1.4, "InfluxDB", "serii de timp", store)
    box(7.8, 0.6, 1.8, 1.4, "Grafana", "dashboard", store)
    arrow(2.0, 4.85, 3.1, 4.4)
    arrow(2.0, 3.05, 3.1, 3.8)
    note(1.05, 1.9, "MQTT/TLS\nwater/{node}/…")
    arrow(5.1, 4.45, 6.1, 4.45)
    arrow(6.1, 3.75, 5.1, 3.75)
    note(5.6, 4.85, "citiri")
    note(5.6, 3.05, "score, anomaly")
    arrow(4.1, 3.3, 4.1, 2.0)
    arrow(5.1, 1.3, 5.6, 1.3)
    arrow(7.4, 1.3, 7.8, 1.3)
    fig.savefig(os.path.join(FIGURES, "fig_r1_architecture.png"))
    plt.close(fig)


def series(plt):
    df = run_detector(generate(4, nodes=1, steps=900))
    pred = variants(df, 2.0, 4)["Final: OR + poartă z + flatline"].to_numpy()
    df = df.iloc[300:900].reset_index(drop=True)
    pred = pred[300:900]
    t = np.arange(len(df)) / 60
    labels = []
    fig, axes = plt.subplots(3, 1, figsize=(W, 2.9), sharex=True)
    for ax, col, lab in zip(axes, ("ph", "temperature", "turbidity"), ("pH", "T [°C]", "NTU")):
        ax.plot(t, df[col], color=SERIES[0], lw=0.8)
        lab_on = df["label"].to_numpy() == 1
        start = None
        for i in range(len(df) + 1):
            on = i < len(df) and lab_on[i]
            if on and start is None:
                start = i
            if not on and start is not None:
                ax.axvspan(t[start], t[i - 1], color="#f2a600", alpha=0.25, lw=0)
                if col == "ph":
                    mid = (t[start] + t[i - 1]) / 2
                    level = 1.16 if labels and mid - labels[-1][0] < 1.0 and labels[-1][1] == 1.02 else 1.02
                    labels.append((mid, level))
                    ax.text(mid, level, df["event"].iat[start], transform=ax.get_xaxis_transform(),
                            ha="center", va="bottom", fontsize=5)
                start = None
        hit = pred.astype(bool)
        ax.scatter(t[hit], df[col][hit], s=3, color=SERIES[7], zorder=3, lw=0)
        ax.set_ylabel(lab, fontsize=6.5)
        ax.tick_params(labelsize=6)
    axes[-1].set_xlabel("timp simulat [h]", fontsize=6.5)
    fig.align_ylabels(axes)
    fig.savefig(os.path.join(FIGURES, "fig_r3_series.png"))
    plt.close(fig)


def f1(plt):
    d = pd.read_csv(os.path.join(RESULTS, "e1_per_seed.csv"))
    methods = list(dict.fromkeys(d["method"]))
    short = {"Praguri + EWMA": "EWMA", "Autoencoder (brut)": "AE brut", "OR inițial (EWMA + AE)": "OR inițial",
             "Autoencoder + poartă z": "AE + poartă z", "OR + poartă z": "OR + poartă z",
             "Final: OR + poartă z + flatline": "Final (+ flatline)"}
    agg = d.groupby("method", sort=False)[["f1", "fpr"]].agg(["mean", "std"])
    fig, ax = plt.subplots(figsize=(W, 1.9))
    y = np.arange(len(methods))[::-1]
    mean = [agg.loc[m, ("f1", "mean")] for m in methods]
    std = [agg.loc[m, ("f1", "std")] for m in methods]
    ax.barh(y, mean, xerr=std, height=0.6, color=[SERIES[1] if m.startswith("Final") else SERIES[0] for m in methods],
            error_kw={"elinewidth": 0.8, "ecolor": "#666666"})
    for yi, m, v in zip(y, methods, mean):
        ax.text(v + 0.015, yi, f"{v:.3f}  (FPR {agg.loc[m, ('fpr', 'mean')] * 100:.1f}%)", va="center", fontsize=5.8)
    ax.set_yticks(y, [short[m] for m in methods], fontsize=6.5)
    ax.set_xlim(0, 1.35)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.tick_params(labelsize=6)
    ax.set_xlabel("F1 pe citiri (medie ± std, 5 seed-uri de test)", fontsize=6.5)
    ax.grid(axis="y", visible=False)
    fig.savefig(os.path.join(FIGURES, "fig_r4_f1.png"))
    plt.close(fig)


def cloud(plt):
    d = pd.read_csv(os.path.join(RESULTS, "e4_latency.csv"))
    fig, ax = plt.subplots(figsize=(W, 1.8))
    y = np.arange(len(d))[::-1]
    ax.barh(y + 0.18, d["median_ms"], height=0.34, color=SERIES[0], label="mediană")
    ax.barh(y - 0.18, d["p99_ms"], height=0.34, color=SERIES[1], label="p99")
    ax.set_xscale("log")
    ax.set_yticks(y, [a.replace("Cloud – ", "Cloud, ") for a in d["arhitectură"]], fontsize=6.3)
    ax.tick_params(labelsize=6)
    ax.set_xlabel("timp de reacție local [ms], scară log", fontsize=6.5)
    ax.legend(fontsize=6, loc="upper right")
    ax.grid(axis="y", visible=False)
    fig.savefig(os.path.join(FIGURES, "fig_r5_edge_cloud.png"))
    plt.close(fig)


def main():
    plt = style()
    plt.rcParams.update({"savefig.dpi": 300})
    arch(plt)
    series(plt)
    f1(plt)
    cloud(plt)
    print("figuri raport generate")


if __name__ == "__main__":
    main()
