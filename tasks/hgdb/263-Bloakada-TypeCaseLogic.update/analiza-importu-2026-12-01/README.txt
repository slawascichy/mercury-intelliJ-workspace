Analiza ponownego importu 22 mln spraw (zadanie 263, 1-2.12.2026). Opis i wnioski: docs/2026-12-01-przebieg-importu-22-mln.md

Dane wejsciowe:
  data/logs/          logi z runnera (/work/logs): load-work-*.log, pipeline.log, convert-*.log, verify.log, build-index.log
  groups.csv          jedna grupa ladowania na wiersz (parse.py)
  batches.csv         co 10. partia kazdej grupy (typ, czas parse i save w ms)
  vers.csv            nazwa|wersja|pola kazdej wersji typu po imporcie (verdiff.sql: klasyfikacja przejsc)
  types-time.csv      nazwa|wersja|from_date wersji typow (narastanie w czasie)

Uruchomienie (Python 3 z matplotlib):
  1. python parse.py         -> groups.csv, batches.csv (z data/logs)
  2. python analyze263.py    -> out/*.png, out/metrics.json (wykresy kopiowane do docs/img)
Porownanie z poprzednim importem czyta batches.csv.gz i vers.csv z tasks/hgdb/257-.../analiza-importu/.
