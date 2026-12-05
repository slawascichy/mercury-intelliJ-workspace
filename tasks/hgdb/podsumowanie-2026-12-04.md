# Podsumowanie 2026-12-04

Dzień upłynął na zadaniach **263** i **257**: raport czwartego importu (3.0.4.68), sprawdzenie poprawek z `hgdb-263b`, wydanie i wdrożenie 3.0.4.70 na klaster, start piątego importu 22 mln, nowe obserwacje i założenie zadania **267**. Rano 5.12 ocena importu i naprawa weryfikacji końcowej potoku. Commity, PR i merge robi autor.

## Zrobione 4.12

- **Raport czwartego importu (3.0.4.68):** `docs/2026-12-04-przebieg-importu-22-mln.md` z porównaniem do trzech poprzednich importów, sześć wykresów w `docs/img/import-22m-2026-12-04-*.png`, link w `README.md`. Wnioski: okno ładowania 6,38 h wobec 6,06 h (+5%), 190 wersji typów, 675 odrzuconych (`CrsInitCase`), 25 braków w indeksie, węzeł 1 z 1 trafieniem po `GOTOWE`, `DIFFERENT_RESULTS` 41/41. W raporcie z 3.12 dopisany podrozdział o powrocie do domyślnych parametrów PostgreSQL (`ALTER SYSTEM RESET` 9 parametrów, `max_connections` 400).
- **`synchronized` w `CaseBusiness`:** wyjaśnione, co naprawia (zbiór podtypów typu iterowany i modyfikowany z puli wątków w `extractSubType`, `ConcurrentModificationException` i `rollback-only`).
- **`SrvTest` na `hgdb-263b`:** zielony (6 scenariuszy: `migrationScenario`, `caseLobPropertyScenario`, `declaredTypeScenario`, `reducedParamsScenario`, `forceAddPK`, `updateCasesParams`). Pierwsze uruchomienie padło, bo Terracotta nie działała (porty 9510 i 51616; infrastrukturę startuje autor, więc sprawdzam porty i proszę). Test jest jednowątkowy, więc nie dowodzi samej synchronizacji.
- **Obserwacje 235–240 w `docs/obserwacje.md`:** 235 odczyty na sprawę, 236 odpowiedź `saveList` (ok. 40% odczytów), 237 `ConcurrentModification` w `extractSubType` (poprawka na `hgdb-263b`), 238 partia `FSMServiceOrder` 4,4 s, 239 `GOTOWE` mimo węzła z 1 trafieniem, 240 braki w indeksie (45, 19, 25). Wpis 241 dopisany omyłkowo (znany, obsłużony wyścig `igo_di_sources_pkey`) usunięty na prośbę autora.
- **Logowanie budowy indeksu sprawdzone lokalnie** (korekta moich wcześniejszych twierdzeń): `logback.xml` pakietu 3.0.4.70 kieruje wszystko do `../logs/mercury-cmd.log` na `INFO`, rotacja co 1 MB, jedna kopia (`maxIndex=1`), więc w godzinnej budowie wcześniejsze błędy dokumentów znikają. Komunikat `Log4j2 could not find a logging implementation` to niewinny szum (`log4j-api` bez implementacji). Poprawione w obserwacji 240 i w raportach 3.12 i 4.12. Do diagnozy wystarczy podmiana `logback.xml` w podzie runnera (większa rotacja albo osobny plik `ERROR`), bez przebudowy jara.
- **Analiza kodu budowy indeksu (tylko odczyt):** ścieżki cichej utraty dokumentów w `MLuceneIndexerSupport.addAllDocuments` i `LuceneIndexFullBuilderThread.call`: wyjątek na obiekcie (licznik, akcja kończy się „bez błędów”), `doc == null` pomijany bez śladu, błąd strony powoduje `return 0` i porzucenie reszty stron wątku; `CaseDAO.findAllForDump` (`loadIdsForDump` plus `findByIdList` bez porównania liczby wyników z liczbą identyfikatorów).
- **Zadanie 267 „Optymalizacja zwrotki metody `saveList`”:** utworzony katalog `tasks/hgdb/267-Optymalizacja-zwrotki-metody-saveList/` z `TASK.md` (cel, dane JFR: 17 s ok. 40% na budowanie odpowiedzi, 6 s `flush`, `CaseDAO.find` 3,1 + 1,0 s, `TypeCodeDAO.find` 1,9 s; kierunki: dyrektywa „bez wyniku”, tańszy wynik z pamięci, wspólny cache odczytów, zgodność wsteczna i tłumaczenia OpenAPI; baseline z 3.0.4.68). Adres zgłoszenia (`.../issues/267`) założony, nie sprawdzony; gałąź `hgdb-267` nie istnieje.
- **Zadanie 257:** `raport-koncowy-257.md` częściowo uzupełniony (status, sekcje 1, 2, 3, 5, 9, źródła). Brakuje: sekcja 4 (czasy per zapytanie na `node1`, współbieżność), sekcja 6 (wykres Ehcache z dwoma serwerami), sekcja 7 (`CostOptimizer`, `maxHits`), warunki pomiaru, porównanie z Lucene 7.5 na tych samych 22 mln, wyjaśnienie `DIFFERENT_RESULTS`, tabela trafień per zapytanie. Wymaga nowego indeksu i wolnego klastra.
- **Wydanie 3.0.4.70:** autor zrobił wydania lokalne `mercury` 3.0.4.70 (z poprawkami `hgdb-263b`; PR i merge `hgdb-263b` w tym samym czasie) i `mercury-cmd` 3.1.4.50. `mercury-docker` podbity do 3.0.4.70 (14 plików, `set-versions.sh`; `HGDB_VERSION` w `mercury-3.0/Dockerfile` to `3.0.4.70.POSTGRESQL.20261204`), pakiety wysłane do repozytorium raw, obrazy zbudowane i wypchnięte do `nexus.scisoftware.local:5000`. Wypychanie przerwała awaria sieci; `build-and-push-images.sh --no-build` dokończył. Dane logowania do Nexusa tylko jako zmienne środowiskowe w poleceniach, nigdzie zapisane.
- **Wdrożenie 3.0.4.70 na klaster:** `kubectl set image` na `mercury-node1`, `-node2`, `-node3` (node1 pierwszy, bez `helm upgrade`); indeksy z poprzedniego importu widoczne na wszystkich węzłach (21 992 584).
- **Czyszczenie klastra i start piątego importu:** kopia schematu (`schema-1204.sql`), skalowanie węzłów do 0, `wipe-mercury-db.sql` (dwukrotnie, bo pierwsze uruchomienie trafiło w kończące się pody), restart Terracotty (`ehcache-nodeN`), usunięcie `index/Case` na wolumenach NFS, skalowanie do 1, `reset`, `setup`, `preflight`, start w `screen lu2hgdb` o 16:18:12 UTC z ważnym tokenem klienta. Parametry jak poprzednio (`THREADS=6`, `CONVERT_THREADS=8`, `CHUNKS=11`, `DO_INDEX=1`).

