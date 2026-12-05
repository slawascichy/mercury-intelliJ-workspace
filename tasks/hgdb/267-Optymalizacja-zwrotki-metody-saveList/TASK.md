# [267] Optymalizacja zwrotki metody `saveList`

https://github.com/slawascichy/hgdb/issues/267

**Status (2026-12-04):** zadanie założone, analiza niezaczęta. Gałąź `hgdb-267` (w `mercury`, ewentualnie `mercury-lib`) do założenia przed pierwszą zmianą kodu. Powiązania: obserwacje 235, 236 i 238 w `docs/obserwacje.md`, zadanie 263 (import 22 mln spraw, pomiary), raport `docs/2026-12-04-przebieg-importu-22-mln.md`.

## Cel

Obniżyć koszt budowania **odpowiedzi** (zwrotki) metody `saveList`, bez pogorszenia zwykłej pracy serwera. Autor chce optymalizować całą funkcjonalność, a nie tylko import: zmiana ma pomagać zarówno zwykłym zapisom, jak i ładowarce `lu2hgdb-load`, która zwrotkę odrzuca.

## Dlaczego

Profil JFR z `node1` w czasie importu 22 mln spraw na 3.0.4.68 (3.12.2026 ok. 19:00 UTC, 72 s, `jdk.SocketRead`, 169 tys. odczytów z PostgreSQL, 43 s czekania łącznie):

- ok. **17 s (ok. 40% czasu odczytów z bazy)** idzie na budowanie wyniku `saveList`: `transform2MrcObject`, `findFirstReferenceByParentCaseIdAndFieldName`, `findByIdList`, `MQuery.execute`. To odpowiedź, którą ładowarka importu odrzuca,
- 6 s na `flush` przy `insert`, 3,1 + 1,0 s na `CaseDAO.find`, 1,9 s na `TypeCodeDAO.find`,
- blokad monitorów (`JavaMonitorEnter`) brak.

Do tego pozostałe odczyty na sprawę (próbka 48 zapisów `FsmAgreement` na `node1`, 3.0.4.67): po ok. 12 odczytów `igo_adm_users` i `igo_da_groupcases`, 5,3 `igo_da_types`, 4,6 `igo_da_typecode`, 7,0 `igo_da_cases`, 4,1 `igo_da_case2subs` (obserwacja 235).

Pełny import na 3.0.4.68 nie skrócił się mimo spadku liczby zapytań (okno ładowania 6,38 h wobec 6,06 h na 3.0.4.65), więc zysk z odczytów trzeba **mierzyć w pełnej skali** (6 wątków, trzy węzły), a nie na jednym wątku.

## Kierunki do rozważenia (przypuszczenia, nic nie zbadano)

1. Dyrektywa „bez wyniku” w żądaniu zapisu (ładowarka jej używa, zwykły klient nie musi).
2. Tańszy wynik budowany z danych, które serwer ma już w pamięci po zapisie (bez ponownych odczytów z bazy i bez `MQuery.execute`).
3. Wspólny bufor odczytów użytkowników, grup i typów w obrębie jednego `saveList` (obserwacja 235).
4. Niezmieniona zwrotka dla istniejących klientów (zgodność wsteczna API SOAP/REST; po zmianie `I*Action`/`I*ExtRest` sprawdzić tłumaczenia OpenAPI).

## Pomiar i kryterium sukcesu

- Punkt odniesienia: import 22 mln na 3.0.4.68 (okno ładowania 6,38 h, koszt sprawy `L0` 14,5 ms, `R` 16,1 ms) i profil JFR z 3.12 (skrypty `jfrtime.py`, `jfrsites.py`).
- Pomiary: liczba zapytań na sprawę (`pg_stat_user_tables`, `measure-l1.sh`), JFR na jednym węźle, potem pełny import.
- Zwykły zapis (`saveList` z wynikiem) ma zwracać to samo co dotąd; test porównawczy odpowiedzi przed i po zmianie.

## Do ustalenia

- Czy zwrotka ma zmienić się dla wszystkich klientów, czy tylko dla wywołań z dyrektywą.
- Zakres: `mercury` (serwis zapisu, `CaseBusiness`), `mercury-lib` (API/DTO), `hgdb-client-open` i `mercury-cmd` (ładowarka).
- Moment pomiaru w pełnej skali: klaster jest zajęty importem 3.0.4.70 (start 4.12 16:18 UTC), wolny po ok. 23:00 UTC i budowie indeksu.

