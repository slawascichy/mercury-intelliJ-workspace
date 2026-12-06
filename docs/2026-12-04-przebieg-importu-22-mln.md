# Przebieg czwartego importu 22 mln spraw na klastrze, po zmianie zapisu historii (3.0.4.68, 6 wątków)

Artykuł opisuje czwarty pełny import danych INEA (21 993 283 spraw wyemitowanych przez konwerter) na klastrze testowym `mercury-cluster` w dniach 3–4.12.2026. Serwer: 3.0.4.68 (odwołania do podspraw z jednym zapytaniem `IN` na typy, kolekcje historii w `Case` tylko do odczytu, `mercury-lib` 3.0.4.34), narzędzia `mercury-cmd` 3.1.4.49 (konwerter wielowątkowy, ponawianie błędów bazy w ładowarce), ładowarki `THREADS=6`, konwersja `CONVERT_THREADS=8`, 11 fragmentów, indeks wstrzymany na czas ładowania i zbudowany z bazy. PostgreSQL pracował na parametrach domyślnych. Porównuje go z importem z 28–29.11 ([2026-11-28-przebieg-importu-22-mln.md](2026-11-28-przebieg-importu-22-mln.md), 3.0.4.61), z importem z 1–2.12 ([2026-12-01-przebieg-importu-22-mln.md](2026-12-01-przebieg-importu-22-mln.md), 3.0.4.63) i z importem z 2–3.12 ([2026-12-03-przebieg-importu-22-mln.md](2026-12-03-przebieg-importu-22-mln.md), 3.0.4.65). Procedurę opisuje [procedura-masowy-import-i-indeks-lucene.md](procedura-masowy-import-i-indeks-lucene.md).

Wszystkie godziny są w UTC (czas lokalny w Polsce to UTC+1).

## W skrócie

- **Czas: 6 h 35 min od startu do załadowania ostatniej części** (16:00:38–22:35:18). Okno ładowania (od pierwszej do ostatniej grupy) trwało 6,38 h wobec 6,06 h w imporcie 3.0.4.65 (**+5%**), 10,45 h w 3.0.4.63 i 10,05 h w 3.0.4.61. Z budową indeksu i kopią na węzły do komunikatu `GOTOWE` minęło 7 h 37 min (23:37:11).
- **Ten import jest nieco wolniejszy od poprzedniego**, choć zmiany w 3.0.4.66–68 zmniejszyły liczbę zapytań na sprawę (patrz sekcja 2). Przyczyny nie ustalono.
- **Brak awarii:** żaden węzeł się nie zrestartował, kontener PostgreSQL pracował bez przerwy na domyślnych parametrach (w poprzednim imporcie został zabity przez OOM).
- **Bilans bez strat:** konwerter wyemitował 21 993 283 spraw, w bazie jest 21 992 609 (w tym 1 katalog CMIS założony przez serwer), czyli załadowano 21 992 608. Różnica 675 to sprawy odrzucone (przypuszczalnie te same `CrsInitCase` z reguły `bpmProcessId`; poprzednio 676 i 684). Relacji jest 6 904 591, tyle co w pełnym imporcie z 1–2.12.
- **Wersje typów: 190 w 92 typach** (183 w poprzednim imporcie; 1994 → 756 → 183 → 190). `FSMServiceOrderExtendedDetails` ma 9 wersji (8).
- **Indeks:** zbudowany w 58 min (3455 s), 21 992 584 dokumenty, czyli o 25 mniej niż spraw w bazie (poprzednio o 19, a wcześniej o 45; za każdym razem inne identyfikatory). **Węzeł 1 nie przeładował indeksu** (zwraca 1 trafienie), a potok mimo to zakończył się `GOTOWE` (w poprzednim imporcie to samo dotyczyło węzła 3).
- `bench-lucene.sh calibrate`: nadal 41 z 41 `DIFFERENT_RESULTS` (89,2 s wobec 86,3 s).
- W logu PostgreSQL 2 błędy `igo_di_sources_pkey` (poprzednio 0).

## Przebieg