## Wynik piątego importu (3.0.4.70)

Pełny raport: `docs/2026-12-05-przebieg-importu-22-mln.md` (porównanie z czterema poprzednimi, sześć wykresów, dane w `tasks/hgdb/263-Bloakada-TypeCaseLogic.update/analiza-importu-2026-12-04/`).

- Okno ładowania **6,38 h**, jak w 3.0.4.68; `GOTOWE` po 7 h 40 min (23:58:09). Bez zmiany także koszt sprawy (`L0` 14,5, `R` 16,0 ms).
- **0 partii zapisanych sprawa po sprawie poza `CrsInitCase`** (poprzednio 4: `FsmAgreement` 2, `FsmTeam`, `FSMServiceOrder`), co zgadza się z poprawką `ConcurrentModification`; to korelacja, logów serwera nie ma.
- Bilans: 21 992 609 załadowanych, **674 odrzuconych** (wszystkie `CrsInitCase`), relacje 6 904 591, 181 wersji typów w 92 typach (poprzednio 190), 1 błąd `igo_di_sources_pkey`, 0 restartów, pamięć węzłów max 5,55 GB.
- Indeks: 3656 s, 21 992 578 dokumentów, **32 braki** (`FsmGpsPosition` 12, `CrsService` 8, `Offer` 4, `FsmService` 4, 4 pojedyncze); **zbiory braków z trzech importów (19, 25, 32) nie mają wspólnego identyfikatora**, więc nie zależą od danych sprawy.