## Analiza kodu (2026-12-05, gałąź `hgdb-267` w `mercury` założona z `master` 690de9e)

Droga zapisu i miejsce budowy zwrotki:

1. `CaseBusiness.saveList` (`mercury-srv`, `org.mercury.single.node.business.data`) wywołuje `SequenceIntervalHint.apply(context)`, potem `transformAndSaveWithTypeRetry` → `saveMrcCaseResults` → `saveDependecies` i `IMrcCaseResultSaver.saveCases`.
2. `MrcCaseResultSaver.saveCases` (`org.mercury.business.data.threads`, transakcja `REQUIRES_NEW`) zapisuje sprawy w wątkach (paczki po 100, najwyżej 5 wątków), a **na samym końcu** buduje zwrotkę: `return caseBusiness.transform2MrcList(context, result)` (linia 248). To jest koszt z profilu JFR (`transform2MrcObject`, `findFirstReferenceByParentCaseIdAndFieldName`, `findByIdList`, `MQuery.execute`), bo `transform2MrcList` przekształca zapisane sprawy z domyślną głębokością (`MAX_DEPTH` albo `context.getMaxDepthResult()`) przez `Cases2MrcListTransformer` (wątki).
3. Istniejące `Context.ignoreCaseHeaderInResponse` działa dopiero przy serializacji (`XMLVariableBuilder`, `DtoMrcDataUtils`), więc nie oszczędza budowy zwrotki.
4. Wzorzec dyrektywy żądania już jest: `SequenceIntervalHint` (zadanie 263) czyta właściwość `saveRequestContext.sequenceInterval` z `context.requestProperties`. Dyrektywę „bez wyniku” da się dodać tym samym sposobem (reuse), bez zmiany API SOAP/REST ani DTO.
5. Klienci, którzy zwrotkę odrzucają: `lu2hgdb-load` (`Lu2HgdbLoad`, wynik tylko drukowany przy `returnSaved` lub dla pierwszych 3 partii) i `mercury-transfer` (`TransferThread`, wynik niewykorzystany).
6. Przy pustej liście `saveCases` zwraca `null`, więc klienci już muszą znosić zwrotkę `null`.

Wniosek wstępny: najtańsza i najmniej ryzykowna zmiana to dyrektywa „bez wyniku” po stronie serwera (pominięcie `transform2MrcList` w `saveCases`, zwrot pustej listy lub `null`) z użyciem we wspomnianych dwóch klientach; zwykły zapis bez dyrektywy zostaje bez zmian. Tańszy wynik z pamięci dla zwykłych klientów to osobna, większa zmiana (zmienia zawartość odpowiedzi).

## Decyzja i zmiana (2026-12-05)

Autor wybrał wariant „oba, po kolei”: (1) tańsza zwrotka dla klientów, którzy jej nie chcą, (2) osobno tańszy wynik z pamięci dla wszystkich.

**Korekta pierwotnej propozycji:** nowa dyrektywa nie jest potrzebna. W całym API obowiązuje już konwencja `maxResults = 0` („klient nie chce obiektów w odpowiedzi”): akcje WS (`save`, `saveList`, `saveXML`, `saveListXML`) przy `maxResults=0` nie serializują wyniku, a `lu2hgdb-load` ustawia `maxResults=0` (opcja `--return-saved` to wyłącza). Mimo to serwer budował zwrotkę do końca (`transform2MrcList` w `saveCases`) i dopiero potem ją odrzucał. Zmiana wykorzystuje istniejący mechanizm, bez zmiany API, DTO ani tłumaczeń OpenAPI.

**Zmiana (etap 1, `mercury`, gałąź `hgdb-267`):** `MrcCaseResultSaver.saveCases` zwraca `null` bez budowania zwrotki, gdy `context.getMaxResults() == 0`. Bezpieczeństwo zwrotki `null`: `CaseBusiness.save` ma `if (mainEntityList != null)`, `saveList` przekazuje wynik dalej, akcje WS przy `maxResults=0` nie dotykają wyniku, `saveCases` już dziś zwraca `null` dla pustej listy, a ścieżka SLAVE→MASTER (`saveListInternal`) przenosi `null` w `WsStatusWithMrcListInternal`. Kompilacja `mercury-srv` przechodzi; testów nie uruchamiano.

**Pomiar (do zrobienia po czyszczeniu klastra):** import z `maxResults=0` na zmienionym serwerze wobec punktu odniesienia 3.0.4.70 (okno ładowania 6,38 h, `L0` 14,5 ms, `R` 16,0 ms). Oczekiwany zysk: do ok. 17 s z 43 s czekania na PostgreSQL w profilu JFR.

