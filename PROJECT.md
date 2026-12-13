# PROJECT.md — Water Quality Monitoring Network

Document de lucru al echipei. Se citește la începutul fiecărei sesiuni și se actualizează la finalul fiecărui pas. Raportul final (IEEE, 4–6 pagini) se scrie din acest fișier.

## 1. Context și scop

- **Materie:** IoT & Edge Computing, master AIAC, 2026–2027. **Tema:** 2.9 „Water Quality Monitoring Network”.
- **Scop:** un sistem complet senzor → edge → dashboard, pentru monitorizarea calității apei (pH, turbiditate, temperatură). Detecția de anomalii rulează la edge, pe gateway, nu în cloud.
- **Motivație:** evenimentele de poluare (deversări acide sau bazice, sedimente, apă caldă evacuată, poluare lentă) trebuie detectate repede și local. Așa sistemul merge și cu conectivitate slabă sau intermitentă, iar spre cloud pleacă doar evenimentele, nu tot fluxul brut.

## 2. Cerințe

| Cod | Cerință |
|---|---|
| R1 | Noduri senzor ESP32 cu pH, turbiditate (NTU) și temperatură (DS18B20); până la hardware sunt simulate fidel |
| R2 | Gateway de edge (Raspberry Pi) cu Mosquitto, serviciul de edge AI, InfluxDB și Grafana; deocamdată totul în Docker pe laptop |
| R3 | MQTT: `water/{node}/ph`, `/turbidity`, `/temperature`, `/anomaly` (QoS 1), `/status` (retained, LWT „offline”) |
| R4 | Detecție de anomalii la edge prin două metode comparate: baseline (praguri + EWMA/z-score) și model mic (autoencoder TFLite) |
| R5 | Dashboard Grafana: variabila `node`, status online/offline, anomalii pe timeline, alerte |
| R6 | Securitate: TLS pe 8883, user și parolă pentru fiecare nod, fără acces anonim, secretele în `.env` |
| R7 | Experimente: precision, recall și F1 pe metodă și pe tip de eveniment, latența de detecție, edge vs cloud |
| R8 | Reproductibilitate: README cu pași clari, seed fix, date generate local |

## 3. Arhitectură

### 3.1 Țintă

```
[ESP32 / nod virtual] --MQTT/TLS 8883--> [Mosquitto] --> [edge-ai] --> water/{node}/anomaly
                                              |                               |
                                              +-----------> [Telegraf] <------+
                                                                 |
                                                            [InfluxDB] --> [Grafana]
```

Principiul de bază: nodul virtual se comportă exact ca un ESP32, cu aceleași topicuri, același JSON și aceeași frecvență. Când vine hardware-ul, se înlocuiește doar sursa datelor.

### 3.2 Contract MQTT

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

### 3.3 Starea inițială (preluată de la coleg)

Docker Compose cu Mosquitto 2 (1883, acces anonim), InfluxDB 2.7, Telegraf 1.32 și Grafana 11.3 cu dashboard provizionat. `simulator.py` simulează 2 noduri, publică un JSON comun pe `water/{node}/telemetry` și face singur detecția (praguri + EWMA). Ground truth-ul (`label`) era trimis pe MQTT.

**Contribuția colegului din 2026-12-13** (commit `7a607b8`): un autoencoder TinyML antrenat și cuantizat int8, în `model/`, cu notebook, `model_data.h` pentru ESP32, metrici și grafice. Mai aduce `simulator/edge_model.py` (inferență cu LiteRT, tflite_runtime sau TensorFlow, plus o variantă numpy) și `simulator/generate_dataset.py` (generator offline de train/test). Simulatorul rulează acum EWMA și autoencoderul și publică `anomaly_ewma`, `anomaly_ml`, `ml_score` și `anomaly` (OR între cele două).

## 4. Decizii

