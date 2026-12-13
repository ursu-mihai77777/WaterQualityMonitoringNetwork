# Hardware

Se completează când avem componentele. Până atunci, nodurile sunt simulate fidel (vezi [ARCHITECTURE.md](ARCHITECTURE.md)).

## Componente

| Componentă | Model propus | Cantitate | Observații | Stare |
|---|---|---|---|---|
| Microcontroler | ESP32 DevKit v1 (ESP32-WROOM-32) | 2 | WiFi, ADC pe 12 biți | de procurat |
| Senzor pH | Modul analogic pH (de tip PH-4502C) + sondă | 2 | Necesită calibrare cu soluții tampon pH 4, 7 și 10 | de procurat |
| Senzor turbiditate | Modul analogic de turbiditate (de tip SEN0189) | 2 | Ieșire analogică, 0–4.5 V | de procurat |
| Senzor temperatură | DS18B20 impermeabil | 2 | 1-Wire, rezistență pull-up de 4.7 kΩ | de procurat |
| Gateway | Raspberry Pi 4 sau 5 (4 GB) | 1 | Rulează stack-ul Docker | de procurat |
| Alimentare | Surse de 5 V | 3 | | de procurat |
| Divizor de tensiune | Rezistențe pentru 5 V → 3.3 V pe ADC | 2 seturi | ESP32 suportă maximum 3.3 V pe ADC | de procurat |

## Conexiuni (propunere)

| Senzor | Pin ESP32 | Observații |
|---|---|---|
| pH (analogic) | GPIO34 (ADC1) | Prin divizor de tensiune |
| Turbiditate (analogic) | GPIO35 (ADC1) | Prin divizor de tensiune |
| DS18B20 (date) | GPIO4 | Pull-up de 4.7 kΩ la 3.3 V |

Pinii ADC1 se folosesc pentru că ADC2 nu merge cât timp WiFi-ul e activ.

## Calibrare

- **pH:** citire în soluțiile tampon de pH 7 și 4 (și 10), apoi regresie liniară tensiune → pH. Coeficienții se trec aici.
- **Turbiditate:** curba tensiune → NTU din fișa tehnică a modulului, verificată cu apă curată (~0 NTU).
- **Temperatura:** DS18B20 e calibrat din fabrică (±0.5 °C).

## Firmware

- PlatformIO, framework Arduino, în folderul `firmware/` (pasul 7).
- Publică exact contractul MQTT din [ARCHITECTURE.md](ARCHITECTURE.md): aceleași topicuri, `{"value","ts","seq"}`, o citire la 5 s, QoS 1, last will `offline`.
- `ts` vine din NTP. `seq` pornește de la 0 la fiecare boot.
- Securitate: conectare la `<IP laptop sau RPi>:8883` cu TLS. Conținutul lui `certs/ca.crt` e inclus în firmware, iar utilizatorul și parola nodului vin din `.env` (de exemplu `node1` / `MQTT_NODE1_PASSWORD`). Certificatul serverului trebuie să conțină IP-ul gateway-ului: `CERT_EXTRA_SAN=IP:192.168.x.y` în `.env`, apoi regenerezi certificatele (vezi `TESTING.md`, pasul 5).
