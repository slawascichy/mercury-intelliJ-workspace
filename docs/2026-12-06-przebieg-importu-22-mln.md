# Przebieg szóstego importu 22 mln spraw na klastrze, po optymalizacji budowy wyniku (3.0.4.74, 6 wątków)

Artykuł opisuje szósty pełny import danych INEA (21 993 283 sprawy wyemitowane przez konwerter) na klastrze testowym `mercury-cluster` 5–6.12.2026. Serwer: 3.0.4.74 (zadanie 267: brak budowy odpowiedzi `saveList` przy `maxResults=0`, wsadowe ładowanie referencji i spraw zależnych, blokujące `Future.get()` zamiast sondowania), narzędzia `mercury-cmd` 3.1.4.54, ładowarki `THREADS=6`, konwersja `CONVERT_THREADS=8`, 11 fragmentów, indeks wstrzymany na czas ładowania i zbudowany z bazy. PostgreSQL pracował na parametrach domyślnych (jak w dwóch poprzednich importach). **Nowość: na węzłach wyłączono cache drugiego poziomu i cache zapytań Hibernate** (`JAVA_OPTS=-Dhibernate.cache.use_second_level_cache=false -Dhibernate.cache.use_query_cache=false`, zalecenie `preflight`); w poprzednich importach były włączone. Porównuje go z importami z 28–29.11 ([2026-11-28-przebieg-importu-22-mln.md](2026-11-28-przebieg-importu-22-mln.md), 3.0.4.61), 1–2.12 ([2026-12-01-przebieg-importu-22-mln.md](2026-12-01-przebieg-importu-22-mln.md), 3.0.4.63), 2–3.12 ([2026-12-03-przebieg-importu-22-mln.md](2026-12-03-przebieg-importu-22-mln.md), 3.0.4.65), 3–4.12 ([2026-12-04-przebieg-importu-22-mln.md](2026-12-04-przebieg-importu-22-mln.md), 3.0.4.68) i 4.12 ([2026-12-05-przebieg-importu-22-mln.md](2026-12-05-przebieg-importu-22-mln.md), 3.0.4.70). Procedurę opisuje [procedura-masowy-import-i-indeks-lucene.md](procedura-masowy-import-i-indeks-lucene.md).

Wszystkie godziny są w UTC (czas lokalny w Polsce to UTC+1).

## W skrócie

- **Ładowanie krótsze o 15,5%: okno 5,39 h wobec 6,38 h** (3.0.4.70). Od startu (22:54:04) do załadowania ostatniej części (04:27:45) minęło 5 h 34 min. Suma pracy wątków grup spadła z 386 896 s do 330 742 s (−14,5%). Każda faza jest krótsza: `L0` −13%, `L1` −21%, `L2` −48%, `R` −14% (sekcja 1). To pierwszy import szybszy niż 3.0.4.65 (6,06 h): −11%.
- **Przyczyny przyspieszenia nie da się rozdzielić.** W tym imporcie zmieniły się dwie rzeczy naraz: zmiany z zadania 267 (mniej pracy na wynik zapisu i odczyt) oraz wyłączony cache drugiego poziomu Hibernate. Pomiary opóźnienia z 5.12 (13 ms zamiast 48 ms na odczyt jednej sprawy, o 10–25 ms krócej na zapis) wskazują, że zmiany 267 mają udział, ale ile dokładnie, ten przebieg nie rozstrzyga. Największy względny zysk ma `L2` (51,6 → 28,4 ms na sprawę), czyli warstwa o największym koszcie odczytów podspraw.
- **Weryfikacja końcowa nie powiodła się: węzeł 1 widzi 1 trafienie** (węzły 2 i 3: 21 992 599). Potok zatrzymał się z komunikatem „nie ogłaszam GOTOWE” i **nie ogłosił `GOTOWE`**. To czwarty import z rzędu z jednym węzłem o 1 trafieniu (65: węzeł 3, 68: węzeł 1, 70: węzeł 3, 74: węzeł 1), tym razem mimo zapytania `cacheUsage=REFRESH` z warstwą `LUCENE` w weryfikacji. **Przyczynę ustaliłem w analizie po imporcie:** JVM węzła 1 zapisywał i czytał stary katalog `index/Case.old-full` (przestarzały wpis klienta NFS po podmianie plików), a nowy `index/Case` pozostał nietknięty; 1 trafienie to stary indeks z katalogiem CMIS (obserwacja 241, sekcja 5). Poprawka weryfikacji z 5.12 wykryła problem poprawnie (potok nie ogłosił `GOTOWE`), ale nie jest jego naprawą.
- **Bilans bez strat:** konwerter wyemitował 21 993 283 sprawy, w bazie jest 21 992 610 (w tym 1 katalog CMIS założony przez serwer), czyli załadowano 21 992 609. Niezaładowanych jest **674** (jak poprzednio): wszystkie to `CrsInitCase` odrzucone przez regułę `bpmProcessId`. Nieudanych partii: 0. Relacji 6 904 591, grup 9 182 211.
- **Indeks: 21 992 599 dokumentów, czyli 11 mniej niż spraw w bazie** (poprzednio 32, 25, 19; najmniej dotąd). Zbiór nie ma żadnego wspólnego elementu z brakami z importu 3.0.4.70. **Budowa trwała 6123 s (1 h 42 min) wobec 3656 s (61 min)**, czyli o 67% dłużej; przyczyny nie zbadano (sekcja 5).
- **Pamięć węzłów:** maksimum 5,63 GB (poprzednio 5,55 GB), 0 restartów węzłów i bazy.
- **Wersje typów: 186 w 92 typach** (181 w poprzednim imporcie).
- **Błędy PostgreSQL:** 0 błędów `igo_di_sources_pkey`; w logu jest 6 błędów składni i nieistniejącej kolumny, wszystkie z moich własnych zapytań pomiarowych w trakcie importu (nie z importu).

