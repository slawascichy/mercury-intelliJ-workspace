# Przebieg trzeciego importu 22 mln spraw na klastrze, po wszystkich poprawkach zadania 263 (3.0.4.65, 6 wątków)

Artykuł opisuje trzeci pełny import danych INEA (21 993 283 spraw wyemitowanych przez konwerter) na klastrze testowym `mercury-cluster` w dniach 2–3.12.2026. Serwer: 3.0.4.65 (zasada 17, tańsze odwołania do podspraw, `getOrCreate` dla słowników), narzędzia `mercury-cmd` 3.1.4.46 (konwerter wielowątkowy, `restore_server_config`), ładowarki `THREADS=6`, konwersja `CONVERT_THREADS=8`, 11 fragmentów, indeks wstrzymany na czas ładowania i zbudowany z bazy. Porównuje go z importem z 28–29.11 ([2026-11-28-przebieg-importu-22-mln.md](2026-11-28-przebieg-importu-22-mln.md), 3.0.4.61) i z importem z 1–2.12 ([2026-12-01-przebieg-importu-22-mln.md](2026-12-01-przebieg-importu-22-mln.md), 3.0.4.63). Procedurę opisuje [procedura-masowy-import-i-indeks-lucene.md](procedura-masowy-import-i-indeks-lucene.md).

Wszystkie godziny są w UTC (czas lokalny w Polsce to UTC+1).

## W skrócie

- **Czas: 6 h 14 min od startu do załadowania ostatniej części** (19:06:31–01:20:49), z czego okno ładowania (od pierwszej do ostatniej grupy) trwało 6,06 h wobec 10,45 h w imporcie z 1–2.12 (−42%). Z budową indeksu i kopią na węzły do komunikatu `GOTOWE` minęło 7 h 12 min (02:18:49).
- **Konwersja: 32 min 26 s zamiast 3,3 h** (11 fragmentów po ok. 3 min, 8 wątków). Ładowanie ruszyło po 10 minutach od startu i nie czekało już na konwerter.
- **Przepustowość:** mediana okien 15-minutowych 1235 spraw/s (487 wcześniej), maksimum 1412 (907). Faza `R` szła w tempie 1123 spraw/s wobec 760.
- **Wersje typów: 183 w 92 typach** (1994 → 756 → 183). `FSMServiceOrderExtendedDetails` ma 8 wersji (46 → 454 → 8). Zatorów 0, błędów `case2subs_pkey` 0, błędów w logach węzłów 0, restartów węzłów 0.
- **Poważny problem: kontener PostgreSQL został zabity (`OOMKilled`) o 00:20:23**, po 5 h 16 min pracy. Baza wróciła po 29 s, ale trzy grupy warstwy `R` zapisały po 1007 odrzuconych spraw i **2 720 spraw nie zostało załadowanych** (2 280 `FsmGpsPosition` i 440 `FsmAgreement`, razem z 1 036 relacjami). Ładowarka traktuje błąd połączenia jak odrzucenie sprawy i nie próbuje ich ponownie. To skutek dostrojenia PostgreSQL (`shared_buffers` 2 GB i inne), które w próbce nie dało żadnego zysku.
- **Indeks:** zbudowany w 55 min (3313 s), 21 989 869 dokumentów, czyli o 19 mniej niż spraw w bazie (poprzednio o 45, ale to inne identyfikatory). **Węzeł 3 nie przeładował indeksu** (zwraca 1 trafienie), a potok mimo to zakończył się `GOTOWE`.
- `bench-lucene.sh calibrate`: nadal 41 z 41 `DIFFERENT_RESULTS`, jak przed poprawkami.

## Przebieg

