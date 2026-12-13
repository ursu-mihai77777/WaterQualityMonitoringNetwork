# Ce spunem la fiecare secțiune

Ghid de vorbit pentru prezentarea proiectului, pe secțiunile din raportul [Raport_IEEE_WaterQuality.docx](Raport_IEEE_WaterQuality.docx). Fiecare secțiune are: ideea principală, ce arăți, ce spui (formulări gata de folosit), cifrele de reținut și întrebările la care să fii pregătit.

**Durată țintă:** ~12 minute de prezentare, plus întrebări. Demo-ul live e integrat la secțiunea IV (pașii din [DEMO.md](../DEMO.md)).

**Împărțire propusă** (schimbați numele după cum vă organizați):

| Cine | Secțiuni | Timp |
|---|---|---|
| Prezentator A | Rezumat, I. Introducere, II. Arhitectura | ~3 min |
| Prezentator B | III. Metodologie, V. Date | ~3 min |
| Prezentator C | IV. Implementare + demo live | ~3 min |
| Prezentator D (sau A) | VI. Experimente, VII. Concluzii | ~3 min |

**Înainte să începeți:** stack-ul pornit cu `docker compose up -d` cu cel puțin 2 minute înainte (EWMA și AI-ul au nevoie de primele 20 de citiri), Grafana deschisă pe dashboard, un terminal în folderul proiectului.

---

## Rezumat (30 s)

**Ideea:** în trei propoziții, ce am făcut și ce am obținut.

**Ce spui:**
> „Am construit un sistem care monitorizează continuu calitatea apei, adică pH, turbiditate și temperatură, și detectează problemele direct pe gateway-ul de lângă senzori, nu în cloud. Combinăm o metodă statistică cu o rețea neuronală mică, de 10 KB. Pe 125.000 de citiri de test detectăm 99,7% din evenimente, cu F1 0,965, în 2 milisecunde și cu trafic de internet cu 96% mai mic decât dacă am trimite totul în cloud.”

**Cifre de reținut:** F1 0,965 · 99,7% evenimente detectate · 2 ms · −96% trafic · model 10,5 KB.

---

## I. Introducere (1 min)

**Ideea:** de ce contează problema și de ce edge.

**Ce spui:**
- „Poluarea apei poate fi bruscă, de exemplu o deversare acidă sau o viitură cu nămol, sau lentă, de exemplu o acidifiere care durează ore.”
- „Prelevarea manuală vede doar momente izolate. Cu senzori ieftini putem măsura continuu, dar atunci trebuie să interpretăm repede un flux mare de date, adesea în locuri cu internet slab.”
- „Dacă trimitem tot în cloud, plătim trafic, avem întârziere și, când pică legătura, nu mai detectăm nimic. De aceea decizia se ia local, pe gateway: asta înseamnă edge computing.”

**Contribuțiile, pe scurt** (le poți număra pe degete):
1. sistem complet, reproductibil cu o comandă;
2. comparație între metoda statistică și autoencoder, plus două corecții găsite experimental;
3. evaluare serioasă: pe tip de eveniment, latență, live și edge vs cloud.

**Întrebări posibile:**
- *De ce nu direct în cloud?* → latență, cost de trafic, dependența de WAN (vezi E4).
- *De ce aceste trei mărimi?* → sunt cei mai folosiți indicatori ieftini de măsurat continuu; pH și turbiditatea au limite în normele de apă potabilă.

---

## II. Arhitectura (1,5 min)

**Ce arăți:** Fig. 1 (diagrama). Arată cu mouse-ul fluxul de la stânga la dreapta.

**Ce spui:**
- „Avem trei niveluri. **Nodurile** ESP32 măsoară și trimit la fiecare 5 secunde valori brute, fără nicio decizie.”
- „**Gateway-ul**, care va fi un Raspberry Pi și acum e un laptop cu Docker, primește datele prin MQTT, în Mosquitto. Serviciul nostru, **edge-ai**, decide dacă e anomalie. Telegraf salvează totul în InfluxDB.”
- „**Grafana** afișează dashboard-ul și trimite alerte.”
- „Fiecare citire are un număr de secvență. Așa aliniem cele trei mărimi și putem compara deciziile cu adevărul.”
- „Dacă o stație pierde curentul, brokerul anunță singur că e offline, prin mecanismul *last will*.”