## Rano 5.12: weryfikacja i naprawa potoku

- `pipeline.sh verify` zaraz po `GOTOWE` (4.12 23:58) i ponownie 5.12 10:58: węzły 1 i 2 21 992 578, **węzeł 3 zwraca 1 trafienie** przez ponad 11 godzin. Hipoteza „weryfikacja biegnie za wcześnie” upadła.
- Log i dyski węzła 3: bez błędów, bez zmiany roli Lucene (SLAVE od początku); pliki indeksu takie same jak po kopiowaniu (101 plików, `segments_1`), węzły 1 i 2 zrobiły commit jako MASTER (`segments_3`). W kodzie `NodeStatusMonitor` ani `LuceneReaderPool` nie znalazłem wyjaśnienia (puli czytnika odświeżanej `openIfChanged` co 1 s i po `markChanged`).
- Po zapytaniach z `cacheUsage=NONE` węzeł 3 zwraca 21 992 578, a po nich także zwykły `verify`, bez zmiany plików. Przyczyna resetu niezbadana (przypuszczenie: stan czytnika albo pamięć podręczna wyszukiwania).
- **Zmiana w `mercury-cmd`** (`mercury-lu2hgdb/cluster/pipeline.sh`, `lu2hgdb-full.sh`; obserwacja 241 ✅): `verify` wysyła zapytanie z `cacheUsage=REFRESH` i `cache.refresh.layers=LUCENE`, przyjmuje oczekiwaną liczbę spraw, przy wyniku niższym o więcej niż 0,1% (`VERIFY_TOLERANCE_PPM=1000`; próg pokrywa znane braki) kończy kodem 1, a `lu2hgdb-full.sh` nie ogłasza `GOTOWE`. Sprawdzone w podzie na kopii skryptu (kod 0 i 1). **Nie testowane na pełnym przebiegu potoku i nieskopiowane na master** (`~/lu2hgdb-run/bin`).

## Otwarte

- **Przyczyna 1 trafienia na węźle 3** (trzeci import z rzędu, za każdym razem inny węzeł: 65 węzeł 3, 68 węzeł 1, 70 węzeł 3) i to, czy zwykłe zapytania użytkowników dostają 1 trafienie z takiego węzła (obserwacje 239, 241).
- **Braki w indeksie (19, 25, 32, rozłączne zbiory):** diagnoza przez dwukrotną budowę z powiększonym logiem w podzie i porównanie zbiorów; sprawdzenie `findByIdList` (rozmiar wobec liczby identyfikatorów), `doc == null` i błędów stron.
- **`DIFFERENT_RESULTS` 41/41:** niewyjaśnione; `bench-lucene.sh calibrate` na tym indeksie nie uruchomiony.
- **Raport końcowy 257:** pomiary per zapytanie na `node1`, wykres Ehcache z dwoma serwerami, wnioski o `CostOptimizer`/`maxHits`.
- **Zadanie 267:** potwierdzić numer zgłoszenia, założyć gałąź `hgdb-267` przed zmianami kodu, zmierzyć baseline.
- **Czas importu 5% gorszy niż w 3.0.4.65** (6,38 h wobec 6,06 h) dalej bez wyjaśnienia (domyślne parametry PostgreSQL, `synchronous_commit=on`).
- **Niezatwierdzone zmiany:**
  - workspace: `README.md`, `docs/2026-12-03-…`, `docs/2026-12-04-…`, `docs/2026-12-05-…`, `docs/img/import-22m-2026-12-05-*.png`, `docs/obserwacje.md` (wiersz 240 poprawiony, 241 dopisany), `tasks/hgdb/267-…/`, `raport-koncowy-257.md`, `analiza-importu-2026-12-03/` i `-04/`, te dwa pliki (podsumowanie i plan),
  - `mercury-docker`: 14 plików z podbiciem do 3.0.4.70,
  - `mercury-cmd`: `pipeline.sh`, `lu2hgdb-full.sh`; lokalnie zmieniony `minor_version.txt` (nie ruszany).
- Pliki `docs/ibmbob/` i `docs/opinia_ibmbob.md` w workspace nie pochodzą z tej pracy.