| Czas (UTC) | Zdarzenie |
|---|---|
| 2.12 19:06:31 | Start potoku, indeksowanie wstrzymane na trzech węzłach. Prefaza: analiza indeksu (71 typów korzeni) do 19:09:16, założenie 71 magazynów, skan modeli typów do 19:14:12, `initModel` 8 s |
| 2.12 19:14:21 | Konwersja fragmentu `c00` (1/11) |
| 2.12 19:17:02 | Pierwsze grupy `L0` (ładowanie rusza po 2 min 41 s od startu konwersji) |
| 2.12 19:46:47 | Koniec konwersji (fragment `c10`), 32 min 26 s razem |
| 2.12 20:24 | Koniec `L0`, początek `L1` |
| 2.12 21:15 / 21:27 | Początek `L2` / `R` (korzenie) |
| 2.12 23:09–23:18 | Pierwsze odrzucenia (676 spraw `CrsInitCase`, reguła `bpmProcessId`, te same co poprzednio) |
| 3.12 00:20:23 | **PostgreSQL zabity (`OOMKilled`, kod 137)**; trzy grupy `R` kończą próbę 1 nieudaną (po 1007 odrzuconych) |
| 3.12 00:20:52 | Baza gotowa po automatycznym odtwarzaniu (29 s) |
| 3.12 01:20:49 | Załadowano ostatnią część (`wszystkie części załadowane`) |
| 3.12 01:20:53–02:16:06 | Budowa indeksu z bazy (12 wątków), CheckIndex w porządku do 02:16:29 |
| 3.12 02:17:13–02:17:31 | Kopia indeksu na trzy węzły |
| 3.12 02:18:49 | `GOTOWE` (węzły 1 i 2: 21 989 869 trafień, węzeł 3: 1) |

## 1. Tempo w czasie

![Tempo ładowania w czasie](img/import-22m-2026-12-03-tempo-w-czasie.png)

| Faza | Czas | Grup | Spraw | Średnie tempo | Import z 1–2.12 |
|---|---|---|---|---|---|
| `L0` | 1,12 h | 68 | 5 174 360 | 1278/s | 3,32 h, 433/s (konwerter) |
| `L1` | 0,86 h | 20 | 786 185 | 255/s | 1,10 h, 198/s |
| `L2` | 0,19 h | 8 | 73 876 | 111/s | 0,19 h, 108/s |
| `R` | 3,90 h | 184 | 15 744 586 | 1123/s | 5,84 h, 760/s |

W starych importach `L0` ładowała się w tempie konwertera (jeden fragment co ok. 4 min). Teraz konwersja kończy się po pół godzinie, więc `L0` idzie z przepustowością ładowarek. Liczby spraw w tabeli pochodzą z logów grup: trzy grupy wznowione po awarii PostgreSQL liczą tylko ostatnie podejście, więc `R` jest zaniżona o ok. 1,3% (213 592 spraw; w bazie są wszystkie).

Tempo w oknach 15-minutowych: mediana 1235/s, 10. percentyl 196/s (fazy `L1` i `L2` oraz początek `R`), 90. percentyl 1392/s, maksimum 1412/s (poprzednio 487 / 196 / 905 / 907). Na wykresie widać trzy zagłębienia: fazy `L1` i `L2` (200–330 spraw/s, sprawy z podsprawami), początek `R` około 21:30–22:00 (ok. 400/s, typ `FSMServiceOrder` o dużej liczbie podspraw, jak w poprzednich importach) oraz chwilowy spadek do ok. 890/s o 00:20 (awaria PostgreSQL).

![Czas faz ładowania w trzech importach](img/import-22m-2026-12-03-fazy.png)

## 2. Przepustowość a liczba wątków

Poprzedni import miał 3 wątki ładowarki na węzeł, ten ma 6, a do tego grupy są większe (12 części zamiast 6, czyli 280 grup zamiast 1093). Przepustowość grupy (spraw na sekundę jednej grupy):

| Warstwa | 3 wątki (1–2.12) | 6 wątków | Zysk |
|---|---|---|---|
| `L0` | 317 | 430 | ×1,35 |
| `L1` | 67 | 86 | ×1,28 |
| `L2` | 39 | 105 | ×2,7 |
| `R` | 257 | 383 | ×1,49 |

