Analiza piatego importu 22 mln spraw (zadanie 263/257, 4.12.2026, 3.0.4.70). Opis i wnioski: docs/2026-12-05-przebieg-importu-22-mln.md
(Katalog nosi date startu importu 4.12 16:18 UTC.)

Dane wejsciowe: jak w ../analiza-importu-2026-12-02/README.txt (data/logs, groups.csv, batches.csv, mem-full.log, vers.csv, types-time.csv,
db-types.csv, idx-types.txt, missing-in-index.txt, missing-by-type.txt, pg-*.txt, nodes.txt, balance.txt). Skrypt zbierajacy dane z mastera
i poda runnera: collect-1204.sh (Count.java i Ids.java z /work w podzie, zapytania do PostgreSQL). Uwagi:
  - vers.csv: nazwa|wersja|pola typu (zapytanie jak w analiza-importu-2026-12-01), types-time.csv: nazwa|wersja|from_date,
  - balance.txt: spraw | relacji case2subs | grupa-sprawy | typow (nazw) | wersji typow,
  - bench-lucene.sh calibrate dla tego indeksu nie byl uruchamiany (brak bench-lc-report.txt).
Uruchomienie: py -3.12 parse.py ; py -3.12 analyze-full.py  -> out/*.png, out/metrics.json (wykresy kopiowane do docs/img)
Porownanie z poprzednimi importami czyta pliki z ../analiza-importu-2026-12-03, -02, -01 i z tasks/hgdb/257-.../analiza-importu.
Zbiory brakujacych w indeksie identyfikatorow (missing-in-index.txt) sa rozlaczne z tymi z importow 3.0.4.65 i 3.0.4.68.
