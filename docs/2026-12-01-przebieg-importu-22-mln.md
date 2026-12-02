# Przebieg ponownego importu 22 mln spraw na klastrze, po poprawkach zadania 263

Artykuł opisuje drugi pełny import danych INEA (21 992 599 spraw) na klastrze testowym `mercury-cluster` w dniach 1–2.12.2026, wykonany na serwerze 3.0.4.63 z poprawkami zadania 263 (blokada w `TypeCaseLogic.update`, nowy algorytm identyfikacji typów, naprawa przedziałów sekwencji). Porównuje go z pierwszym importem z 28–29.11 (opis: [2026-11-28-przebieg-importu-22-mln.md](2026-11-28-przebieg-importu-22-mln.md)), pod kątem tych samych miar: czas pracy, tempo, koszt sprawy, zatory i liczba wersji typów. Procedurę opisuje [procedura-masowy-import-i-indeks-lucene.md](procedura-masowy-import-i-indeks-lucene.md), a narzędzie [lu2hgdb-instrukcja.md](lu2hgdb-instrukcja.md).

Wszystkie godziny są w UTC (czas lokalny w Polsce to UTC+1).

## W skrócie

- Załadowano **21 992 599 spraw** (15 958 178 korzeni i 6 034 421 podspraw), tyle samo co w pierwszym imporcie. Odrzucono 684 sprawy typu `CrsInitCase` (reguła `bpmProcessId`, te same co poprzednio). W bazie jest 21 992 600 wierszy (dodatkowy to `CmisFolder.890002` założony przez serwer).
- **Zatory zniknęły: 0 wobec 4 zatorów (15,4 h) w pierwszym imporcie.** Cały import przeszedł bez ręcznego odblokowywania sesji, ładowanie trwało **10,45 h zegarowych** (od 18:59 do 05:26) wobec 10,05 h pracy i 25,5 h zegarowych poprzednio.
- **Czas pracy nie zmienił się w granicach błędu** (10,45 h wobec 10,05 h, 585 wobec 608 spraw/s). Koszt załadowania sprawy jest taki sam: łączna praca wątków 266,8 tys. s wobec 260,9 tys. s (+2,3% przy tej samej metodzie). Nowy algorytm identyfikacji typów nie spowolnił ładowania mierzalnie.
- **Wersji typów jest 756 zamiast 1994** (−62%) w tych samych 92 typach. Typów z jedną wersją jest 39 (było 31). Jeden typ, `FSMServiceOrderExtendedDetails`, ma jednak **454 wersje** (60% wszystkich), choć jego zbiór pól się nie zmienia. To drugi mechanizm wersjonowania, jeszcze nienaprawiony (rozdział 3). Bez tego typu wersji jest 302.
- **Błędy `igo_da_case2subs_pkey` (utrata relacji): 0** w tym imporcie. Poprzedni przebieg na 3.0.4.62 (zatrzymany) miał ich 6901 przez nakładanie się przedziałów sekwencji.
- Indeks Lucene zbudowano z bazy w 3655 s (12 wątków): 21 992 555 dokumentów, 5443 MB, CheckIndex bez błędów. To o 45 dokumentów mniej niż wierszy w bazie. Różnicy jeszcze nie wyjaśniono.

## Przebieg

Potok `lu2hgdb` działał na jednym podzie roboczym, a dane dzielono na 44 fragmenty po ok. 500 tys. spraw, jak poprzednio. Przed startem baza została wyczyszczona (zostały tabele uprawnień, a baza sekwencji `mercury-common` nie była ruszana).

| Czas (UTC) | Zdarzenie |
|---|---|
| 1.12 18:35 | Start potoku (po prefazie: analiza indeksu, 71 magazynów, modele typów z `--init-models`) |
| 1.12 18:47 | Błąd zakładania grup `c00`: trzy ładowarki równocześnie zakładały źródło `lu2hgdb-load`, jedna dostała `igo_di_sources_pkey` (wyścig, do naprawy w `mercury-cmd`) |
| 1.12 18:57 | Wznowienie `run` (operacja idempotentna); grupy `c00` założono ponownie, 450 duplikatów `igo_da_groupcases_pkey` to skutek wznowienia |
| 1.12 18:59 | Pierwsze ładowanie `L0` |
| 1.12 22:16 | Koniec konwersji 44 fragmentów (3,3 h od wznowienia) |
| 1.12 22:19 | Koniec `L0`, początek `L1` |
| 1.12 23:25 | Początek `L2` |
| 1.12 23:36 | Początek `R` (korzenie) |
| 2.12 05:26 | Załadowano ostatnią część (`wszystkie części załadowane`) |
| 2.12 05:27–06:28 | Budowa indeksu z bazy, CheckIndex w porządku |

