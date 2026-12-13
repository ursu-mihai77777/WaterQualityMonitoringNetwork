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

Opțiuni: `--nodes`, `--interval`, `--speed`, `--anomaly-prob`, `--csv`, `--seed`, `--model-dir`, `--no-model`. Datele generate ajung în `simulator/data/` și nu se pun în git.

Dacă găsește `model/model_config.json`, simulatorul rulează și autoencoderul TinyML. Pentru modelul `.tflite` int8 instalezi în plus `pip install ai-edge-litert` (sau `tensorflow`). Fără ele, folosește automat greutățile float din `.npz`, printr-o implementare numpy.

## Set de date pentru antrenare

```bash
cd simulator
python generate_dataset.py --nodes 10 --steps 5000
```

Generează offline, fără MQTT, `data/train.csv` (seed 1) și `data/test.csv` (seed 2).

## Modelul TinyML (`model/`)

| Fișier | Conținut |
|---|---|
| `train_autoencoder.ipynb` | Notebook-ul de antrenare (Colab sau local) |
| `wq_autoencoder_int8.tflite` | Modelul cuantizat int8 (~10 KB) |
| `model_data.h` | Același model ca tablou C, pentru TFLite Micro pe ESP32 |
| `model_config.json` | Fereastra, normalizarea și pragul |
| `wq_autoencoder_float.npz` | Greutățile float, folosite de varianta numpy |
| `results.json`, `*.png` | Metrici și grafice |

Reantrenare: deschizi `train_autoencoder.ipynb` în Colab, încarci `simulator.py`, `edge_model.py` și `generate_dataset.py`, apoi dai *Run all*. Fișierele rezultate le pui în `model/`.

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
simulator/           noduri virtuale, generator de date, inferența modelului
model/               autoencoderul antrenat și rezultatele lui
```

## Probleme frecvente

- **Port ocupat (1883, 3000, 8086):** e deja pornit alt Mosquitto sau altă Grafana. Oprește-l sau schimbă portul din `docker-compose.yml`.
- **Grafana fără date:** verifică `docker compose logs telegraf` și uită-te dacă simulatorul afișează „Conectat la MQTT”.
- **ESP32-ul nu se conectează:** folosește IP-ul laptopului din rețeaua WiFi, nu `localhost`, și permite portul în firewall.
