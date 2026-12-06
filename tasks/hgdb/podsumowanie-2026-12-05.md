# Podsumowanie 2026-12-05

Dzień upłynął na zadaniach **257** (zamknięcie) i **267** (optymalizacja zwrotki `saveList` i budowy wyniku). Wieczorem wdrożono 3.0.4.74 na cały klaster, wyczyszczono bazę i indeksy i ruszył szósty import 22 mln.

## Zrobione 5.12

- **Zadanie 257 zamknięte** (PR i merge robi autor): `raport-koncowy-257.md` uzupełniony (sekcje 4, 6, 7, wnioski o ETS, warunki, tabele per zapytanie, sformułowania o zgodności wyników). Test współbieżności na indeksie r3 (`LuceneConcurrencyPerfTest`) opisany w `stanowisko-wspolbieznosc-r3.md`.
- **Mercury-docker, Terracotta:** poprawiony adres klastra Ehcache w chartach i kompozycjach (lista hostów, jedna ścieżka `/clustered`), zatwierdzone (b4ffdbf). Test awarii aktywnego serwera opisany jako obserwacja 245 (osobne zadanie).
- **Obserwacje:** 241 rozszerzona o decyzję z 5.12 (może zniknąć po imporcie z poprawną weryfikacją), 245 dopisana, **246** dopisana (kolejność najwyższego poziomu wyniku `findByIdList` nie jest deterministyczna już w 3.0.4.70).
- **Zadanie 267, etap 1:** `MrcCaseResultSaver.saveCases` zwraca `null` bez budowania zwrotki przy `maxResults=0`. Import (`lu2hgdb-load`) ustawia `maxResults=0` domyślnie, więc zmiana nie wymaga zmian po stronie narzędzia.
- **Zadanie 267, etap 2 (cała budowa wyniku):**
  - Wsadowe ładowanie referencji i spraw zależnych (`SubCaseResultPrefetch`, `ICase2SubCaseDAO.findReferencesByParentCaseIdsAndFieldName`), przypisane do wątku, z zagnieżdżeniem.
  - Pierwsza wersja (3.0.4.72) zwracała listy spraw zależnych w całości (2828 zamiast 60 pozycji, 5,8 MB zamiast 202 kB) i w innej kolejności; wykryte porównaniem odpowiedzi, poprawione w 3.0.4.73 (partia tylko dla list do `Page.DEFAULT_PAGE_SIZE`, sortowanie rosnąco po id).
  - Poprawiony błąd: `decodeSubCaseList` zmieniał `context.setMaxResults(...)` w kontekście żądania (limit wyciekał do reszty żądania i innych wątków paczek); teraz zmieniana jest kopia kontekstu.
  - Usunięte sondowanie czekające `Thread.sleep` (40 ms i 15 ms) w pięciu klasach (`Cases2MrcListTransformer`, `MrcList2CasesTransformer`, `CasesParamsSaver`, `Case2SubCaseExtractor`, `Case2SubCaseTransfer`): blokujące `Future.get()`. Dolna granica opóźnienia 48 ms niezależnie od liczby spraw zniknęła.
  - `igo_da_groupcases` (większość skanów po zmianach) to nie N+1, lecz jedno wyszukiwanie po indeksie na wczytaną sprawę (złączenie `case → groupcase`); `putCaseObject` i `CacheRefresh.refreshAll` bez zmierzonego zysku, nie zmieniane.
- **Wyniki 3.0.4.74 (węzeł 1) wobec 3.0.4.70 (węzeł 2):**
  - skany tabel na wywołanie `findByIdList` (100 `FsmAgreement`): 1455 → 532 oraz 2018 → 1043,
  - opóźnienie odczytu: 1 sprawa 48 → 13 ms, 10 spraw 48 → 16 ms, 100 spraw 51 → 23–27 ms,
  - zapis (`CaseBusinessExtRest/save`, `dirty=true`, świeże sprawy): ok. 10–25 ms mniej na wywołanie (wynik orientacyjny, szum duży),
  - porównanie odpowiedzi (10 przypadków): równe po pominięciu kolejności tablic, kolejność w listach zagnieżdżonych identyczna.
- **Wydania lokalne:** `mercury` 3.0.4.71, .72, .73, .74 i `mercury-cmd` 3.1.4.51–54 (autor); `mercury-docker` podbity do 3.0.4.74 (`set-versions.sh`), pakiety i obraz `ibpm/mercury:mercury-hgdb-3.0.4.74` wysłane do Nexusa.
- **Klaster:** `mercury-node1` dostał 3.0.4.72 → .73 → .74 (pomiary), węzły 2 i 3 zostały na .70 jako odniesienie. Odstępstwa od chartu (Postgres na `hostPath`, obrazy przez `set image`) zapisane w pamięci.
- **Czyszczenie i start szóstego importu (22:54):** kopia schematu (`~/backup-mercury-db/schema-20261205.sql` na masterze), węzły do 0 i `set image` 3.0.4.74 na wszystkich trzech, `wipe-mercury-db.sql`, restart Terracotty (ACTIVE/PASSIVE), usunięcie `index/Case` na wolumenach (`Case.old-full` zostaje), start węzłów, `reset`, na masterze podmienione `lu2hgdb-full.sh` i `pipeline.sh` (wersje z poprawioną weryfikacją, także w podzie runnera). `preflight` wykazał jedną uwagę (brak wyłączonego L2 Hibernate), więc na trzech węzłach ustawiono `JAVA_OPTS=-Dhibernate.cache.use_second_level_cache=false -Dhibernate.cache.use_query_cache=false`; po tym 0 uwag. Import w `screen lu2hgdb` na masterze.

## Stan na koniec dnia

- Import 22 mln: start 22:54, na 23:01 prefaza (analiza indeksu źródłowego: 71 typów korzeni, 15 959 093 spraw korzeni, `DATE_RESCHEDULING=399`), załadowano 0 z ok. 22 028 880.
- Na węzłach 3.0.4.74 z dodatkowym `JAVA_OPTS` (do zdjęcia po imporcie).

## Otwarte

- **Wynik importu na 3.0.4.74:** czas okna ładowania wobec 6,38 h (3.0.4.70), liczba odrzuconych, indeks, weryfikacja trzech węzłów (wcześniej węzeł z 1 trafieniem w trzech importach z rzędu, obserwacje 239 i 241).
- **Obserwacja 241:** decyzja po imporcie (czy węzeł na `Case.old-full` się powtórzy).
- **Zamknięcie 267:** PR i merge `hgdb-267` (autor), skrócenie `TASK.md` do wniosków. Do sprawdzenia: czy `CaseBusinessExtRest/save` zwraca `dto` przy `maxResults=0` także na 3.0.4.74 (na 3.0.4.70 zwracał); zapisu testowego w trakcie importu nie wolno robić.
- **Zadanie 268:** przykładowe zapytania do `TASK.md` (po imporcie), pytania o CCRTO i zależność od 269.
- **Awaria Ehcache (obs. 245):** ponowne łączenie węzłów, lease, dołączanie zabitego serwera: osobne zadanie w `mercury-docker`.
- **Obserwacja 246:** gwarancja kolejności wyniku `findByIdList`.
- **Czas importu o ok. 5% gorszy niż w 3.0.4.65** (6,38 h wobec 6,06 h): nadal bez wyjaśnienia.
- **Niezatwierdzone zmiany (autor):** workspace: `docs/obserwacje.md` (wiersz 246), `tasks/hgdb/podsumowanie-2026-12-05.md`, `tasks/hgdb/plan-2026-12-06.md`; `mercury-lib`: `minor_version.txt` (nie ruszane dziś).