Czas ładowania jest liczony od pierwszej grupy po wznowieniu (18:59:50). Pierwsza próba (18:35–18:47) i przerwa na naprawę nie wchodzą do czasu, tak samo jak pierwsza nieudana próba w poprzednim imporcie.

## 1. Tempo w czasie

![Tempo ładowania w czasie](img/import-22m-2026-12-01-tempo-w-czasie.png)

| Faza | Czas | Spraw | Średnie tempo | Poprzednio (czas pracy / tempo) |
|---|---|---|---|---|
| `L0` | 3,32 h | 5 174 360 | 433/s | 3,26 h / 441/s |
| `L1` | 1,10 h | 786 185 | 198/s | 1,12 h / 196/s |
| `L2` | 0,19 h | 73 876 | 108/s | 0,14 h / 148/s |
| `R` | 5,84 h | 15 958 178 | 760/s (do 907/s) | 5,53 h / 801/s (do 951/s) |

Zachowanie jest takie samo jak poprzednio: `L0` jest ograniczona konwerterem (ładowarki czekają na kolejne fragmenty, które powstają co ok. 4 min), `L1` i `L2` są wolne, bo każda ich sprawa z definicji ma podsprawy (wysokość poddrzewa co najmniej 1), a koszt sprawy rośnie z liczbą podspraw. W `R` większość korzeni (`FsmGpsPosition`, `CrsService`, `Offer`) ma niewiele podspraw lub wcale (wynika to z kosztu ok. 10 ms, liczby podspraw w tym imporcie nie liczyłem) i warstwa idzie z pełną przepustowością. Korzenie z wieloma podsprawami też są w `R` i są wolne (`FSMServiceOrder`, 89 ms), co widać jako zagłębienie opisane niżej. Tempo w oknach 15-minutowych: mediana 487/s, 10. percentyl 196/s, 90. percentyl 905/s, maksimum 907/s (poprzednio 477 / 237 / 944 / 951).

W fazie `R` widać jedno głębokie zagłębienie (ok. 01:00–02:00, tempo ok. 110–150 spraw/s). To nie awaria: w tym oknie ładowano typ `FSMServiceOrder` (22 tys. spraw po 89 ms, czyli 9 wątków dają ok. 100 spraw/s). Wynika z kolejności typów w częściach, jak poprzednio dla typów z podsprawami. Węzły pracowały nierówniej niż poprzednio: 7,54 / 7,47 / 6,98 mln spraw (poprzednio 7,23 / 7,32 / 7,45).

Poza grupami przez 1,35 h (43 przerwy) nic nie było ładowane: to czekanie na konwerter w fazie `L0` i krótkie przerwy między grupami. Jest to już wliczone w czasy faz powyżej.

## 2. Koszt sprawy: poprawki nie spowolniły ładowania

![Koszt wg warstwy](img/import-22m-2026-12-01-koszt-wg-warstwy.png)

Koszt policzono z logów ładowarek tą samą metodą dla obu importów (co 10. partia po 40 spraw, partie dłuższe niż 30 s pominięte; 55 966 partii w tym imporcie):

| Warstwa | Poprzednio | Teraz | Zmiana |
|---|---|---|---|
| `L0` | 8,46 ms | 8,65 ms | +2,2% |
| `L1` | 42,80 ms | 42,69 ms | −0,3% |
| `L2` | 51,49 ms | 68,76 ms | +34% (7 946 próbek, 22 grupy; wyjaśnienie niżej) |
| `R` | 11,26 ms | 11,49 ms | +2,1% |

Koszt pary (warstwa, typ) dla największych typów różni się o kilka procent: `FsmGpsPosition` 10,0 ms (było 9,49), `CrsService` 9,9 (9,43), `FsmAgreement` w `L1` 53,5 (54,18), `CrsInitCase` 12,1 (12,28). Praca wątków po przemnożeniu przez liczbę spraw: 266,8 tys. s wobec 260,9 tys. s. Przy 9 wątkach to 8,2 h teoretycznie wobec 10,45 h zegarowych (79%, poprzednio 72% przy 10,05 h).

