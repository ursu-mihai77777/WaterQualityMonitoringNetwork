# PROJECT.md — Water Quality Monitoring Network

Punctul de pornire al proiectului: scop, cerințe, plan și unde se află fiecare informație. **Unde am rămas** e în [STATUS.md](STATUS.md).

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

## 3. Arhitectură pe scurt

```
[ESP32 / nod virtual] --MQTT--> [Mosquitto] --> [edge-ai] --> water/{node}/anomaly, /score
                                     |                               |
                                     +-----------> [Telegraf] <------+
                                                        |
                                                   [InfluxDB] --> [Grafana]
```

Nodul virtual se comportă exact ca un ESP32, cu aceleași topicuri, același JSON și aceeași frecvență. Când vine hardware-ul, se înlocuiește doar sursa datelor. Detaliile sunt în [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 4. Plan pe pași

| Pas | Descriere | Stare |
|---|---|---|
| 1 | Restructurare: README, PROJECT.md, `.env`, CSV scos din git | gata (2026-12-07) |
| 2 | Nod virtual: date brute pe topicuri separate, status + LWT, ground truth separat | gata (2026-12-13) |
| 3 | Serviciul edge-ai: baseline + autoencoder TFLite | gata (2026-12-13) |
| 4 | Telegraf pe topicurile noi; Grafana cu `node`, status, anomalii, alerte, design refăcut; mod demo | gata (2026-12-13) |
| 5 | TLS 8883 + autentificare + ACL | gata (2026-12-13) |
| 6 | Experimente: P/R/F1, latență, edge vs cloud | gata (2026-12-13) |
| 7 | Schelet de firmware ESP32 (PlatformIO, Arduino) | planificat |

## 5. Documentație

| Fișier | Conținut | Secțiunea din raport |
|---|---|---|
| [STATUS.md](STATUS.md) | Unde am rămas, ce urmează, cum verifici ultima modificare | – |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Reguli de lucru în echipă | – |
| [docs/TASKS.md](docs/TASKS.md) | Cine ce face | – |
| [docs/DEMO.md](docs/DEMO.md) | Scenariul de prezentare | Prezentare |
| [docs/TESTING.md](docs/TESTING.md) | Cum se testează fiecare pas | Implementare |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Diagrama, MQTT, InfluxDB, servicii | Arhitectura |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Decizii și motivele lor | Metodologie, Implementare |
| [docs/METHODOLOGY.md](docs/METHODOLOGY.md) | Detecția la edge, simularea, datele | Metodologie Edge/AI, Date |
| [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) | Protocoale și rezultate | Experimente și rezultate |
| [docs/REPORT_OUTLINE.md](docs/REPORT_OUTLINE.md) | Scheletul raportului IEEE | Toate |
| [docs/raport/Raport_IEEE_WaterQuality.docx](docs/raport/Raport_IEEE_WaterQuality.docx) | Raportul IEEE, prima variantă completă (4 pagini) | Toate |
| [docs/raport/PREZENTARE.md](docs/raport/PREZENTARE.md) | Ce spunem la fiecare secțiune, împărțirea pe prezentatori, întrebări probabile | Prezentare |
| [docs/HARDWARE.md](docs/HARDWARE.md) | Componente, conexiuni, calibrare | Implementare |
| [docs/JOURNAL.md](docs/JOURNAL.md) | Jurnalul pe date | – |

## 6. Reguli

- La începutul unei sesiuni de lucru se citesc `STATUS.md` și acest fișier.
- La finalul fiecărui pas se actualizează `STATUS.md`, `docs/JOURNAL.md` și fișierele din `docs/` atinse de modificare.
- Codul nu are comentarii. Dacă sunt absolut necesare, se scriu cu litere mici și fără diacritice.
- Mediul de dezvoltare: Windows 10 cu Docker Desktop (per-user, backend WSL 2) și Python 3.13.
