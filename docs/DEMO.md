# Scenariu de demo

Cum arăți sistemul cuiva în 5 minute. Totul rulează în Docker, inclusiv simulatorul, deci nu pornești nimic cu `python`.

## Ce rulează

```
wq-node1, wq-node2   stațiile simulate (aici e simulatorul)
        │  MQTT
        ▼
wq-mosquitto         brokerul: primește mesajele de la stații
        ▼
wq-telegraf          pune mesajele în baza de date
        ▼
wq-influxdb          baza de date
        ▼
wq-grafana           dashboard-ul din browser
```

## Înainte de prezentare (cu 5 minute înainte)

1. Pornești **Docker Desktop** și aștepți „Engine running”.
2. Pentru mai multe evenimente vizibile, pui în `.env` `SIM_ANOMALY_PROB=0.05`.
3. În terminal, din folderul proiectului, rulezi:
   ```powershell
   docker compose up -d --build
   ```
4. Deschizi http://localhost:3000 și te loghezi cu `admin` și parola din `.env`.

## În timpul prezentării

| # | Ce arăți | Ce faci | Ce spui |
|---|---|---|---|
| 1 | Arhitectura | Deschizi `docs/ARCHITECTURE.md` | Senzor → edge → dashboard; detecția rulează pe gateway, nu în cloud |
| 2 | Datele live | Dashboard-ul din Grafana | Fiecare stație trimite pH, temperatură și turbiditate la 5 s |
| 3 | Mesajele MQTT | `docker exec -it wq-mosquitto mosquitto_sub -t "water/#" -v` | Același format îl va trimite ESP32-ul real; se schimbă doar sursa datelor |
| 4 | Căderea unei stații | `docker kill wq-node1`, apoi `docker exec wq-mosquitto mosquitto_sub -t "water/+/status" -v -W 2` | Brokerul anunță singur `offline` prin last will |
| 5 | Revenirea | `docker start wq-node1` | Stația revine `online` |
| 6 | Anomaliile (după pasul 3) | Panoul de anomalii din Grafana | EWMA prinde salturile bruște, autoencoderul prinde poluarea lentă |
| 7 | Rezultatele | `docs/EXPERIMENTS.md` | P/R/F1 pe metode și pe tipuri de eveniment |

## După prezentare

```powershell
docker compose down
```

## Dacă ceva nu merge

- **Grafana nu are date:** rulează `docker compose ps`. Dacă un container nu e „Up”, verifică-l cu `docker compose logs <nume>`.
- **Portul e ocupat:** oprește alt Mosquitto sau altă Grafana pornită pe laptop.
- **`docker` nu e recunoscut:** redeschide terminalul.
