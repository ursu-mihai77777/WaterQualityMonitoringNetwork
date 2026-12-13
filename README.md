# Water Quality Monitoring Network

Sistem IoT pentru monitorizarea calității apei: noduri senzor (pH, turbiditate, temperatură) → gateway de edge cu detecție de anomalii → InfluxDB + Grafana. Hardware-ul (ESP32) e simulat deocamdată. Contextul și planul sunt în [PROJECT.md](PROJECT.md). Unde am rămas e în [STATUS.md](STATUS.md), regulile de echipă în [CONTRIBUTING.md](CONTRIBUTING.md), testele în [docs/TESTING.md](docs/TESTING.md), iar demo-ul în [docs/DEMO.md](docs/DEMO.md).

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
docker compose up -d --build
docker compose ps
```

Pornește brokerul, baza de date, Telegraf, Grafana, serviciul de detecție `wq-edge-ai` și două noduri virtuale (`wq-node1`, `wq-node2`). Fiecare nod trimite o citire la 5 s.

| Serviciu | Adresă |
|---|---|
| Grafana | http://localhost:3000 (utilizator și parolă din `.env`) |
| InfluxDB | http://localhost:8086 |
| MQTT | `localhost:8883`, doar TLS, cu utilizator și parolă (vezi mai jos) |

## Securitate

- Brokerul acceptă doar **TLS pe 8883**, cu utilizator și parolă. Accesul anonim e interzis.
- La prima pornire, containerul `wq-certs` generează automat o CA locală și certificatul serverului în `certs/` (folder care nu intră în git). Clienții verifică serverul cu `certs/ca.crt`.
- Parolele MQTT (`MQTT_NODE1_PASSWORD`, `MQTT_NODE2_PASSWORD`, `MQTT_EDGE_PASSWORD`, `MQTT_TELEGRAF_PASSWORD`, `MQTT_ADMIN_PASSWORD`) stau în `.env`.
- ACL-ul (`mosquitto/config/acl`) permite fiecărui nod să scrie doar pe topicurile lui.
- Detalii în [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#securitate).

## Demo

```powershell
.\demo start            # porneste tot
.\demo acid node1       # provoaca o poluare acida la statia 1
.\demo offline node2    # statia 2 cade
.\demo                  # lista de comenzi
```

Pe Linux sau Raspberry Pi: `./demo.sh ...`. Scenariul complet de prezentare e în [docs/DEMO.md](docs/DEMO.md).

## Contractul MQTT

Același contract îl respectă și firmware-ul ESP32.

| Topic | Payload | QoS | Retained |
|---|---|---|---|
| `water/{node}/ph` | `{"value": 7.21, "ts": 1765130000123, "seq": 42}` | 1 | nu |
| `water/{node}/turbidity` | idem, în NTU | 1 | nu |
| `water/{node}/temperature` | idem, în °C | 1 | nu |
| `water/{node}/status` | `online` / `offline` (last will) | 1 | da |
| `water/{node}/anomaly` | alarmă de la edge-ai: `methods`, `metrics`, `ae_score`, `latency_ms` | 1 | nu |
| `water/{node}/score` | decizia edge-ai la fiecare citire | 0 | nu |
| `edge/status` | `online` / `offline` al edge-ai | 1 | da |

- `ts` e timpul citirii, în epoch ms.
- `seq` crește la fiecare citire și e același pentru cele trei mărimi ale unei citiri.

## Noduri virtuale

Setările din `.env`:

| Variabilă | Implicit | Rol |
|---|---|---|
| `SIM_INTERVAL` | 5 | Secunde între citiri |
| `SIM_ANOMALY_PROB` | 0.01 | Probabilitatea de a porni un eveniment la fiecare citire |
| `SIM_SEED_NODE1`, `SIM_SEED_NODE2` | gol (aleator) | Seed pentru rulări reproductibile |

Ground truth-ul (ce eveniment a fost injectat la fiecare `seq`) nu se trimite pe MQTT. Se scrie local în `data/ground_truth/{node}-{start}.csv`.

Evenimentele simulate sunt:
- `acid` și `base`: salt de pH.
- `mud`: turbiditate mare.
- `hot`: apă caldă.
- `slow_ph_drift`: pH-ul scade lent.
- `stuck`: senzorul rămâne blocat pe o valoare.
- `spike`: o valoare aberantă, care durează 1–3 citiri.

### Rulare locală, fără container

```bash
docker compose stop node1 node2
cd simulator
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux/macOS
pip install -r requirements.txt
python simulator.py --node-ids node1 --username node1 --password <MQTT_NODE1_PASSWORD din .env> --anomaly-prob 0.03 --seed 42
```

Local se conectează la `localhost:8883` cu TLS și folosește automat `certs/ca.crt`. Un nod rulat local are nevoie de utilizatorul și parola lui, deci se rulează câte unul.

Opțiuni: `--node-ids`, `--host`, `--port`, `--ca`, `--username`, `--password`, `--interval`, `--sim-step`, `--anomaly-prob`, `--events all|legacy`, `--seed`, `--data-dir`.

### Mod offline (date pentru experimente)

```bash
python simulator.py --offline --node-ids node1,node2,node3 --steps 20000 --seed 7
```

Scrie fără MQTT `data/offline/raw_seed7.csv`, cu coloanele `node, seq, ts, ph, temperature, turbidity, event, label`. Același seed dă aceleași date.

## Serviciul edge-ai

`edge-ai/` primește citirile, le aliniază pe `seq` și rulează trei detectoare, iar decizia finală e OR între ele:
- praguri + EWMA;
- autoencoderul int8 din `model/`, prin LiteRT, cu poartă z (`EDGE_AE_GATE`, implicit 2.0);
- senzor blocat: aceeași valoare de N ori la rând (`EDGE_FLAT_N`, implicit 4).

Pentru fiecare citire publică scorul. La anomalie publică în plus o alarmă. Logurile se văd cu:

```bash
docker compose logs -f edge-ai
```

Același detector se poate rula offline, pe un CSV generat:

```bash
python simulator/simulator.py --offline --node-ids node1,node2,node3 --steps 3000 --seed 2 --out data/offline/test.csv
pip install numpy
python edge-ai/replay.py data/offline/test.csv --out data/offline/test_decisions.csv
```

Afișează precision, recall și F1 pe metodă și rata de detecție pe tip de eveniment.

## Set de date pentru antrenare

```bash
cd simulator
python generate_dataset.py --nodes 10 --steps 5000
```

Generează offline, fără MQTT, `data/train.csv` (seed 1) și `data/test.csv` (seed 2). Folosește doar cele 5 evenimente inițiale și praguri + EWMA ca referință, așa că rezultatele din `model/results.json` rămân reproductibile.

## Modelul TinyML (`model/`)

| Fișier | Conținut |
|---|---|
| `train_autoencoder.ipynb` | Notebook-ul de antrenare (Colab sau local) |
| `wq_autoencoder_int8.tflite` | Modelul cuantizat int8 (~10 KB) |
| `model_data.h` | Același model ca tablou C, pentru TFLite Micro pe ESP32 |
| `model_config.json` | Fereastra, normalizarea și pragul |
| `wq_autoencoder_float.npz` | Greutățile float, folosite de varianta numpy |
| `results.json`, `*.png` | Metrici și grafice |

Reantrenare: deschizi `train_autoencoder.ipynb` în Colab, încarci `node_model.py`, `baseline.py`, `edge_model.py` și `generate_dataset.py`, apoi dai *Run all*. Fișierele rezultate le pui în `model/`. Local, notebook-ul folosește direct `../simulator`.

Pentru modelul `.tflite` int8 la inferență instalezi `pip install ai-edge-litert`. Fără el, `edge_model.py` folosește automat greutățile float din `.npz`.

## Experimente

Rulează în containerul `experiments`, cu același cod și același runtime LiteRT ca edge-ai. Rezultatele ajung în `experiments/results/`, figurile în `docs/figures/`, rezumatul în [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md).

```bash
docker compose --profile experiments build experiments
docker compose --profile experiments run --rm experiments python experiments/detection.py      # E1, E2 (~1 min)
docker compose --profile experiments run --rm experiments python experiments/cost.py           # E5
docker compose --profile experiments run --rm experiments python experiments/live.py --start -1h   # E3, stack-ul pornit
docker compose --profile experiments run --rm experiments python experiments/edge_vs_cloud.py  # E4, după E1 și E3
```

## Verificare

- Mesajele MQTT: `.\demo watch`
- Cine e online: `.\demo status`
- Securitatea: `python scripts/security_check.py` → `19/19 verificari trecute`
- Statusul nodurilor: `docker kill wq-node1` și, în câteva secunde, `water/node1/status` devine `offline`. Revii cu `docker start wq-node1`.
- Grafana: dashboard-ul „Water Quality Monitoring Network” se deschide ca pagină principală.

## Oprire

```bash
docker compose down          # păstrează datele
docker compose down -v       # șterge și volumele (InfluxDB, Grafana)
```

## Structura

```
docker-compose.yml   stack-ul de edge
scripts/             gen-certs.sh (certificate), security_check.py (test de securitate)
mosquitto/           configurația brokerului MQTT
telegraf/            MQTT -> InfluxDB
grafana/             datasource și dashboard provizionate
simulator/           noduri virtuale (node_model, simulator), generator de date pentru antrenare
edge-ai/             detecția la edge: baseline, edge_model, detector, service, replay
experiments/         scripturile experimentelor E1–E5 și rezultatele lor (results/)
data/                ground truth și date generate (nu intră în git)
model/               autoencoderul antrenat și rezultatele lui
```

## Probleme frecvente

- **Port ocupat (8883, 3000, 8086):** e deja pornit alt Mosquitto sau altă Grafana. Oprește-l sau schimbă portul din `docker-compose.yml`.
- **Grafana fără date:** verifică `docker compose logs telegraf` și `docker compose logs node1`.
- **Un nod local se tot deconectează:** rulează în paralel și containerul cu același nume de nod. Oprește-l cu `docker compose stop node1 node2`.
- **ESP32-ul nu se conectează:** folosește IP-ul laptopului din rețeaua WiFi, nu `localhost`, și permite portul în firewall.