**Securitate (30 s):**
> „Comunicația e criptată TLS pe portul 8883, fără acces anonim. Fiecare stație are parola ei și poate scrie doar pe topicurile ei. O stație compromisă nu poate trimite date în numele alteia și nu poate da alarme false. Am verificat automat 19 scenarii de atac, toate blocate.”

**Cifre:** TLS 8883 · 5 utilizatori separați · 19/19 teste de securitate.

**Întrebări posibile:**
- *De ce MQTT?* → protocol ușor, făcut pentru IoT, cu QoS și last will; ESP32 îl suportă nativ.
- *Unde sunt parolele?* → doar în `.env`, care nu intră în git; certificatele se generează local.
- *Ce e QoS 0 vs 1?* → 1 = mesajul e confirmat (citiri, alarme); 0 = fără confirmare (scorul de la fiecare citire, care e doar pentru grafice).

---

## III. Metodologie Edge/AI (2 min) — partea cea mai importantă

**Ideea:** trei detectoare care se completează, combinate prin SAU.

**Ce spui:**

1. **Metoda statistică (EWMA):**
   > „Pentru fiecare mărime avem praguri fixe, de exemplu pH între 6,5 și 8,5, și o medie mobilă care învață nivelul normal al râului. Dacă o valoare se abate de peste 4 ori deviația standard, e anomalie. E rapidă, nu dă alarme false, dar ratează schimbările lente.”

2. **Autoencoderul (AI-ul):**
   > „E o rețea neuronală mică, antrenată doar pe date normale. Primește ultimele 20 de citiri și încearcă să le reconstruiască. Dacă nu reușește, înseamnă că a văzut ceva ce n-a mai văzut, deci anomalie. Învață forma semnalului, nu nivelul, așa că merge pe orice râu. Are 4.484 de parametri și 10,5 KB după cuantizarea int8.”

3. **Problema descoperită și corecția (poarta z):**
   > „Când am testat pe tot fluxul, am observat că AI-ul rămânea în alarmă încă vreo 20 de citiri după fiecare eveniment, pentru că revenirea la normal era încă în fereastra lui. Soluția: acceptăm alarma AI doar dacă o confirmă și metoda statistică. După eveniment, semnalul e deja normal, deci alarma se respinge. În timpul unui drift, abaterea crește, deci alarma trece.”

4. **Senzorul blocat (flatline):**
   > „Un senzor defect care rămâne pe aceeași valoare pare normal pentru ambele metode. Dar un senzor real are mereu puțin zgomot, deci dacă vedem aceeași valoare de 4 ori la rând, îl declarăm blocat.”

5. **Rigoare:**
   > „Parametrii, adică pragul porții și numărul de valori identice, i-am ales pe date de validare și raportăm pe alte date, de test, ca să nu ne umflăm rezultatele. Și evaluăm exact codul care rulează live: deciziile coincid 100%.”

**Cifre:** fereastră 20 × 3 · 4.484 parametri · 10,5 KB · poartă g = 2,0 · flatline N = 4 · validare seed 101–103, test seed 1–5.

**Întrebări posibile:**
- *De ce autoencoder și nu clasificator?* → nu avem date etichetate cu toate tipurile de poluare; autoencoderul învață doar normalul și detectează orice abatere.
- *Ce înseamnă int8?* → greutățile sunt numere întregi pe 8 biți în loc de float pe 32; modelul e de 2 ori mai mic și poate rula pe microcontroler, cu decizii identice în 99,8% din cazuri.
- *De ce SAU și nu vot?* → metodele prind tipuri diferite de evenimente; cu SAU nu pierdem ce prinde doar una dintre ele, iar poarta z ține alarmele false sub control.
- *De ce g = 2,0?* → a dat cel mai bun F1 pe validare (Fig. de calibrare în `docs/figures/fig_e1_tuning.png`).