| # | Data | Decizie | Motiv |
|---|---|---|---|
| D1 | 2026-12-07 | Payload `{"value","ts","seq"}`, cu `ts` în epoch ms | Același format va fi trimis de firmware-ul ESP32; `seq` permite alinierea mărimilor și evaluarea |
| D2 | 2026-12-07 | O citire la 5 s pe nod | Realist pentru ESP32 alimentat de la rețea; pentru experimente există un mod de timp accelerat sau offline |
| D3 | 2026-12-07 | Secretele în `.env` (ignorat de git); în repo e doar `.env.example` | Cerința de securitate R6; fără secrete în cod |
| D4 | 2026-12-07 | Datele generate (CSV) nu intră în git | Se regenerează determinist, cu seed fix |
| D5 | 2026-12-07 | Detecția se mută din simulator într-un serviciu separat `edge-ai` | Nodul trimite doar date brute, ca un ESP32 real; detecția aparține gateway-ului |
| D6 | 2026-12-07 | Ground truth-ul se salvează local, în `data/ground_truth/`, nu se trimite pe MQTT | Un senzor real nu își cunoaște eticheta |
| D7 | 2026-12-07 | Lucrul se face direct pe `main`, fără push fără acord | Decizie de echipă |
| D8 | 2026-12-07 | Autoencoderul se antrenează cu TensorFlow, iar inferența la edge folosește doar runtime-ul LiteRT | Runtime ușor, disponibil pe arm64 (Raspberry Pi) |
| D9 | 2026-12-13 | Păstrăm modelul colegului (`model/`) și îl reutilizăm în serviciul edge-ai la pasul 3 | E deja antrenat, cuantizat și evaluat; nu refacem munca |
| D10 | 2026-12-13 | Artefactele mici ale modelului (`model/*.tflite`, `*.npz`) intră în git; datele generate nu | Modelul trebuie să fie disponibil imediat după clonare, iar datele se regenerează determinist |
| D11 | 2026-12-13 | Fiecare citire avansează timpul simulat cu 60 s (`--sim-step`), indiferent de intervalul real de 5 s | Autoencoderul a fost antrenat pe pași de 60 s; dinamica semnalului trebuie să rămână aceeași ca la antrenare |
| D12 | 2026-12-13 | Câte un container pentru fiecare nod virtual (`wq-node1`, `wq-node2`), din aceeași imagine | Fiecare nod are identitate, conexiune și last will proprii, ca un ESP32 real; un nod poate fi oprit independent (test LWT) |
| D13 | 2026-12-13 | Generator cu RNG separat pentru fiecare nod (`random.Random(f"{seed}-{node}")`) | Date reproductibile pentru fiecare nod, indiferent câte noduri rulează sau în ce ordine |
| D14 | 2026-12-13 | Două evenimente noi, `stuck` (senzor blocat) și `spike` (valoare aberantă, 1–3 citiri); `generate_dataset.py` păstrează doar cele 5 inițiale | Defecte realiste de senzor pentru evaluare; datele de antrenare ale modelului rămân identice octet cu octet |
| D15 | 2026-12-13 | În InfluxDB: măsurătoarea `reading` (tag-uri `node` și `metric`, câmpuri `value` și `seq`, timpul din `ts`) și `status` (tag `node`) | O singură schemă pentru toate mărimile; timpul e cel de la senzor, nu cel de la sosire |

## 5. Stare curentă

| Pas | Descriere | Stare |
|---|---|---|
| 1 | Restructurare: README, PROJECT.md, `.env`, CSV scos din git | gata (2026-12-07) |
| 2 | Nod virtual: date brute pe topicuri separate, status + LWT, ground truth separat | gata (2026-12-13) |
| 3 | Serviciul edge-ai: baseline + autoencoder TFLite | urmează; modelul e antrenat (coleg), lipsește serviciul separat |
| 4 | Telegraf pe topicurile noi; Grafana cu `node`, status, anomalii, alerte | parțial: Telegraf și graficele de mărimi sunt adaptate |
| 5 | TLS 8883 + autentificare + ACL | planificat |
| 6 | Experimente: P/R/F1, latență, edge vs cloud | planificat |
| 7 | Schelet de firmware ESP32 (PlatformIO, Arduino) | planificat |

**Note:**
- Mediul de dezvoltare: Windows 10 cu Docker Desktop (per-user, backend WSL 2) și Python 3.13.
- Codul nu are comentarii. Dacă sunt absolut necesare, se scriu cu litere mici și fără diacritice.

### Jurnal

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

## 6. Metodologie Edge/AI

Se completează la pasul 3.

