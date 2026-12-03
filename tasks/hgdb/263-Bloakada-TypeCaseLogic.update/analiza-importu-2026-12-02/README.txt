Analiza trzeciego importu 22 mln spraw (zadanie 263, 2-3.12.2026, 3.0.4.65). Opis i wnioski: docs/2026-12-03-przebieg-importu-22-mln.md

Dane wejsciowe:
  data/logs/               logi z runnera (/work/logs): load-work-*.log, pipeline.log, convert-*.log, create-groups-*.log, build-index.log
  groups.csv, batches.csv  jedna grupa ladowania na wiersz i co 10. partia (parse.py z data/logs)
  mem-full.log             pamiec kontenerow wezlow co 5 min i restarty (zapis na masterze w czasie importu)
  vers.csv, types-time.csv wersje typow i czasy ich utworzenia (zapytania do bazy po imporcie)
  db-types.csv, idx-types.txt, missing-in-index.txt  liczba spraw na typ w bazie i w indeksie oraz 19 spraw bez dokumentu w indeksie
  bench-lc-report*.txt     wynik bench-lucene.sh calibrate (te same 41 zapytan co w poprzednich pomiarach)
  pg-*.txt, pg-*.json, nodes.txt, balance.txt  ustawienia PostgreSQL, powod zabicia kontenera (OOMKilled), bledy, bilans

Uruchomienie (Python 3 z matplotlib):
  1. python parse.py          -> groups.csv, batches.csv (z data/logs)
  2. python analyze-full.py   -> out/*.png, out/metrics.json (wykresy kopiowane do docs/img)
Porownanie z poprzednimi importami czyta pliki z ../analiza-importu-2026-12-01 i z tasks/hgdb/257-.../analiza-importu.