---

## IV. Implementare + demo live (3 min)

**Ideea:** totul pornește cu o comandă, iar demo-ul arată detecția în timp real.

**Ce spui înainte de demo (30 s):**
> „Tot gateway-ul e un fișier Docker Compose: broker, bază de date, Grafana, serviciul nostru și câte un container pentru fiecare stație virtuală. Stația virtuală se comportă exact ca un ESP32: aceleași mesaje, același format, aceeași frecvență. Când vine hardware-ul, schimbăm doar sursa datelor.”

**Demo (urmează pașii din [DEMO.md](../DEMO.md)):**

| Ce faci | Ce spui |
|---|---|
| Arăți „Stare sistem” | „Două stații și gateway-ul, toate online, apa e OK.” |
| `.\demo acid node1` | „Simulez o deversare acidă pe stația 1.” După ~5 s: „pH-ul a scăzut, banda roșie apare doar pe pH, iar starea a trecut în ALARMĂ. Decizia s-a luat local, în câteva milisecunde.” |
| Arăți „Ultimele alarme” | „Vedem ce mărime e afectată, ce metodă a prins-o și latența.” |
| `.\demo slow_ph_drift node2` | „O poluare lentă: aici contribuie AI-ul, pentru că pragurile o prind târziu.” |
| `.\demo stuck node1 15` | „Un senzor blocat. După 15 secunde apare rândul «senzor blocat».” |
| `.\demo offline node1`, apoi `.\demo online node1` | „Stația pică: brokerul o anunță singur ca offline și pornește alerta.” |