**Etap 2 (osobne zadanie):** tańszy wynik z pamięci dla zwykłych klientów (zmienia zawartość odpowiedzi; test porównawczy odpowiedzi przed i po).

## Zakres rozszerzony (2026-12-05)

Autor chce zoptymalizować **całą budowę wyniku** (`transform2MrcList` / `transform2MrcObject`), czyli także wyniki wyszukiwania (`findByIdList`, `findByGroupCaseIds`, `loadCaseHistoryTraces` i zwrotka zapisu), w tym samym zadaniu 267 (bez nowego zadania). Import i tak pójdzie z `maxResults=0`, ale celem jest mniejsza liczba zapytań do bazy.

Kandydaci (z czytania kodu, do potwierdzenia pomiarem):

1. N+1 w polach `SUBCASE` i listach spraw zależnych (`findFirstReferenceByParentCaseIdAndFieldName` + `caseLogic.find`; `findReferencesByParentCaseIdAndFieldName` + `findByIdList`): ładowanie wsadowe poziom po poziomie. Brak gotowej metody wsadowej w `ICase2SubCaseDAO`.
2. `Cases2MrcListTransformer`: sondowanie co 40 ms (`TRANSFORMER_MT_SLEEP_MS`) to stała dolna granica ok. 40 ms na wywołanie przy jednej paczce; osobna transakcja `readOnly` w wątku paczki.
3. `putCaseObject` do `caseObjectMapCache` także przy zapisie (zwykle bez odczytu).
4. `decodeSubCaseList` ustawia na stałe `context.setMaxResults(MercuryConfig.getQueryMaxHits())` (zmiana kontekstu wywołującego; po przekształceniu `maxResults=0` przestaje obowiązywać).
5. `CacheRefresh.refreshAll(context)` na końcu `saveCases` wymusza `REFRESH` wszystkich warstw dla zwrotki.

### Punkt odniesienia `findByIdList` (5.12.2026, klaster `mercury-cluster`, węzeł 1, 3.0.4.70, baza z próbką 1 024 224 spraw)

Skrypt `perf267.sh` (na masterze `~/lu2hgdb-run/`, parametry: typ, liczba spraw, węzeł; zmienne `OFFSET` i `MODE`): wywołuje `CaseBusinessExtRest/findByIdList` dla kolejnych, jeszcze niczytanych identyfikatorów i liczy przyrost `seq_scan + idx_scan` w `pg_stat_user_tables` (na wywołanie, po 2 s na odświeżenie liczników). Dla 100 spraw `FsmAgreement` z zagnieżdżonymi sprawami zależnymi (ok. 660–680 kB JSON):

| Tabela | skany na wywołanie |
|---|---|
| `igo_da_groupcases` | ok. 780 |
| `igo_da_case2subs` | ok. 305 |
| `igo_adm_users` | ok. 300 |
| `igo_da_cases` | ok. 200 |
| `igo_da_stores`, `igo_da_types`, `igo_di_typekinds` | po ok. 61–65 |
| `igo_da_typecode`, `igo_di_sources` | ok. 65 i 60 |
| **Razem** | **ok. 1670–1940** (ok. 19 na sprawę główną), czas 0,19–0,24 s |

Uwagi: wynik nie zależy od rozgrzania pamięci podręcznych (nowe identyfikatory), a `hibernate.default_batch_fetch_size=50` jest już włączone, więc skany `groupcases` i `users` nie pochodzą ze zwykłego N+1 na leniwych proxy; źródło trzeba ustalić (log instrukcji SQL z jednego wywołania). Wywołania z tym samym zestawem identyfikatorów dają 0–1 skan (pamięć podręczna odpowiedzi HTTP i warstwy L2), więc do pomiarów trzeba zawsze używać nowych identyfikatorów (`OFFSET`).

### Wykonano (2026-12-05, wydanie lokalne 3.0.4.72)

Log instrukcji SQL z jednego wywołania `findByIdList` (tymczasowe `log_statement=all`, potem `RESET`) pokazał: ok. 30 zapytań o referencje na 10 spraw głównych, wielokrotne ładowanie `typeparams` i `subtypes` (4×), a skany `igo_da_groupcases` są efektem złączeń, nie osobnymi zapytaniami.

Zmiany w `mercury` (gałąź `hgdb-267`):