Suma pracy grup spadła z 91 963 s do 63 027 s (−31%). Podwojenie wątków daje więc ×1,3–1,5, a nie ×2. Zysk ×2,7 w `L2` jest przypuszczalnie częściowo skutkiem poprawki zasady 17: w imporcie z 1–2.12 w tym oknie powstawało 424 wersji typu `FSMServiceOrderExtendedDetails`, teraz nie powstają.

Szacunek z próbki 1 mln (6 wątków dawało 6,2 h pracy na ładowarkę dla całości) okazał się trafny: okno ładowania wyniosło 6,06 h.

![Koszt wg warstwy](img/import-22m-2026-12-03-koszt-wg-warstwy.png)

Koszt jednej sprawy w wątku (z próbkowanych partii, ta sama metoda co w poprzednich raportach) **wzrósł** przy 6 wątkach: `L0` 13,6 ms (było 8,6), `L1` 66,6 (42,7), `R` 15,1 (11,5), tylko `L2` spadł (52,3 wobec 68,8). Pojedyncza sprawa trwa dłużej o 30–55%, bo wątki rywalizują o zasoby serwera (nie badano o które), więc przepustowość rośnie wolniej niż liczba wątków. Łączna praca wątków wzrosła z 264 do 364 tys. s.

## 3. Pamięć węzłów i awaria PostgreSQL

### Węzły Mercury

![Pamięć węzłów](img/import-22m-2026-12-03-pamiec-wezlow.png)

Pamięć kontenerów (`memory.current`, limit 6 GiB = 6,44 GB) rośnie w pierwszych ok. 25 minutach do 5,3 GB, a potem powoli do 5,6–5,8 GB i zostaje na tym poziomie do końca ładowania. Maksimum: węzeł 1 5,81 GB, węzeł 2 5,62 GB, węzeł 3 5,65 GB (86–90% limitu). Żaden węzeł się nie zrestartował, w logach nie było błędów `ERROR`, a sterta po GC po imporcie to ok. 0,3 GB. Po zakończeniu importu (ok. 02:15) pamięć spadła do 2,3 GB. Pamięć węzłów jest więc stabilna, ale blisko limitu.

### PostgreSQL zabity przez OOM

Kontener `postgres-db` został zabity o 00:20:23 (`reason: OOMKilled`, kod 137), 5 h 16 min po starcie (19:04:04). Limit pamięci poda to 6 GiB (żądanie 3 GiB). Przed importem ustawiono (`ALTER SYSTEM`): `synchronous_commit=off`, `shared_buffers` 2 GB (było 128 MB), `effective_cache_size` 8 GB, `max_wal_size` 16 GB, `min_wal_size` 2 GB, `checkpoint_timeout` 15 min, `wal_compression`, `wal_buffers` 64 MB, `maintenance_work_mem` 512 MB; `max_connections` 400. W poprzednim kontenerze było 21 punktów kontrolnych (co 15 min, po ok. 14–17% buforów, 259–293 przetworzonych plików WAL) i 0 błędów w logu. Przyczyny zabicia nie ustalono (nie ma metryk pamięci PostgreSQL). Przypuszczenie: suma `shared_buffers`, buforów WAL, pamięci połączeń 18 wątków ładowarek i strony pamięci podręcznej plików WAL i danych liczonej do limitu cgroup. Z próbki wiadomo, że to dostrojenie **nie skróciło** ładowania (koszt sprawy bez zmian), więc nic nie dawało, a mogło zaszkodzić.

Skutki awarii:

