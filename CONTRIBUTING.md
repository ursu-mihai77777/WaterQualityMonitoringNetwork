# Cum lucrăm în echipă

## Prima configurare

1. Clonezi repo-ul și instalezi Docker Desktop (backend WSL 2 pe Windows).
2. `cp .env.example .env` și completezi parole proprii. `.env` nu intră niciodată în git.
3. `docker compose up -d --build` și verifici cu [docs/TESTING.md](docs/TESTING.md).

## Înainte de fiecare sesiune

1. Citești [STATUS.md](STATUS.md) și [docs/TASKS.md](docs/TASKS.md).
2. Dai **pull** (în VS Code: Sync) **înainte** să modifici ceva. Așa eviți conflictele.
3. Îți treci numele în `docs/TASKS.md` la sarcina pe care o iei și dai push, ca să știe și ceilalți.

## În timpul lucrului

- **Un fișier, un om:** dacă altcineva lucrează pe un fișier (vezi TASKS.md), anunți înainte să-l modifici.
- **Nu copiezi foldere în alte locuri**, de exemplu `simulator/model`. Există o singură copie pentru fiecare fișier, și anume cea din rădăcină.
- **Fără secrete în cod:** parolele și tokenurile stau doar în `.env`, iar în cod se citesc din variabile de mediu.
- **Fără date generate în git:** `data/`, CSV-urile, `__pycache__/` și `.venv/` sunt ignorate. Excepție: modelul din `model/`.
- **Fără comentarii în cod.** Dacă sunt absolut necesare: litere mici, fără diacritice.
- Contractul MQTT ([docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)) nu se schimbă fără acordul echipei, pentru că de el depind simulatorul, edge-ai, Telegraf și firmware-ul.

## Modificarea dashboard-ului

Dashboard-ul e provizionat din `grafana/dashboards/water-quality.json` și nu poate fi salvat direct din interfață. Pași:
1. Îl modifici în Grafana.
2. Dai Share → Export → „Export for sharing externally” dezactivat → Save to file.
3. Înlocuiești conținutul fișierului JSON cu cel exportat și păstrezi `"uid": "water-quality"`.
4. Rulezi `docker compose restart grafana` și verifici.

## Commit și push

- Commit-uri mici, câte unul pentru fiecare lucru terminat. Mesajul spune ce s-a schimbat, de exemplu `Add edge-ai service with EWMA detector`.
- Înainte de push: **pull**. Dacă apar conflicte, nu apeși Continue până nu le rezolvi.
- Lucrăm direct pe `main` până decidem altfel.

## După un pas terminat

Actualizezi:
- [STATUS.md](STATUS.md): unde am rămas și ce urmează;
- [docs/JOURNAL.md](docs/JOURNAL.md): ce ai făcut și cum ai verificat;
- [docs/DECISIONS.md](docs/DECISIONS.md), dacă ai luat o decizie;
- [docs/TESTING.md](docs/TESTING.md), cu cum se testează noua funcționalitate;
- [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md), dacă ai rezultate.

## Dacă ai conflicte la Sync

1. Nu apeși Continue cu fișiere marcate „!”.
2. Deschizi fiecare fișier în conflict, alegi varianta corectă sau le combini, apoi salvezi.
3. Dacă nu ești sigur, rulezi `git merge --abort`, ca să revii la starea dinainte, și întrebi echipa.
