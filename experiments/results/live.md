# E3 — măsurători live din InfluxDB (generat de experiments/live.py)

Interval: -4h → acum; 1000 puncte score (0.76 h); 116 potrivite cu ground truth (data/ground_truth), detecția evaluată de la 2026-12-13T20:55:30Z (configurația finală).

latency_ms = de la `ts` (momentul citirii pe nod) până la decizia edge-ai, include așteptarea grupului de 3 metrici; transport_ms = până la sosirea ultimei metrici la edge-ai; baseline_us/ae_us = timp de calcul pe citire (ae_us doar unde fereastra de 20 de citiri e plină).

| marime | n | median | p95 | p99 | max | mean |
|---|---|---|---|---|---|---|
| latency_ms | 1000 | 2.00 | 4.00 | 5.00 | 2360.00 | 4.14 |
| transport_ms | 1000 | 1.00 | 3.00 | 5.00 | 2360.00 | 3.85 |
| baseline_us | 1000 | 32.20 | 74.79 | 145.53 | 418.80 | 37.90 |
| ae_us | 913 | 240.00 | 599.52 | 899.38 | 1236.60 | 252.78 |

## Detecție live vs ground truth

| metoda | precision | recall | f1 | fpr |
|---|---|---|---|---|
| ewma | 1.000 | 0.258 | 0.410 | 0.000 |
| ae | 1.000 | 0.258 | 0.410 | 0.000 |
| flat | 1.000 | 0.516 | 0.681 | 0.000 |
| anomaly | 1.000 | 0.774 | 0.873 | 0.000 |

## Recall live pe tip de eveniment (metoda finală)

| event | reading_recall |
|---|---|
| acid | 1.000 |
| stuck | 0.696 |