- trzy grupy warstwy `R` (po jednej na węzeł) dostały błędy `RemoteInvocationFailureException` i zapisały po 1007 odrzuconych spraw (limit `MAX_REJECTED=1000` przerywa grupę), po czym ładowarki wznowiły te grupy,
- w plikach odrzuconych jest 3 021 wpisów z awarii: 2 549 `FsmGpsPosition` i 472 `FsmAgreement`,
- w bazie brakuje w stosunku do poprzedniego importu 2 280 `FsmGpsPosition` i 440 `FsmAgreement`, razem **2 720 spraw**, oraz 1 036 relacji (6 903 555 wobec 6 904 591); pozostałe 301 wpisów załadowało się przy ponownych podejściach (przypuszczenie),
- 46 razy w logu PostgreSQL: `the database system is not yet accepting connections` (ładowarki łączyły się w czasie odtwarzania).

Przyczyna utraty (wniosek z logów i z konstrukcji wznowienia grupy po `.progress`, kodu ładowarki w tej analizie nie czytano): sprawy z błędem połączenia trafiają do odrzuconych, a wznowiona grupa nie wraca do części oznaczonych jako przetworzone. Sprawy nie są więc doładowywane automatycznie. Pliki ZIP z częściami są jeszcze w podzie, a lista odrzuconych w `/work/state/rejected`, więc doładowanie jest możliwe.

### Powrót do domyślnych parametrów (3.12.2026)

Po awarii wycofano dostrojenie: `ALTER SYSTEM RESET` dla dziewięciu parametrów (`synchronous_commit`, `shared_buffers`, `effective_cache_size`, `max_wal_size`, `min_wal_size`, `checkpoint_timeout`, `wal_compression`, `wal_buffers`, `maintenance_work_mem`) i restart kontenera. `max_connections` zostało 400. Po restarcie baza i węzły działały bez błędów (`cases=21989888`). Następny import (3–4.12, 3.0.4.68) szedł już na parametrach domyślnych (`synchronous_commit=on`, `shared_buffers` 128 MB) i PostgreSQL nie padł, ale ładowanie było o ok. 5% wolniejsze. Nie rozdzielono wpływu parametrów od zmian w serwerze 3.0.4.66–68; zob. [2026-12-04-przebieg-importu-22-mln.md](2026-12-04-przebieg-importu-22-mln.md).

## 4. Wersje typów

![Wersje typów](img/import-22m-2026-12-03-wersje-typow.png)

| Miara | 28–29.11 (3.0.4.61) | 1–2.12 (3.0.4.63) | 2–3.12 (3.0.4.65) |
|---|---|---|---|
| Wersji typów | 1994 | 756 | **183** |
| Typów | 92 | 92 | 92 |
| Typów z 1 wersją | 31 | 39 | 39 |
| Najwięcej wersji jednego typu | 368 (`FSMServiceOrder`) | 454 (`FSMServiceOrderExtendedDetails`) | 8 (`FSMServiceOrderExtendedDetails`) |
| `FSMServiceOrderExtendedDetails` | 46 | 454 | **8** |
| Typów z polami o kilku wersjach definicji | brak danych | 48 (69 pól) | 45 (61 pól) |

Rozkład liczby wersji na typ: 1 wersja 39 typów, 2 wersje 36, 3 wersje 9, 4 wersje 3, po jednym typie z 5, 6 i 8 wersjami oraz dwa typy z 7. Najwięcej wersji mają `FSMServiceOrderExtendedDetails` (8), `FsmAcceptanceProtocol` (7), `FSMServiceOrder` (7), `SlmAppMobileDetails` (6) i `FsmTeam` (5). 128 611 spraw `FSMServiceOrderExtendedDetails` rozkłada się na 8 wersji (najliczniejsza ma 40 796). Poprawka zasady 17 wyeliminowała przełączanie definicji, które w poprzednim imporcie dawało 454 wersje.

![Narastanie wersji w czasie](img/import-22m-2026-12-03-wersje-w-czasie.png)

Pola z kilkoma wersjami definicji (np. `CrsClaim.bsCrsClientAddress`, `CrsDefectQuestionnaire.packageName`) zostają w 45 typach. To inny mechanizm niż lista kontra pole pojedyncze i nie był badany.

## 5. Poprawność