1. **Wsadowe ładowanie referencji i spraw zależnych.** Nowa klasa `SubCaseResultPrefetch` (przypisana do wątku, `ThreadLocal`) zbiera sprawy jednej paczki (`Cases2MrcListTransformerCallable`) albo listy przekształcanej w jednym wątku (`transform2MrcListInSameThread`). Na pierwsze pytanie o pole ładuje referencje wszystkich spraw partii jednym zapytaniem (`ICase2SubCaseDAO.findReferencesByParentCaseIdsAndFieldName`, porcje po 500), a sprawy zależne jednym `findByIdList`. Sprawy zależne stają się rodzicami następnego poziomu, więc zagnieżdżenie też wchodzi do partii. Gdy cała partia jest w pamięci podręcznej obiektów, nie powstaje żadne zapytanie.
2. **Listy spraw zależnych** idą z partii tylko przy pustej liście albo gdy mieszczą się w limicie trafień (status `ALL`/`NULL`). Przy przekroczeniu limitu (`FRAGMENT`) działa dotychczasowa ścieżka.
3. **Poprawka błędu (punkt 4 kandydatów):** `decodeSubCaseList` zmieniał `context.setMaxResults(...)` w kontekście żądania, więc limit wyciekał do dalszej obsługi i do innych wątków paczek. Zmieniam teraz kopię kontekstu (`context.copy()`).

Nie zrobiono (do decyzji po pomiarze): sondowanie co 40 ms w `Cases2MrcListTransformer` (punkt 2), `putCaseObject` przy zapisie (3), `CacheRefresh.refreshAll` (5).

**Do zrobienia:** pomiar `perf267.sh` na nowych identyfikatorach (`OFFSET`) wobec punktu odniesienia powyżej oraz porównanie odpowiedzi przed i po (głębokość 1–8, puste referencje, brakujące sprawy zależne, listy ucięte limitem).

### Wynik pomiaru i porównanie odpowiedzi (2026-12-05, wydanie 3.0.4.73)

Wdrożenie: obraz `ibpm/mercury:mercury-hgdb-3.0.4.73` tylko na `mercury-node1`; `mercury-node2` i `mercury-node3` zostały na 3.0.4.70 jako punkt odniesienia (stan klastra: pamięć `klaster-reczne-odstepstwa-od-chartu`). Skrypty na masterze: `~/lu2hgdb-run/perf267.sh`, `cmp267.sh`, `cmp267-all.sh`; odpowiedzi w `~/cmp267`.

**Liczba skanów tabel PostgreSQL na wywołanie `findByIdList`** (100 spraw `FsmAgreement`, `REFRESH` na wszystkich warstwach, te same identyfikatory na obu węzłach):

| Zakres (offset) | 3.0.4.70 (node2) | 3.0.4.73 (node1) | Czas 70 → 73 |
|---|---|---|---|
| 2000 | 1455 | 532 | 0,14 → 0,06 s |
| 8000 | 2018 | 1043 | 0,23 → 0,11 s |

Zmniejszyły się skany `igo_adm_users` (ok. 260–320 → 10), `igo_da_case2subs` (ok. 300 → 19–91) i `igo_da_cases` (ok. 160–240 → 24–129). `igo_da_groupcases` (440–817 skanów) prawie się nie zmieniły i stanowią teraz większość reszty (do zbadania: zapytanie, które je generuje).

**Porównanie odpowiedzi 3.0.4.73 z 3.0.4.70** (te same identyfikatory; przypadki: `FsmAgreement` 100 przy głębokości domyślnej, 1, 2, 3 i 8; `SlmAddress` 100; `FSMServiceOrder` 50; trzy sprawy z listami 873–2828 pozycji; `FsmGpsPosition` 100 bez spraw zależnych; `maxResults=5`): po pominięciu kolejności tablic wszystkie odpowiedzi są równe, a kolejność w listach zagnieżdżonych jest identyczna (0 różnic na ponad 2000 list). Listy dłuższe niż jedna strona (60) zwracają, jak dotąd, pierwszą stronę.

**Odkryte po drodze:**
- Pierwsza wersja wsadowa (3.0.4.72) zwracała listy w całości (2828 zamiast 60 pozycji, 5,8 MB zamiast 202 kB) i w innej kolejności. Poprawione w 3.0.4.73 (partia tylko dla list do `Page.DEFAULT_PAGE_SIZE`, sortowanie rosnąco po id).
- Kolejność najwyższego poziomu wyniku nie jest deterministyczna już w 3.0.4.70: ten sam zestaw identyfikatorów dał inną kolejność na `mercury-node2` i `mercury-node3` (paczki liczone równolegle). To nie jest skutek zmiany; wymaga osobnej obserwacji, jeśli kolejność ma być gwarantowana.

