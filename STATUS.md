# STATUS — unde am rămas

**Actualizat:** 2026-12-13, după pasul 4.

## Pe scurt

Sistemul complet rulează în Docker: 2 noduri virtuale ESP32 → Mosquitto → edge-ai (EWMA + autoencoder int8) → Telegraf → InfluxDB → **Grafana, cu dashboard complet și alerte**. Evenimentele se pot declanșa la cerere cu comanda `demo`, deci proiectul se poate prezenta.

## Ultimul pas făcut: pasul 4, dashboard și mod demo

- Dashboard-ul nou are 5 secțiuni:
  - stare sistem (stații, gateway, apă OK/ALARMĂ);
  - gauge-uri;
  - grafice cu benzi roșii pe mărimea afectată și scorul AI;
  - timeline EWMA vs AI, tabel cu alarme și alerte active;
  - diagnoză edge (latență, timp de inferență, z-score).
- Variabila **Stație** filtrează tot dashboard-ul.
- Trei alerte Grafana: anomalie, stație offline, gateway offline.
- **Mod demo:** `.\demo acid node1`, `.\demo offline node2` etc. Scenariul complet e în [docs/DEMO.md](docs/DEMO.md).
- Captura pentru raport e în `docs/figures/fig_dashboard.png`.
- Cum verifici: [docs/TESTING.md](docs/TESTING.md#pasul-4--dashboard-alerte-și-mod-demo).

**Constatări deschise pentru raport** (detalii în [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md)):
- Autoencoderul rămâne în alarmă ~20 de citiri după fiecare eveniment.
- `stuck` nu e detectat.

## Următorul pas: pasul 5, securitatea

1. Certificate generate local (CA proprie și certificat de server), cu un script care rulează în Docker.
2. Mosquitto pe 8883 cu TLS, `allow_anonymous false`, fișier de parole și ACL. Fiecare nod scrie doar în `water/{nodul_lui}/#`. edge-ai, Telegraf și comanda demo au utilizatori proprii.
3. Toate parolele stau în `.env`. Simulatorul, edge-ai, Telegraf și `demo` se conectează cu TLS și autentificare.

## Ce rămâne după

| Pas | Ce înseamnă |
|---|---|
| 6 | Experimente pentru raport: P/R/F1, latență, edge vs cloud |
| 7 | Schelet de firmware ESP32 |

## Blocaje și întrebări deschise

- Hardware-ul nu e disponibil încă: lista de componente e în [docs/HARDWARE.md](docs/HARDWARE.md).
- Sarcinile încă nu sunt împărțite pe persoane: [docs/TASKS.md](docs/TASKS.md).

## Starea git

- Lucrăm direct pe `main`. Înainte de lucru dai **pull** (Sync), după commit dai **push**.
- Ultimul commit: pasul 4. Verifică cu `git log --oneline -5`.
