# STATUS — unde am rămas

**Actualizat:** 2026-12-13, după pasul 3.

## Pe scurt

Sistemul complet rulează în Docker: 2 noduri virtuale ESP32 → Mosquitto → **edge-ai** (EWMA + autoencoder int8) → Telegraf → InfluxDB → Grafana. Anomaliile sunt detectate la edge și publicate pe `water/{node}/anomaly`.

## Ultimul pas făcut: pasul 3, serviciul edge-ai

- Containerul `wq-edge-ai` aliniază citirile pe `seq` și rulează ambele metode, cu modelul colegului în varianta int8 prin LiteRT.
- Publică `water/{node}/score` la fiecare citire, `water/{node}/anomaly` doar la alarme și `edge/status`.
- Panourile de anomalii din Grafana funcționează din nou.
- `edge-ai/replay.py` rulează același detector offline, pentru experimente.
- Cum verifici: [docs/TESTING.md](docs/TESTING.md#pasul-3--edge-ai).

**De verificat data viitoare:** testul de reboot al unui nod (`docker restart wq-node1`, apoi `docker compose logs edge-ai` trebuie să arate „stare resetata”). Stack-ul a fost oprit în timpul testului.

**Constatări importante pentru raport** (detalii în [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md)):
- Autoencoderul dă ~20 de citiri de alarmă falsă după fiecare eveniment.
- Senzorul blocat (`stuck`) nu e detectat de nicio metodă.

## Următorul pas: pasul 4, dashboard-ul complet

1. Variabila `node` (o stație sau toate), panou de status online/offline pentru stații și gateway.
2. Anomaliile marcate pe graficele de mărimi și un timeline de evenimente pentru fiecare stație și metodă.
3. Indicatoare (gauge) cu zone de culoare, tabel cu ultimele alarme, design refăcut.
4. Reguli de alertă Grafana provizionate.

## Ce rămâne după

| Pas | Ce înseamnă |
|---|---|
| 5 | Securitate: TLS pe 8883, user și parolă pentru fiecare nod, ACL |
| 6 | Experimente pentru raport: P/R/F1, latență, edge vs cloud |
| 7 | Schelet de firmware ESP32 |

## Blocaje și întrebări deschise

- Hardware-ul nu e disponibil încă: lista de componente e în [docs/HARDWARE.md](docs/HARDWARE.md).
- Sarcinile încă nu sunt împărțite pe persoane: [docs/TASKS.md](docs/TASKS.md).

## Starea git

- Lucrăm direct pe `main`. Înainte de lucru dai **pull** (Sync), după commit dai **push**.
- Ultimul commit: pasul 3. Verifică cu `git log --oneline -5`.
