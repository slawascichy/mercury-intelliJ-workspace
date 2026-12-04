# Podsumowanie 2026-12-03

Dzień upłynął na zadaniu **263** („Blokada `TypeCaseLogic.update`”): ocena importu na 3.0.4.65, odczyty na odwołaniach do podspraw po stronie serwera, zmiana zapisu historii, zamknięcie zadania (rytuał) i start kolejnego pełnego importu 22 mln na 3.0.4.68. Commity, PR i merge robi autor.

## Zrobione

- **Przywrócenie domyślnych parametrów PostgreSQL** (`ALTER SYSTEM RESET` dla 9 parametrów, restart): baza i węzły bez błędów, `cases=21989888`. Powód: dostrojenie nie dało zysku w próbce, a po `shared_buffers` 2 GB i `max_wal_size` 16 GB kontener `postgres-db` zginął (`OOMKilled`, import 2–3.12).
- **Ładowarka (`mercury-cmd`, `Lu2HgdbLoad`):** błędy bazy zwrócone przez serwer (`CannotCreateTransactionException`, `JDBCConnectionException`, `terminating connection` i in.) traktowane jak problem z połączeniem (do 12 prób, ok. 5 min), po 20 odrzuceniach z rzędu partia się przerywa, komunikat odrzucenia do 1500 znaków. Weszło do `mercury-cmd` 3.1.4.47–49.
- **Odwołania do podspraw po stronie serwera (`mercury` 3.0.4.66–67):**
  - 3.0.4.66: cache podtypu `(typeId, fieldName)` w `SubTypeDAO`, podtyp ze zbioru podtypów typu, kod typu odwołania bez wczytywania encji (`findTypeCode`).
  - 3.0.4.67: kody typów odwołań jednym zapytaniem `IN` przed `addParams`, referencje istniejącej sprawy nadrzędnej jednym zapytaniem.
  - Zapytań na sprawę (próbka 48 zapisów `FsmAgreement`, `node1`), 3.0.4.65 → 3.0.4.67: `igo_adm_users` 55 → 12, `igo_da_typesubs` 11 → 0,4, `igo_da_types` 17,5 → 5,3, `igo_da_typecode` 17 → 4,6, `igo_da_cases` 15 → 7,0, `igo_da_case2subs` 12 → 4,1. Czas partii 16 spraw na jednym wątku bez zmiany (ok. 500–550 ms).
