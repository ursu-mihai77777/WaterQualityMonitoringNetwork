# Schelet raport IEEE (4–6 pagini)

Aici adunăm pe parcurs ideile, cifrele, figurile și sursele pentru fiecare secțiune. La final, raportul se scrie pe template-ul IEEE, pornind de aici.

## Titlu și abstract

- **Titlu (propunere):** „Edge-Based Anomaly Detection for a Low-Cost Water Quality Monitoring Network”.
- **Abstract (~150 de cuvinte):** problema, sistemul (ESP32 → gateway RPi → Grafana), cele două metode, rezultatele principale (F1, latență, edge vs cloud) și concluzia.
- **Keywords:** IoT, edge computing, TinyML, anomaly detection, water quality, MQTT.

## I. Introducere

- De ce contează monitorizarea continuă a calității apei: poluarea punctuală și cea lentă.
- Limitele prelevării manuale și ale analizei în cloud: latență, conectivitate, trafic.
- Contribuții:
  1. un sistem complet senzor → edge → dashboard, reproductibil;
  2. comparația dintre praguri + EWMA și un autoencoder int8 la edge;
  3. evaluarea pe tipuri de eveniment, cu latență și comparație edge vs cloud.
- Surse de căutat: normele de calitate a apei (pH 6.5–8.5, turbiditate) și lucrări despre TinyML și anomaly detection în IoT.

## II. Arhitectura

- Sursă: [ARCHITECTURE.md](ARCHITECTURE.md).
- **Figura 1:** diagrama sistemului.
- **Tabelul I:** contractul MQTT (topicuri, QoS, retained, last will).
- Securitatea (pasul 5): TLS, autentificarea pe fiecare nod, ACL.

## III. Metodologie Edge/AI

- Sursă: [METHODOLOGY.md](METHODOLOGY.md) și [DECISIONS.md](DECISIONS.md).
- Baseline-ul: praguri și EWMA/z-score, cu parametri și justificare.
- Autoencoderul: fereastră de 20 × 3, normalizare centrată pe fereastră, arhitectura 60-32-8-32-60, prag pe percentila 99.5, cuantizare int8 (10.5 KB).
- Combinarea celor două (OR) și de ce se completează.

## IV. Implementare

- Docker Compose pe laptop, același stack pe Raspberry Pi.
- Nodul virtual identic cu ESP32 (D1, D2, D11, D12). Firmware-ul ESP32: [HARDWARE.md](HARDWARE.md).
- **Figura 2:** captură din dashboard-ul Grafana.

## V. Date

- Sursă: [METHODOLOGY.md](METHODOLOGY.md#date).
- Modelul semnalului, cele 7 tipuri de eveniment, seed-uri, volume și împărțirea train/test.
- **Figura 3:** exemplu de serie cu anomaliile marcate.

## VI. Experimente și rezultate

- Sursă: [EXPERIMENTS.md](EXPERIMENTS.md).
- **Tabelul II:** P/R/F1 pe metodă.
- **Tabelul III:** recall pe tip de eveniment.
- **Figura 4:** latența de detecție.
- **Tabelul IV:** edge vs cloud (latență, trafic).
- Discuție: drift-ul lent, alarmele false de după un eveniment, costul int8.

## VII. Concluzii

- Ce funcționează, limitările (date simulate, un singur tip de râu) și pașii următori (hardware real, calibrare, mai multe noduri).

## Referințe

Se adaugă pe parcurs, în format IEEE.

1.
