# Decizii

Fiecare decizie importantă, cu data și motivul ei. Se adaugă doar la final; o decizie schimbată primește un rând nou care o înlocuiește pe cea veche (de exemplu „înlocuiește D5”).

Folosit în raport la secțiunile **Metodologie** și **Implementare**, unde se justifică alegerile.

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
| D16 | 2026-12-13 | `water/{node}/anomaly` doar la alarmă (QoS 1); separat, `water/{node}/score` la fiecare citire (QoS 0) | Topicul de anomalii rămâne semantic curat și e singurul care ar pleca spre cloud (economie de trafic, E4); scorul continuu servește dashboard-ul și experimentele |
| D17 | 2026-12-13 | Logica de detecție (`EdgeDetector`) e separată de MQTT; `replay.py` rulează același cod offline | Experimentele măsoară exact codul de pe gateway; testele nu au nevoie de broker |
| D18 | 2026-12-13 | Aliniere pe `(node, seq)`, cu timeout de 15 s pentru grupuri incomplete; reset la scăderea lui `seq` cu mai mult de 10 | Mărimile vin pe topicuri separate; un nod repornit începe iar de la `seq` 0 |
| D19 | 2026-12-13 | Modelul e montat în container din `model/` (read-only), nu copiat în imagine; inferența folosește LiteRT int8, cu rezervă numpy float | Modelul se poate schimba fără rebuild; LiteRT are pachete pentru x86_64 și arm64 (Raspberry Pi) |
| D20 | 2026-12-13 | `baseline.py` și `edge_model.py` se mută în `edge-ai/`; `generate_dataset.py` și notebook-ul le importă de acolo | Detecția aparține gateway-ului; o singură copie a codului |
| D21 | 2026-12-13 | Aspectul dashboard-ului rămâne în Grafana, refăcut complet la pasul 4 | Cerut de arhitectura temei; alerte, filtrare și utilizatori incluse; dashboard reproductibil ca JSON în git |
| D22 | 2026-12-13 | Mod demo: simulatorul ascultă pe `sim/{node}/inject`, iar comanda `demo` (`demo.cmd` / `demo.sh`) declanșează evenimente la cerere | La prezentare, evenimentele trebuie să apară când vrei; topicul de control există doar în simulare și nu afectează contractul ESP32 |
| D23 | 2026-12-13 | Benzile de alarmă de pe grafice se colorează doar pe mărimea afectată (câmpul `metrics` din `score`) | Arată exact ce mărime a declanșat alarma, nu doar că s-a întâmplat ceva |
| D24 | 2026-12-13 | Alertele Grafana sunt provizionate din fișier, fără canal de notificare deocamdată | Reproductibile din git; canalul (Discord, Telegram, email) cere date de cont, care vor sta în `.env` |
| D25 | 2026-12-13 | Doar listenerul TLS 8883, inclusiv pentru clienții interni din Docker (edge-ai, Telegraf); 1883 eliminat | Un singur drum, criptat, identic cu cel al ESP32-ului; nu rămâne niciun port necriptat deschis din greșeală |
| D26 | 2026-12-13 | CA locală proprie, generată automat la primul `docker compose up` (containerul `wq-certs`) | Reproductibil, fără pași manuali și fără OpenSSL pe Windows; certificatele nu intră în git |
| D27 | 2026-12-13 | Fișierul de parole Mosquitto se generează la pornire din `.env`, nu se ține în repo | Secretele rămân într-un singur loc (`.env`); hash-urile nu ajung în git |
| D28 | 2026-12-13 | ACL bazat pe `%u` pentru noduri și utilizatori dedicați pentru edge-ai, Telegraf și admin | Un nod compromis nu poate impersona alt nod, nu poate genera alarme false și nu poate citi datele altora; principiul celui mai mic privilegiu |
| D29 | 2026-12-13 | Comenzile `demo watch` și `demo status` înlocuiesc `mosquitto_sub` manual | Brokerul cere acum TLS și parolă; comenzile ascund detaliile de conectare |
| D30 | 2026-12-13 | Poarta z pe alarmele autoencoderului (g = 2.0, `EDGE_AE_GATE`) | Elimină alarmele false din fereastra de revenire (83% → 0.6%) fără reantrenare; un singur parametru, calibrat pe validare |
| D31 | 2026-12-13 | Detector flatline pentru senzor blocat (N = 4 valori identice, `EDGE_FLAT_N`) | `stuck` nu era prins de nicio metodă (0%); cu flatline e prins în 99% din cazuri, după 3 citiri |
| D32 | 2026-12-13 | Calibrare pe seed-uri de validare (101–103), raportare pe seed-uri de test (1–5) | Evită alegerea parametrilor pe datele pe care raportăm |
| D33 | 2026-12-13 | Experimentele rulează în containerul `experiments` (profil Docker), cu același cod și același runtime LiteRT ca edge-ai | Reproductibil pe orice laptop cu Docker; pe Windows nu există pachet LiteRT |
| D34 | 2026-12-13 | Edge vs cloud evaluat prin simulare cu profile WAN documentate și trafic calculat din payload-urile reale | Nu avem o legătură WAN reală de testat; ipotezele sunt explicite și reproductibile |
