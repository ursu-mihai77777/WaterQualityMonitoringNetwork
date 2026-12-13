# E1/E2 — detecție și latență (generat de experiments/detection.py)

Validare: seed-uri [101, 102, 103]; test: seed-uri [1, 2, 3, 4, 5]; 5 noduri × 5000 pași, prob. eveniment 0.01, toate cele 7 tipuri. Test: 125000 citiri, 1041 evenimente. Backend AE: ai_edge_litert.interpreter.

Parametri aleși pe validare (max F1, apoi min FPR): **poarta z g = 2.0**, **flatline N = 4**. Acord cod live (EdgeDetector) vs evaluare post-hoc: 100.000%.

## E1. Metrici pe citiri (medie ± std pe seed-urile de test)

fpr_far = alarme false departe de evenimente; fpr_recovery = alarme false în primele 20 citiri după eveniment; event_recall = fracția de evenimente cu cel puțin o alarmă; false_alarms_1k = episoade de alarmă falsă la 1000 de citiri.

| Metoda | precision | recall | f1 | fpr | fpr_far | fpr_recovery | event_recall | false_alarms_1k |
|---|---|---|---|---|---|---|---|---|
| Praguri + EWMA | 1.000 ± 0.000 | 0.745 ± 0.021 | 0.854 ± 0.014 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.836 ± 0.022 | 0.000 ± 0.000 |
| Autoencoder (brut) | 0.510 ± 0.017 | 0.678 ± 0.027 | 0.582 ± 0.019 | 0.159 ± 0.009 | 0.004 ± 0.001 | 0.834 ± 0.009 | 0.897 ± 0.018 | 9.400 ± 0.310 |
| OR inițial (EWMA + AE) | 0.565 ± 0.016 | 0.846 ± 0.019 | 0.677 ± 0.016 | 0.159 ± 0.009 | 0.004 ± 0.001 | 0.834 ± 0.009 | 0.897 ± 0.018 | 9.400 ± 0.310 |
| Autoencoder + poartă z | 0.992 ± 0.002 | 0.601 ± 0.028 | 0.749 ± 0.022 | 0.001 ± 0.000 | 0.000 ± 0.000 | 0.006 ± 0.001 | 0.859 ± 0.015 | 0.592 ± 0.095 |
| OR + poartă z | 0.994 ± 0.001 | 0.808 ± 0.019 | 0.891 ± 0.012 | 0.001 ± 0.000 | 0.000 ± 0.000 | 0.006 ± 0.001 | 0.866 ± 0.011 | 0.592 ± 0.095 |
| Final: OR + poartă z + flatline | 0.994 ± 0.001 | 0.938 ± 0.008 | 0.965 ± 0.004 | 0.001 ± 0.000 | 0.000 ± 0.000 | 0.006 ± 0.001 | 0.997 ± 0.004 | 0.824 ± 0.151 |

## E1. Recall pe citiri, pe tip de eveniment

| event | Praguri + EWMA | Autoencoder (brut) | OR inițial (EWMA + AE) | Autoencoder + poartă z | OR + poartă z | Final: OR + poartă z + flatline |
|---|---|---|---|---|---|---|
| acid | 1.000 | 0.657 | 1.000 | 0.641 | 1.000 | 1.000 |
| base | 1.000 | 0.669 | 1.000 | 0.662 | 1.000 | 1.000 |
| mud | 1.000 | 0.999 | 1.000 | 0.987 | 1.000 | 1.000 |
| hot | 1.000 | 0.685 | 1.000 | 0.685 | 1.000 | 1.000 |
| slow_ph_drift | 0.347 | 0.899 | 0.899 | 0.531 | 0.728 | 0.728 |
| spike | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| stuck | 0.000 | 0.070 | 0.070 | 0.000 | 0.000 | 0.886 |

## E1. Evenimente detectate (cel puțin o alarmă), pe tip

| event | Praguri + EWMA | Autoencoder (brut) | OR inițial (EWMA + AE) | Autoencoder + poartă z | OR + poartă z | Final: OR + poartă z + flatline |
|---|---|---|---|---|---|---|
| acid | 1.000 | 1.000 | 1.000 | 0.987 | 1.000 | 1.000 |
| base | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| mud | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| hot | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| slow_ph_drift | 0.772 | 1.000 | 1.000 | 0.953 | 0.987 | 0.987 |
| spike | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| stuck | 0.000 | 0.217 | 0.217 | 0.000 | 0.000 | 0.993 |

## E2. Latența de detecție (metoda finală), de la prima citire anomală

Întârzierea în citiri; median_s_live = la 5 s/citire (demo live); median_min_sim = în timp simulat (60 s/pas).

| event | n | median_readings | p95_readings | max_readings | median_s_live | median_min_sim |
|---|---|---|---|---|---|---|
| acid | 155 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| base | 165 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| mud | 146 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| hot | 129 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| slow_ph_drift | 147 | 3.0 | 7.0 | 23.0 | 15.0 | 3.0 |
| spike | 159 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| stuck | 137 | 3.0 | 3.0 | 3.0 | 15.0 | 3.0 |

## Calibrare (validare, top 8)

| gate | flat_n | precision | recall | f1 | fpr | false_alarms_1k |
|---|---|---|---|---|---|---|
| 2.000 | 4.000 | 0.995 | 0.940 | 0.967 | 0.001 | 0.653 |
| 1.500 | 4.000 | 0.973 | 0.960 | 0.966 | 0.007 | 3.533 |
| 2.000 | 3.000 | 0.981 | 0.947 | 0.964 | 0.005 | 3.267 |
| 2.000 | 5.000 | 0.996 | 0.933 | 0.964 | 0.001 | 0.507 |
| 1.500 | 5.000 | 0.973 | 0.954 | 0.963 | 0.007 | 3.387 |
| 1.500 | 3.000 | 0.960 | 0.967 | 0.963 | 0.010 | 6.093 |
| 2.000 | 6.000 | 0.996 | 0.927 | 0.960 | 0.001 | 0.493 |
| 1.500 | 6.000 | 0.973 | 0.947 | 0.960 | 0.007 | 3.373 |