### Bilans spraw

| Pozycja | Spraw |
|---|---|
| Wyemitowane przez konwerter (11 fragmentów) | 21 993 283 |
| W bazie (`igo_da_cases`) | 21 989 888 (w tym 1 katalog CMIS założony przez serwer) |
| Załadowane z importu | 21 989 887 |
| Niezaładowane | 3 396 |
| – odrzucone zgodnie z regułą `bpmProcessId` (`CrsInitCase`) | 676 (poprzednio 684) |
| – utracone w awarii PostgreSQL (`FsmGpsPosition`, `FsmAgreement`) | 2 720 |

Osiem spraw `CrsInitCase` więcej niż poprzednio się załadowało. Przypuszczalnie dlatego, że reguła przyjmuje pierwszą z konfliktujących spraw, a przy innym podziale na grupy i wątki kolejność ładowania jest inna (nie sprawdzano). Status `lu2hgdb-full.sh` pokazuje 21 779 007 (98,9%): zaniżenie wynika z liczenia tylko ostatniego podejścia trzech wznowionych grup (liczba z bazy jest właściwa).

### Błędy

- `igo_da_case2subs_pkey`, `igo_di_sources_pkey`, `igo_da_groupcases_pkey`: **0** w całym imporcie (poprzedni kontener PostgreSQL miał 0 `ERROR`). Grupy `c00` założyły się bez błędu, bez wznowienia (zadziałał `getOrCreate` i bezpiecznik w ładowarce).
- Logi węzłów: 0 `ERROR`, 0 restartów.
- PostgreSQL: jedyny błąd to `FATAL: the database system is not yet accepting connections` (46 razy) w trakcie odtwarzania po OOM.

### Indeks

- Budowa trwała 3313 s (poprzednio 3655 s), CheckIndex bez błędów: 21 989 869 dokumentów, 5488 MB.
- W bazie jest 21 989 888 wierszy, więc **19 spraw nie ma w indeksie** (nadmiar w indeksie: 0): `FsmService` 7, `CrsService` 5, `FsmGpsPosition` 3 oraz po jednej z `FsmInstallationAddress`, `FSMServiceOrderDetailsFault`, `CrsFault`, `FsmAcceptanceProtocol`. W poprzednim imporcie brakowało 45, ale **z 19 brakujących identyfikatorów żaden nie powtarza się** z tamtych 45, więc braki są niedeterministyczne. Przyczyny nie ustalono (narzędzie loguje błędy pojedynczych dokumentów do `mercury-cmd.log`, ale plik rotuje się co 1 MB z jedną kopią, więc przy kilku tysiącach stron zostają tylko ostatnie ok. 2 MB i dawne błędy znikają).
- **Węzeł 3 nie przeładował indeksu:** zwraca 1 trafienie zamiast 21 989 869, a jego wolumen NFS ma indeks tak jak skopiowano (164 pliki, `segments_1`, 5,4 GB). Węzły 1 i 2 mają po 168 plików (`segments_4`: otworzyły indeks i dopisały segment). Potok kończy się `GOTOWE` mimo rozbieżności, więc końcowa weryfikacja nie przerywa przy niezgodnej liczbie trafień. Węzeł 3 wymaga przeładowania (restart albo wywołanie przeładowania indeksu), czego nie wykonano.
- `bench-lucene.sh calibrate` (te same 41 zapytania co w poprzednich pomiarach, kopia indeksu w podzie): 86,3 s, **41 z 41 `DIFFERENT_RESULTS`**, jak przed poprawkami. Drugi plan daje stałe liczby trafień (956, 2343, 4694), a pierwszy zmienia je między budowami indeksu (34, 24, 16 dla pierwszego zapytania), co sugeruje różnice w semantyce lub limitach planów, a nie w danych. Przyczyny nie badano.

## Wnioski

