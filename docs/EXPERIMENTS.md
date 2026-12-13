# Experimente

Folosit în raport la secțiunea **Experimente și rezultate**. Pentru fiecare experiment: scopul, comanda exactă de reproducere (cu seed), rezultatele și figurile (în `docs/figures/`).

## E0. Rezultate preliminare ale colegului (`model/results.json`)

- **Scop:** o primă comparație între praguri + EWMA, autoencoder și combinația lor, pe date offline.
- **Reproducere:** `model/train_autoencoder.ipynb`, cu train seed 1 (40 de noduri × 3000 de pași) și test seed 2 (20 de noduri nevăzute × 3000 de pași).
- **Figuri:** `model/confusion_matrices.png`, `model/recall_per_event.png`.

| Metodă | Precision | Recall | F1 | Rata alarmelor false |
|---|---|---|---|---|
| Praguri + EWMA | 1.000 | 0.875 | 0.933 | 0.0% |
| Autoencoder (float) | 0.987 | 0.787 | 0.876 | 0.3% |
| Combinat (OR) | 0.990 | 0.981 | 0.985 | 0.3% |

F1 pentru autoencoderul int8 este 0.875, practic fără pierdere față de varianta float.

Recall pe tip de eveniment:

| Eveniment | EWMA | Autoencoder | Combinat |
|---|---|---|---|
| acid | 1.000 | 0.682 | 1.000 |
| base | 1.000 | 0.699 | 1.000 |
| hot | 1.000 | 0.666 | 1.000 |
| mud | 1.000 | 1.000 | 1.000 |
| slow_ph_drift | 0.385 | 0.905 | 0.905 |

Pe scurt: EWMA prinde salturile bruște, iar autoencoderul prinde drift-ul lent. Cele două se completează.

## Experimente planificate (pasul 6)

| Cod | Experiment | Metrică | Stare |
|---|---|---|---|
| E1 | Precision, recall și F1 pe metodă (EWMA, autoencoder, OR) și pe tip de eveniment, inclusiv `stuck` și `spike` | P/R/F1 | planificat |
| E2 | Latența de detecție: câte citiri și câte secunde trec de la începutul evenimentului până la prima alarmă | mediană, p95 | planificat |
| E3 | Latența end-to-end pe flux: de la publicarea nodului la anomalia publicată | ms | planificat |
| E4 | Edge vs cloud: același detector, cu întârziere și jitter de rețea simulate, plus traficul trimis | ms, octeți/zi | planificat |
| E5 | Costul la edge: timpul de inferență și memoria (laptop, apoi Raspberry Pi) | µs/fereastră, MB | planificat |
