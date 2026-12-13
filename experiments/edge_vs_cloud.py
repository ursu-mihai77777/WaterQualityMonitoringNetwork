import json
import os

import numpy as np
import pandas as pd

from common import FIGURES, RESULTS, SERIES, md_table, save_json, style

INTERVAL_S = 5
READINGS_DAY = 86400 // INTERVAL_S
SAMPLES = 200_000
TCP_IP = 52
TLS_REC = 22
KEEPALIVE_S = 60

PROFILES = [
    {"profil": "Fibră / ADSL", "rtt_ms": 20, "jitter_ms": 5, "loss": 0.001, "outage_frac": 0.0, "outage_min": 0},
    {"profil": "4G bun", "rtt_ms": 50, "jitter_ms": 15, "loss": 0.005, "outage_frac": 0.001, "outage_min": 5},
    {"profil": "4G rural", "rtt_ms": 150, "jitter_ms": 60, "loss": 0.02, "outage_frac": 0.01, "outage_min": 10},
    {"profil": "Satelit GEO", "rtt_ms": 650, "jitter_ms": 50, "loss": 0.01, "outage_frac": 0.005, "outage_min": 5},
    {"profil": "NB-IoT", "rtt_ms": 1600, "jitter_ms": 800, "loss": 0.01, "outage_frac": 0.01, "outage_min": 10},
]


def mqtt_publish(topic, payload, qos):
    body = 2 + len(topic) + (2 if qos else 0) + len(payload)
    return 1 + (1 if body < 128 else 2) + body


def wire_bytes(topic, payload, qos):
    up = TCP_IP + TLS_REC + mqtt_publish(topic, payload, qos)
    down = (TCP_IP + TLS_REC + 4 + TCP_IP) if qos else TCP_IP
    return up + down


def ping_bytes():
    return 2 * (TCP_IP + TLS_REC + 2) + TCP_IP


def one_way(rng, p, n):
    base = np.maximum(rng.normal(p["rtt_ms"] / 2, p["jitter_ms"] / 2, n), p["rtt_ms"] / 8)
    rto = max(200.0, 2 * p["rtt_ms"])
    extra = np.zeros(n)
    lost = rng.random(n) < p["loss"]
    k = 0
    while lost.any() and k < 6:
        extra[lost] += rto * 2 ** k
        lost &= rng.random(n) < p["loss"]
        k += 1
    return base + extra


def cloud_latency(rng, p, edge_ms):
    n = SAMPLES
    t = one_way(rng, p, n) + edge_ms + one_way(rng, p, n)
    if p["outage_frac"]:
        hit = rng.random(n) < p["outage_frac"]
        t[hit] += rng.exponential(p["outage_min"] * 60_000, hit.sum())
    return t