### Skany `igo_da_groupcases` (2026-12-05, 3.0.4.73)

Log instrukcji SQL jednego wywołania `findByIdList` (100 `FsmAgreement`, `REFRESH` na wszystkich warstwach; tymczasowe `log_statement=all`, potem `RESET`, sprawdzone: `none`) pokazał **28 instrukcji** (w tym ActiveMQ, uwierzytelnianie i licznik statystyk), a po stronie wyniku:

| Tabela | Instrukcje | Uwagi |
|---|---|---|
| `igo_da_cases` (z `inner join igo_da_groupcases` i `left join igo_da_ktms`) | 4 | po jednej na poziom zagnieżdżenia, `where id in (...)` |
| `igo_da_case2subs` | 4 | wsadowe (`package_id in (...)` dla 100–332 rodziców) |
| `igo_da_types`, `igo_da_typeparameters`, `igo_da_typesubs`, `igo_da_stores` | po 4 | metadane typu ładowane na każdym poziomie (`REFRESH` omija pamięć L2) |
| `igo_adm_users`, `igo_di_sources` | po 2 | |

**Wniosek:** 440–775 skanów `igo_da_groupcases` to nie N+1. To jedno wyszukiwanie po indeksie na każdy wczytany wiersz sprawy (złączenie `case → groupcase`, 100 spraw głównych + sprawy zależne), więc licznik `pg_stat_user_tables` rośnie z liczbą wczytanych spraw, nie z liczbą instrukcji. Dalszej optymalizacji tu nie ma: sprawy są już ładowane wsadowo, a złączenie z grupą jest konieczne. Liczba instrukcji (28 na wywołanie) jest lepszą miarą niż liczba skanów tabel.

### Pozostałe punkty (2026-12-05, po 3.0.4.73)

**Punkt 2: sondowanie co 40 ms w `Cases2MrcListTransformer` — potwierdzone pomiarem, poprawione.** Opóźnienie `findByIdList` (REFRESH, `mercury-node2` na 3.0.4.70, 5 powtórzeń): 1 sprawa 48 ms, 10 spraw 49 ms, 100 spraw 51 ms, czyli stała dolna granica ok. 48 ms niezależnie od liczby spraw (pętla monitorująca czeka `Thread.sleep(40)` także wtedy, gdy paczka kończy się po kilku ms). Zmiana (gałąź `hgdb-267`): monitor zastąpiony blokującym `Future.get()` po kolejnych paczkach; usunięto `checkThreads`, `isDoneMap` i stałą `TRANSFORMER_MT_SLEEP_MS` tej klasy. Wynik i kolejność paczek bez zmian (`prepareResult` jak dotąd). Do sprawdzenia po wydaniu: `lat267.sh` powinno dać kilka ms dla 1 sprawy.

**Podobne pętle czekające w ścieżce zapisu (do zbadania, nie zmieniane):** `MrcList2CasesTransformer`, `CasesParamsSaver`, `Case2SubCaseExtractor`, `Case2SubListModifier` (po 15 ms) i `Case2SubCaseTransfer` (40 ms). `MrcCaseResultSaver` już czeka blokująco. Przy zapisie jednej sprawy mogą dawać stałe 15 ms na fazę; wymaga pomiaru opóźnienia `save` dla 1 sprawy.

**Punkt 3: `putCaseObject` przy zapisie.** `CaseObjectMapCache` jest w konfiguracji serwera pamięcią lokalną (sterta, 150 000 wpisów; `terracotta:clustered-store` bez zasobu klastrowego), więc zapis to dwie operacje w pamięci procesu, nie wywołanie sieciowe. Część „ciężka" (`CaseObjectMapCacheShared`, Terracotta) zapisuje tylko obiekty o koszcie przekształcenia powyżej `mercury.cache.caseObject.shared.minCostMs` (25 ms). Koszt jest więc głównie obciążeniem sterty (obiekty `MrcObject` w 150 000 wpisów) i tylko dla zapisów z `maxResults != 0`; przy `maxResults=0` (import) zwrotka w ogóle nie powstaje. Tryb `REFRESH` jest też używany przez czytających do odświeżenia pamięci, więc nie wolno wyłączyć `put` ogólnie. **Nie zmieniam; bez mierzalnego zysku.**