## Przebieg

| Czas (UTC) | Zdarzenie |
|---|---|
| 5.12 22:54:04 | Start potoku (`lu2hgdb-full.sh run`), indeksowanie wstrzymane na trzech węzłach; wszystkie trzy węzły 3.0.4.74 z `JAVA_OPTS` (L2 Hibernate wyłączony) |
| 5.12 22:54–23:04 | Prefaza: analiza indeksu źródłowego (71 typów korzeni, 15 959 093 spraw korzeni) |
| 5.12 23:04:24 | Pierwsza grupa `L0` |
| 5.12 23:34:11 | Koniec konwersji (11 fragmentów, 40 min 7 s od startu) |
| 6.12 00:07 / 00:48 / 00:54 | Początek `L1` / `L2` / `R` (korzenie) |
| 6.12 04:27:44 | Ostatnia grupa załadowana; 04:27:45 „wszystkie części załadowane” |
| 6.12 04:28:02–06:10:05 | Budowa indeksu z bazy (6123 s, 12 wątków, Xmx 6 GB) |
| 6.12 06:11:15 | `CheckIndex` w porządku: 21 992 599 dokumentów, 5510 MB |
| 6.12 06:12 | Kopia indeksu na trzy węzły, wymiana podów |
| 6.12 06:13:38 | Weryfikacja: węzeł 1 — 1 trafienie, węzły 2 i 3 — 21 992 599; **błąd, bez `GOTOWE`** |

## 1. Tempo w czasie

![Tempo ładowania w czasie](img/import-22m-2026-12-06-tempo-w-czasie.png)

| Faza | Czas | Grup | Spraw | Średnie tempo | Import 3.0.4.70 |
|---|---|---|---|---|---|
| `L0` | 1,05 h | 67 | 5 174 360 | 1375/s | 1,20 h, 1200/s |
| `L1` | 0,69 h | 20 | 786 185 | 318/s | 0,87 h, 253/s |
| `L2` | 0,10 h | 8 | 73 876 | 214/s | 0,19 h, 110/s |
| `R` | 3,56 h | 184 | 15 958 188 | 1245/s | 4,13 h, 1073/s |
| razem | 5,39 h | 279 | 21 992 609 | 1115/s (okno) | 6,38 h |

Tempo w oknach 15-minutowych: mediana 1334/s, 10. percentyl 421/s (fazy `L1` i `L2`), 90. percentyl 1459/s, maksimum 1518/s (poprzednio 1148 / 212 / 1277 / 1319), czyli +16%, +99%, +14%, +15%.

![Czas faz ładowania w sześciu importach](img/import-22m-2026-12-06-fazy.png)

### Porównanie z 3.0.4.65 i 3.0.4.70

| Faza | 3.0.4.65 | 3.0.4.70 | 3.0.4.74 | .70 → .74 | .65 → .74 |
|---|---|---|---|---|---|
| `L0` | 1,125 h | 1,197 h | 1,045 h | −0,152 h | −0,080 h |
| `L1` | 0,856 h | 0,865 h | 0,686 h | −0,179 h | −0,170 h |
| `L2` | 0,185 h | 0,186 h | 0,096 h | −0,090 h | −0,089 h |
| `R` | 3,896 h | 4,130 h | 3,560 h | −0,570 h | −0,336 h |
| razem | 6,062 h | 6,378 h | 5,389 h | −0,989 h | −0,673 h |

