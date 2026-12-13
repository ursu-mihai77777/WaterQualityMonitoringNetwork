# E5 — costul detecției la edge (generat de experiments/cost.py)

20000 citiri / ferestre, un nod, după 200 de rulări de încălzire.

| componentă | median_us | p95_us | p99_us | mean_us |
|---|---|---|---|---|
| Praguri + EWMA (3 metrici) | 7.6 | 15.3 | 41.7 | 9.9 |
| Autoencoder int8 (LiteRT) | 46.4 | 96.1 | 208.6 | 57.9 |
| Autoencoder float (numpy) | 40.0 | 74.2 | 145.8 | 47.5 |

- parametri autoencoder: 4484; fișier int8: 10.5 KB; ponderi float: 19.4 KB
- memorie proces (max RSS): 80 MB start → 80 MB după baseline → 89 MB după încărcare LiteRT int8
- acord decizie int8 vs float: 99.82%
- cost total per citire (baseline + AE int8, medie): 68 µs → 14765 citiri/s pe un nucleu
- la o citire / 5 s per nod: ~73825 noduri pe un nucleu; estimare conservatoare Raspberry Pi (×10 mai lent): ~7383 noduri
