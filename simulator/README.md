# Water Quality Monitoring Network – Pasul 0 (backend + date simulate)

Scopul pasului 0: ai tot lanțul **MQTT → InfluxDB → Grafana** funcțional pe laptop, cu date simulate,
înainte să ajungă hardware-ul. Când vin plăcile, ESP32-ul publică pe același topic și totul merge la fel.

```
simulator.py (acum)  ──┐
                       ├─ MQTT water/<nod>/telemetry ─> Mosquitto ─> Telegraf ─> InfluxDB ─> Grafana
gateway ESP32 (mai târziu) ┘
```

## 1. Ce instalezi (o singură dată)

1. **Docker Desktop**: https://www.docker.com/products/docker-desktop/ (pe Windows acceptă instalarea WSL2 când ți se cere; repornește PC-ul).
2. **Python 3.10+**: https://www.python.org/downloads/ (bifează „Add Python to PATH”).
3. **MQTT Explorer** (opțional, dar foarte util): https://mqtt-explorer.com/

## 2. Pornești backend-ul

Deschide un terminal în acest folder (`water-quality-step0`) și rulezi:

```bash
docker compose up -d
docker compose ps        # toate cele 4 containere trebuie să fie "running"
```

| Serviciu  | Adresă                 | Login               |
|-----------|------------------------|---------------------|
| Grafana   | http://localhost:3000  | admin / admin       |
| InfluxDB  | http://localhost:8086  | admin / admin12345  |
| Mosquitto | localhost:1883         | fără parolă         |

## 3. Pornești simulatorul

Într-un al doilea terminal:

```bash
cd simulator
pip install -r requirements.txt
python simulator.py
```

Vezi în terminal citirile celor 2 noduri, iar anomaliile apar marcate cu `<-- ANOMALIE`.

Opțiuni utile:

```bash
python simulator.py --nodes 3            # 3 noduri
python simulator.py --anomaly-prob 0.03  # mai multe anomalii (bun pentru demo)
python simulator.py --interval 1         # o citire pe secundă
```

## 4. Verifici

1. **MQTT Explorer**: conectare la `localhost:1883`. Trebuie să vezi `water/node1/telemetry` și `water/node2/telemetry`.
2. **Grafana**: http://localhost:3000. Dashboard-ul *Water Quality Monitoring Network* se deschide direct (refresh la 5 s):
   - pH, temperatură, turbiditate pe fiecare nod, cu zonele de prag colorate;
   - o bandă OK / ANOMALIE pentru fiecare nod;
   - numărul de citiri anomale și ultimele valori.

## 5. Ce face simulatorul (și de ce contează pentru proiect)

- Generează date realiste: ciclu zi/noapte, zgomot, drift lent al sondei de pH.
- Injectează anomalii: `acid` (oțet), `base` (bicarbonat), `mud` (pământ), `hot` (apă caldă) și `slow_ph_drift` (poluare lentă).
- Rulează **detectorul edge de bază**: praguri fixe plus EWMA cu adaptare la drift. Aceeași logică o porți pe ESP32 la pasul 5.
- Salvează totul în `simulator/data/simulated_readings.csv`, cu coloana `label` (adevărul). Fișierul îți servește la:
  - evaluarea baseline-ului (precision / recall / F1);
  - primul prototip al modelului TinyML în Colab.

Test rapid, offline: baseline-ul prinde anomaliile bruște (precizie ~1.0), dar ratează o parte din **drift-ul lent** (recall ~0.87).
Pe aceste cazuri trebuie să arate modelul TinyML că e mai bun; e un argument bun pentru raport.

## Modelul TinyML (autoencoder) – folderul `model/`

Folderul conține deja un model antrenat; simulatorul îl încarcă automat.

