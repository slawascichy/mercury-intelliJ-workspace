Analiza importu 22 mln spraw (zadanie 257). Opis i wnioski: docs/przebieg-importu-22-mln.md

Dane wejsciowe:
  pipeline.log        log potoku z runnera (/work/logs/pipeline.log), czas UTC
  groups.csv          jedna grupa ladowania na wiersz (parse.py z logow load-work-*.log)
  batches.csv.gz      co 10. partia kazdej grupy (typ, czas parse i save w ms); rozpakuj: gunzip -k batches.csv.gz
  db-types.csv        liczba spraw na typ (po imporcie), db-sizes.csv rozmiary wierszy (probka 1% stron), db-refs.csv podsprawy na sprawe

Uruchomienie (Python 3 z matplotlib i numpy):
  1. logi load-*.log z /work/logs umiesc w data/logs obok skryptow, a pipeline.log w data/logs/pipeline.log
  2. python parse.py          -> groups.csv, batches.csv
  3. python analyze257.py     -> out/*.png, out/metrics.json, out/model-params.json
Wyniki liczbowe z przebiegu 2026-11-29: metrics.json, model-params.json (koszt ms na sprawe wg warstwy i typu).
