# Arhitectură

Folosit în raport la secțiunile **Arhitectura** și **Implementare**.

## Diagrama

```
[ESP32 / nod virtual] --MQTT/TLS 8883--> [Mosquitto] --> [edge-ai] --> water/{node}/anomaly
                                              |                               |
                                              +-----------> [Telegraf] <------+
                                                                 |
                                                            [InfluxDB] --> [Grafana]
```

Principiul de bază: nodul virtual se comportă exact ca un ESP32, cu aceleași topicuri, același JSON și aceeași frecvență. Când vine hardware-ul, se înlocuiește doar sursa datelor.

## Servicii și porturi

| Container | Imagine | Port pe laptop | Rol |
|---|---|---|---|
| `wq-node1`, `wq-node2` | build din `simulator/` | – | Noduri virtuale ESP32 |
| `wq-mosquitto` | eclipse-mosquitto:2 | 1883 (8883 TLS de la pasul 5) | Broker MQTT |
| `wq-telegraf` | telegraf:1.32 | – | MQTT → InfluxDB |
| `wq-influxdb` | influxdb:2.7 | 8086 | Baza de date pentru serii de timp |
| `wq-grafana` | grafana/grafana:11.3.0 | 3000 | Dashboard și alerte |
| `wq-edge-ai` | build din `edge-ai/` (pasul 3) | – | Detecția anomaliilor la edge |

Pe gateway-ul final (Raspberry Pi) rulează aceleași containere, mai puțin nodurile virtuale, care sunt înlocuite de ESP32.

## Contractul MQTT

| Topic | Payload | QoS | Retained |
|---|---|---|---|
| `water/{node}/ph` | `{"value": 7.21, "ts": <epoch ms>, "seq": <int>}` | 1 | nu |
| `water/{node}/turbidity` | idem, în NTU | 1 | nu |
| `water/{node}/temperature` | idem, în °C | 1 | nu |
| `water/{node}/anomaly` | publicat de edge-ai (formatul se fixează la pasul 3) | 1 | nu |
| `water/{node}/status` | `online` / `offline` (LWT) | 1 | da |

- Frecvența: o citire la 5 s pe nod.
- Fiecare nod are un client MQTT propriu, cu `client_id` = numele nodului și keepalive 15 s. La conectare publică `online` (retained). La oprire normală publică explicit `offline`. La căderea bruscă, brokerul publică singur `offline` prin last will.
- Payload-ul are doar `value`, `ts` și `seq`. Nu conține etichete, decizii sau metadate de simulare.
- `seq` crește la fiecare citire. Cele trei mărimi ale aceleiași citiri au același `seq`, ca edge-ai să le poată alinia și detecțiile să poată fi potrivite cu ground truth-ul.

## Schema InfluxDB (bucket `water`)

| Măsurătoare | Tag-uri | Câmpuri | Timp | Sursă |
|---|---|---|---|---|
| `reading` | `node`, `metric` (`ph`, `temperature`, `turbidity`) | `value`, `seq` | `ts` de la nod | `water/+/ph`, `turbidity`, `temperature` |
| `status` | `node` | `value` (`online` / `offline`) | sosirea la Telegraf | `water/+/status` |
| `anomaly` | se definește la pasul 3 | | | `water/+/anomaly` |

## Structura repo-ului

```
STATUS.md            unde am rămas
PROJECT.md           scop, cerințe, cuprins
CONTRIBUTING.md      reguli de lucru în echipă
docs/                documentație (arhitectură, decizii, jurnal, teste, experimente, raport)
docker-compose.yml   stack-ul de edge
simulator/           noduri virtuale, generator de date, inferența modelului (temporar)
model/               autoencoderul antrenat și rezultatele lui
mosquitto/ telegraf/ grafana/   configurații
data/                ground truth și date generate (nu intră în git)
```

## Istoric: starea inițială și contribuții

Docker Compose cu Mosquitto 2 (1883, acces anonim), InfluxDB 2.7, Telegraf 1.32 și Grafana 11.3 cu dashboard provizionat. `simulator.py` simulează 2 noduri, publică un JSON comun pe `water/{node}/telemetry` și face singur detecția (praguri + EWMA). Ground truth-ul (`label`) era trimis pe MQTT.

**Contribuția colegului din 2026-12-13** (commit `7a607b8`): un autoencoder TinyML antrenat și cuantizat int8, în `model/`, cu notebook, `model_data.h` pentru ESP32, metrici și grafice. Mai aduce `simulator/edge_model.py` (inferență cu LiteRT, tflite_runtime sau TensorFlow, plus o variantă numpy) și `simulator/generate_dataset.py` (generator offline de train/test). Simulatorul rulează acum EWMA și autoencoderul și publică `anomaly_ewma`, `anomaly_ml`, `ml_score` și `anomaly` (OR între cele două).