| Czas (UTC) | Zdarzenie |
|---|---|
| 3.12 16:00:38 | Start potoku (`lu2hgdb-full.sh run`), indeksowanie wstrzymane na trzech węzłach; w logu drugi komunikat „uruchamiam potok” o 16:02:02 |
| 3.12 16:09:58 | Konwersja fragmentu `c00` (1/11) po prefazie (analiza indeksu, magazyny, skan modeli typów) |
| 3.12 16:12:39 | Pierwsze grupy `L0` (ładowanie rusza po 2 min 41 s od startu konwersji) |
| 3.12 16:42:38 | Koniec konwersji (`c10`), 32 min 40 s razem |
| 3.12 17:24 | Koniec `L0`, początek `L1` |
| 3.12 18:15 / 18:27 | Początek `L2` / `R` (korzenie) |
| 3.12 20:02 | Zerwany strumień `kubectl exec` (`tls: bad record MAC`) w sesji, w której szła obserwacja; potok działa dalej w `screen` na masterze |
| 3.12 22:35:18 | Załadowano ostatnią część (`wszystkie części załadowane`) |
| 3.12 22:35:55–23:33:30 | Budowa indeksu z bazy (3455 s), CheckIndex w porządku o 23:34:44 |
| 3.12 23:35:30–23:35:51 | Kopia indeksu na trzy węzły (92 pliki, 5574 MB) |
| 3.12 23:37:11 | `GOTOWE` (węzły 2 i 3: 21 992 584 trafienia, węzeł 1: 1) |

## 1. Tempo w czasie

![Tempo ładowania w czasie](img/import-22m-2026-12-04-tempo-w-czasie.png)

| Faza | Czas | Grup | Spraw | Średnie tempo | Import 3.0.4.65 |
|---|---|---|---|---|---|
| `L0` | 1,20 h | 68 | 5 174 360 | 1197/s | 1,12 h, 1278/s |
| `L1` | 0,85 h | 20 | 786 185 | 256/s | 0,86 h, 255/s |
| `L2` | 0,19 h | 8 | 73 876 | 110/s | 0,19 h, 111/s |
| `R` | 4,14 h | 184 | 15 958 187 | 1072/s | 3,90 h, 1123/s |

Tabela porównuje czasy faz, ale **liczba spraw w `R` poprzednio była zaniżona** (grupy wznowione po awarii PostgreSQL liczą tylko ostatnie podejście, o ok. 213 592 spraw). Po poprawce poprzednie `R` miało ok. 15 958 178 spraw i tempo ok. 1137/s, więc tempo `R` spadło o ok. 6%, a nie o 4,5%, jak wynika z tabeli.

Tempo w oknach 15-minutowych: mediana 1144/s, 10. percentyl 219/s (fazy `L1` i `L2`), 90. percentyl 1281/s, maksimum 1318/s (poprzednio 1235 / 196 / 1392 / 1412). Maksimum i 90. percentyl są niższe o 6–9%, a 10. percentyl wyższy, bo nie ma okna po awarii bazy.

![Czas faz ładowania w czterech importach](img/import-22m-2026-12-04-fazy.png)

Wcześniej opisane zagłębienie na początku `R` (typ `FSMServiceOrder`, partie ok. 4,5 s) wystąpiło też teraz. Około 19:00 ładowarki `node1` i `node3` siedziały na `FSMServiceOrder`: zapis partii 40 spraw trwał ok. 4,3–4,5 s przy niskim obciążeniu procesora (poprzednio średnio 5,4 s), po czym tempo wróciło. To zjawisko nie jest regresją, ale jego przyczyna nie jest wyjaśniona.

## 2. Przepustowość a koszt sprawy

| Warstwa | Przepustowość grupy 3.0.4.65 | Przepustowość grupy 3.0.4.68 | Koszt sprawy 3.0.4.65 [ms] | Koszt sprawy 3.0.4.68 [ms] |
|---|---|---|---|---|
| `L0` | 430 | 403 | 13,6 | 14,5 |
| `L1` | 86 | 86 | 66,6 | 66,4 |
| `L2` | 105 | 105 | 52,3 | 51,2 |
| `R` | 383 | 360 | 15,1 | 16,1 |

