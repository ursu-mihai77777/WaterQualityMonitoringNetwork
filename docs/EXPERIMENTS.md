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

## E0b. Verificarea serviciului edge-ai (pasul 3)

- **Date:** `simulator.py --offline --node-ids node1..node5 --steps 3000 --seed 2`.
- **Reproducere:** `edge-ai/replay.py`. „toate” înseamnă cele 7 evenimente; „legacy” înseamnă primele 5.

| Set | Metodă | P | R | F1 | Rata alarmelor false |
|---|---|---|---|---|---|
| legacy | Praguri + EWMA | 1.000 | 0.929 | 0.963 | 0.00% |
| legacy | Autoencoder (float) | 0.557 | 0.791 | 0.654 | 16.35% |
| legacy | Combinat (OR) | 0.611 | 0.989 | 0.756 | 16.35% |
| toate | Praguri + EWMA | 1.000 | 0.787 | 0.881 | 0.00% |
| toate | Autoencoder (float) | 0.530 | 0.733 | 0.615 | 14.17% |
| toate | Combinat (OR) | 0.570 | 0.864 | 0.687 | 14.17% |

Rata de detecție pe evenimentele noi („toate”):

| Eveniment | EWMA | AE | OR |
|---|---|---|---|
| spike | 1.000 | 1.000 | 1.000 |
| stuck | 0.000 | 0.018 | 0.018 |

Observații:
- Alarmele false ale autoencoderului vin aproape toate din cele 20 de citiri de după un eveniment: 95% acolo, față de 0.39% în rest. Explicația e în [METHODOLOGY.md](METHODOLOGY.md#constatare-alarmele-false-ale-autoencoderului-după-un-eveniment).
- `stuck` (senzor blocat) nu e prins de nicio metodă. Valoarea fixă rămâne în interval și nu produce salturi. Ar fi nevoie de un detector de varianță nulă.
- **Int8 vs float:** deciziile autoencoderului coincid în **99.89%** din citiri, iar metricile diferă cu cel mult 0.002.
- **Cost la edge (laptop, container Docker, LiteRT int8):** inferența autoencoderului durează 51 µs (mediană) și 107 µs (p95) pe fereastră; baseline-ul durează ~25 µs.
- **Live:** de la citirea senzorului la decizia publicată trec 1–2 ms (broker și edge pe aceeași mașină).

## S1. Verificarea securității (pasul 5)

- **Reproducere:** `python scripts/security_check.py`. Rezultat: **19/19 verificări trecute**.

| Atac sau situație | Rezultat |
|---|---|
| Conectare pe 1883 (necriptat) | port închis |
| MQTT necriptat pe 8883 | refuzat (handshake TLS eșuat) |
| Server neverificabil (fără CA-ul proiectului) | `CERTIFICATE_VERIFY_FAILED` |
| Conectare anonimă / parolă greșită | `Not authorized` |
| node1 publică în numele lui node2 | mesaj blocat de ACL |
| node1 publică alarme false pe `water/node1/anomaly` | blocat |
| node1 trimite comenzi demo către node2 | blocat |
| edge-ai falsifică citiri | blocat |
| Telegraf publică | blocat |
| node2 citește datele lui node1 | blocat |

## Experimente planificate (pasul 6)

| Cod | Experiment | Metrică | Stare |
|---|---|---|---|
| E1 | Precision, recall și F1 pe metodă (EWMA, autoencoder, OR) și pe tip de eveniment, inclusiv `stuck` și `spike` | P/R/F1 | planificat |
| E2 | Latența de detecție: câte citiri și câte secunde trec de la începutul evenimentului până la prima alarmă | mediană, p95 | planificat |
| E3 | Latența end-to-end pe flux: de la publicarea nodului la anomalia publicată | ms | planificat |
| E4 | Edge vs cloud: același detector, cu întârziere și jitter de rețea simulate, plus traficul trimis | ms, octeți/zi | planificat |
| E5 | Costul la edge: timpul de inferență și memoria (laptop, apoi Raspberry Pi) | µs/fereastră, MB | planificat |
