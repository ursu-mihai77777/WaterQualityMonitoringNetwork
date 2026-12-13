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
| `wq-certs` | alpine:3.20 | – | Rulează o dată la pornire: generează CA-ul și certificatul serverului în `certs/`, dacă lipsesc |
| `wq-mosquitto` | eclipse-mosquitto:2 | 8883 (doar TLS) | Broker MQTT cu autentificare și ACL |
| `wq-telegraf` | telegraf:1.32 | – | MQTT → InfluxDB |
| `wq-influxdb` | influxdb:2.7 | 8086 | Baza de date pentru serii de timp |
| `wq-grafana` | grafana/grafana:11.3.0 | 3000 | Dashboard și alerte |
| `wq-edge-ai` | build din `edge-ai/` | – | Detecția anomaliilor la edge (EWMA + autoencoder int8 prin LiteRT cu poartă z + senzor blocat); modelul e montat din `model/` |

Pe gateway-ul final (Raspberry Pi) rulează aceleași containere, mai puțin nodurile virtuale, care sunt înlocuite de ESP32.

## Contractul MQTT

| Topic | Payload | QoS | Retained |
|---|---|---|---|
| `water/{node}/ph` | `{"value": 7.21, "ts": <epoch ms>, "seq": <int>}` | 1 | nu |
| `water/{node}/turbidity` | idem, în NTU | 1 | nu |
| `water/{node}/temperature` | idem, în °C | 1 | nu |
| `water/{node}/anomaly` | publicat de edge-ai **doar la anomalie**: `{"seq","ts","edge_ts","latency_ms","anomaly":1,"methods":"ewma,ae,flat","metrics":"ph","ae_score"}` | 1 | nu |
| `water/{node}/score` | publicat de edge-ai la **fiecare citire**: deciziile `ewma`/`ae`/`ae_raw`/`flat`/`anomaly`, `ae_score`, `z_max`, `z_ph`, `z_temperature`, `z_turbidity`, `methods`, `metrics`, `baseline_us`, `ae_us`, `latency_ms`, `transport_ms` | 0 | nu |
| `edge/status` | `online` / `offline` (last will al edge-ai) | 1 | da |
| `sim/{node}/inject` | **doar în simulare**: comandă de demo, de exemplu `acid` sau `acid:10` (eveniment:durată) sau `stop`. Firmware-ul ESP32 nu are acest topic. | 1 | nu |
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
| `score` | `node` | `ewma`, `ae`, `anomaly`, `ae_score`, `z_*`, `methods`, `metrics`, `baseline_us`, `ae_us`, `latency_ms`, `transport_ms`, `seq` | `ts` al citirii | `water/+/score` |
| `anomaly` | `node` | `anomaly`, `methods`, `metrics`, `ae_score`, `latency_ms`, `seq`, `edge_ts` | `ts` al citirii | `water/+/anomaly` |
| `edge_status` | – | `value` (`online` / `offline`) | sosirea la Telegraf | `edge/status` |

## Structura repo-ului

```
STATUS.md            unde am rămas
PROJECT.md           scop, cerințe, cuprins
CONTRIBUTING.md      reguli de lucru în echipă
docs/                documentație (arhitectură, decizii, jurnal, teste, experimente, raport)
docker-compose.yml   stack-ul de edge
simulator/           noduri virtuale (node_model, simulator), generator de date pentru antrenare
edge-ai/             serviciul de edge: baseline, autoencoder, detector, service (MQTT), replay (offline)
model/               autoencoderul antrenat și rezultatele lui
mosquitto/ telegraf/ grafana/   configurații
data/                ground truth și date generate (nu intră în git)
```

## Istoric: starea inițială și contribuții

Docker Compose cu Mosquitto 2 (1883, acces anonim), InfluxDB 2.7, Telegraf 1.32 și Grafana 11.3 cu dashboard provizionat. `simulator.py` simulează 2 noduri, publică un JSON comun pe `water/{node}/telemetry` și face singur detecția (praguri + EWMA). Ground truth-ul (`label`) era trimis pe MQTT.

**Contribuția colegului din 2026-12-13** (commit `7a607b8`): un autoencoder TinyML antrenat și cuantizat int8, în `model/`, cu notebook, `model_data.h` pentru ESP32, metrici și grafice. Mai aduce `simulator/edge_model.py` (inferență cu LiteRT, tflite_runtime sau TensorFlow, plus o variantă numpy) și `simulator/generate_dataset.py` (generator offline de train/test). Simulatorul rulează acum EWMA și autoencoderul și publică `anomaly_ewma`, `anomaly_ml`, `ml_score` și `anomaly` (OR între cele două).

## Serviciul edge-ai