| Fișier | Ce e |
|---|---|
| `train_autoencoder.ipynb` | Notebook-ul de antrenare (Colab sau local), deja rulat, cu toate graficele |
| `wq_autoencoder_int8.tflite` | Modelul cuantizat int8 (~10 KB), exact fișierul pentru ESP32 |
| `model_data.h` | Același model ca tablou C, pentru TensorFlow Lite Micro |
| `model_config.json` | Fereastra (20 citiri), scalarea, pragul |
| `wq_autoencoder_float.npz` | Greutăți float: rezervă numpy dacă n-ai TensorFlow instalat |
| `results.json`, `*.png` | Metricile și graficele pentru raport |

**Ce face:** primește ultimele 20 de citiri ale unui nod (pH, temperatură, NTU), centrate pe media lor, și încearcă să le reconstruiască.
Antrenat doar pe date normale, reconstruiește bine doar ce e normal. **Scor = eroare / prag**, iar peste 1 înseamnă anomalie.
Învață *forma* semnalului (pante, salturi), nu nivelul absolut. Decizia finală a nodului este `Praguri+EWMA OR TinyML`.

**Rezultate (setul de test, 20 de noduri nevăzute la antrenare):**

| Metodă | Precision | Recall | F1 | Alarme false |
|---|---|---|---|---|
| Praguri + EWMA | 1.000 | 0.875 | 0.933 | 0.0% |
| Autoencoder TinyML | 0.987 | 0.787 | 0.876 | 0.3% |
| **Combinat** | **0.990** | **0.981** | **0.985** | 0.3% |

La **poluarea lentă** (`slow_ph_drift`), recall-ul crește de la 0,39 (EWMA) la 0,91. Pragurile prind doar valorile ieșite din interval, iar EWMA se adaptează treptat la drift, așa că îl ratează.
Limitare: după terminarea unei anomalii, autoencoderul mai semnalează încă ~20 de citiri, pentru că vede saltul înapoi în fereastră.

**Reantrenare în Colab:** deschide `train_autoencoder.ipynb` în Colab, încarcă `simulator.py`, `edge_model.py` și `generate_dataset.py`, apoi *Run all*.
La final descarcă `model_output.zip` și pune fișierele în `model/`.

Ca să rulezi simulatorul cu modelul `.tflite` int8 (nu cu rezerva numpy), instalează și `pip install tensorflow`.
Simulatorul afișează la pornire ce variantă folosește.

## Demo recomandat

```bash
python simulator.py --anomaly-prob 0.02
```

În Grafana urmărește panoul **„Praguri+EWMA vs Autoencoder TinyML”**: la evenimentele `slow_ph_drift` din terminal, banda TinyML devine roșie înaintea benzii EWMA.
Panoul **„Scor anomalie TinyML”** arată scorul față de linia roșie de la 1.

## Format mesaj MQTT (contractul pe care îl va respecta și ESP32-ul)

Topic: `water/<nod>/telemetry`

```json
{"ph": 7.21, "temp": 18.4, "ntu": 4.7, "anomaly": 0,
 "anomaly_ewma": 0, "anomaly_ml": 0, "ml_score": 0.42,
 "anomaly_ph": 0, "anomaly_temp": 0, "anomaly_ntu": 0, "label": 0}
```

`ml_score` lipsește în primele 20 de citiri ale fiecărui nod, cât timp se umple fereastra.

Câmpul `label` există doar în simulare; ESP32-ul real nu-l trimite.

## Oprire / resetare

```bash
docker compose down          # oprește (datele rămân)
docker compose down -v       # oprește și ȘTERGE datele (InfluxDB + Grafana)
```

## Probleme frecvente

- **Port ocupat (1883 / 3000 / 8086)**: ai deja alt Mosquitto sau Grafana pornit. Oprește-l sau schimbă portul din stânga în `docker-compose.yml`.
- **Grafana fără date**: rulează `docker compose logs telegraf` și verifică că simulatorul afișează „Conectat la MQTT”.
- **ESP32-ul de mai târziu nu se conectează**: în `simulator`/ESP32 folosești **IP-ul laptopului** din rețeaua WiFi (ex. `192.168.1.50`), nu `localhost`. Pe Windows, permite portul 1883 în firewall.
- Configurația e **doar pentru dezvoltare** (MQTT fără parolă, token fix). Pentru raport, menționează asta la „limitări / securitate”.