Dwie zmiany mogły wpływać na czas w przeciwne strony i nie rozdzielono ich pomiarem: nowy algorytm identyfikacji typów (więcej pracy na sprawę) i przedział sekwencji 10 000 (mniej odwołań do tabeli sekwencji). Wynik netto to +2% pracy. Różnica w `L2` ma prawdopodobną przyczynę: 7371 z 7946 próbkowanych partii `L2` to typ `FSMServiceOrderExtendedDetails` (71 ms na sprawę), a w oknie `L2` (23:25–23:36) powstało **424 z 454 wersji tego typu** (rozdział 3). Każda zmiana definicji pola to zapis nowej wersji typu, czyli dodatkowa praca w trakcie ładowania. Zgodność w czasie jest silna, ale nie sprawdzono tego osobnym pomiarem (przypuszczenie). W pozostałych warstwach koszt się nie zmienił.

W logu PostgreSQL jest 140 komunikatów o zbyt częstych punktach kontrolnych (`max_wal_size` 1 GB, punkty co ok. minutę). Wpływu na tempo nie mierzono, ale to możliwe miejsce do strojenia przed następnym importem (przypuszczenie).

## 3. Wersje typów

![Wersje typów po imporcie](img/import-22m-2026-12-01-wersje-typow.png)

| Miara | Import 28–29.11 (3.0.4.61) | Import 1–2.12 (3.0.4.63) |
|---|---|---|
| Wersji typów | 1994 | **756** |
| Typów | 92 | 92 |
| Typów z 1 wersją | 31 | 39 |
| Najwięcej wersji jednego typu | 368 (`FSMServiceOrder`) | 454 (`FSMServiceOrderExtendedDetails`) |
| Wersji bez najgorszego typu | 1626 | 302 |

Typy, które najbardziej cierpiały poprzednio, są teraz prawie bez wersji: `FSMServiceOrder` 368 → 4, `FsmCustomer` 234 → 2, `SlmAppMobileDetails` 182 → 34, `FsmAcceptanceProtocol` 171 → 18. Poprawka z zadania 263 (nadzbiór pól, stałe pozycje, zachowanie podtypów przy braku relacji) działa.

### Pozostały problem: `FSMServiceOrderExtendedDetails`

![Narastanie wersji w czasie](img/import-22m-2026-12-01-wersje-w-czasie.png)

Typ ma 454 wersje, z czego 453 powstało między 23:16 a 23:36 UTC, czyli w ciągu 20 minut: 27 w końcówce `L1` i 424 w `L2` (cały `L2` trwał 11 minut). Zbiór pól się nie zmienia (7 pól, 4 podtypy w każdej wersji), a suma kontrolna przyjmuje tylko 5 wartości. Dwa pola, `acceptance` i `diagnosticsDataList`, mają w bazie po dwie wersje definicji, a typ przeskakuje między ich kombinacjami: wersje 450 i 451 różnią się jedynie wersją definicji `acceptance` (1 i 2). To przypuszczalnie przełączanie się między dwiema definicjami pola przy równoległym ładowaniu spraw o różnym kształcie tej samej wartości; przyczyny jeszcze nie zbadano.

Przejścia między kolejnymi wersjami (w całej bazie, 664): 1 bez zmiany pól i definicji, 34 tylko dodane pola (średnio 1,2), 629 ta sama lista pól z inną wersją definicji któregoś pola (poprzednio dominowało 1060 przejść „dodane i usunięte jednocześnie”). Znaczna część tych 629 przejść to opisany typ (ok. 450). Poza nim 48 typów (łącznie z nim) ma co najmniej jedno pole z więcej niż jedną wersją definicji (69 takich pól), m.in. typy kwestionariuszy (`CrsDefectQuestionnaire*`, `BskQuestionnaire*`, `CrsDict*`). Pełnego rozkładu przejść na typy nie policzono.

## 4. Poprawność