Suma pracy grup wzrosła z 367 071 s do 387 377 s (+5,5%). Wzrost dotyczy dwóch warstw, które mają najwięcej spraw (`L0` +7%, `R` +6,6%), a w `L1` i `L2` koszt się nie zmienił. Pomiar na jednym węźle (próbka 48 zapisów `FsmAgreement`): od 3.0.4.65 do 3.0.4.67 liczba zapytań na sprawę spadła (`igo_adm_users` 55 → 12, `igo_da_typesubs` 11 → 0,4, `igo_da_types` 17,5 → 5,3, `igo_da_typecode` 17 → 4,6, `igo_da_cases` 15 → 7,0, `igo_da_case2subs` 12 → 4,1), a po zmianie historii (3.0.4.68) tabele historii, komentarzy, zadań i dokumentów nie są już czytane. Czas partii na jednym wątku nie zmienił się w tym pomiarze (ok. 500–550 ms). W pełnym imporcie z 6 wątkami i 3 węzłami **tej oszczędności nie widać w czasie**, a koszt sprawy wzrósł o 6–7%.

Co to może znaczyć (wszystko przypuszczenia, nic nie sprawdzono):

- ograniczeniem nie jest liczba zapytań, tylko inne zasoby: PostgreSQL z `synchronous_commit=on` (po przywróceniu domyślnych parametrów; w poprzednim imporcie było `off`), blokady, pamięć węzłów,
- w tym imporcie PostgreSQL pracował bez dostrojenia, więc zapis (zatwierdzenie transakcji) mógł zdrożeć; poprzedni import miał wyłączone `synchronous_commit`,
- na `node1` w trakcie obserwacji trwała nagrywarka JFR (ok. 72 s, ok. +0,5 GB pamięci), co mogło chwilowo spowolnić jedną ładowarkę.

Żadnej z tych hipotez nie udowodniono. Różnica jest niewielka (5%), przy jednym przebiegu każdej konfiguracji mieści się w możliwym rozrzucie między przebiegami.

![Koszt wg warstwy](img/import-22m-2026-12-04-koszt-wg-warstwy.png)

## 3. Pamięć węzłów

![Pamięć węzłów](img/import-22m-2026-12-04-pamiec-wezlow.png)

Pamięć kontenerów (`memory.current`, limit 6 GiB = 6,44 GB) rośnie w pierwszych ok. 25 minutach do ok. 5,3 GB, potem powoli do ok. 5,6–5,7 GB i zostaje na tym poziomie. Maksimum: węzeł 1 6,11 GB, węzeł 2 5,58 GB, węzeł 3 5,70 GB (87–95% limitu). Maksimum węzła 2 przypada na koniec ładowania (22:34), a węzłów 1 i 3 na 23:34 (kopia indeksu na węzły); wartość węzła 1 zawyża nagrywanie JFR. Żaden węzeł się nie zrestartował, nie było pełnych GC. Po imporcie pamięć spadła do ok. 2,1–2,2 GB. Pamięć jest stabilna, ale blisko limitu (jak w poprzednim imporcie).

W logach węzłów jest po 1 wpisie `ERROR` na węzeł (nie zbadano, jakie; logi węzłów zniknęły po wymianie podów przy podmianie indeksu, więc nie da się ich już odczytać).

**Węzły Mercury w tym imporcie nie zginęły i PostgreSQL też nie.** Poprzedni kontener `postgres-db` został zabity (`OOMKilled`) przy dostrojonych parametrach; po powrocie do domyślnych w tym imporcie nie padł ani razu.

## 4. Wersje typów

![Wersje typów](img/import-22m-2026-12-04-wersje-typow.png)

| Miara | 28–29.11 (3.0.4.61) | 1–2.12 (3.0.4.63) | 2–3.12 (3.0.4.65) | 3–4.12 (3.0.4.68) |
|---|---|---|---|---|
| Wersji typów | 1994 | 756 | 183 | **190** |
| Typów | 92 | 92 | 92 | 92 |
| Typów z 1 wersją | 31 | 39 | 39 | 39 |
| Najwięcej wersji jednego typu | 368 (`FSMServiceOrder`) | 454 (`FSMServiceOrderExtendedDetails`) | 8 (`FSMServiceOrderExtendedDetails`) | 9 (`FSMServiceOrderExtendedDetails`) |
| `FSMServiceOrderExtendedDetails` | 46 | 454 | 8 | **9** |

