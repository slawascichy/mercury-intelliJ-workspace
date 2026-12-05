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