- **Historia (`mercury-lib` 3.0.4.34, `mercury` 3.0.4.68):** pięć kolekcji w `Case` (`historyStream`, `history`, `comments`, `quickTasks`, `documents`) tylko do odczytu (`insertable=false, updatable=false`), `Case.fullCopyTo(target, withCollections)`, brak kopiowania i synchronizacji zbiorów historii w `CaseBusiness` i `CaseLogicHelperService`. Test `checkHistorySurvivesUpdate` w `DeclaredTypeScenario` (przed zmianą i po niej `SrvTest` zielony). Pomiar na `node1` (3.0.4.68): `igo_da_cases` 7,0 (bez zmiany), tabele historii, komentarzy, zadań i dokumentów bez odczytów, czas partii bez zmiany.
- **Przegląd blokad JVM wokół operacji bazodanowych** (obserwacja 230): wszystkie użycia `LockGeneratorUtils.generateLock` sprawdzone. Jedyne odwrócenie blokad poza naprawionym `TypeCaseLogic.update`: `PoiServerLoader.saveSavedValue`. Poprawione na gałęzi `hgdb-263b` (`SavedValueLogic.saveSavedValue` przez `getOrCreate`, bez `synchronized` w `PoiServerLoader`). Kompiluje się, testów nie uruchamiano.
- **Błąd z 3.0.4.66 znaleziony na klastrze i poprawiony na `hgdb-263b`:** `ConcurrentModificationException` w `CaseBusiness.findPersistedSubTypeOnType` (referencje z listy są przetwarzane w puli wątków, a `extractSubType` iteruje po zbiorze podtypów typu i dopisuje do niego bez synchronizacji). Skutek: 12 błędów `rollback-only` na node1 i jedna partia zapisana sprawa po sprawie. Poprawka: cztery bloki `synchronized (currentType)` w pamięci, bez zapytań do bazy w środku. Kompiluje się, testów nie uruchamiano, **na klastrze nie jest wdrożona**.
- **Wydania i obrazy:** `mercury` 3.0.4.66, .67, .68, `mercury-lib` 3.0.4.34, `mercury-cmd` 3.1.4.47–49, obrazy w Nexusie; `mercury-docker` podbity do 3.0.4.68. Wszystkie trzy węzły klastra na 3.0.4.68 (node2 i node3 były na .65).
- **Obserwacje:** 233 oznaczona ✅ (wersje typów jako nadzbiór, 183 wersje zamiast 1994), 230 oznaczona ✅ z adnotacją o `PoiServerLoader` (do wdrożenia w kolejnym wydaniu). 229 i 234 bez zmian.
- **Zamknięcie zadania 263 (rytuał):** autor zrobił commity, PR (`mercury` #265, `mercury-lib` #47, `mercury-cmd` #24, `mercury-docker` #21) i merge; `git pull` w repozytoriach po stronie Claude: aktualne, gałęzi `hgdb-263` lokalnie już nie ma.
- **Zadanie 257:** szkielet raportu końcowego `tasks/hgdb/257-*/raport-koncowy-257.md` (miejsca do uzupełnienia oznaczone **[DO UZUPEŁNIENIA]**).
- **Czyszczenie klastra i start importu 22 mln na 3.0.4.68:** kopia schematu, `TRUNCATE` (`wipe-mercury-db.sql`), restart Terracotty, usunięcie `index/Case` na wolumenach NFS, `lu2hgdb-run` 3.1.4.49 na masterze, `reset`, `setup`, `preflight` (jedyna uwaga: L2 Hibernate nie wyłączony, tak jak w poprzednich importach). Parametry: `THREADS=6`, `CONVERT_THREADS=8`, `CHUNKS=11`, `DO_INDEX=1`. Start 16:00:37 czasu mastera (`screen lu2hgdb`, wyjście w `~/lu2hgdb-run/run-full-1203.out`).

## Import 22 mln na 3.0.4.68 (stan 19:16 czasu mastera)

- Załadowano 7 826 021 z ok. 22 028 880 (35,5%), 0 odrzuconych, węzły bez restartów i bez pełnych GC.
- Warstwy `L0`, `L1`, `L2` gotowe (ok. 18:27), ładowana jest warstwa `R`. Tempo z 15 min: 1229 spraw/s (o 19:00 było 446/s, w trakcie dnia 1292/s). Szacunek skryptu do końca ładowania: 5 h 17 min – 5 h 56 min.
- Obserwacja o 19:00: ładowarki node1 i node3 siedziały na `FSMServiceOrder` (zapis partii 40 spraw ok. 4,3–4,5 s przy niskim CPU, node2 na lżejszych typach ok. 0,5 s). W poprzednim imporcie ta partia trwała średnio 5,4 s (4,5 s teraz), więc to nie regresja. Po 19:00 tempo wróciło.
- JFR z `node1` (72 s, 169 tys. odczytów z PostgreSQL, 43 s czekania w sumie): ok. 17 s idzie na budowanie wyniku `saveList` (`transform2MrcObject`: `findFirstReferenceByParentCaseIdAndFieldName`, `findByIdList`, `MQuery.execute`), czyli na odpowiedź, którą ładowarka odrzuca; 6 s na `flush` przy `insert`; 3,1 + 1,0 s `CaseDAO.find`; 1,9 s `TypeCodeDAO.find`. Blokad monitorów (`JavaMonitorEnter`) brak. Plik: scratchpad `t263/a1d.jfr`, analizator `jfrtime.py`.

## Otwarte

- **Wdrożenie poprawek z `hgdb-263b`** (`ConcurrentModification`, `PoiServerLoader`): niewydane, niezatwierdzone, bez testów (`SrvTest` po zmianach nie był uruchamiany).
- **Koszt budowania odpowiedzi `saveList`** (ok. 40% czasu odczytów z bazy na `node1`): do osobnego zadania (dyrektywa „bez wyniku” albo tańszy wynik z danych w pamięci). Autor woli optymalizować całą funkcjonalność, nie tylko import.
- **Pozostały koszt odwołań:** po 12 odczytów `igo_adm_users` i `igo_da_groupcases` na sprawę, `igo_da_types` 5,3, `igo_da_typecode` 4,6; efekt przy 6 wątkach i obciążonej bazie niezmierzony.
- **Przyczyna braków w indeksie** (45 → 19 spraw), brak przeładowania indeksu na węźle 3 przy `GOTOWE` w imporcie 3.0.4.65, **`DIFFERENT_RESULTS` 41/41:** niezbadane.
- **Dokumentacja 263:** zapis powrotu do domyślnych parametrów PostgreSQL w `docs/2026-12-03-przebieg-importu-22-mln.md` i planie; nowe obserwacje do `docs/obserwacje.md` (po 12 odczytów `igo_adm_users`/`igo_da_groupcases`, koszt odpowiedzi `saveList`, `ConcurrentModification` w `extractSubType`) niedopisane.
- **Niezatwierdzone zmiany w workspace:** `TASK.md` zadania 263, `docs/obserwacje.md`, `raport-koncowy-257.md`, te pliki (podsumowanie i plan).
- Lokalnie zmodyfikowany `minor_version.txt` w `mercury`, `mercury-lib`, `mercury-cmd` (nie ruszany).
