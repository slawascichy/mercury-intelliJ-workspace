# [267] Optymalizacja zwrotki metody `saveList`

https://github.com/slawascichy/hgdb/issues/267

**Status (2026-12-06):** zrobione i zmierzone, gałąź `hgdb-267` w `mercury` gotowa do PR (6 commitów, wydania lokalne 3.0.4.71–74). Zmiana pomocnicza w `mercury-cmd` (potok importu, obserwacja 241) leży na gałęzi `hgdb-267` w `mercury-cmd`. Powiązania: obserwacje 235, 236, 238, 241 i 246 w `docs/obserwacje.md`, zadanie 263, raport importu `docs/2026-12-06-przebieg-importu-22-mln.md`.

## Cel

Obniżyć koszt budowania **odpowiedzi** (zwrotki) metody `saveList` i całej budowy wyniku (`transform2MrcList`, `transform2MrcObject`, także wyniki wyszukiwania), bez zmiany zawartości odpowiedzi i bez zmiany API. Zmiana ma pomagać zarówno zwykłym klientom, jak i ładowarce `lu2hgdb-load`, która zwrotkę odrzuca.

## Punkt wyjścia

Profil JFR z `node1` w imporcie 22 mln spraw na 3.0.4.68 (3.12.2026, 72 s): ok. 17 s z 43 s czekania na odczyty z PostgreSQL (ok. 40%) szło na budowę zwrotki `saveList`, którą ładowarka odrzuca. Na wywołanie `findByIdList` 100 spraw `FsmAgreement` serwer wykonywał ok. 1670–1940 skanów tabel (ok. 19 na sprawę główną) i miał stałą dolną granicę opóźnienia ok. 48 ms (sondowanie `Thread.sleep`). Okno ładowania importu na 3.0.4.70: 6,38 h.

## Zmiany (`mercury`, gałąź `hgdb-267`)

1. **Brak zwrotki przy `maxResults=0`.** `MrcCaseResultSaver.saveCases` zwraca `null` bez budowania odpowiedzi. Konwencja `maxResults=0` („klient nie chce obiektów”) już obowiązywała w API, a `lu2hgdb-load` ustawia ją domyślnie, więc nie zmieniono API, DTO ani tłumaczeń OpenAPI. Zwrotka `null` jest bezpieczna: `CaseBusiness.save` ma sprawdzenie `null`, `saveCases` zwracał `null` dla pustej listy, akcje WS przy `maxResults=0` nie dotykają wyniku, ścieżka SLAVE→MASTER przenosi `null`.
2. **Wsadowe ładowanie referencji i spraw zależnych** (`SubCaseResultPrefetch`, `ICase2SubCaseDAO.findReferencesByParentCaseIdsAndFieldName`, `Case2SubCaseLogic`). Prefetch przypisany do wątku zbiera sprawy jednej paczki (`Cases2MrcListTransformerCallable`) albo listy przekształcanej w jednym wątku i ładuje referencje wszystkich rodziców jednym zapytaniem (porcje po 500). Idzie z niego tylko lista do `Page.DEFAULT_PAGE_SIZE` (60) pozycji; dłuższe listy działają jak dotąd (pierwsza strona). Sprawy zależne sortowane rosnąco po długości i wartości id, jak dotychczasowa kolejność.
3. **Poprawka błędu:** `decodeSubCaseList` zmieniał `context.setMaxResults(...)` w kontekście żądania (limit wyciekał do dalszej obsługi i innych wątków paczek); teraz zmieniana jest kopia (`context.copy()`).
4. **Blokujące `Future.get()` zamiast sondowania `Thread.sleep` (40 i 15 ms)** w `Cases2MrcListTransformer`, `MrcList2CasesTransformer`, `CasesParamsSaver`, `Case2SubCaseExtractor` i `Case2SubCaseTransfer` (usunięto `checkThreads`, `isDoneMap` i stałą `TRANSFORMER_MT_SLEEP_MS`). `Case2SubListModifier` i `MrcCaseResultSaver` czekały już blokująco.

