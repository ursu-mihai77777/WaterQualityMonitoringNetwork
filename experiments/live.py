import argparse
import csv
import glob
import io
import os
import urllib.request

import numpy as np
import pandas as pd

from common import FIGURES, RESULTS, ROOT, SERIES, md_table, reading_metrics, save_json, style

FIELDS = ["latency_ms", "transport_ms", "baseline_us", "ae_us", "anomaly", "ewma", "ae", "flat", "seq"]


def flux(query):
    req = urllib.request.Request(
        os.environ.get("INFLUX_URL", "http://localhost:8086") + "/api/v2/query?org=" + os.environ["INFLUXDB_ORG"],
        data=query.encode(), method="POST",
        headers={"Authorization": "Token " + os.environ["INFLUXDB_TOKEN"], "Content-Type": "application/vnd.flux",
                 "Accept": "application/csv"})
    with urllib.request.urlopen(req, timeout=60) as r:
        text = r.read().decode()
    rows = [r for r in csv.reader(io.StringIO(text)) if r and not r[0].startswith("#")]
    out, header = [], None
    for r in rows:
        if "_time" in r:
            header = r
            continue
        if header:
            out.append(dict(zip(header, r)))
    return pd.DataFrame(out)


def load_scores(start):
    fields = " or ".join(f'r._field == "{f}"' for f in FIELDS)
    q = f'''from(bucket: "{os.environ["INFLUXDB_BUCKET"]}")
  |> range(start: {start})
  |> filter(fn: (r) => r._measurement == "score" and ({fields}))
  |> pivot(rowKey: ["_time", "node"], columnKey: ["_field"], valueColumn: "_value")
  |> keep(columns: ["_time", "node", {", ".join(f'"{f}"' for f in FIELDS)}])'''
    df = flux(q)
    if df.empty:
        return df
    for f in FIELDS:
        if f in df:
            df[f] = pd.to_numeric(df[f], errors="coerce")
    t = pd.to_datetime(df["_time"], format="ISO8601", utc=True)
    df["ts"] = ((t - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(milliseconds=1)).astype("int64")
    return df


def load_truth():
    frames = []
    for path in glob.glob(os.path.join(ROOT, "data", "ground_truth", "*.csv")):
        node = os.path.basename(path).split("-")[0]
        g = pd.read_csv(path)
        g["node"] = node
        frames.append(g)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def stats(x):
    x = x.dropna().to_numpy(dtype=float)
    return {"n": len(x), "median": float(np.median(x)), "p95": float(np.percentile(x, 95)),
            "p99": float(np.percentile(x, 99)), "max": float(x.max()), "mean": float(x.mean())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="-2h")
    ap.add_argument("--det-start", default=None)
    args = ap.parse_args()

    df = load_scores(args.start)
    if df.empty:
        raise SystemExit("nu exista puncte score in intervalul cerut")
    df.loc[df["ae_us"] < 5, "ae_us"] = np.nan
    lat = pd.DataFrame([{"marime": k, **stats(df[k])} for k in ("latency_ms", "transport_ms", "baseline_us", "ae_us")])

    truth = load_truth()
    det_df = df
    if args.det_start:
        det_df = df[pd.to_datetime(df["_time"], format="ISO8601") >= pd.Timestamp(args.det_start)]
    joined = det_df.merge(truth[["node", "ts", "event", "label"]], on=["node", "ts"], how="inner")
    det = {}
    if len(joined):
        joined = joined.sort_values(["node", "ts"]).reset_index(drop=True)
        for name in ("ewma", "ae", "flat", "anomaly"):
            det[name] = reading_metrics(joined[name].fillna(0).astype(bool), joined)
        det_rows = pd.DataFrame([{"metoda": k, **v} for k, v in det.items()])
        per_event = joined[joined["label"] == 1].groupby("event")["anomaly"].mean().rename("reading_recall").reset_index()
    else:
        det_rows = pd.DataFrame()
        per_event = pd.DataFrame()

    span_h = (df["ts"].max() - df["ts"].min()) / 3_600_000
    lat.to_csv(os.path.join(RESULTS, "e3_live_latency.csv"), index=False)
    save_json("e3_live.json", {"start": args.start, "score_points": len(df), "matched_ground_truth": len(joined),
                               "hours": span_h, "latency": lat.to_dict("records"), "detection": det})

    plt = style()
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.4))
    for ax, col, title, color in ((axes[0], "latency_ms", "Latență end-to-end senzor → decizie edge [ms]", SERIES[0]),
                                  (axes[1], "ae_us", "Timp inferență autoencoder int8 [µs]", SERIES[2])):
        x = df[col].dropna()
        hi = np.percentile(x, 99.5)
        ax.hist(x[x <= hi], bins=40, color=color, edgecolor="white", linewidth=0.5)
        ax.axvline(np.median(x), color="#191919", linestyle="--", linewidth=1)
        ax.set_title(title, fontsize=9)
        ax.set_ylabel("citiri")
        ax.grid(axis="x", visible=False)
    fig.suptitle(f"E3. Măsurători live ({len(df)} citiri, {span_h:.1f} h, 2 noduri)", fontsize=10, y=1.04)
    fig.savefig(os.path.join(FIGURES, "fig_e3_live.png"))
    plt.close(fig)

    md = ["# E3 — măsurători live din InfluxDB (generat de experiments/live.py)", "",
          f"Interval: {args.start} → acum; {len(df)} puncte score ({span_h:.2f} h); "
          f"{len(joined)} potrivite cu ground truth (data/ground_truth)"
          + (f", detecția evaluată de la {args.det_start} (configurația finală)" if args.det_start else "") + ".", "",
          "latency_ms = de la `ts` (momentul citirii pe nod) până la decizia edge-ai, include așteptarea grupului de 3 metrici; "
          "transport_ms = până la sosirea ultimei metrici la edge-ai; baseline_us/ae_us = timp de calcul pe citire (ae_us doar unde fereastra de 20 de citiri e plină).", "",
          md_table(lat, 2), ""]
    if len(det_rows):
        md += ["## Detecție live vs ground truth", "", md_table(det_rows), "",
               "## Recall live pe tip de eveniment (metoda finală)", "", md_table(per_event), ""]
    with open(os.path.join(RESULTS, "live.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