- **Evenimente simulate:** `acid` (pH −1.8), `base` (pH +1.4), `mud` (+60 NTU), `hot` (+8 °C), `slow_ph_drift` (pH scade cu 0.04 la fiecare citire). Fiecare durează 15–40 de citiri. Defectele de senzor adăugate la pasul 2:
  - `stuck`: o mărime aleasă aleator rămâne fixă 15–40 de citiri.
  - `spike`: valoare aberantă timp de 1–3 citiri: pH ±1.5–3, T ±5–10 °C sau NTU +30–80.
- **Baseline:** praguri absolute (pH 6.5–8.5, T 2–30 °C, NTU 0–50) plus EWMA pe fiecare mărime (α = 0.05, k = 4σ, warm-up de 20 de citiri). Baseline-ul nu se actualizează cu valorile marcate ca anomalii.
- **Autoencoder (coleg):** intrarea e o fereastră glisantă de 20 de citiri × 3 mărimi (pH, T, NTU). Fiecare fereastră e centrată pe media ei și împărțită la deviația standard de la antrenare, ca modelul să învețe forma semnalului (salturi, pante, zgomot), nu nivelul absolut, care diferă de la un râu la altul. Rețeaua e dense, cu 4484 de parametri și 10.5 KB în int8. E antrenată doar pe date normale. Scorul este eroarea de reconstrucție (MSE) împărțită la prag, iar peste 1 înseamnă anomalie. Pragul e 1.242 pentru int8 și 1.224 pentru float.
- **Limitare cunoscută:** după ce se termină o anomalie, autoencoderul mai semnalează încă ~20 de citiri, cât timp saltul înapoi e în fereastră.

## 7. Date

- **Semnal:** ciclu zi/noapte cu perioada de 24 h simulate (pH ±0.10, T ±1.5 °C), drift lent al sondei de pH (pas aleator cu σ = 0.0005) și zgomot gaussian (pH 0.02, T 0.05 °C, NTU 0.3).
- **Antrenarea modelului** (`generate_dataset.py`, apelat din notebook): train cu 40 de noduri × 3000 de pași (seed 1) și test cu 20 de noduri nevăzute × 3000 de pași (seed 2). Pasul e de 60 s, probabilitatea de eveniment e 0.01 la fiecare pas și se folosesc doar cele 5 evenimente inițiale. Fiecare nod are un nivel de bază diferit: pH 6.9–7.8, T 10–24 °C, NTU 1–10.
- **Flux live:** câte un container pentru fiecare nod, cu o citire la 5 s și 60 s simulate pe citire. Ground truth-ul ajunge în `data/ground_truth/{node}-{start}.csv` (`seq, ts, event, label`), iar nivelurile de bază ale nodurilor live sunt pH 7.0–7.6, T 16–21 °C, NTU 2–8.
- **Offline pentru experimente:** `simulator.py --offline` scrie `node, seq, ts, ph, temperature, turbidity, event, label`, cu toate cele 7 evenimente. E determinist în funcție de seed și nod. De exemplu, 3 noduri × 20.000 de citiri cu seed 7 conțin aproximativ 20% citiri etichetate ca anomalii.

## 8. Experimente și rezultate

### 8.1 Rezultate preliminare (coleg, `model/results.json`, setul de test offline)

| Metodă | Precision | Recall | F1 | Rata alarmelor false |
|---|---|---|---|---|
| Praguri + EWMA | 1.000 | 0.875 | 0.933 | 0.0% |
| Autoencoder (float) | 0.987 | 0.787 | 0.876 | 0.3% |
| Combinat (OR) | 0.990 | 0.981 | 0.985 | 0.3% |

F1 pentru autoencoderul int8 este 0.875, practic fără pierdere față de varianta float.

Recall pe tip de eveniment:

| Eveniment | EWMA | Autoencoder | Combinat |
|---|---|---|---|
| acid | 1.000 | 0.682 | 1.000 |
| base | 1.000 | 0.699 | 1.000 |
| hot | 1.000 | 0.666 | 1.000 |
| mud | 1.000 | 1.000 | 1.000 |
| slow_ph_drift | 0.385 | 0.905 | 0.905 |

Pe scurt: EWMA prinde salturile bruște, iar autoencoderul prinde drift-ul lent. Cele două se completează.

### 8.2 Experimentele finale

Se completează la pasul 6, cu P/R/F1 pe evenimente, latența de detecție și comparația edge vs cloud.