def load_measured():
    edge_ms, alarm_frac = 3.0, 0.2
    path = os.path.join(RESULTS, "e3_live.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            lat = {r["marime"]: r for r in json.load(f)["latency"]}
        edge_ms = lat["latency_ms"]["median"]
    path = os.path.join(RESULTS, "detection_params.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            alarm_frac = json.load(f).get("alarm_fraction", alarm_frac)
    return edge_ms, alarm_frac


def traffic(alarm_frac):
    ts = 1765650000000
    reading = json.dumps({"value": 7.234, "ts": ts, "seq": 123456}, separators=(",", ":")).encode()
    alarm = json.dumps({"seq": 123456, "ts": ts, "edge_ts": ts + 3, "latency_ms": 3, "anomaly": 1,
                        "methods": "ewma,ae", "metrics": "ph"}, separators=(",", ":")).encode()
    summary = json.dumps({"ts": ts, "n": 12, "ph": [7.101, 7.215, 7.302], "temperature": [18.21, 18.4, 18.62],
                          "turbidity": [4.12, 4.6, 5.03], "alarms": 0}, separators=(",", ":")).encode()
    per_reading_raw = sum(wire_bytes(f"water/node1/{m}", reading, 1) for m in ("ph", "temperature", "turbidity"))
    alarm_w = wire_bytes("water/node1/anomaly", alarm, 1)
    summary_w = wire_bytes("water/node1/summary", summary, 1)
    ping_day = 86400 / KEEPALIVE_S * ping_bytes()
    payload_raw = 3 * len(reading)
    rows = []
    for label, frac in ((f"simulare (alarme {alarm_frac * 100:.0f}% din citiri)", alarm_frac),
                        ("realist (alarme 1% din citiri)", 0.01)):
        cloud = READINGS_DAY * per_reading_raw
        alarms = READINGS_DAY * frac * alarm_w
        edge_only = alarms + ping_day
        edge_sum = alarms + 1440 * summary_w
        rows += [
            {"scenariu": label, "variantă": "Cloud: toate citirile brute", "mesaje_zi": READINGS_DAY * 3,
             "kb_zi": cloud / 1024, "mb_luna": cloud * 30 / 1024 ** 2},
            {"scenariu": label, "variantă": "Edge: alarme + rezumat la 1 min", "mesaje_zi": int(READINGS_DAY * frac + 1440),
             "kb_zi": edge_sum / 1024, "mb_luna": edge_sum * 30 / 1024 ** 2},
            {"scenariu": label, "variantă": "Edge: doar alarme", "mesaje_zi": int(READINGS_DAY * frac),
             "kb_zi": edge_only / 1024, "mb_luna": edge_only * 30 / 1024 ** 2},
        ]
    t = pd.DataFrame(rows)
    for s in t["scenariu"].unique():
        m = t["scenariu"] == s
        t.loc[m, "reducere_vs_cloud"] = 1 - t.loc[m, "kb_zi"] / t.loc[m & t["variantă"].str.startswith("Cloud"), "kb_zi"].iat[0]
    sizes = {"payload_citire_B": len(reading), "payload_alarma_B": len(alarm), "payload_rezumat_B": len(summary),
             "fir_citire_3_metrici_B": per_reading_raw, "fir_alarma_B": alarm_w, "fir_rezumat_B": summary_w,
             "payload_util_3_metrici_B": payload_raw, "ping_zi_B": ping_day}
    return t, sizes


def main():
    rng = np.random.default_rng(2026)
    edge_ms, alarm_frac = load_measured()

    rows, dists = [], {}
    edge = np.full(SAMPLES, edge_ms)
    dists["Edge (local)"] = edge
    for p in PROFILES:
        dists["Cloud – " + p["profil"]] = cloud_latency(rng, p, edge_ms)
    for name, d in dists.items():
        rows.append({"arhitectură": name, "median_ms": float(np.median(d)), "p95_ms": float(np.percentile(d, 95)),
                     "p99_ms": float(np.percentile(d, 99)), "peste_1s_%": float((d > 1000).mean() * 100),
                     "peste_60s_%": float((d > 60_000).mean() * 100)})
    lat = pd.DataFrame(rows)
    traf, sizes = traffic(alarm_frac)
    lat.to_csv(os.path.join(RESULTS, "e4_latency.csv"), index=False)
    traf.to_csv(os.path.join(RESULTS, "e4_traffic.csv"), index=False)
    save_json("e4_edge_vs_cloud.json", {"edge_ms": edge_ms, "profiles": PROFILES, "sizes": sizes,
                                        "latency": rows, "traffic": traf.to_dict("records")})

    plt = style()
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.7), gridspec_kw={"width_ratios": [1.35, 1]})
    ax = axes[0]
    y = np.arange(len(lat))[::-1]
    ax.barh(y + 0.17, lat["median_ms"], height=0.32, color=SERIES[0], label="median")
    ax.barh(y - 0.17, lat["p99_ms"], height=0.32, color=SERIES[1], label="p99")
    ax.set_xscale("log")
    ax.set_yticks(y, lat["arhitectură"])
    ax.set_xlabel("Timp de reacție local [ms], scară log")
    ax.set_title("Latența deciziei", fontsize=9)
    ax.legend(fontsize=8, loc="upper right")
    ax.grid(axis="y", visible=False)
    ax = axes[1]
    sub = traf[traf["scenariu"].str.startswith("realist")]
    y2 = np.arange(len(sub))[::-1]
    ax.barh(y2, sub["kb_zi"], height=0.55, color=[SERIES[1], SERIES[0], SERIES[2]])
    for yi, v in zip(y2, sub["kb_zi"]):
        ax.text(v * 1.03, yi, f"{v:,.0f} KB", va="center", fontsize=8)
    ax.set_yticks(y2, ["Cloud: brut", "Edge: alarme\n+ rezumat", "Edge: alarme"])
    ax.set_xlim(0, sub["kb_zi"].max() * 1.35)
    ax.set_xlabel("Trafic WAN / nod / zi [KB]")
    ax.set_title("Trafic (alarme 1% din citiri)", fontsize=9)
    ax.grid(axis="y", visible=False)
    fig.suptitle("E4. Edge vs cloud (simulare cu profile WAN documentate)", fontsize=10, y=1.03)
    fig.savefig(os.path.join(FIGURES, "fig_e4_edge_cloud.png"))
    plt.close(fig)

    prof = pd.DataFrame(PROFILES)
    md = ["# E4 — edge vs cloud (generat de experiments/edge_vs_cloud.py)", "",
          f"Latența de reacție locală (ex. alarmă/închidere vană la stație). Edge: {edge_ms:.1f} ms = latența mediană măsurată live (E3). "
          f"Cloud: uplink + aceeași procesare + downlink, cu jitter gaussian, pierderi cu retransmisie (RTO = max(200 ms, 2·RTT), dublat la fiecare pierdere) "
          f"și întreruperi WAN (fracție din timp, durată reziduală exponențială). {SAMPLES} eșantioane Monte Carlo per profil.", "",
          "## Profile WAN (ipoteze)", "", md_table(prof, 3), "",
          "## Latență", "", md_table(lat, 1), "",
          "## Trafic WAN per nod", "",
          f"Pe fir: TCP/IPv4 cu timestamps {TCP_IP} B/segment, record TLS 1.3 {TLS_REC} B, MQTT QoS1 cu PUBACK + ACK TCP; keepalive {KEEPALIVE_S} s. "
          f"Dimensiuni măsurate din payload-urile reale: citire {sizes['payload_citire_B']} B, alarmă {sizes['payload_alarma_B']} B, "
          f"rezumat {sizes['payload_rezumat_B']} B; pe fir: 3 metrici {sizes['fir_citire_3_metrici_B']} B / citire, alarmă {sizes['fir_alarma_B']} B.", "",
          md_table(traf, 3), ""]
    with open(os.path.join(RESULTS, "edge_vs_cloud.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
