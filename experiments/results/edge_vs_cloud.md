# E4 — edge vs cloud (generat de experiments/edge_vs_cloud.py)

Latența de reacție locală (ex. alarmă/închidere vană la stație). Edge: 2.0 ms = latența mediană măsurată live (E3). Cloud: uplink + aceeași procesare + downlink, cu jitter gaussian, pierderi cu retransmisie (RTO = max(200 ms, 2·RTT), dublat la fiecare pierdere) și întreruperi WAN (fracție din timp, durată reziduală exponențială). 200000 eșantioane Monte Carlo per profil.

## Profile WAN (ipoteze)

| profil | rtt_ms | jitter_ms | loss | outage_frac | outage_min |
|---|---|---|---|---|---|
| Fibră / ADSL | 20 | 5 | 0.001 | 0.000 | 0 |
| 4G bun | 50 | 15 | 0.005 | 0.001 | 5 |
| 4G rural | 150 | 60 | 0.020 | 0.010 | 10 |
| Satelit GEO | 650 | 50 | 0.010 | 0.005 | 5 |
| NB-IoT | 1600 | 800 | 0.010 | 0.010 | 10 |

## Latență

| arhitectură | median_ms | p95_ms | p99_ms | peste_1s_% | peste_60s_% |
|---|---|---|---|---|---|
| Edge (local) | 2.0 | 2.0 | 2.0 | 0.0 | 0.0 |
| Cloud – Fibră / ADSL | 22.0 | 27.9 | 30.5 | 0.0 | 0.0 |
| Cloud – 4G bun | 52.1 | 70.6 | 237.9 | 0.1 | 0.1 |
| Cloud – 4G rural | 154.9 | 279.8 | 1023.3 | 1.0 | 0.9 |
| Cloud – Satelit GEO | 653.5 | 721.2 | 1978.1 | 2.5 | 0.4 |
| Cloud – NB-IoT | 1630.8 | 2752.2 | 8158.8 | 88.2 | 0.9 |

## Trafic WAN per nod

Pe fir: TCP/IPv4 cu timestamps 52 B/segment, record TLS 1.3 22 B, MQTT QoS1 cu PUBACK + ACK TCP; keepalive 60 s. Dimensiuni măsurate din payload-urile reale: citire 47 B, alarmă 119 B, rezumat 124 B; pe fir: 3 metrici 829 B / citire, alarmă 349 B.

| scenariu | variantă | mesaje_zi | kb_zi | mb_luna | reducere_vs_cloud |
|---|---|---|---|---|---|
| simulare (alarme 18% din citiri) | Cloud: toate citirile brute | 51840 | 13989.375 | 409.845 | 0.000 |
| simulare (alarme 18% din citiri) | Edge: alarme + rezumat la 1 min | 4633 | 1586.357 | 46.475 | 0.887 |
| simulare (alarme 18% din citiri) | Edge: doar alarme | 3193 | 1375.420 | 40.296 | 0.902 |
| realist (alarme 1% din citiri) | Cloud: toate citirile brute | 51840 | 13989.375 | 409.845 | 0.000 |
| realist (alarme 1% din citiri) | Edge: alarme + rezumat la 1 min | 1612 | 556.706 | 16.310 | 0.960 |
| realist (alarme 1% din citiri) | Edge: doar alarme | 172 | 345.769 | 10.130 | 0.975 |