**Dacă ceva nu merge:** nu intra în panică, arată captura din raport (Fig. 2) și continuă. Probleme frecvente în [DEMO.md](../DEMO.md#dacă-ceva-nu-merge).

**Întrebări posibile:**
- *Cum treceți pe hardware real?* → firmware-ul ESP32 publică pe aceleași topicuri; gateway-ul nu se schimbă (pasul 7, plus [HARDWARE.md](../HARDWARE.md)).
- *Rulează pe Raspberry Pi?* → da, toate imaginile există pentru arm64, inclusiv LiteRT.
- *De unde știți eticheta în live?* → simulatorul o scrie local într-un CSV, nu o trimite pe rețea (un senzor real nu și-o cunoaște).

---

## V. Date (1 min)

**Ce arăți:** Fig. 3 (seria cu benzi galbene și puncte roșii) și Tabelul II.

**Ce spui:**
- „Datele sunt simulate realist: ciclu zi/noapte, drift lent al senzorului de pH și zgomot.”
- „Peste ele punem 7 tipuri de evenimente: acid, bazic, nămol, apă caldă, drift lent de pH, valoare aberantă și senzor blocat.”
- „În figură, galbenul e ce s-a întâmplat de fapt, iar punctele roșii sunt alarmele noastre. Se suprapun aproape perfect.”
- „Setul de test are 125.000 de citiri și 1.041 de evenimente.”

**Întrebări posibile:**
- *De ce date simulate?* → nu avem încă hardware; simularea ne dă etichete exacte și scenarii controlate. Limitarea e asumată în concluzii.
- *Nu sunt evenimentele prea dese?* → da, ~20% din citiri sunt anomale, intenționat, ca să avem destule evenimente; de aceea la trafic raportăm și un scenariu realist, cu 1%.

---

## VI. Experimente și rezultate (2,5 min)

**Ce arăți:** Fig. 4 (barele F1), Tabelul IV, Fig. 5 (edge vs cloud).

**Ce spui:**

1. **E1, detecția (Fig. 4):**
   > „Combinația inițială avea F1 de doar 0,68, din cauza alarmelor false ale AI-ului: aproape 16%. Poarta z le-a redus la 0,1% și F1 a urcat la 0,89. Cu detectorul de senzor blocat, ajungem la **0,965**, cu precizie 0,994.”

2. **Pe tip de eveniment (Tabelul IV):**
   > „Metodele se completează: statistica prinde perfect salturile, AI-ul ajută la drift, iar flatline rezolvă senzorul blocat, de la 0 la 99% evenimente detectate.”

3. **E2, viteza:**
   > „Salturile le prindem la prima citire. Drift-ul și senzorul blocat după 3 citiri, adică 15 secunde.”

4. **E3, live:**
   > „Pe sistemul real în Docker, de la citire la decizie trec **2 milisecunde**.”

5. **E4, edge vs cloud (Fig. 5):**
   > „Am simulat același detector în cloud, pe cinci tipuri de rețea. Pe fibră, cloud-ul răspunde în 22 ms, pe NB-IoT în 1,6 secunde, și când pică internetul nu răspunde deloc. Edge-ul răspunde în 2 ms indiferent de rețea. În plus, trimitem doar alarmele, deci traficul scade cu 96%.”

6. **E5, costul:**
   > „Detecția costă ~68 de microsecunde pe citire, deci un singur nucleu ar putea servi mii de stații. Nu calculul e limita.”

**Cifre:** F1 0,677 → 0,891 → 0,965 · alarme false 15,9% → 0,1% · stuck 0% → 99% · 2 ms · cloud 22 ms–1,6 s · −96% trafic · 68 µs.

**Întrebări posibile:**
- *Ce e F1?* → media armonică dintre precizie (câte alarme sunt reale) și recall (câte anomalii prindem); 1 e perfect.
- *De ce scade recall-ul pe drift după poartă?* → poarta respinge începutul drift-ului, cât abaterea e încă mică; dar 98,7% din evenimentele de drift sunt detectate, doar puțin mai târziu.
- *Edge vs cloud e măsurat?* → e simulat, cu profile de rețea tipice documentate; latența edge e măsurată live. E menționat ca limitare.
- *De ce int8 nu e mai rapid decât float?* → modelul e atât de mic încât domină costul fix al apelului; câștigul e dimensiunea și rularea pe microcontroler.

---

## VII. Concluzii (45 s)

**Ce spui:**
> „Am construit un sistem IoT complet, securizat și reproductibil, cu detecție la edge. Metodele se completează, iar testarea pe tot fluxul, nu doar pe date curate, ne-a arătat o problemă reală a AI-ului, pe care am rezolvat-o cu o corecție simplă. Rezultatul: F1 0,965, latență de milisecunde și trafic redus cu peste 96%.”

**Limitări (spune-le singur, înainte să le spună profesorul):**
- datele sunt simulate, cu un singur model de râu;
- comparația cu cloud-ul folosește profile de rețea presupuse.

**Pași următori:** firmware ESP32, senzori reali calibrați, date de teren, rulare pe Raspberry Pi.

**Încheiere:**
> „Vă mulțumim. Codul, datele și toate experimentele se pot reproduce cu comenzile din README.”

---

## Întrebări generale, oricând

| Întrebare | Răspuns scurt |
|---|---|
| Cât costă un nod? | Componentele estimate sunt în [HARDWARE.md](../HARDWARE.md) (ESP32 + senzor pH + senzor turbiditate + DS18B20). |
| Ce se întâmplă dacă pică gateway-ul? | Grafana arată „Gateway offline” și pornește alerta; la repornire, brokerul îi livrează mesajele păstrate (sesiune persistentă, QoS 1). |
| Cum se reproduc rezultatele? | `docker compose --profile experiments run --rm experiments python experiments/detection.py`, cu seed-uri fixe; comenzile complete sunt în README. |
| Ce ați face cu mai mult timp? | Date reale, reantrenarea modelului pe ele, notificări pe telefon, mai multe noduri. |
| Cine a făcut ce? | Vezi [TASKS.md](../TASKS.md). |
