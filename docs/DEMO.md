# Scenariu de demo

Cum arăți sistemul cuiva în 5–7 minute. Prezentarea se face **pe dashboard**. Consola o folosești doar pentru comenzile `demo` și pentru 1–2 dovezi „din spate”. Totul rulează în Docker, inclusiv stațiile simulate.

## Ce rulează

```
wq-node1, wq-node2   stațiile simulate (ca niște ESP32)
        │  MQTT
        ▼
wq-mosquitto         brokerul: primește mesajele
        ▼
wq-edge-ai           gateway-ul: detectează anomaliile (EWMA + AI int8)
        ▼
wq-telegraf → wq-influxdb → wq-grafana   stocare și dashboard
```

## Comanda `demo`

Se rulează în terminal, din folderul proiectului. Pe Windows (cmd sau PowerShell): `.\demo <comanda>`. Pe Linux sau Raspberry Pi: `./demo.sh <comanda>`.

| Comandă | Ce face | Ce se vede în dashboard |
|---|---|---|
| `.\demo start` | Pornește tot sistemul | Stațiile și gateway-ul devin ONLINE |
| `.\demo acid node1` | „Torn oțet în apă” la stația 1 | pH-ul scade sub 6.5, apare bandă roșie, „Calitatea apei” devine ALARMĂ |
| `.\demo base node1` | „Torn bicarbonat” | pH-ul crește |
| `.\demo mud node2` | Apă tulbure la stația 2 | Turbiditatea sare peste 50 NTU |
| `.\demo hot node1` | Deversare de apă caldă | Temperatura crește cu 8 °C |
| `.\demo slow_ph_drift node1` | Poluare lentă | pH-ul scade treptat. **AI-ul o prinde înaintea EWMA** (vezi timeline-ul). |
| `.\demo spike node1` | O valoare aberantă scurtă | Un vârf izolat |
| `.\demo acid node1 10` | Eveniment cu durată aleasă (10 citiri = 50 s) | |
| `.\demo stop node1` | Oprește evenimentul curent | Valorile revin la normal |
| `.\demo offline node1` | Stația 1 „cade” | Devine OFFLINE (last will), iar alerta „Stație offline” pornește |
| `.\demo online node1` | Stația 1 revine | Redevine ONLINE |
| `.\demo status` | Arată cine e online (stații și gateway) | |
| `.\demo watch` | Fluxul de mesaje MQTT live, prin TLS (Ctrl+C pentru oprire) | |
| `.\demo stop-all` | Oprește tot sistemul | |

Fără argumente, `.\demo` afișează lista de comenzi.

## Înainte de prezentare (cu ~5 minute înainte)

1. Pornești **Docker Desktop** și aștepți „Engine running”.
2. Verifici că în `.env` e `SIM_ANOMALY_PROB=0.01`, ca evenimentele aleatoare să fie rare. Pe cele importante le declanșezi tu.
3. Rulezi `.\demo start`.
4. **Aștepți 2 minute.** EWMA și AI-ul au nevoie de primele 20 de citiri (~100 s) ca să învețe nivelul normal.
5. Deschizi http://localhost:3000 și te loghezi cu `admin` și parola din `.env`. Dashboard-ul pornește direct. Apasă F11 pentru ecran complet.

## Scenariul

| # | Ce faci | Ce arăți și ce spui |
|---|---|---|
| 1 | Nimic | **Stare sistem:** „Avem 2 stații de măsurare și un gateway de edge, toate online. Apa e OK.” |
| 2 | Nimic | **Valori curente** și **Evoluție:** „Fiecare stație trimite pH, temperatură și turbiditate la 5 secunde.” |
| 3 | `.\demo acid node1` | În ~5 s: pH-ul pe node1 scade, apare banda roșie, iar „Calitatea apei acum” devine ALARMĂ. „Gateway-ul a detectat deversarea local, în câteva milisecunde, fără cloud.” |
| 4 | Nimic | **Ultimele alarme** și **Alerte active:** ce mărime e afectată, ce metodă a prins-o, latența, alerta Grafana. |
| 5 | `.\demo slow_ph_drift node2` | **Cine a detectat și când:** „Poluarea lentă e greu de prins statistic. Rândul AI se face roșu înaintea rândului EWMA. De asta folosim două metode.” |
| 6 | `.\demo offline node1` | Stația devine OFFLINE, iar alerta „Stație offline” pornește. „Dacă o stație pierde curentul sau rețeaua, brokerul anunță singur (last will).” Apoi `.\demo online node1`. |
| 7 | `python scripts/security_check.py` | „Comunicația e criptată TLS. Fiecare stație are parola ei și poate scrie doar pe topicurile ei. O stație compromisă nu poate trimite date în numele alteia și nu poate da alarme false.” Rezultat: 19/19. |
| 8 | Opțional, în consolă: `docker compose logs -f edge-ai` | „Acesta e serviciul de pe gateway. Rulează modelul int8 de 10 KB, cu inferență în ~50 µs.” |
| 9 | `.\demo stuck node1 15` | După ~15 s apare rândul „senzor blocat”. „Un senzor defect care rămâne pe aceeași valoare pare normal pentru praguri și pentru AI. L-am detectat separat: un senzor real are mereu zgomot.” |
| 10 | Deschizi `docs/EXPERIMENTS.md` | Rezultatele: F1 de la 0.68 (combinația inițială) la 0.965 (finală), latență de 2 ms la edge, trafic cu 96% mai mic decât în cloud. |

## După prezentare

```powershell
.\demo stop-all
```

## Dacă ceva nu merge

- **`demo` nu e recunoscut:** ești în alt folder. Rulează-l din folderul proiectului, cu `.\` în față.
- **Graficele sunt goale:** rulează `docker compose ps`. Toate cele 7 containere trebuie să fie „Up”.
- **Scorul AI lipsește:** nu au trecut încă primele 20 de citiri (~100 s) de la pornire.
- **Rândul AI nu se face roșu la fiecare eveniment:** e normal. O alarmă AI e acceptată doar dacă e confirmată de o abatere statistică (poarta z), ca să nu dea alarme false după eveniment. Salturile mari le prinde oricum EWMA. Vezi `docs/METHODOLOGY.md`.
- **Portul e ocupat:** oprește alt Mosquitto sau altă Grafana pornită pe laptop.