- Zysk względem .70 rozkłada się na `R` (58%), `L1` (18%), `L0` (15%) i `L2` (9%); względnie największy w `L2` (−48%) i `L1` (−21%).
- **Nie rozstrzygamy, czy wzrost z 3.0.4.68 (+5%) był skutkiem zmian kodu czy zasobów:** ten import jest szybszy o 11% od najlepszego poprzedniego (.65), więc „5% gorszy niż .65” nie obowiązuje, ale zmiany 267 i wyłączony cache L2 Hibernate działają razem i nie da się ich rozdzielić jednym przebiegiem. Do rozdzielenia potrzebny jest kolejny import na tym samym serwerze z włączonym cache drugiego poziomu albo próbka 1 mln spraw w obu wariantach.

## 2. Przepustowość a koszt sprawy

| Warstwa | .61 [ms] | .63 | .65 | .68 | .70 | **.74** |
|---|---|---|---|---|---|---|
| `L0` | 8,5 | 8,6 | 13,6 | 14,5 | 14,5 | **12,6** |
| `L1` | 42,8 | 42,7 | 66,6 | 66,4 | 67,7 | **54,0** |
| `L2` | 51,5 | 68,8 | 52,3 | 51,2 | 51,6 | **28,4** |
| `R` | 11,3 | 11,5 | 15,1 | 16,1 | 16,0 | **13,8** |

Suma pracy grup (przy kosztach z próbki): 330 742 s wobec 386 896 s (−14,5%). Koszt sprawy spadł we wszystkich warstwach (−13%, −20%, −45%, −14% wobec .70), po raz pierwszy od 3.0.4.61 poniżej wartości z 3.0.4.65 w `L1`, `L2` i `R`. Pierwsze dwa importy miały 3 wątki na ładowarkę, więc ich koszt nie jest wprost porównywalny.

![Koszt wg warstwy](img/import-22m-2026-12-06-koszt-wg-warstwy.png)

## 3. Pamięć węzłów

![Pamięć węzłów](img/import-22m-2026-12-06-pamiec-wezlow.png)

Maksimum pamięci kontenerów (`memory.current`, limit 6 GiB = 6,44 GB): węzeł 1 5,61 GB (03:06), węzeł 2 5,63 GB (04:26), węzeł 3 5,61 GB (04:26); 87% limitu. Pod koniec ładowania 5,37–5,49 GB. Żaden węzeł ani baza się nie zrestartowały. Pody węzłów mają po imporcie wiek ok. 4 h, bo zostały wymienione przy podmianie indeksu; logi z czasu ładowania zniknęły razem z nimi.

## 4. Wersje typów

![Wersje typów](img/import-22m-2026-12-06-wersje-typow.png)

| Miara | .61 | .63 | .65 | .68 | .70 | **.74** |
|---|---|---|---|---|---|---|
| Wersji typów | 1994 | 756 | 183 | 190 | 181 | **186** |
| Typów | 92 | 92 | 92 | 92 | 92 | 92 |
| Typów z 1 wersją | 31 | 39 | 39 | 39 | 39 | 39 |
| `FSMServiceOrderExtendedDetails` | 46 | 454 | 8 | 9 | 9 | 8 |

Rozkład liczby wersji na typ: 1 wersja 39 typów, 2 wersje 35, 3 wersje 9, 4 wersje 2, 5 wersji 3, 6 wersji 2, 7 wersji 1, 8 wersji 1. Najwięcej mają `FSMServiceOrderExtendedDetails` (8), `FsmAcceptanceProtocol` (7), `FSMServiceOrder` (6) i `SlmAppMobileDetails` (6). Różnice względem .70: `FsmDefectQuestionnaire` 5 (było 3), `CrsDefectQuestionnaireQuestionDict` 5 (4), `FSMServiceOrder` 6 (5), `CrsFault` 3 (2), `FSMServiceOrderDetailsFault` 4 (3), `FSMServiceOrderExtendedDetails` 8 (9). Liczba wersji zależy od kolejności zapisów przy równoległym ładowaniu, więc ±10 jest zwykłym rozrzutem.

![Narastanie wersji w czasie](img/import-22m-2026-12-06-wersje-w-czasie.png)

## 5. Poprawność

### Bilans spraw

| Pozycja | Spraw |
|---|---|
| Wyemitowane przez konwerter (11 fragmentów) | 21 993 283 |
| W bazie (`igo_da_cases`) | 21 992 610 (w tym 1 katalog CMIS założony przez serwer) |
| Załadowane z importu | 21 992 609 |
| Niezaładowane (odrzucone) | 674 |
| Relacje (`igo_da_case2subcase`) | 6 904 591 |
| Grupy | 9 182 211 |

