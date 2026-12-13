# Cum testăm

Comenzile se rulează în PowerShell, din folderul repo-ului, cu Docker Desktop pornit. Fiecare pas are verificări cu rezultatul așteptat.

## Pornire și oprire

```powershell
docker compose up -d --build
docker compose ps
docker compose down
docker compose down -v
```

- `up -d --build` pornește tot. `ps` trebuie să arate toate containerele „Up”.
- `down` oprește tot, dar datele rămân. `down -v` oprește și șterge datele din InfluxDB și Grafana.

Dacă `docker` nu e recunoscut, închide și redeschide VS Code sau terminalul.

## Pasul 1 — Restructurare

| Verificare | Comandă | Rezultat așteptat |
|---|---|---|
| Secretele nu sunt în git | `git grep -n -e admin12345 -e wq-dev-token -- ":!docs"` | niciun rezultat |
| Grafana vede InfluxDB | Grafana → Connections → Data sources → InfluxDB → Test | „datasource is working” |

## Pasul 2 — Nod virtual

| Verificare | Comandă | Rezultat așteptat |
|---|---|---|
| Nodurile rulează | `docker compose ps` | `wq-node1` și `wq-node2` sunt „Up” |
| Mesajele sunt corecte | `docker exec -it wq-mosquitto mosquitto_sub -t "water/#" -v` | Câte 3 mesaje pentru fiecare citire, cu același `seq`; de exemplu `water/node1/ph {"value":7.02,"ts":...,"seq":12}` |
| Nu pleacă etichete pe MQTT | același `mosquitto_sub` | Payload-ul are doar `value`, `ts` și `seq` |
| Status online | `docker exec wq-mosquitto mosquitto_sub -t "water/+/status" -v -W 2` | `water/node1/status online`, `water/node2/status online` |
| Last will la cădere | `docker kill wq-node1`, apoi comanda de status | `water/node1/status offline` |
| Oprire normală | `docker stop wq-node2`, apoi comanda de status | `water/node2/status offline` |
| Revenire | `docker start wq-node1 wq-node2`, apoi comanda de status | ambele `online` |
| Ground truth | `dir data\ground_truth` | Câte un `nodeX-<data>.csv` cu `seq,ts,event,label` |
| Jurnalul nodului | `docker compose logs -f node1` | `node1 #N: pH=... T=... NTU=...`, iar evenimentele apar între paranteze, de exemplu `[acid]` |
| Date în Grafana | http://localhost:3000 | Graficele de pH, temperatură și turbiditate se actualizează la 5 s |
| Generatorul pentru antrenare | `cd simulator`, apoi `python generate_dataset.py --nodes 2 --steps 500` | Scrie `data/train.csv` și `data/test.csv` |
| Modul offline e determinist | `python simulator.py --offline --node-ids node1 --steps 500 --seed 7` de două ori, cu `--out a.csv` și `--out b.csv` | `fc a.csv b.csv` nu găsește diferențe |

Pentru mai multe evenimente într-un demo pui `SIM_ANOMALY_PROB=0.05` în `.env`, apoi rulezi `docker compose up -d`.

## Pasul 3 — edge-ai

| Verificare | Comandă | Rezultat așteptat |
|---|---|---|
| Serviciul rulează cu int8 | `docker compose logs edge-ai` | `edge-ai conectat la mosquitto:1883, autoencoder: ai_edge_litert.interpreter` |
| Statusul gateway-ului | `docker exec wq-mosquitto mosquitto_sub -t "edge/status" -v -W 2` | `edge/status online` |
| Scor la fiecare citire | `docker exec -it wq-mosquitto mosquitto_sub -t "water/+/score" -v` | Câte un mesaj pentru fiecare citire, cu `ewma`, `ae`, `ae_score`, `z_*` și `latency_ms`. `ae_score` apare după primele 20 de citiri (~100 s). |
| Alarme | `docker exec -it wq-mosquitto mosquitto_sub -t "water/+/anomaly" -v` | Mesaje doar în timpul evenimentelor. În `docker compose logs -f node1` evenimentul apare între paranteze, de exemplu `[acid]`. |
| Mai multe evenimente | pui `SIM_ANOMALY_PROB=0.2` în `.env`, apoi `docker compose up -d node1 node2` | În ~2–3 minute apar alarme; la final revii la 0.01 |
| Panourile de anomalii | Grafana | „Anomalii pe edge” și „Scor anomalie TinyML” au date |
| Reboot nod | după ~1 minut, `docker restart wq-node1`, apoi `docker compose logs edge-ai` | `node1: seq a revenit de la N la 0, stare resetata` |
| Detector offline (din `edge-ai`, local) | `python ..\simulator\simulator.py --offline --node-ids node1,node2,node3,node4,node5 --steps 3000 --seed 2 --events legacy --out ..\data\offline\legacy.csv`, apoi `python replay.py ..\data\offline\legacy.csv` | Praguri + EWMA: P 1.000, R 0.929, F1 0.963 |
| Int8 la fel ca float | `docker cp` CSV-ul în container, apoi `docker exec wq-edge-ai python replay.py /tmp/legacy.csv` | Aceleași metrici, cu diferențe de cel mult ±0.002 |

Local, `replay.py` cere `pip install numpy`. Fără `ai-edge-litert` (care nu are pachet pentru Windows), folosește automat greutățile float.

## Pasul 4 — Dashboard, alerte și mod demo

| Verificare | Comandă | Rezultat așteptat |
|---|---|---|
| Dashboard-ul se încarcă | http://localhost:3000 | 5 secțiuni, toate panourile au date după ~2 minute |
| Filtrare pe stație | Lista „Stație” de sus → doar node1 | Toate panourile arată doar node1 |
| Eveniment la cerere | `.\demo acid node1` | În ≤ 5 s: pH-ul scade, apare bandă roșie pe pH, „Calitatea apei acum” devine ALARMĂ, rândul în „Ultimele alarme” arată `ph` |
| Alerta de anomalie | după pasul de mai sus, Grafana → Alerting → Alert rules | „Anomalie calitatea apei” e Firing pentru node1 |
| Stație căzută | `.\demo offline node2` | „Stații” arată node2 OFFLINE, iar alerta „Stație offline” pornește în ~10–20 s |
| Revenire | `.\demo online node2` | node2 redevine ONLINE |
| Gateway căzut | `docker stop wq-edge-ai`, apoi `docker start wq-edge-ai` | „Gateway edge-ai” devine OFFLINE și apoi ONLINE |
| Comandă greșită | `.\demo xyz` | Afișează lista de comenzi |
