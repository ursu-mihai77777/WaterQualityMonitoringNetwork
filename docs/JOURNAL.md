# Jurnal

Ce s-a făcut și ce s-a verificat, în ordine cronologică. La fiecare intrare: data, pasul, ce s-a schimbat și cum s-a verificat.

- **2026-12-07, pasul 1:** am mutat secretele (token InfluxDB, parole InfluxDB și Grafana) din compose, Telegraf și datasource-ul Grafana în `.env`, prin substituție `${VAR}`. Am adăugat `.gitignore` și `.env.example`, am scos `simulated_readings.csv` din git, am curățat comentariile din cod și am scris README-ul și acest document.
- **2026-12-13, merge și curățenie:** am integrat commit-ul colegului. La conflictul din `docker-compose.yml` am păstrat varianta cu `.env`. Am șters duplicatele copiate din greșeală (`simulator/model`, `simulator/simulator`, `simulator/grafana`, `simulator/telegraf`, `simulator/mosquitto`, `simulator/docker-compose.yml`, care conținea și secrete în clar). Am scos din git `__pycache__` și `live_readings.csv`. Am mutat conținutul din `simulator/README.md` în README-ul principal și aici. Am verificat că modelul se încarcă (varianta numpy) și că generatorul de date rulează.
- **2026-12-13, verificare end-to-end:** Docker Desktop instalat. `docker compose up -d` pornește toate cele 4 containere cu secretele din `.env`. Simulatorul publică, Telegraf scrie în InfluxDB (am verificat cu o interogare Flux că sosesc puncte pentru node1 și node2), datasource-ul Grafana răspunde OK și dashboard-ul e provizionat.
- **2026-12-13, pasul 2:** am rescris simulatorul ca nod virtual ESP32.
  - `node_model.py` conține semnalul și evenimentele, fără detecție.
  - `simulator.py` are câte un client MQTT pentru fiecare nod, publică pe 3 topicuri cu QoS 1 și gestionează statusul cu last will. Ground truth-ul se scrie în `data/ground_truth/{node}-{start}.csv`. Are și un mod `--offline`.
  - Detecția (praguri + EWMA) a fost mutată temporar în `simulator/baseline.py`, folosită doar de `generate_dataset.py`. La pasul 3 se mută în `edge-ai`.
  - În compose au intrat serviciile `node1` și `node2`. Telegraf citește noile topicuri, iar graficele de pH, T și NTU folosesc noua schemă. Panourile de anomalii rămân goale până la pasul 3.
  - Verificări:
    - Mesajele MQTT au formatul corect.
    - Datele ajung în InfluxDB, atât `reading`, cât și `status`.
    - La `docker kill`, brokerul trimite `offline` prin last will. La `docker stop`, nodul publică explicit `offline`. După repornire, statusul revine la `online`.
    - `generate_dataset.py` produce același CSV, octet cu octet, ca versiunea colegului.
    - Modul offline e determinist și generează 60.000 de citiri în mai puțin de o secundă.
- **2026-12-13, documentație:** am împărțit PROJECT.md în fișiere cu un singur rol: `STATUS.md`, `CONTRIBUTING.md` și, în `docs/`, `ARCHITECTURE`, `DECISIONS`, `METHODOLOGY`, `EXPERIMENTS`, `JOURNAL`, `TESTING`, `DEMO`, `TASKS`, `REPORT_OUTLINE`, `HARDWARE` și `figures/`. PROJECT.md rămâne cuprinsul.
- **2026-12-13, pasul 3:** serviciul `edge-ai` (container `wq-edge-ai`).
  - Aliniază citirile pe `seq` și rulează praguri + EWMA și autoencoderul int8 (LiteRT).
  - Publică `water/{node}/score` la fiecare citire, `water/{node}/anomaly` la alarmă și `edge/status` cu last will.
  - Telegraf scrie măsurătorile `score`, `anomaly` și `edge_status`, iar panourile de anomalii din Grafana au fost refăcute pe noua schemă.
  - `replay.py` rulează detectorul pe CSV-uri offline.
  - Verificări:
    - `generate_dataset.py` dă în continuare date identice octet cu octet.
    - Int8 și float iau aceeași decizie în 99.89% din cazuri.
    - Inferența durează 51 µs (mediană).
    - Live: mesajele de scor ajung în InfluxDB, iar un eveniment real de pH pe `node2` a produs alarme de la ambele metode.
    - De la senzor la decizie trec 1–2 ms.
  - Constatare: autoencoderul dă alarme false ~20 de citiri după fiecare eveniment, iar `stuck` nu e detectat. Detalii în `METHODOLOGY.md` și `EXPERIMENTS.md`.
  - Testul de reboot (resetarea stării) nu a putut fi rulat live, pentru că stack-ul a fost oprit în timpul testului. Logica e implementată și se verifică data viitoare, conform `TESTING.md`.
