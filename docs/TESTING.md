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

Se completează la pasul 3.
