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

## Pasul 6 — experimentele E1–E5

Toate rulează în containerul `experiments` (același cod și același LiteRT ca edge-ai). Comenzile sunt în [README.md](../README.md#experimente). Rezultatele brute sunt în `experiments/results/` (CSV, JSON și câte un `.md` generat pentru fiecare script), figurile în `docs/figures/`. Protocolul e descris în [METHODOLOGY.md](METHODOLOGY.md#protocol-experimental-pasul-6).

### E1. Precision, recall, F1 pe metodă

- **Date:** validare seed 101–103, test seed 1–5; fiecare seed are 5 noduri × 5000 de pași, toate cele 7 evenimente. Test: 125.000 de citiri, 1041 de evenimente.
- **Calibrare (validare):** poarta z **g = 2.0** și flatline **N = 4** (max F1, apoi min FPR). Figura `fig_e1_tuning.png`.
- **Verificare:** varianta finală calculată offline coincide 100% cu deciziile codului live (`EdgeDetector`).

Pe seed-urile de test (medie ± abatere standard pe 5 seed-uri):

| Metodă | Precision | Recall | F1 | FPR | FPR în revenire | Evenimente detectate | Episoade false / 1000 citiri |
|---|---|---|---|---|---|---|---|
| Praguri + EWMA | 1.000 ± 0.000 | 0.745 ± 0.021 | 0.854 ± 0.014 | 0.0% | 0.0% | 83.6% | 0.00 |
| Autoencoder (brut) | 0.510 ± 0.017 | 0.678 ± 0.027 | 0.582 ± 0.019 | 15.9% | 83.4% | 89.7% | 9.40 |
| OR inițial (EWMA + AE) | 0.565 ± 0.016 | 0.846 ± 0.019 | 0.677 ± 0.016 | 15.9% | 83.4% | 89.7% | 9.40 |
| Autoencoder + poartă z | 0.992 ± 0.002 | 0.601 ± 0.028 | 0.749 ± 0.022 | 0.1% | 0.6% | 85.9% | 0.59 |
| OR + poartă z | 0.994 ± 0.001 | 0.808 ± 0.019 | 0.891 ± 0.012 | 0.1% | 0.6% | 86.6% | 0.59 |
| **Final: OR + poartă z + flatline** | **0.994 ± 0.001** | **0.938 ± 0.008** | **0.965 ± 0.004** | **0.1%** | **0.6%** | **99.7%** | 0.82 |

![E1 metode](figures/fig_e1_methods.png)

Recall pe citiri, pe tip de eveniment:

| Eveniment | EWMA | AE brut | AE + poartă | Final |
|---|---|---|---|---|
| acid | 1.000 | 0.657 | 0.641 | 1.000 |
| base | 1.000 | 0.669 | 0.662 | 1.000 |
| mud | 1.000 | 0.999 | 0.987 | 1.000 |
| hot | 1.000 | 0.685 | 0.685 | 1.000 |
| slow_ph_drift | 0.347 | 0.899 | 0.531 | 0.728 |
| spike | 1.000 | 1.000 | 1.000 | 1.000 |
| stuck | 0.000 | 0.070 | 0.000 | 0.886 |

![E1 evenimente](figures/fig_e1_events.png)

Concluzii E1:
- Fără corecții, combinația OR moștenește alarmele false ale autoencoderului (F1 0.677). Cauza e fereastra de revenire de după evenimente, nu modelul în sine: departe de evenimente AE are doar 0.4% alarme false.
- Poarta z elimină aproape toate alarmele false (15.9% → 0.1%) și ridică F1 de la 0.677 la 0.891.
- Flatline rezolvă `stuck` (0% → 99% din evenimente detectate) și duce F1 la **0.965**.
- Prețul porții: pe `slow_ph_drift` recall-ul pe citiri scade de la 0.899 la 0.728, dar 98.7% din evenimentele de drift sunt tot detectate; se pierde doar începutul lor.
- Recall-ul pe `stuck` e 0.886, nu 1.0: primele 3 citiri ale unui senzor blocat sunt, prin definiție, imposibil de distins de zgomot.

### E2. Latența de detecție (metoda finală)

Numărul de citiri de la prima citire anomală până la prima alarmă, pe seed-urile de test:

| Eveniment | Evenimente | Mediană | p95 | Max | Mediană live (5 s/citire) |
|---|---|---|---|---|---|
| acid, base, mud, hot, spike | 754 | 0 | 0 | 0 | imediat (la prima citire) |
| slow_ph_drift | 147 | 3 | 7 | 23 | 15 s |
| stuck | 137 | 3 | 3 | 3 | 15 s |

![E2 latență](figures/fig_e2_latency.png)

Salturile bruște sunt prinse la prima citire. Drift-ul lent are nevoie de câteva citiri până când abaterea devine semnificativă; senzorul blocat are nevoie de N = 4 valori identice.

### E3. Măsurători live (stack-ul Docker)

Din InfluxDB, 1000 de citiri de la 2 noduri (`experiments/results/live.md`):

| Mărime | Mediană | p95 | p99 |
|---|---|---|---|
| Latență senzor → decizie edge | 2 ms | 4 ms | 5 ms |
| Transport până la edge-ai | 1 ms | 3 ms | 5 ms |
| Calcul praguri + EWMA | 32 µs | 75 µs | 146 µs |
| Inferență autoencoder int8 | 240 µs | 600 µs | 899 µs |

- Maximul de 2.36 s e un caz izolat (p99 = 5 ms), cel mai probabil o citire procesată la repornirea unui serviciu.
- Inferența live e mai lentă decât în E5 (240 vs 46 µs) pentru că live rulează o inferență la 2.5 s, cu cache-uri reci și CPU în mod economic; E5 măsoară în buclă continuă. Ambele sunt neglijabile față de intervalul de 5 s.
- **Detecție live vs ground truth** (configurația finală, 116 citiri, evenimente injectate `acid` și `stuck`): precision 1.000, recall 0.774, fără alarme false. Recall-ul sub 1 vine din primele 3 citiri ale lui `stuck`, ca în E1. Eșantionul e mic: e o verificare de funcționare, nu o evaluare statistică.

![E3 live](figures/fig_e3_live.png)

### E4. Edge vs cloud

Simulare Monte Carlo (200.000 de eșantioane pe profil) a timpului de reacție local (de exemplu alarmă sau închiderea unei vane la stație). Edge: 2 ms, latența măsurată în E3. Cloud: aceeași procesare, plus uplink și downlink peste WAN, cu jitter, pierderi cu retransmisie TCP și întreruperi. Profilele sunt ipoteze tipice, documentate în `experiments/results/edge_vs_cloud.md`.

| Arhitectură | RTT ipotetic | Mediană | p99 | > 1 s | > 60 s |
|---|---|---|---|---|---|
| **Edge (local)** | – | **2 ms** | **2 ms** | 0% | 0% |
| Cloud – fibră / ADSL | 20 ms | 22 ms | 31 ms | 0% | 0% |
| Cloud – 4G bun | 50 ms | 52 ms | 238 ms | 0.1% | 0.1% |
| Cloud – 4G rural | 150 ms, 2% pierderi | 155 ms | 1.0 s | 1.0% | 0.9% |
| Cloud – satelit GEO | 650 ms | 654 ms | 2.0 s | 2.5% | 0.4% |
| Cloud – NB-IoT | 1.6 s | 1.6 s | 8.2 s | 88% | 0.9% |

Trafic WAN pe nod, calculat din payload-urile reale (citire 47 B, alarmă 119 B) plus overhead MQTT, TLS 1.3 și TCP/IP:

| Variantă | Mesaje / zi | Trafic / zi | Trafic / lună | Reducere |
|---|---|---|---|---|
| Cloud: toate citirile brute | 51.840 | 13.7 MB | 410 MB | – |
| Edge: alarme + rezumat la 1 min | 1.612 | 0.54 MB | 16 MB | 96% |
| Edge: doar alarme | 172 | 0.34 MB | 10 MB | 97.5% |

(cu alarme la 1% din citiri; în simulare evenimentele sunt mult mai dese, 18% din citiri, și reducerea e tot 89–90%). La varianta „doar alarme”, cea mai mare parte din trafic sunt mesajele keepalive.

![E4 edge vs cloud](figures/fig_e4_edge_cloud.png)

Concluzii E4: edge-ul câștigă clar la reacția locală pe orice legătură mai slabă decât fibra și, mai ales, nu depinde de WAN: la o întrerupere, cloud-ul nu poate reacționa deloc (aproape 1% din evenimente întârziate peste un minut pe 4G rural sau NB-IoT), pe când edge-ul continuă. Traficul scade cu 96–97.5%, ceea ce contează pe conexiuni plătite la MB (NB-IoT, satelit).

### E5. Costul detecției la edge

20.000 de citiri, un nod, în containerul Docker pe laptop (`experiments/results/cost.md`):

| Componentă | Mediană | p95 | p99 |
|---|---|---|---|
| Praguri + EWMA (3 mărimi) | 7.6 µs | 15 µs | 42 µs |
| Autoencoder int8 (LiteRT) | 46 µs | 96 µs | 209 µs |
| Autoencoder float (numpy) | 40 µs | 74 µs | 146 µs |

- Modelul: 4484 de parametri, 10.5 KB în int8 față de 19.4 KB în float; decizii identice în 99.82% din cazuri.
- Memorie: încărcarea LiteRT int8 adaugă ~9 MB la proces.
- Pe laptop, int8 nu e mai rapid decât float: modelul e atât de mic încât domină costul fix al apelului. Avantajul int8 e dimensiunea și faptul că rulează pe microcontrolere (TFLite Micro, `model/model_data.h`).
- Calculul costă ~68 µs pe citire, deci ~14.700 de citiri/s pe un nucleu. La o citire la 5 s, detecția nu e factorul limitativ nici pe un Raspberry Pi (estimare conservatoare, de 10 ori mai lent: mii de noduri); limita practică vine din procesarea MQTT în Python.

![E5 cost](figures/fig_e5_cost.png)