Liczba odrzuconych (674) zgadza się z liczbą wierszy `REJECTED` w logach grup, wszystkie to `CrsInitCase` (reguła `bpmProcessId`). Logi grup raportują 0 nieudanych partii. Liczba partii zapisanych sprawa po sprawie (373 w poprzednim imporcie) nie została tym razem policzona, więc nie porównuję z poprzednią.

### Błędy PostgreSQL

Zero błędów `igo_di_sources_pkey` (poprzednio 1). W logu jest 6 błędów (składnia, `last_modify_date does not exist`), wszystkie pochodzą z zapytań, które sam wykonywałem do pomiarów w trakcie importu; nie są błędami importu. Checkpointów 26, w tym 21 wymuszonych przez WAL (`max_wal_size` 1 GB, `shared_buffers` 128 MB, `max_connections` 400); ostrzeżeń „checkpoints are occurring too frequently” nie sprawdzano osobno.

### Indeks

- Budowa trwała 6123 s (poprzednio 3656 s, +67%); `CheckIndex` bez błędów: 21 992 599 dokumentów, 5510 MB. Dłuższej budowy nie zbadano: konfiguracja (12 wątków, Xmx 6 GB) jest taka sama jak poprzednio według skryptu potoku, ale węzły i baza pracowały razem z narzędziem; żadnej z możliwych przyczyn (obciążenie bazy po imporcie, jej cache, `autovacuum`, inny stan dysku) nie sprawdzono.
- W bazie 21 992 610 wierszy, **w indeksie brakuje 11 dokumentów**, nadmiaru nie ma. Rozkład: `CrsService` 4, `Offer` 2, `FsmGpsPosition` 2, po 1 `FsmServiceOrderActivity`, `FsmCustomer`, `FsmAgreement`. Zbiór brakujących identyfikatorów **nie ma żadnego wspólnego elementu** z brakami z importu 3.0.4.70 (32), więc potwierdza się wniosek z poprzedniego raportu: braki są losowe i nie zależą od konkretnych danych. Wcześniej: 19, 25, 32, teraz 11.
- **Węzeł 1 zwracał 1 trafienie po wymianie indeksu: przyczyna ustalona na dowodach z plików.** Weryfikacja (`cacheUsage=REFRESH`, warstwa `LUCENE`, 06:13:38) wykazała: węzeł 1: 1, węzły 2 i 3: 21 992 599. Ślady z klastra:
  - `index/Case` na węźle 1 (nowy indeks): `segments_1`, 101 plików, `write.lock` z mtime kopii (04:28:07), czyli **nikt go nie otworzył do zapisu**. Węzły 2 i 3 mają w `Case` `segments_3` z 06:13 i świeży `write.lock`.
  - `index/Case.old-full` na węźle 1 (stary indeks sprzed importu, przemianowany przez potok): **zapisy po podmianie** (`write.lock` 06:12:40 tuż po komunikacie „Przekazywanie dokumentów Lucene włączone” 06:12:40,375, `segments_8` i `_6.*` 06:13:08–09, katalog zmieniony 06:13:39, w chwili weryfikacji). Na węzłach 2 i 3 `Case.old-full` jest nietknięty (22:53).
  - Węzeł 1 wystartował pierwszy (06:12:32; węzły 2 i 3 mają dodatkowy init `wait-for-master`, start 06:12:56–59), więc jego JVM rozwiązał ścieżkę `index/Case` na stary katalog (przypuszczenie: przestarzały wpis klienta NFS na workerze po `mv` i `tar` wykonanych na serwerze NFS; mount `nfs4 vers=4.2`, domyślne limity pamięci atrybutów). To ten sam mechanizm, który obserwacja 241 opisała 5.12 dla węzła 3; wtedy nie dało się go odtworzyć, teraz zapisy w złym katalogu są udokumentowane.
  - 1 trafienie to stary indeks z jednym dokumentem (katalog CMIS założony przy starcie węzła), co tłumaczy, czemu `REFRESH` nie pomógł: odświeżał warstwę wyników, a czytnik wskazywał zły katalog.
  - **Stan wygasł sam:** zapytanie o 10:35 dało na węźle 1 pełny wynik (21 992 599) z nowego `Case` (inode zgodny z serwerem). Moment powrotu nieustalony: w logu węzła brak zapytań w międzyczasie.
  - **Ryzyko do restartu węzła 1:** jego writer (MASTER od 06:13:15) był otwarty na starym katalogu, więc do restartu nie zapisywać na nim spraw ani nie uruchamiać indeksowania.
  - Obserwacje 239 i 241 pozostają otwarte (dopisany ślad 6.12). Propozycje poprawki potoku: odczekać ≥ 2 min po kopii przed `scale --replicas=1`, przenosić stary indeks poza `index/`, sprawdzać po starcie, czy `Case.old-full` nie ma plików nowszych niż start, a przy 1 trafieniu restartować węzeł i powtórzyć `verify`.
