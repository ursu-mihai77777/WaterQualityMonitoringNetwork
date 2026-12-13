# STATUS — unde am rămas

**Actualizat:** 2026-12-13, după pasul 6 și prima variantă a raportului.

## Pe scurt

Sistemul complet rulează în Docker, securizat: 2 noduri virtuale ESP32 → Mosquitto (TLS 8883, parole, ACL) → edge-ai (EWMA + autoencoder int8 cu poartă z + detector de senzor blocat) → Telegraf → InfluxDB → Grafana, cu dashboard și alerte. Comanda `demo` declanșează evenimente la cerere. Experimentele E1–E5 sunt făcute și documentate. **Demo-ul și rezultatele se pot prezenta.**

## Ultimul pas făcut: pasul 6, experimentele

- Scripturi în `experiments/`, rulate în containerul `experiments` (vezi [README.md](README.md#experimente)). Rezultate în `experiments/results/`, figuri în `docs/figures/`, rezumat în [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md).
- Două corecții adăugate în edge-ai pe baza experimentelor, calibrate pe seed-uri de validare:
  - **poarta z** (g = 2.0): alarmele false ale AI-ului scad de la 15.9% la 0.1%;
  - **senzor blocat** (N = 4 valori identice): `stuck` trece de la 0% la 99% evenimente detectate.
- Rezultate principale (seed-uri de test):
  - F1: 0.677 (combinația inițială) → **0.965** (finală); precision 0.994, recall 0.938.
  - Salturile sunt detectate la prima citire; drift-ul și senzorul blocat după ~3 citiri (15 s live).
  - Latență live senzor → decizie: 2 ms mediană, 4 ms p95.
  - Edge vs cloud: 2 ms față de 22 ms (fibră) … 1.6 s (NB-IoT); trafic WAN cu 96–97.5% mai mic.
  - Cost: ~68 µs de calcul pe citire; modelul are 10.5 KB.
- Dashboard: rândul „senzor blocat” în timeline și noile combinații în „Ultimele alarme”.
- Cum verifici: [docs/TESTING.md](docs/TESTING.md#pasul-6--experimente-și-detectoare-noi).

## Făcut după pasul 6

- Raportul IEEE: [docs/raport/Raport_IEEE_WaterQuality.docx](docs/raport/Raport_IEEE_WaterQuality.docx) (4 pagini). De completat: autorii, facultatea, e-mailurile din antet.
- Ghidul de vorbit pe secțiuni: [docs/raport/PREZENTARE.md](docs/raport/PREZENTARE.md).
- Demo-ul merge fără pasul 7. Înainte de prezentare: `docker compose up -d --build` (o dată, pentru detectorul nou), așteptat 2 minute, test cu `.\demo acid node1`.

## Următorul pas: pasul 7, firmware ESP32 (opțional pentru demo)

1. Proiect PlatformIO (Arduino) în `firmware/`.
2. Același contract: `water/{node}/ph|turbidity|temperature` cu `{"value","ts","seq"}`, status + LWT, o citire la 5 s.
3. TLS 8883 cu CA-ul proiectului inclus în firmware; utilizator și parolă per nod, din fișier local neversionat (fără secrete în git).
4. Senzori: pH (GPIO34), turbiditate (GPIO35), DS18B20 (GPIO4), conform [docs/HARDWARE.md](docs/HARDWARE.md); NTP pentru `ts`.

## Ce rămâne după

| Ce | Detalii |
|---|---|
| `docs/WALKTHROUGH.md` | Ghid pentru colegi: cum funcționează sistemul, turul dashboard-ului, exerciții, întrebări probabile de la profesor, cine prezintă ce |
| Raportul IEEE | Structura în [docs/REPORT_OUTLINE.md](docs/REPORT_OUTLINE.md); tabelele și figurile sunt gata în `docs/` |

## Blocaje și întrebări deschise

- Hardware-ul nu e disponibil încă: lista de componente e în [docs/HARDWARE.md](docs/HARDWARE.md).
- Colegii trebuie să adauge în `.env` cele 5 parole MQTT (vezi `.env.example`); opțional `EDGE_AE_GATE` și `EDGE_FLAT_N`.

## Starea git

- Lucrăm direct pe `main`. Înainte de lucru dai **pull** (Sync), după commit dai **push**.
- Ultimul commit: pasul 6. Verifică cu `git log --oneline -5`.
