# Podsumowanie 2026-12-09

Dzień: zamknięcie zadania **272** (PR i merge: `mercury` #274, `mercury-lib` #49), wydania 3.0.4.84–3.0.4.88 wdrażane na klaster, pomiar `codefields`, obserwacje 246/247/251/254/263, artykuły o czterech testerach zapytań. Praca nad poprawkami poszła na gałąź `hgdb-273` (`mercury`, `mercury-docker`, `mercury-cmd`).

## Grupowanie: `codefields`

- Pomiar na klastrze (22 mln spraw, `mrc_status, count(1)`, 2000–2026, `percent=50`): **27–29 s → 1,4 s**, ten sam wynik. Pułapka pomiaru: pamięć podręczna wyników zapytań ignoruje `cacheUsage=NONE`, więc zapytanie trzeba różnicować (koniec zakresu −1 ms).
- `lucene.query.groupby.codefields=mrc_status` ustawione na stałe w `lucene.properties` (`mercury-srv`, `mercury-ws-server`, `mercury-docker`, `mercury-cmd`); w klastrze działa od 3.0.4.84.
- Wynik wstawiony do artykułów (Group By Tester oraz podsekcja „Wydajność grupowania” w `Lucene_queries`).

## Obserwacje

- **246 ✅** `findByIdList`, 100 identyfikatorów w losowej kolejności: kolejność zgodna z żądaniem na `node1/2/3`, odpowiedzi identyczne.
- **247 (częściowo):** na ścieżkach planu (`searchByQuery`, `groupByQuery`, także `nested.batch=false`) utraty nie odtworzono (3493 rodziców, suma przedziałów równa całości). Ścieżka `CaseIndexer.addParameter2QueryClause` (wyszukiwanie po parametrach) miała realny limit 1000 kluczy; poprawka w `LuceneJoinUtil` (porcje po 1000 w zagnieżdżonych klauzulach `SHOULD`, błąd powyżej 1 024 000 wartości). **Niezweryfikowana, niezacommitowana.**
- **251 ✅** groupBy kończy się błędem „Agregacja przerwana: trafień N, a limit … to M” zamiast cichego obcięcia. Droga do przyczyny: heurystyka `>= limit` (wycofana), potem logi DEBUG: obcięcie zgłoszone na węźle części zdalnej nie wracało do węzła zlecającego. Poprawka w `PlanRowsPart`/`ParallelPlanExecutor` (3.0.4.88), sprawdzona na klastrze (`aggregate=false`, części zdalne). Testy `LuceneTruncationTest` (6).
- **254 ✅** `trunc(…, HH/HD/MI/SS)` daje `DATE_LONG`, więc etykieta ma godzinę (`21-02-2026 12:00:00 Z`). Test `DateTruncMethodTest`.
- **263 ✅** `-XX:+ExitOnOutOfMemoryError` w `setenv.sh` (potwierdzone w procesie Tomcata); `maxgroups` i sonda liveness bez zmian (decyzja autora).
- **260:** runner do przemyślenia (`mercury-cmd` to głównie narzędzia lokalnej obsługi węzła).

## Wydania i wdrożenia (klaster, `kubectl set image`)

3.0.4.84 (`isTruncationAnError`, `codefields` w pliku) → .85 (godzina `HH`, błąd agregacji w ścieżce lokalnej) → .86 (rejestracja po scaleniu) → .87 (logi DEBUG części) → **.88 (przenoszenie obcięcia z części zdalnych)**. Obraz `mercury-hgdb-3.0.4.88` w Nexusie; `node1–3` na 3.0.4.88; brak nadpisań w `com_system_settings` ani zmienionych poziomów loggerów.

## Dokumentacja (`docusaurus-hgdb`, zacommitowana, publikacja z 3.0.5.1)

Artykuły en + pl w `010_GUI_Application_overview/`: `003_Query_tester`, `004_Group_by_tester`, `005_Date_metric_tester`, `006_Field_metric_tester`; `index.mdx` wymienia testery i ustawienia systemu; linki pomocy czterech testerów przełączone w `mercury-ui-help.properties` (zacommitowane w `hgdb-273`).

## Stan na koniec dnia

- Klaster: **3.0.4.88**, `JAVA_OPTS=-Dmercury.query.parallel.remote.percent=50` bez zmian.
- **Niezacommitowane:** `LuceneJoinUtil.java` (247) w `mercury` (`hgdb-273`); `docs/obserwacje.md` w workspace.
- Gałąź `hgdb-273` nie jest jeszcze zmergowana: linki pomocy w panelach działają dopiero po wydaniu i publikacji artykułów (3.0.5.1).
- Nexus: dane logowania nie są zapisane, trzeba je podać przy następnym wdrożeniu.

## Otwarte (na jutro)

Zobacz `plan-2026-12-10.md`.