**Punkt 5: `CacheRefresh.refreshAll(context)` w `saveCases`.** Ustawia tylko dwa pola kontekstu (`cacheUsage=REFRESH`, warstwy `ALL`): koszt zerowy. Jest potrzebne, gdy zwrotka powstaje (odświeżenie przy budowie wyniku i XML-i); przy `maxResults=0` nie ma efektu. Nie zmieniam (zysku brak, a przeniesienie zmienia kontekst żądania).

**Aktualizacja (2026-12-05): poprawiono wszystkie pętle czekające.** Blokujące `Future.get()` zamiast sondowania wprowadzono też w `MrcList2CasesTransformer`, `CasesParamsSaver`, `Case2SubCaseExtractor` (po 15 ms) i `Case2SubCaseTransfer` (40 ms), obok `Cases2MrcListTransformer`. `Case2SubListModifier` i `MrcCaseResultSaver` czekały już blokująco. Pomiar po wdrożeniu: `lat267.sh` (odczyt) i opóźnienie `save` jednej sprawy (zapis).

### Pomiar po wdrożeniu 3.0.4.74 (2026-12-05)

`mercury-node1` na 3.0.4.74 (blokujące `Future.get()` we wszystkich pętlach), `mercury-node2` na 3.0.4.70.

**Odczyt, `findByIdList` (`lat267.sh`, REFRESH, 5 powtórzeń, ustabilizowane wartości):**

| Liczba spraw | 3.0.4.70 (node2) | 3.0.4.74 (node1) |
|---|---|---|
| 1 | 48 ms | 13 ms |
| 10 | 48 ms | 16 ms |
| 100 | 51 ms | 23–27 ms |

**Porównanie odpowiedzi** (`cmp267-all.sh`, 10 przypadków): po pominięciu kolejności tablic wszystkie równe; kolejność w listach zagnieżdżonych identyczna, kolejność najwyższego poziomu bywa inna także między dwoma węzłami 3.0.4.70.

**Zapis (`CaseBusinessExtRest/save`, `save267.sh`, `maxResults=0`, istniejące `FsmAgreement`, 6 powtórzeń):** 1 sprawa: ok. 68–85 ms (node1) wobec 90–100 ms (node2); 10 spraw: ok. 210–235 ms wobec 315–350 ms. **Zastrzeżenie:** odpowiedź pokazuje niezmienioną wartość pola (`number`) i `lastModifyDate`, a `max(scn)` w `igo_da_cases` się nie zmienia, więc zapis nie zmieniał danych (ścieżka walidacji i budowy odpowiedzi bez zapisu do bazy; przyczyny nie ustalono). Pomiar zapisu z rzeczywistą zmianą wymaga importu (`lu2hgdb-load`) albo poprawnego zapisu aktualizacji. Wynik odczytu jest wiarygodny; wynik zapisu traktować jako orientacyjny.

**Korekta pomiaru zapisu (2026-12-05).** Poprzednie zapisy nie zmieniały danych, bo w `mrcCaseHeader` brakowało `dirty=true` (podpowiedź autora). Z `dirty=true` i zmienionym polem tekstowym zapis tworzy nową wersję sprawy (`max(scn)` rośnie, liczba wierszy +1), a ponowny zapis tej samej, już zamkniętej wersji kończy się błędem („The case with the identifier ... is closed and has a newer version”), więc każde powtórzenie musi dotyczyć innej sprawy. Pomiar powtórzony na świeżych sprawach `FsmAgreement` (6 powtórzeń na serię, po jednej sprawie albo po 5 na wywołanie, `CaseBusinessExtRest/save`, `maxResults=0`):

| Spraw w wywołaniu | 3.0.4.70 (node2) | 3.0.4.74 (node1) |
|---|---|---|
| 1 | 172–276 ms (ustabilizowane ok. 175) | 155–510 ms (ustabilizowane ok. 155–190) |
| 5 | 350–521 ms | 286–409 ms |

Różnica wynosi ok. 10–25 ms na wywołanie (zgodnie z usuniętymi czekaniami 15 ms), ale szum jest duży, a pierwsze powtórzenie jest wolniejsze (rozgrzewka). `CaseBusinessExtRest/save` zwraca zapisaną sprawę (`dto`) także przy `maxResults=0`, więc ten pomiar nie sprawdza pominięcia zwrotki z etapu 1; ją zmierzy dopiero import `lu2hgdb-load` (`CaseBusinessRest.saveList`). Skrypt: `~/lu2hgdb-run/save267.sh`.