- `bench-lucene.sh calibrate` w tym imporcie nie był uruchamiany.

## Wnioski

1. **Zmiany z zadania 267 i wyłączony cache L2 Hibernate skracają ładowanie o 15,5%** (6,38 → 5,39 h; koszt sprawy −13% do −45% zależnie od warstwy), bez strat danych (bilans identyczny jak w poprzednim imporcie: 674 odrzuconych, wszystkie `CrsInitCase`). Udział każdej z dwóch zmian trzeba zmierzyć osobno.
2. **Import nie jest zamknięty:** weryfikacja wykazała węzeł z 1 trafieniem, `GOTOWE` nie ogłoszono. Problem występuje w czterech importach z rzędu na zmiennym węźle; przyczyną jest start JVM węzła na przestarzałym wpisie katalogu NFS (zapisy trafiły do `Case.old-full`), a nie cache wyników. Węzeł 1 wymaga restartu przed zapisami i ponownego `verify`; poprawka potoku opisana w sekcji 5.
3. **Budowa indeksu wydłużyła się o 67%** (1 h 42 min), choć ładowanie skróciło się; to osobne zagadnienie do zbadania (nie powiązane z ładowaniem).
4. **Braki w indeksie nadal losowe i mniejsze** (11, zero wspólnych z poprzednimi zbiorami); przyczyna w przebiegu budowy, nie w danych (obserwacja 240).
5. **Do zrobienia po imporcie:** zdjąć `JAVA_OPTS` z węzłów (`kubectl -n mercury-cluster set env deploy/mercury-nodeN JAVA_OPTS-`), po czym ewentualnie powtórzyć pomiar z włączonym cache L2 w celu rozdzielenia wpływu.

## Ograniczenia

- Jeden przebieg każdej konfiguracji; różnice poniżej kilku procent mieszczą się w rozrzucie, zysk 15% jest większy od niego.
- **Zmienne mieszane:** zmiany 267 i wyłączony cache L2 Hibernate wprowadzono razem, więc przyspieszenia nie da się przypisać jednej z nich.
- Koszt sprawy pochodzi z próbkowanych partii (co 10. partia) i zawiera czas oczekiwania na zasoby serwera.
- Logi węzłów z czasu importu zniknęły po wymianie podów (podmiana indeksu o 06:12); nie policzono błędów serwera ani `ConcurrentModificationException`.
- W trakcie importu wykonywałem odczytowe zapytania do bazy (pomiary); mogły one minimalnie obciążyć PostgreSQL, nie zmieniały danych. Zapisu testowego świadomie nie robiłem.
- Liczby partii zapisanych sprawa po sprawie nie policzono.
- Brak weryfikacji końcowej: `GOTOWE` nie zostało osiągnięte. Mechanizm 1 trafienia (zapisy do `Case.old-full` po stronie NFS) opiera się na śladach plików i logu węzła; przyczyna przestarzałego wpisu NFS jest przypuszczeniem, a moment samoistnego powrotu węzła 1 do właściwego katalogu nieustalony.

## Dane i skrypty

Skrypty `parse.py`, `analyze-full.py`, `collect-1205.sh` oraz dane (`groups.csv`, `batches.csv`, `mem-full.log`, `progress.log`, `vers.csv`, `types-time.csv`, `db-types.csv`, `idx-types.txt`, `missing-in-index.txt`, `missing-by-type.txt`, `pg-*.txt`, `nodes.txt`, `balance.txt`, `data/logs/`) leżą w `tasks/hgdb/267-Optymalizacja-zwrotki-metody-saveList/analiza-importu-2026-12-05/`. Wykresy powstają poleceniem `py -3.12 analyze-full.py` (wymaga `matplotlib`). Dane poprzednich importów są w `tasks/hgdb/263-Bloakada-TypeCaseLogic.update/analiza-importu-2026-12-04/` (3.0.4.70), `analiza-importu-2026-12-03/` (3.0.4.68), `analiza-importu-2026-12-02/`, `analiza-importu-2026-12-01/` i w `tasks/hgdb/257-Test-porównawczy-dla-indeksu-Lucene-9/analiza-importu/`.
