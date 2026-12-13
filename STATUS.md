# STATUS — unde am rămas

**Actualizat:** 2026-12-13, după pasul 5.

## Pe scurt

Sistemul complet rulează în Docker, **securizat**: 2 noduri virtuale ESP32 → Mosquitto (TLS 8883, parole, ACL) → edge-ai (EWMA + autoencoder int8) → Telegraf → InfluxDB → Grafana, cu dashboard și alerte. Comanda `demo` declanșează evenimente la cerere. **Demo-ul se poate prezenta.**

## Ultimul pas făcut: pasul 5, securitatea

- Certificatele (CA proprie și certificatul serverului) se generează automat la primul `docker compose up`, în `certs/`.
- Mosquitto acceptă doar TLS pe 8883, fără acces anonim, cu câte un utilizator pentru fiecare client și ACL.
- Comenzi noi: `.\demo status` și `.\demo watch`. `mosquitto_sub` direct nu mai merge fără parolă.
- Test automat: `python scripts/security_check.py` → 19/19.
- Cum verifici: [docs/TESTING.md](docs/TESTING.md#pasul-5--securitate).

**Constatări deschise pentru raport** (detalii în [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md)):
- Autoencoderul rămâne în alarmă ~20 de citiri după fiecare eveniment.
- `stuck` nu e detectat.

## Următorul pas: pasul 6, experimentele

1. E1: P/R/F1 pe metodă și pe tip de eveniment, pe un set offline mare, cu seed-uri fixe și mai multe repetări.
2. E2: latența de detecție, în citiri și secunde de la începutul evenimentului.
3. E3 și E4: latența end-to-end live, plus edge vs cloud (întârziere de rețea simulată și traficul trimis).
4. E5: costul la edge (timp de inferență, memorie).
5. Corecții de evaluat: alarmele false după eveniment și detecția `stuck`.
6. Tabelele și graficele ajung în `docs/EXPERIMENTS.md` și `docs/figures/`.

## Ce rămâne după

| Pas | Ce înseamnă |
|---|---|
| 7 | Schelet de firmware ESP32 |

## Blocaje și întrebări deschise

- Hardware-ul nu e disponibil încă: lista de componente e în [docs/HARDWARE.md](docs/HARDWARE.md).
- Sarcinile încă nu sunt împărțite pe persoane: [docs/TASKS.md](docs/TASKS.md).

## Starea git

- Lucrăm direct pe `main`. Înainte de lucru dai **pull** (Sync), după commit dai **push**.
- Ultimul commit: pasul 5. Verifică cu `git log --oneline -5`.