```
water/+/ph ─┐
water/+/temperature ─┼─> aliniere pe (node, seq) ─> EdgeDetector ─┬─> water/{node}/score   (fiecare citire)
water/+/turbidity ─┘     timeout 15 s pentru grupuri incomplete     └─> water/{node}/anomaly (doar alarme)
```

- `detector.py` (`EdgeDetector`) combină trei detectoare prin OR: praguri + EWMA, autoencoderul (acceptat doar dacă max |z| ≥ `EDGE_AE_GATE`, implicit 2.0) și senzor blocat (`EDGE_FLAT_N` = 4 valori identice). `ae_raw` păstrează decizia autoencoderului fără poartă, pentru comparație.
- `detector.py` nu știe de MQTT. Același cod rulează live (`service.py`) și offline (`replay.py`), deci experimentele măsoară exact ce rulează pe gateway.
- Clientul MQTT are `client_id=edge-ai` și `clean_session=false`, cu QoS 1 pe citiri. Dacă edge-ai repornește, brokerul îi păstrează mesajele.
- Dacă `seq` unui nod scade cu mai mult de 10 (nodul a repornit), starea acelui nod se resetează: EWMA și fereastra autoencoderului.
- `water/{node}/anomaly` conține doar alarmele. Ar fi singurul flux trimis spre cloud, de unde și economia de trafic față de varianta cu tot fluxul brut în cloud.

## Dashboard-ul Grafana

Dashboard-ul e provizionat din `grafana/dashboards/water-quality.json`, iar alertele din `grafana/provisioning/alerting/rules.yml`. Captura e în `docs/figures/fig_dashboard.png`.

| Secțiune | Panouri | Sursă |
|---|---|---|
| Stare sistem | Stații ONLINE/OFFLINE; gateway edge-ai; calitatea apei acum (OK/ALARMĂ în ultimele 30 s); citiri anomale în interval | `status`, `edge_status`, `score`, `anomaly` |
| Valori curente | Gauge pentru pH, temperatură și turbiditate, cu zone verde, portocaliu și roșu | `reading` |
| Evoluție | Grafice pentru pH, temperatură și turbiditate, cu **benzi roșii** acolo unde edge-ai a semnalat mărimea respectivă; scorul AI pe scară logaritmică, cu pragul 1 | `reading`, `score` |
| Detecții la edge | Timeline pe stație și metodă (EWMA, AI, senzor blocat); tabel cu ultimele alarme; alertele active | `score`, `anomaly`, Grafana alerting |
| Diagnoză edge | Latența senzor → decizie; timpul de inferență (AI int8 vs EWMA); z-score-urile EWMA | `score` |

- Variabila **Stație** (`node`) filtrează tot dashboard-ul. Valorile vin automat din InfluxDB.
- **Alerte:**
  - „Anomalie calitatea apei” (evaluată la 10 s, pe ultimele 30 s);
  - „Stație offline” (după 10 s);
  - „Gateway edge-ai offline” (după 10 s).
- Nu e configurat încă un canal de notificare (email, Discord, Telegram). Alertele se văd în Grafana, la Alerting și în panoul „Alerte active”.

## Securitate

| Mecanism | Implementare |
|---|---|
| Criptare | Doar listenerul **8883 cu TLS** (minimum TLS 1.2; în practică se negociază TLS 1.3, `TLS_AES_256_GCM_SHA384`). Portul 1883 nu mai există. |
| Certificate | CA locală proprie (RSA 2048, 825 de zile) și certificatul serverului cu SAN `mosquitto`, `localhost`, `127.0.0.1`, plus `CERT_EXTRA_SAN` opțional. Generate de `scripts/gen-certs.sh` în containerul `wq-certs`. `certs/` nu intră în git. |
| Autentificare | `allow_anonymous false`. Fișierul de parole se generează la fiecare pornire a brokerului, din `.env` (`mosquitto/entrypoint.sh`). Un utilizator pentru fiecare client. |
| Autorizare | ACL în `mosquitto/config/acl` (tabelul de mai jos) |
| Secrete | Toate parolele și tokenurile stau doar în `.env`. Cheile private stau doar în `certs/`. |

| Utilizator | Poate scrie | Poate citi |
|---|---|---|
| `node1`, `node2` (`%u` = numele nodului) | `water/%u/ph`, `turbidity`, `temperature`, `status` | `sim/%u/inject` |
| `edge-ai` | `water/+/score`, `water/+/anomaly`, `edge/status` | `water/+/ph`, `turbidity`, `temperature`, `edge/status` |
| `telegraf` | – | `water/#`, `edge/status` |
| `admin` (comanda `demo`) | tot | tot |

Un nod nou (de exemplu `node3`) are nevoie doar de o parolă nouă în `.env` și de o linie în `mosquitto/entrypoint.sh`. ACL-ul se aplică automat prin `%u`.

Verificarea e automată, cu `scripts/security_check.py` (19 verificări, vezi `TESTING.md`).
