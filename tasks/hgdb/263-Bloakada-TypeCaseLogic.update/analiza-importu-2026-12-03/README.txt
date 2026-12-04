Analiza czwartego importu 22 mln spraw (zadanie 263, 3-4.12.2026, 3.0.4.68). Opis i wnioski: docs/2026-12-04-przebieg-importu-22-mln.md
(Katalog nosi date zalozenia; dotyczy importu rozpoczetego 3.12 o 16:00 UTC.)

Dane wejsciowe: jak w ../analiza-importu-2026-12-02/README.txt (data/logs, groups.csv, batches.csv, mem-full.log, vers.csv, types-time.csv,
db-types.csv, idx-types.txt, missing-in-index.txt, missing-by-type.txt, bench-lc-report.txt, pg-*.txt, nodes.txt, balance.txt).
Uruchomienie: py -3.12 parse.py ; py -3.12 analyze-full.py  -> out/*.png, out/metrics.json (wykresy kopiowane do docs/img)
