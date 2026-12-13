# Metodologie și date

Folosit în raport la secțiunile **Metodologie Edge/AI** și **Date**.

## Metodologie Edge/AI

Detecția rulează în serviciul `edge-ai` de pe gateway, nu pe nod. Pentru fiecare citire completă (cele 3 mărimi cu același `seq`) se aplică trei detectoare, iar decizia finală e OR între ele: praguri + EWMA, autoencoderul cu poartă z și detectorul de senzor blocat (flatline). Ultimele două au fost adăugate la pasul 6, pe baza experimentelor.

- **Evenimente simulate:** `acid` (pH −1.8), `base` (pH +1.4), `mud` (+60 NTU), `hot` (+8 °C), `slow_ph_drift` (pH scade cu 0.04 la fiecare citire). Fiecare durează 15–40 de citiri. Defectele de senzor adăugate la pasul 2:
  - `stuck`: o mărime aleasă aleator rămâne fixă 15–40 de citiri.
  - `spike`: valoare aberantă timp de 1–3 citiri: pH ±1.5–3, T ±5–10 °C sau NTU +30–80.
- **Baseline:** praguri absolute (pH 6.5–8.5, T 2–30 °C, NTU 0–50) plus EWMA pe fiecare mărime (α = 0.05, k = 4σ, warm-up de 20 de citiri). Baseline-ul nu se actualizează cu valorile marcate ca anomalii.
- **Autoencoder (coleg):** intrarea e o fereastră glisantă de 20 de citiri × 3 mărimi (pH, T, NTU). Fiecare fereastră e centrată pe media ei și împărțită la deviația standard de la antrenare, ca modelul să învețe forma semnalului (salturi, pante, zgomot), nu nivelul absolut, care diferă de la un râu la altul. Rețeaua e dense, cu 4484 de parametri și 10.5 KB în int8. E antrenată doar pe date normale. Scorul este eroarea de reconstrucție (MSE) împărțită la prag, iar peste 1 înseamnă anomalie. Pragul e 1.242 pentru int8 și 1.224 pentru float.
- **Poarta z (pasul 6):** o alarmă a autoencoderului e acceptată doar dacă cel puțin o mărime are și abaterea EWMA |z| ≥ g. Pragul g = 2.0 a fost ales pe seed-uri de validare (101–103), separat de seed-urile de test (1–5). Variabila `EDGE_AE_GATE`.
- **Flatline (pasul 6):** dacă o mărime are N = 4 valori consecutive identice, senzorul e considerat blocat. Un senzor real are mereu zgomot, deci repetarea exactă e suspectă. N ales tot pe validare. Variabila `EDGE_FLAT_N`.

## Date

- **Semnal:** ciclu zi/noapte cu perioada de 24 h simulate (pH ±0.10, T ±1.5 °C), drift lent al sondei de pH (pas aleator cu σ = 0.0005) și zgomot gaussian (pH 0.02, T 0.05 °C, NTU 0.3).
- **Antrenarea modelului** (`generate_dataset.py`, apelat din notebook): train cu 40 de noduri × 3000 de pași (seed 1) și test cu 20 de noduri nevăzute × 3000 de pași (seed 2). Pasul e de 60 s, probabilitatea de eveniment e 0.01 la fiecare pas și se folosesc doar cele 5 evenimente inițiale. Fiecare nod are un nivel de bază diferit: pH 6.9–7.8, T 10–24 °C, NTU 1–10.
- **Flux live:** câte un container pentru fiecare nod, cu o citire la 5 s și 60 s simulate pe citire. Ground truth-ul ajunge în `data/ground_truth/{node}-{start}.csv` (`seq, ts, event, label`), iar nivelurile de bază ale nodurilor live sunt pH 7.0–7.6, T 16–21 °C, NTU 2–8.
- **Offline pentru experimente:** `simulator.py --offline` scrie `node, seq, ts, ph, temperature, turbidity, event, label`, cu toate cele 7 evenimente. E determinist în funcție de seed și nod. De exemplu, 3 noduri × 20.000 de citiri cu seed 7 conțin aproximativ 20% citiri etichetate ca anomalii.

## Constatare: alarmele false ale autoencoderului după un eveniment

Pe datele offline (5 noduri × 3000 de citiri, seed 2, cele 5 evenimente inițiale), autoencoderul are:
- **0.39% alarme false** pe citirile normale aflate departe de evenimente. Corespunde cu cele 0.3% raportate în notebook.
- **95% alarme false** în primele 20 de citiri normale de după un eveniment. Fereastra de 20 de citiri încă îl conține, iar saltul înapoi la normal nu seamănă cu nimic din antrenare.

Notebook-ul colegului exclude aceste citiri din evaluare („ferestrele de revenire”). Live, efectul înseamnă ~100 s de alarmă după fiecare eveniment. Din acest motiv, pe tot fluxul, rata de alarme false a autoencoderului e 16%, nu 0.3%.

**Corecția aleasă la pasul 6: poarta z.** După eveniment, semnalul a revenit deja la normal, deci abaterea EWMA e mică, iar alarma AE e respinsă. În schimb, în timpul unui drift lent, abaterea crește, deci alarma AE trece. Am preferat-o variantelor „scor doar pe ultimele citiri” și „suprimare cât timp fereastra conține un eveniment” pentru că nu cere reantrenarea modelului și are un singur parametru, calibrat pe validare. Efect pe test (E1): alarmele false ale AE scad de la 15.9% la 0.1%, iar în fereastra de revenire de la 83% la 0.6%. Costul: AE singur pierde o parte din recall pe drift (0.90 → 0.53 pe citiri), dar evenimentele de drift sunt tot detectate în 99% din cazuri. Detalii în [EXPERIMENTS.md](EXPERIMENTS.md).

## Protocol experimental (pasul 6)

- **Validare / test separate:** parametrii (g, N) se aleg pe seed-urile 101–103 (maxim F1, apoi minim FPR), apoi se raportează pe seed-urile 1–5, nefolosite la calibrare. Fiecare seed: 5 noduri × 5000 de pași, toate cele 7 evenimente, probabilitate 0.01.
- **Același cod ca live:** detectorul (`EdgeDetector`) rulează o dată fără poartă și fără flatline, iar variantele se derivă din ieșirile lui. Rezultatul variantei finale e verificat contra codului live (acord 100%).
- **Metrici pe citiri:** precision, recall, F1, rata alarmelor false (FPR), separat departe de evenimente și în cele 20 de citiri de revenire.
- **Metrici pe eveniment:** un eveniment e detectat dacă are cel puțin o alarmă; latența = numărul de citiri de la prima citire anomală până la prima alarmă.
- **Medie ± abatere standard** pe cele 5 seed-uri de test.