Wersji jest o 7 więcej niż poprzednio, bo przy równoległym ładowaniu zbiór wersji zależy od kolejności zapisów: w porównaniu z poprzednim importem `CrsFault` ma 3 wersje (było 2), `FsmDefectQuestionnaire` 5 (3), `SlmAddress` 5 (4), `SLMAddressGroupDSB` 6 (2), `FSMServiceOrderExtendedDetails` 9 (8), a `FSMServiceOrder` 5 (7); suma różnic to +7. Rozkład liczby wersji na typ: 1 wersja 39 typów, 2 wersje 34, 3 wersje 9, 4 wersje 2, 5 wersji 4, 6 wersji 2, 7 wersji 1 i 9 wersji 1. Najwięcej mają `FSMServiceOrderExtendedDetails` (9), `FsmAcceptanceProtocol` (7), `SLMAddressGroupDSB` (6), `SlmAppMobileDetails` (6), `FsmDefectQuestionnaire` (5) i `FSMServiceOrder` (5). Wynik jest zgodny z założeniem obserwacji 233 ([archiwum](obserwacje_poprawione_stan_na_2026-12-06.md); wersje jako nadzbiór, rząd 190 zamiast 1994).

![Narastanie wersji w czasie](img/import-22m-2026-12-04-wersje-w-czasie.png)

## 5. Poprawność

### Bilans spraw

| Pozycja | Spraw |
|---|---|
| Wyemitowane przez konwerter (11 fragmentów) | 21 993 283 |
| W bazie (`igo_da_cases`) | 21 992 609 (w tym 1 katalog CMIS założony przez serwer) |
| Załadowane z importu | 21 992 608 |
| Niezaładowane (odrzucone) | 675 |

Dokładnie 675 odrzuconych zgadza się z licznikiem odrzuconych w logach grup. Poprzednio odrzucono 676, wcześniej 684 (reguła `bpmProcessId`, `CrsInitCase`; ta liczba zależy od kolejności ładowania, nie sprawdzano rozbicia na typy w tym imporcie). W bazie nie ma strat spraw, których poprzedni import doświadczył po awarii PostgreSQL (2 720). Relacje: 6 904 591 (komplet).

### Błędy

- PostgreSQL: dwa błędy `duplicate key value violates unique constraint "igo_di_sources_pkey"` (procesy 16302 i 16330). W poprzednim imporcie nie było takich błędów. Moment błędu nie jest zapisany w pliku `pg-errors.txt`, a pozostałe klucze (`igo_da_case2subs_pkey`, `igo_da_groupcases_pkey`) nie wystąpiły. Wpływu na bilans nie widać (wszystkie niezaładowane sprawy to odrzucenia), ale nie zbadano, czy jedna z odrzuconych partii nie powstała właśnie z tego powodu.
- Logi węzłów: po 1 wpisie `ERROR` na węzeł (nie odczytano, patrz wyżej), 0 restartów.
- Błąd `ConcurrentModificationException` w `extractSubType` (znaleziony na klastrze w 3.0.4.66) nie jest naprawiony w 3.0.4.68: poprawka leży na gałęzi `hgdb-263b` i nie jest wdrożona. Jego wystąpień w tym imporcie nie liczono (logi węzłów utracone).

### Indeks

- Budowa trwała 3455 s (poprzednio 3313 s), CheckIndex bez błędów: 21 992 584 dokumentów, 5574 MB (poprzednio 5488 MB).
- W bazie jest 21 992 609 wierszy, więc **25 spraw nie ma w indeksie** (nadmiar w indeksie: 0). Rozkład: `FsmGpsPosition` 12, po 2 z `CrsDefectQuestionnaire`, `CrsService`, `FsmAgreement`, `FsmService`, po 1 z `CrsComplaint`, `CrsInitCase`, `Service`, `SlmAddress`, `SlmAppMobileDetails`. Identyfikatory zmieniają się między budowami (45, 19, teraz 25), więc braki są niedeterministyczne. Przyczyny nie ustalono (narzędzie loguje błędy dokumentów do `mercury-cmd.log` z rotacją co 1 MB i jedną kopią, więc w godzinnej budowie dawne błędy znikają; `build-index.log` ich nie zawiera).
- **Węzeł 1 nie przeładował indeksu:** zwraca 1 trafienie zamiast 21 992 584, a potok kończy się `GOTOWE`. W poprzednim imporcie to samo dotyczyło węzła 3. Węzeł wymaga przeładowania (restart albo wywołanie przeładowania indeksu), czego nie wykonano. Ten sam objaw na innym węźle w kolejnym imporcie sugeruje defekt przeładowania lub weryfikacji potoku, a nie wadę jednego węzła (przypuszczenie).
- `bench-lucene.sh calibrate` (te same 41 zapytań, kopia indeksu w podzie): 89,2 s, **41 z 41 `DIFFERENT_RESULTS`**, jak w poprzednich pomiarach. Różnice liczby trafień między planami są duże (np. 5 i 956, 10 294 i 10 000), pierwszy plan zmienia wynik między budowami indeksu. Przyczyny nie badano.

