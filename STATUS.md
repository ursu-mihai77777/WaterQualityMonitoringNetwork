# STATUS — unde am rămas

**Actualizat:** 2026-12-13, după pasul 2.

## Pe scurt

Sistemul rulează complet în Docker: 2 noduri virtuale ESP32 → Mosquitto → Telegraf → InfluxDB → Grafana. Nodurile trimit doar date brute și au status online/offline. **Detecția anomaliilor e momentan oprită**: a fost scoasă din simulator și urmează să intre în serviciul `edge-ai`.

## Ultimul pas făcut: pasul 2, nodul virtual

- Simulatorul publică pe `water/{node}/ph`, `/turbidity` și `/temperature` mesajul `{"value","ts","seq"}` (QoS 1) și ține `water/{node}/status` (retained, cu last will).
- Ground truth-ul se scrie doar local, în `data/ground_truth/`.
- Nodurile rulează ca containerele `wq-node1` și `wq-node2`.
- Cum verifici: [docs/TESTING.md](docs/TESTING.md#pasul-2--nod-virtual).

## Următorul pas: pasul 3, serviciul `edge-ai`

1. Un container nou, `edge-ai/`, care se abonează la citirile brute și le aliniază pe `seq`.
2. Rulează două metode: praguri + EWMA (mutate din `simulator/baseline.py`) și autoencoderul colegului (`model/`, LiteRT int8).
3. Publică pe `water/{node}/anomaly` (QoS 1) un mesaj cu metoda, scorul, mărimile afectate, `seq` și latența.
4. Telegraf scrie anomaliile în InfluxDB, iar panourile de anomalii din Grafana se refac.

## Ce rămâne după

| Pas | Ce înseamnă |
|---|---|
| 4 | Dashboard complet: variabila `node`, panou de status, anomalii pe timeline, alerte |
| 5 | Securitate: TLS pe 8883, user și parolă pentru fiecare nod, ACL |
| 6 | Experimente pentru raport: P/R/F1, latență, edge vs cloud |
| 7 | Schelet de firmware ESP32 |

## Blocaje și întrebări deschise

- Hardware-ul nu e disponibil încă: lista de componente e în [docs/HARDWARE.md](docs/HARDWARE.md).
- Sarcinile încă nu sunt împărțite pe persoane: [docs/TASKS.md](docs/TASKS.md).

## Starea git

- Lucrăm direct pe `main`. Înainte de lucru dai **pull** (Sync), după commit dai **push**.
- Ultimele commit-uri: pasul 2 și documentația. Verifică cu `git log --oneline -5`.