- **Sekwencje:** 0 błędów `igo_da_case2subs_pkey` po starcie 3.0.4.63 (w bazie 6 904 591 wierszy relacji). 6901 błędów w logu to wyłącznie przebieg na 3.0.4.62 z 12-01 16:52–17:21, zatrzymany i wyczyszczony.
- **Zatory:** w logu PostgreSQL nie ma `deadlock` ani oczekiwania na blokadę; błędy po starcie to tylko `igo_da_groupcases_pkey` (450, skutek wznowienia po wyścigu o źródło) i moje zapytania diagnostyczne. Żadna grupa `L1` nie stała dłużej niż minutę.
- **Bilans spraw:** konwerter 21 993 283, załadowano 21 992 599, odrzucono 684 (zgodne co do sztuki, jak poprzednio). Węzły nie restartowały się, pełnych GC po 24, sterta po GC 311–318 MB z 1536 MB.
- **Indeks:** 21 992 555 dokumentów na każdym z trzech węzłów (`verify.log`), czyli o 45 mniej niż wierszy w bazie (w drugą stronę 0). Brakujących jest dokładnie 45 identyfikatorów (plik `indeks-brakujace-id.txt`): `CrsService` 21, `FsmGpsPosition` 8, `FsmService` 6, `Offer` 3, `FsmAgreement`, `FsmNotification`, `FsmOrderForward` po 2, `FSMServiceOrderExtendedDetails` 1. Wspólnej cechy nie znaleziono (rozmiar wiersza średni, daty od 2025-10 do 2026-11, różne role w relacjach), a log budowy indeksu nie ma błędów, ale w podzie logowanie nie było skonfigurowane, więc błędy pominiętych dokumentów mogły zniknąć. Nie sprawdzono, czy poprzedni indeks miał te same braki.
- **`bench-lucene.sh calibrate` (`lc`):** te same 41 zapytania co poprzednio dają nadal **41 z 41 `DIFFERENT_RESULTS`** (86 s wobec 90,5 s). Poprawki zadania 263 nie zmieniły tego wskaźnika; przyczynę (semantyka lub limity planów) pozostawiono do osobnego zbadania.

## Wnioski

1. **Naprawa blokady zadziałała na pełnej skali:** 0 zatorów w 22 mln spraw, wobec 4 zatorów i 15,4 h przestoju. Czas zegarowy zrównał się z czasem pracy (10,45 h).
2. **Nowy algorytm identyfikacji typów ograniczył wersje o 62% i nie spowolnił ładowania** (+2% pracy wątków). Cel „wersje ≈ liczba wzorców pól” jest w większości osiągnięty, ale jeden typ (`FSMServiceOrderExtendedDetails`) ma 454 wersje przez przełączanie wersji definicji pola. Bez niego jest 302 wersje.
3. **Poprawka sekwencji usunęła utratę relacji** (0 błędów `igo_da_case2subs_pkey` wobec tysięcy). Ten błąd wykryto dopiero przy imporcie na 3.0.4.62 i bez poprawki dawałby ciche braki relacji.
4. **Czas pracy nie ma już istotnego zysku do znalezienia w serwerze:** `L0` trwa tyle, ile konwersja (3,3 h), a `R` osiąga 907 spraw/s przy 9 wątkach. Dalsze skrócenie wymaga szybszej konwersji albo więcej wątków (nie sprawdzano obciążenia bazy).
5. **Do zrobienia:** potwierdzić kolejnym importem poprawkę przełączania wersji definicji pola (`acceptance`, `diagnosticsDataList`; zasada 17, opakowanie pojedynczej wartości w listę jednoelementową, wdrożona w kodzie 2026-12-02 i sprawdzona testem jednowątkowym), zbadać koszt odwołania do podsprawy, naprawić wyścig przy zakładaniu źródła `lu2hgdb-load` w ładowarkach, wyjaśnić 45 dokumentów różnicy w indeksie i zmierzyć `lc` (`DIFFERENT_RESULTS`).

## Ograniczenia

- Koszt liczono z co 10. partii (55 966 z ok. 560 tys.), a partie dłuższe niż 30 s pominięto. Porównanie z poprzednim importem używa tej samej metody (liczby różnią się od tych z poprzedniego artykułu, który podawał medianę par warstwa–typ: `R` 9,5 ms).
- Czas zegarowy 10,45 h dotyczy ładowania po wznowieniu. Nie rozdzielono wpływu zmiany algorytmu typów i przedziału sekwencji 10 000 na czas.
- Przyczyny przełączania definicji pól i różnicy 45 dokumentów w indeksie nie zbadano.
- Wpływ częstych punktów kontrolnych PostgreSQL na tempo jest przypuszczeniem.

## Dane i skrypty

Skrypty `parse.py`, `analyze263.py` i `verdiff.sql`, dane źródłowe (`groups.csv`, `batches.csv`, `vers.csv`, `types-time.csv`, `data/logs/`) i wyniki liczbowe (`out/metrics.json`) leżą w `tasks/hgdb/263-Bloakada-TypeCaseLogic.update/analiza-importu-2026-12-01/`. Wykresy powstają poleceniem `python analyze263.py` (wymaga `matplotlib`). Dane z poprzedniego importu (`batches.csv.gz`, `vers.csv`) są w `tasks/hgdb/257-Test-porównawczy-dla-indeksu-Lucene-9/analiza-importu/`.
