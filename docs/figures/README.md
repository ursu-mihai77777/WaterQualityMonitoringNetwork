# Figuri pentru raport

Aici punem graficele și capturile folosite în raport și în prezentare. Numele fișierului spune ce conține, de exemplu `fig1_architecture.png` sau `fig2_grafana_dashboard.png`.

| Fișier | Conținut | Folosit în | Cum se regenerează |
|---|---|---|---|
| `fig_dashboard.png` | Dashboard-ul Grafana în timpul unor evenimente injectate | Implementare (Fig. 2) | Pornești stack-ul, declanșezi evenimente cu `demo`, apoi faci o captură a dashboard-ului |
| `../../model/confusion_matrices.png` | Matricile de confuzie EWMA / AE / OR | Experimente | `model/train_autoencoder.ipynb` |
| `../../model/recall_per_event.png` | Recall pe tip de eveniment | Experimente | `model/train_autoencoder.ipynb` |
| `fig_e1_methods.png` | F1 și rata alarmelor false pe metodă (E1) | Experimente | `experiments/detection.py` |
| `fig_e1_events.png` | Recall pe tip de eveniment (E1) | Experimente | `experiments/detection.py` |
| `fig_e1_tuning.png` | Calibrarea porții z și a lui N pe validare | Metodologie / Experimente | `experiments/detection.py` |
| `fig_e2_latency.png` | Latența de detecție pe tip de eveniment (E2) | Experimente | `experiments/detection.py` |
| `fig_e3_live.png` | Latența live și timpul de inferență (E3) | Experimente | `experiments/live.py` (stack pornit) |
| `fig_e4_edge_cloud.png` | Edge vs cloud: latență și trafic (E4) | Experimente | `experiments/edge_vs_cloud.py` |
| `fig_e5_cost.png` | Costul detecției pe gateway (E5) | Experimente | `experiments/cost.py` |
| `fig_r1_architecture.png`, `fig_r2_dashboard.png`, `fig_r3_series.png`, `fig_r4_f1.png`, `fig_r5_edge_cloud.png` | Figurile 1–5 din raport, la lățimea unei coloane | Raport | `experiments/report_figures.py` (`fig_r2` e decupată din `fig_dashboard.png`) |