## Wnioski

1. **Zmiany z 3.0.4.66–68 nie skróciły importu w pełnej skali:** okno ładowania 6,38 h wobec 6,06 h (+5%), mimo mniejszej liczby zapytań na sprawę (próbka na jednym węźle). Oszczędność zapytań nie przekłada się na czas przy 6 wątkach i trzech węzłach, więc ograniczeniem są najpewniej zasoby wspólne (PostgreSQL, blokady, zapis), a nie same odczyty. Dalsze zmniejszanie odczytów należy mierzyć w pełnej skali, a nie na pojedynczym wątku.
2. **Zmiana zapisu historii jest bezpieczna w pełnej skali:** wszystkie sprawy i relacje są na miejscu, 0 zatorów, 0 restartów, wersje typów bez regresji (190 wobec 183).
3. **Powrót do domyślnych parametrów PostgreSQL usunął awarię OOM** z poprzedniego importu i nie zmienił istotnie wyniku (po jednym przebiegu nie da się odróżnić wpływu `synchronous_commit` od innych czynników).
4. **Weryfikacja końcowa potoku wciąż nie zawodzi** przy rozbieżnej liczbie trafień na węźle (teraz węzeł 1 zwraca 1). To powtarzający się defekt, który warto naprawić (przerwać z błędem i spróbować przeładować indeks).
5. **Braki w indeksie (25) i `DIFFERENT_RESULTS` 41/41** pozostają niewyjaśnione i trzeba je badać osobno (zadanie 257).
6. **Najbardziej obiecujące dalsze optymalizacje:** koszt budowania odpowiedzi `saveList` (ok. 40% czasu odczytów z bazy na `node1` wg JFR) i pozostałe odczyty na sprawę (po 12 `igo_adm_users`/`igo_da_groupcases`, 5,3 `igo_da_types`, 4,6 `igo_da_typecode`); wymagają osobnego zadania.

## Ograniczenia

- Jeden przebieg każdej konfiguracji; 5% różnicy może mieścić się w rozrzucie między przebiegami.
- Koszt sprawy pochodzi z próbkowanych partii (co 10. partia) i zawiera czas oczekiwania na zasoby serwera.
- W czasie importu na `node1` nagrywano JFR (ok. 72 s), co chwilowo zwiększyło pamięć węzła (ok. +0,5 GB) i mogło wpłynąć na jego tempo.
- Różnica parametrów PostgreSQL (`synchronous_commit` `off` w 3.0.4.65, `on` teraz) i wersji serwera występuje jednocześnie, więc ich wpływów nie da się rozdzielić.
- Logi węzłów zniknęły po wymianie podów przy podmianie indeksu; nie odczytano treści pojedynczych wpisów `ERROR` ani wystąpień `ConcurrentModificationException`.
- Błędy `igo_di_sources_pkey` (2) nie mają znacznika czasu w zebranych danych.
- 25 spraw poza indeksem, nieprzeładowany indeks węzła 1 i `DIFFERENT_RESULTS`: przyczyny niezbadane.

## Dane i skrypty

Skrypty `parse.py` i `analyze-full.py` oraz dane (`groups.csv`, `batches.csv`, `mem-full.log`, `progress.log`, `vers.csv`, `types-time.csv`, `db-types.csv`, `idx-types.txt`, `missing-in-index.txt`, `missing-by-type.txt`, `bench-lc-report.txt`, `pg-*.txt`, `data/logs/`) leżą w `tasks/hgdb/263-Bloakada-TypeCaseLogic.update/analiza-importu-2026-12-03/` (katalog nosi datę założenia, dotyczy importu 3–4.12). Wykresy powstają poleceniem `py -3.12 analyze-full.py` (wymaga `matplotlib`). Dane poprzednich importów są w `analiza-importu-2026-12-02/`, `analiza-importu-2026-12-01/` i w `tasks/hgdb/257-Test-porównawczy-dla-indeksu-Lucene-9/analiza-importu/`.