Świadomie nie zmieniane (bez mierzalnego zysku): `putCaseObject` przy zapisie (pamięć lokalna, zysk tylko przy `maxResults != 0`), `CacheRefresh.refreshAll` (koszt zerowy), skany `igo_da_groupcases` (jedno wyszukiwanie po indeksie na wczytaną sprawę, nie N+1).

## Wyniki

**Odczyt** (`findByIdList`, 5.12.2026, węzeł na 3.0.4.74 wobec 3.0.4.70, `REFRESH`):

| Miara | 3.0.4.70 | 3.0.4.74 |
|---|---|---|
| Skany tabel, 100 `FsmAgreement` (offset 2000 / 8000) | 1455 / 2018 | 532 / 1043 |
| Opóźnienie, 1 sprawa | 48 ms | 13 ms |
| Opóźnienie, 10 spraw | 48 ms | 16 ms |
| Opóźnienie, 100 spraw | 51 ms | 23–27 ms |

Liczba instrukcji SQL na wywołanie: 28 (w tym ActiveMQ i uwierzytelnianie); lepsza miara niż liczba skanów.

**Zapis** (`CaseBusinessExtRest/save`, `dirty=true`, świeże sprawy, `maxResults=0`): ok. 10–25 ms mniej na wywołanie, wynik orientacyjny (szum duży).

**Porównanie odpowiedzi** 3.0.4.74 z 3.0.4.70 (10 przypadków: głębokości 1–8, listy 873–2828 pozycji, bez spraw zależnych, `maxResults=5`): równe po pominięciu kolejności tablic; kolejność w listach zagnieżdżonych identyczna (0 różnic na ponad 2000 list).

**Pełny import 22 mln (3.0.4.74, 5–6.12.2026, szósty):** okno ładowania **5,39 h wobec 6,38 h (−15,5%)**, koszt sprawy: `L0` 12,6 ms (było 14,5), `L1` 54,0 (67,7), `L2` 28,4 (51,6), `R` 13,8 (16,0); bilans bez strat (674 odrzuconych, wszystkie `CrsInitCase`), pamięć węzłów ≤ 5,63 GB, 0 restartów. **Zastrzeżenie:** w tym imporcie wyłączono jednocześnie cache drugiego poziomu Hibernate (`JAVA_OPTS`), więc udziału samych zmian 267 nie da się wyodrębnić jednym przebiegiem. Szczegóły: `docs/2026-12-06-przebieg-importu-22-mln.md`.

## Odkryte po drodze

- Pierwsza wersja wsadowa (3.0.4.72) zwracała listy w całości (2828 zamiast 60 pozycji) i w innej kolejności; wykryte porównaniem odpowiedzi, poprawione w 3.0.4.73.
- Kolejność najwyższego poziomu wyniku `findByIdList` nie jest deterministyczna już w 3.0.4.70 (paczki liczone równolegle): obserwacja 246 (decyzja o gwarancji kolejności otwarta).
- Zapis z `dirty=false` nie zmienia danych; zapis z `dirty=true` tworzy nową wersję, a ponowny zapis tej samej zamkniętej wersji kończy się błędem.
- Po podmianie indeksu węzeł startujący tuż po podmianie może pracować na starym katalogu NFS (obserwacja 241); poprawki potoku importu w `mercury-cmd` (`lu2hgdb-full.sh`), nieprzetestowane na klastrze.

## Otwarte

- Sprawdzić, czy `CaseBusinessExtRest/save` zwraca `dto` przy `maxResults=0` na 3.0.4.74 (na 3.0.4.70 zwracał). Test zapisu wymaga zmiany danych w bazie autora, więc nie wykonano go po imporcie.
- Udział samych zmian 267 w skróceniu importu: powtórzyć import z włączonym cache L2 Hibernate albo próbkę 1 mln spraw w obu wariantach.
- Obserwacje 241 (przyczyna przestarzałego wpisu NFS, test poprawek potoku) i 246 (kolejność wyniku).