1. **Czas importu spadł o ok. 40%** (okno ładowania 6,06 h wobec 10,45 h; od startu do końca ładowania 6 h 14 min) dzięki trzem zmianom: konwerter w 8 wątkach z 11 fragmentami (32 min zamiast 3,3 h, `L0` nie czeka już na konwerter), 6 wątkom ładowarek (przepustowość grupy ×1,3–1,5) i tańszym odwołaniom do podspraw. Szacunek z próbki 1 mln (6,2 h) był trafny.
2. **Poprawki zadania 263 działają w pełnej skali:** 0 zatorów, 0 duplikatów kluczy, wersje typów 183 (−91% wobec 1994), a `FSMServiceOrderExtendedDetails` 8 wersji zamiast 454.
3. **Dostrojenie PostgreSQL nie dawało zysku i prawdopodobnie spowodowało OOM.** Należy wrócić do domyślnych parametrów (albo zmniejszyć `shared_buffers` i `max_wal_size` i dać podowi zapas), bo koszt pamięci nie ma uzasadnienia w tempie.
4. **Ładowarka traci dane przy awarii bazy:** błąd połączenia jest odrzuceniem sprawy, a wznowienie grupy go nie ponawia. Warto rozróżnić błąd infrastruktury (ponowić) od błędu reguły biznesowej (odrzucić) i doładować 2 720 spraw z istniejących części ZIP.
5. **Końcowa weryfikacja potoku powinna zawodzić** przy rozbieżności liczby trafień na węzłach (węzeł 3 zwraca 1, a potok kończy `GOTOWE`).
6. **Przepustowość zbliża się do ograniczeń po stronie serwera:** pojedyncza sprawa przy 6 wątkach trwa o 30–55% dłużej, a pamięć węzłów stoi na 86–90% limitu. Dalsze zwiększanie wątków nie jest uzasadnione bez zbadania rywalizacji (i bez zapasu pamięci, którego nie ma).

## Ograniczenia

- Koszt sprawy pochodzi z próbkowanych partii (co 10. partia, 55 279 partii); przy 6 wątkach zawiera czas oczekiwania na zasoby serwera.
- Liczby spraw w tabeli faz pochodzą z logów grup i są zaniżone dla `R` (ok. 1,3%) przez grupy wznowione po awarii.
- Przyczyna zabicia PostgreSQL jest przypuszczeniem (brak metryk pamięci bazy); nie sprawdzano, czy przy domyślnych parametrach i 6 wątkach do OOM by nie doszło.
- Różnica 301 wpisów między plikami odrzuconych a brakami w bazie (ponowne podejścia) jest przypuszczeniem.
- Nie sprawdzano, które identyfikatory są wśród 2 720 utraconych poza ich rozkładem na typy (z porównania liczności typów z poprzednim importem).
- 19 spraw poza indeksem i `DIFFERENT_RESULTS`: przyczyny niezbadane.
- Czasy faz w starych importach liczono jako pracę bez zatorów (pierwszy import) albo okno ładowania od pierwszej grupy (drugi); `L0` zawierała tam czekanie na konwerter, więc porównanie fazy `L0` dotyczy wpływu konwersji, a nie samego ładowania.
- Jeden przebieg każdej konfiguracji (brak powtórzeń, zakłócony awarią bazy).

## Dane i skrypty

Skrypty `parse.py` i `analyze-full.py` oraz dane (`groups.csv`, `batches.csv`, `mem-full.log`, `vers.csv`, `types-time.csv`, `db-types.csv`, `idx-types.txt`, `missing-in-index.txt`, `bench-lc-report.txt`, `pg-*.txt`, `data/logs/`) leżą w `tasks/hgdb/263-Bloakada-TypeCaseLogic.update/analiza-importu-2026-12-02/`. Wykresy powstają poleceniem `python analyze-full.py` (wymaga `matplotlib`). Dane poprzednich importów są w `analiza-importu-2026-12-01/` i w `tasks/hgdb/257-Test-porównawczy-dla-indeksu-Lucene-9/analiza-importu/`.
