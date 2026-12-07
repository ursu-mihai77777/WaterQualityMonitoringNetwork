# Water Quality Monitoring Network

Sistem IoT pentru monitorizarea calității apei: noduri senzor (pH, turbiditate, temperatură) → gateway de edge cu detecție de anomalii → InfluxDB + Grafana. Hardware-ul (ESP32) e simulat deocamdată. Contextul complet și deciziile sunt în [PROJECT.md](PROJECT.md).

## Cerințe

- Docker Desktop, cu Docker Compose v2
- Python 3.11+ pentru simulator

## Configurare

```bash
cp .env.example .env
```

Editează `.env` și pune parole și un token proprii. Fișierul `.env` nu se pune în git.

## Pornire

```bash
docker compose up -d
docker compose ps
```

| Serviciu | Adresă |
|---|---|
| Grafana | http://localhost:3000 (utilizator și parolă din `.env`) |
| InfluxDB | http://localhost:8086 |
| MQTT | `localhost:1883` |

## Simulator

```bash
cd simulator
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux/macOS
pip install -r requirements.txt
python simulator.py --seed 42
```

Opțiuni: `--nodes`, `--interval`, `--speed`, `--anomaly-prob`, `--csv`, `--seed`. Datele generate ajung în `simulator/data/` și nu se pun în git.

## Verificare

- Mesajele MQTT: `docker exec -it wq-mosquitto mosquitto_sub -t 'water/#' -v`
- Grafana: dashboard-ul „Water Quality Monitoring Network” se deschide ca pagină principală.

## Oprire

```bash
docker compose down          # păstrează datele
docker compose down -v       # șterge și volumele (InfluxDB, Grafana)
```

## Structura

```
docker-compose.yml   stack-ul de edge
mosquitto/           configurația brokerului MQTT
telegraf/            MQTT -> InfluxDB
grafana/             datasource și dashboard provizionate
simulator/           noduri virtuale
```
