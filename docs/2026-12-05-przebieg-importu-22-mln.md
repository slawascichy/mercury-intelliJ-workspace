# Przebieg piątego importu 22 mln spraw na klastrze, po poprawce `ConcurrentModificationException` (3.0.4.70, 6 wątków)

Artykuł opisuje piąty pełny import danych INEA (21 993 283 sprawy wyemitowane przez konwerter) na klastrze testowym `mercury-cluster` 4.12.2026. Serwer: 3.0.4.70 (3.0.4.68 plus poprawki z gałęzi `hgdb-263b`: synchronizacja zbioru podtypów w `extractSubType` i `SavedValueLogic.saveSavedValue` przez `getOrCreate`), narzędzia `mercury-cmd` 3.1.4.50, ładowarki `THREADS=6`, konwersja `CONVERT_THREADS=8`, 11 fragmentów, indeks wstrzymany na czas ładowania i zbudowany z bazy. PostgreSQL pracował na parametrach domyślnych (jak w poprzednim imporcie). Porównuje go z importami z 28–29.11 ([2026-11-28-przebieg-importu-22-mln.md](2026-11-28-przebieg-importu-22-mln.md), 3.0.4.61), 1–2.12 ([2026-12-01-przebieg-importu-22-mln.md](2026-12-01-przebieg-importu-22-mln.md), 3.0.4.63), 2–3.12 ([2026-12-03-przebieg-importu-22-mln.md](2026-12-03-przebieg-importu-22-mln.md), 3.0.4.65) i 3–4.12 ([2026-12-04-przebieg-importu-22-mln.md](2026-12-04-przebieg-importu-22-mln.md), 3.0.4.68). Procedurę opisuje [procedura-masowy-import-i-indeks-lucene.md](procedura-masowy-import-i-indeks-lucene.md).

Wszystkie godziny są w UTC (czas lokalny w Polsce to UTC+1).

## W skrócie

- **Czas bez zmian: 6 h 35 min od startu do załadowania ostatniej części** (16:18:12–22:52:59), okno ładowania 6,38 h, dokładnie tyle co w imporcie 3.0.4.68 (6,38 h). Z budową indeksu i kopią na węzły do komunikatu `GOTOWE` minęło 7 h 40 min (23:58:09; poprzednio 7 h 37 min). Poprawka z `hgdb-263b` nie zmienia czasu importu, bo nie miała go skrócić. **W stosunku do importu 3.0.4.65 (6,06 h) jest to +0,32 h (+5%), prawie w całości z `R` (+0,23 h) i `L0` (+0,07 h); `L1` (+0,01 h) i `L2` (+0,001 h) bez zmian, czyli `L2` nie został przyspieszony** (sekcja 1).
- **Poprawka `ConcurrentModificationException` działa:** w poprzednim imporcie 4 partie typów innych niż `CrsInitCase` (`FsmAgreement` 2, `FsmTeam` 1, `FSMServiceOrder` 1) zapisały się sprawa po sprawie po błędzie. Teraz takich partii jest 0; zostają tylko partie `CrsInitCase` (373, poprzednio 366), które zawodzą ze względu na regułę `bpmProcessId`. Logów serwera z czasu importu nie ma (węzły wymieniono przy podmianie indeksu), więc przyczynę poprzednich czterech błędów wnioskuję z kodu i z gałęzi poprawki, a nie z logu.
- **Bilans bez strat:** konwerter wyemitował 21 993 283 sprawy, w bazie jest 21 992 610 (w tym 1 katalog CMIS założony przez serwer), czyli załadowano 21 992 609. Niezaładowanych jest **674** (poprzednio 675, 676, 684): wszystkie to `CrsInitCase` odrzucone przez regułę `bpmProcessId`, zgadza się z licznikiem w logach grup. Relacji jest 6 904 591, tyle co zawsze.
- **Wersje typów: 181 w 92 typach** (190 w poprzednim imporcie; 1994 → 756 → 183 → 190 → 181). Zbiór wersji zależy od kolejności zapisów, więc ±10 jest normalnym rozrzutem.
- **Pamięć węzłów niższa:** maksimum 5,55 GB (poprzednio 6,11 GB), bez nagrywania JFR; żaden węzeł się nie zrestartował, PostgreSQL bez przerwy.
- **Indeks:** zbudowany w 61 min (3656 s), 21 992 578 dokumentów, czyli **o 32 mniej niż spraw w bazie** (poprzednio 25, 19, 45). Zbiory brakujących identyfikatorów w trzech ostatnich importach **nie mają żadnego wspólnego elementu** (19, 25 i 32 identyfikatory, 0 wspólnych), więc braki nie zależą od konkretnych danych.
- **`GOTOWE` mimo węzła, który widzi 1 trafienie:** tym razem węzeł 3 (w 3.0.4.68 węzeł 1, w 3.0.4.65 węzeł 3). Stan trwał ponad 11 godzin i nie przeszedł sam, więc to nie jest wyścig weryfikacji z przeładowaniem indeksu. Węzeł zaczął zwracać pełny wynik po zapytaniach z `cacheUsage=NONE`. W `mercury-cmd` poprawiono weryfikację (obserwacja 241).
- W logu PostgreSQL 1 błąd `igo_di_sources_pkey` (poprzednio 2, wcześniej 0).

## Przebieg

| Czas (UTC) | Zdarzenie |
|---|---|
| 4.12 16:18:12 | Start potoku (`lu2hgdb-full.sh run`), indeksowanie wstrzymane na trzech węzłach; drugi komunikat „uruchamiam potok” o 16:19:32 |
| 4.12 16:29:54 | Konwersja fragmentu `c00` (1/11) po prefazie (analiza indeksu i skan modeli typów, 10 min 22 s od startu) |
| 4.12 16:30:13 | Pierwsze grupy `L0` (ładowanie rusza 19 s po końcu pierwszego fragmentu) |
| 4.12 17:00:27 | Koniec konwersji (`c10`), 42 min 15 s od startu |
| 4.12 17:42 / 18:34 / 18:45 | Początek `L1` / `L2` / `R` (korzenie) |
| 4.12 20:19 | Zerwany strumień `kubectl exec` (`tls: bad record MAC`) w sesji obserwacyjnej; potok działa dalej w `screen` na masterze |
| 4.12 22:52:59 | Załadowano ostatnią część (`wszystkie części załadowane`) |
| 4.12 22:53:32–23:54:28 | Budowa indeksu z bazy (3656 s), `CheckIndex` w porządku o 23:55:43 |
| 4.12 23:56:28–23:56:48 | Kopia indeksu na trzy węzły (101 plików, 5475 MB) |
| 4.12 23:58:09 | `GOTOWE` (węzły 1 i 2: 21 992 578 trafień, węzeł 3: 1) |

## 1. Tempo w czasie

![Tempo ładowania w czasie](img/import-22m-2026-12-05-tempo-w-czasie.png)

| Faza | Czas | Grup | Spraw | Średnie tempo | Import 3.0.4.68 |
|---|---|---|---|---|---|
| `L0` | 1,20 h | 68 | 5 174 360 | 1200/s | 1,20 h, 1197/s |
| `L1` | 0,87 h | 20 | 786 185 | 253/s | 0,85 h, 256/s |
| `L2` | 0,19 h | 8 | 73 876 | 110/s | 0,19 h, 110/s |
| `R` | 4,13 h | 184 | 15 958 188 | 1073/s | 4,14 h, 1072/s |

Tempo w oknach 15-minutowych: mediana 1148/s, 10. percentyl 212/s (fazy `L1` i `L2`), 90. percentyl 1277/s, maksimum 1319/s (poprzednio 1144 / 219 / 1281 / 1318). Różnice mieszczą się w 1%.

![Czas faz ładowania w pięciu importach](img/import-22m-2026-12-05-fazy.png)

Zagłębienie `FSMServiceOrder` na początku `R` (partie ok. 4,5 s) opisane w poprzednim raporcie nie jest tu szczegółowo analizowane; tempo całej fazy `R` jest niemal identyczne.

### Skąd bierze się wydłużenie w stosunku do importu 3.0.4.65

Import jest o 0,32 h (5%) dłuższy niż 3.0.4.65 (6,06 h). Rozbicie na fazy pokazuje, **która warstwa za to odpowiada**:

| Faza | 3.0.4.65 | 3.0.4.70 | Różnica | Udział we wzroście | Koszt sprawy .65 → .70 [ms] |
|---|---|---|---|---|---|
| `L0` | 1,125 h | 1,197 h | +0,072 h | 23% | 13,6 → 14,5 (+7%) |
| `L1` | 0,856 h | 0,865 h | +0,009 h | 3% | 66,6 → 67,7 (+2%) |
| `L2` | 0,185 h | 0,186 h | +0,001 h | 0,3% | 52,3 → 51,6 (−1%) |
| `R` | 3,896 h | 4,130 h | +0,234 h | 74% | 15,1 → 16,0 (+6%) |
| razem | 6,062 h | 6,378 h | +0,316 h | 100% | |

(Czasy `R` z 3.0.4.65 dotyczą 15 744 586 spraw zapisanych w logach; po doliczeniu ok. 213 tys. spraw z grup wznowionych po awarii bazy tempo `R` wynosi ok. 1137/s, czyli ok. 3,90 h, tyle samo.)

- **`L1` i `L2` nie zmieniły się** (w granicach rozrzutu między przebiegami). W szczególności **`L2` nie został przyspieszony**: poprawki z 3.0.4.66–68 (odwołania do podspraw, historia) nie dotknęły tego, co dominuje w tej warstwie (ok. 52 ms na sprawę wobec ok. 15 ms w `L0` i `R`).
- **Całe wydłużenie to `R` (74%) i `L0` (23%)**, czyli dwie warstwy z największą liczbą spraw (16 mln i 5 mln), w których koszt sprawy wzrósł o 6–7%.
- **Skok nastąpił między 3.0.4.65 a 3.0.4.68 i został:** 3.0.4.68 i 3.0.4.70 mają tę samą długość każdej fazy co do 0,01 h. Poprawki z `hgdb-263b` niczego nie zmieniły.
- W tym samym kroku zmieniły się **dwie rzeczy naraz**: kod serwera (3.0.4.66–68) i parametry PostgreSQL (w 3.0.4.65 `synchronous_commit=off`, większe `shared_buffers` i `max_wal_size`; od 3.0.4.68 wartości domyślne). Warstwy o największym udziale zapisu (`L0`, `R`) ucierpiałyby najbardziej, co pasuje do danych, ale to **tylko przypuszczenie, osłabione wcześniejszym pomiarem**: próbka 1 mln spraw z 2.12 (3 wątki, 3.0.4.65 z dostrojonym PostgreSQL wobec 3.0.4.64 bez dostrojenia) dała praktycznie ten sam koszt sprawy (`L0` 9,5 wobec 9,6 ms, `R` 11,8 wobec 11,4 ms), więc parametry bazy wtedy nie były dźwignią. Tamten pomiar był jednak przy 3 wątkach, a rywalizacja o zasoby rośnie przy 6, więc nie wyklucza wpływu w pełnej skali. Próbki A–D na 3.0.4.70 przy 6 wątkach (niżej) pokazały, że parametry bazy nie zmieniają czasu ładowania.

### Próbki PostgreSQL A–D (5.12.2026, 3.0.4.70)

Cztery próbki po 1 024 224 spraw (przedział haszu `[0,01; 0,056)`, `CHUNKS=2`, `THREADS=6`, `CONVERT_THREADS=8`, `BATCH=40`, bez budowy indeksu), z wyczyszczeniem klastra między nimi (procedura z `README.md` w `mercury-lu2hgdb/cluster`) i jedną zmianą parametrów bazy na wariant. Skrypt `~/lu2hgdb-run/pg-samples.sh` na masterze, wyniki w `~/lu2hgdb-run/pgsample/`.

| Wariant | Parametry PostgreSQL | Start | Koniec | Czas ładowania | Checkpointy (WAL / czasowe) | Pamięć poda bazy |
|---|---|---|---|---|---|---|
| A | domyślne (`synchronous_commit=on`, `shared_buffers` 128 MB, `max_wal_size` 1 GB) | 14:57:13 | 15:31:02 | **33 min 49 s** | 12 (9 / 4) | 3,75 GB |
| B | A + `synchronous_commit=off` | 15:36:49 | 16:10:42 | **33 min 53 s** | 11 (9 / 3) | 3,75 GB |
| C | B + `shared_buffers=1GB` | 16:14:28 | 16:48:40 | **34 min 12 s** | 11 (9 / 3) | 4,36 GB |
| D | C + `max_wal_size=4GB` | 16:52:52 | 17:26:45 | **33 min 53 s** | 6 (0 / 7) | 4,36 GB |

- **Parametry bazy nie przyspieszają ładowania:** rozrzut czasu między wariantami jest poniżej 1%, mimo że `max_wal_size=4GB` całkowicie usunął checkpointy wymuszone przez WAL (z 9 na 0), a `shared_buffers=1GB` zwiększył pamięć poda o ok. 0,6 GB (limit 6 GiB, bez zagrożenia OOM). Ostrzeżeń „checkpoints are occurring too frequently” nie było w żadnym wariancie. Wniosek: w próbce baza nie jest wąskim gardłem, a hipoteza „dostrojony PostgreSQL tłumaczy różnicę względem 3.0.4.65” nie ma poparcia.
- **Zastrzeżenie:** w pełnym imporcie (7,7 h pracy bazy) checkpointów było 588 (426 wymuszonych WAL), więc `max_wal_size` mógłby mieć wpływ dopiero przy długiej pracy z całym zbiorem; próbka 1 mln spraw tego nie rozstrzyga. Wariant „pełny import z `max_wal_size=4GB`” nie był mierzony.
- **Porównanie z próbką 2.12 (3.0.4.65, dostrojony PostgreSQL, 6 wątków: 23 min 2 s):** obecne próbki są o ok. 47% dłuższe, a pełny import tylko o 5%. Obie liczby nie pasują do siebie, więc próbka z 2.12 nie jest porównywalna bez dodatkowych sprawdzeń (np. te same wartości `CONVERT_THREADS`, `CONVERT_XMX`, stan klastra i workera, kolejność wariantów); nie wyciągamy z niej wniosku o regresji.
- Po próbkach przywrócono parametry domyślne (`ALTER SYSTEM RESET` trzech parametrów, restart bazy) i `run.env` pełnego importu. W bazie zostaje próbka D (1 024 224 spraw).

## 2. Przepustowość a koszt sprawy

| Warstwa | Koszt sprawy 3.0.4.61 [ms] | 3.0.4.63 | 3.0.4.65 | 3.0.4.68 | 3.0.4.70 |
|---|---|---|---|---|---|
| `L0` | 8,5 | 8,6 | 13,6 | 14,5 | 14,5 |
| `L1` | 42,8 | 42,7 | 66,6 | 66,4 | 67,7 |
| `L2` | 51,5 | 68,8 | 52,3 | 51,2 | 51,6 |
| `R` | 11,3 | 11,5 | 15,1 | 16,1 | 16,0 |

Pierwsze dwa importy miały 3 wątki na ładowarkę, pozostałe 6, więc koszt „ms pracy wątku na sprawę” nie jest bezpośrednio porównywalny między tymi grupami (więcej wątków oznacza dłuższe oczekiwanie na zasoby). Suma pracy grup (przy kosztach z próbki) wynosi 386 896 s wobec 387 377 s w 3.0.4.68 (−0,1%). Czyli **poprawki z `hgdb-263b` nie zmieniły kosztu sprawy** w żadnej warstwie. Wniosek z poprzedniego raportu pozostaje w mocy: odczyty na sprawę po zmianach 3.0.4.66–68 są tańsze w liczbie zapytań, ale ograniczeniem w pełnej skali są zasoby wspólne (PostgreSQL, blokady, zapis), a nie odczyty.

![Koszt wg warstwy](img/import-22m-2026-12-05-koszt-wg-warstwy.png)

## 3. Pamięć węzłów

![Pamięć węzłów](img/import-22m-2026-12-05-pamiec-wezlow.png)

Maksimum pamięci kontenerów (`memory.current`, limit 6 GiB = 6,44 GB): węzeł 1 5,55 GB (20:57), węzeł 2 5,54 GB (22:37, koniec ładowania), węzeł 3 5,53 GB (23:52, kopia indeksu); 86% limitu. W poprzednim imporcie maksimum węzła 1 wynosiło 6,11 GB, ale zawyżało je nagrywanie JFR, którego tym razem nie było. Żaden węzeł się nie zrestartował, nie było pełnych GC. Po imporcie pamięć spadła do ok. 2,1–2,2 GB.

Logi węzłów dostępne teraz obejmują tylko czas po wymianie podów przy podmianie indeksu (23:56). W każdym jest po 1 wpisie `ERROR`: `/ehcache.properties (No such file or directory)` (`Configurations.java:192`) przy starcie. To najpewniej ten sam wpis, który w poprzednim imporcie liczono jako „1 `ERROR` na węzeł”: komunikat startowy, nie błąd importu. Błędów z czasu ładowania logi nie obejmują.

## 4. Wersje typów

![Wersje typów](img/import-22m-2026-12-05-wersje-typow.png)

| Miara | 28–29.11 (.61) | 1–2.12 (.63) | 2–3.12 (.65) | 3–4.12 (.68) | 4.12 (.70) |
|---|---|---|---|---|---|
| Wersji typów | 1994 | 756 | 183 | 190 | **181** |
| Typów | 92 | 92 | 92 | 92 | 92 |
| Typów z 1 wersją | 31 | 39 | 39 | 39 | 39 |
| `FSMServiceOrderExtendedDetails` | 46 | 454 | 8 | 9 | 9 |

W porównaniu z poprzednim importem różnice: `SLMAddressGroupDSB` 2 (było 6), `FsmDefectQuestionnaire` 3 (5), `SlmAddress` 4 (5), `CrsFault` 2 (3), `CrsRequest` 2 (3), `FSMServiceOrderDetailsFault` 3 (4), `FsmCompany` 3 (2); suma różnic −9. Rozkład liczby wersji na typ: 1 wersja 39 typów, 2 wersje 36, 3 wersje 10, 4 wersje 2, 5 wersji 2, 6 wersji 1, 7 wersji 1, 9 wersji 1. Najwięcej mają `FSMServiceOrderExtendedDetails` (9), `FsmAcceptanceProtocol` (7), `SlmAppMobileDetails` (6), `FSMServiceOrder` (5) i `FsmTeam` (5). Liczba wersji zależy od kolejności zapisów przy równoległym ładowaniu, więc po jednym przebiegu nie ma powodu wiązać różnicy z poprawką.

![Narastanie wersji w czasie](img/import-22m-2026-12-05-wersje-w-czasie.png)

## 5. Poprawność

### Bilans spraw

| Pozycja | Spraw |
|---|---|
| Wyemitowane przez konwerter (11 fragmentów) | 21 993 283 |
| W bazie (`igo_da_cases`) | 21 992 610 (w tym 1 katalog CMIS założony przez serwer) |
| Załadowane z importu | 21 992 609 |
| Niezaładowane (odrzucone) | 674 |

Liczba odrzuconych (674) zgadza się z liczbą wierszy `REJECTED` w logach grup i wszystkie dotyczą `CrsInitCase` (reguła `bpmProcessId`; poprzednio 675, 676 i 684, więc kolejność ładowania nieznacznie zmienia wynik). Relacje: 6 904 591. Ewentualne straty po awarii PostgreSQL z importu 3.0.4.65 nie wystąpiły.

### Partie zapisane sprawa po sprawie

| Typ | 3.0.4.68 | 3.0.4.70 |
|---|---|---|
| `CrsInitCase` | 366 | 373 |
| `FsmAgreement` | 2 | 0 |
| `FsmTeam` | 1 | 0 |
| `FSMServiceOrder` | 1 | 0 |

Partie `CrsInitCase` zawodzą z powodu reguły `bpmProcessId` (każda kończy się odrzuceniem pojedynczych spraw). Pozostałe cztery partie z poprzedniego importu zawiodły z innego powodu i po poprawce `extractSubType` nie wystąpiły. Przyczyny wcześniejszych czterech nie da się potwierdzić logiem serwera, więc to **korelacja z poprawką**, a nie dowód. Po jednym przebiegu 0 wobec 4 może też mieścić się w rozrzucie, bo błąd zależy od kolejności wątków.

### Błędy PostgreSQL

Jeden błąd `duplicate key value violates unique constraint "igo_di_sources_pkey"` (proces 72912); poprzednio 2, wcześniej 0. Znany wyścig przy tworzeniu źródeł; wpływu na bilans nie widać (wszystkie niezaładowane sprawy to odrzucenia `CrsInitCase`). Ustawienia bazy: wartości domyślne (poza `max_connections=400`).

### Indeks

- Budowa trwała 3656 s (poprzednio 3455 s, +6%), `CheckIndex` bez błędów: 21 992 578 dokumentów, 5475 MB w 101 plikach (poprzednio 5574 MB, 92 pliki).
- W bazie jest 21 992 610 wierszy, więc **brakuje 32 dokumentów**, nadmiaru w indeksie nie ma. Rozkład: `FsmGpsPosition` 12, `CrsService` 8, `Offer` 4, `FsmService` 4, po 1 `SlmGpsPosition`, `SlmAppMobileDetails`, `FsmAgreement`, `FsmAdditionalActivity`.
- **Braki są losowe:** porównanie zbiorów brakujących identyfikatorów w importach 3.0.4.65 (19), 3.0.4.68 (25) i 3.0.4.70 (32) pokazuje **zero wspólnych identyfikatorów**. Gdyby przyczyną były dane konkretnej sprawy (np. pole, którego nie da się zindeksować), te same sprawy znikałyby za każdym razem. Pozostają przyczyny zależne od przebiegu budowy: błąd jednego dokumentu albo strony w wątku budującym indeks (`LuceneIndexFullBuilderThread`), pominięcie dokumentu `null`, albo niezgodność odczytu bazy w trakcie budowy. Narzędzie loguje błędy dokumentów do `mercury-cmd.log` z rotacją co 1 MB i jedną kopią, więc w godzinnej budowie dawne błędy znikają. Dopóki log nie zostanie powiększony (albo osobny plik tylko z `ERROR`), przyczyny nie da się wskazać.
- **Węzeł 3 zwraca 1 trafienie po `GOTOWE`.** Pliki indeksu na węźle 3 są takie same jak na pozostałych w chwili kopiowania (101 plików, 5475 MB); węzły 1 i 2 mają później `segments_3`, bo jako MASTER zrobiły commit, a węzeł 3 (SLAVE, nietknięty) nadal `segments_1`. W logu węzła 3 nie ma błędów ani zmiany roli Lucene. Stan trwał ponad 11 godzin (10:58 UTC następnego dnia) i zniknął po zapytaniach z `cacheUsage=NONE`, bez żadnej zmiany na dysku. Co dokładnie węzeł zapamiętał, nie jest ustalone (obserwacja 241). To trzeci import z rzędu, w którym jeden węzeł ma ten sam objaw, za każdym razem inny (65: węzeł 3, 68: węzeł 1, 70: węzeł 3).
- `bench-lucene.sh calibrate` (41 zapytań, kopia indeksu w podzie) w tym imporcie **nie był uruchamiany**; wcześniejszy wynik to 41 z 41 `DIFFERENT_RESULTS` (89,2 s na 3.0.4.68).

## Wnioski

1. **Poprawka z `hgdb-263b` jest bezpieczna w pełnej skali** (0 awarii, bilans bez strat, 0 partii typów innych niż `CrsInitCase` zapisanych sprawa po sprawie) i **nie zmienia czasu importu** (6,38 h, koszt sprawy bez zmiany). Jej wpływ można mierzyć tylko liczbą partii zapisanych sprawa po sprawie, a nie czasem.
2. **Czas importu jest ustabilizowany na ok. 6,4 h, ale o 5% gorszy niż w 3.0.4.65:** trzy ostatnie importy 6,06 h, 6,38 h i 6,38 h; wzrost leży w `R` i `L0`, a `L1` i `L2` się nie zmieniły (sekcja 1), przy czym kod (3.0.4.66–68) i parametry PostgreSQL zmieniły się jednocześnie, więc przyczyny nie rozdzielono. Dalszy zysk wymaga zmiany w ścieżce zapisu lub odpowiedzi serwera, a nie kolejnych poprawek odczytów (zob. zadanie 267, odpowiedź `saveList`). Próbki PostgreSQL A–D (sekcja 1) wykluczyły parametry bazy jako przyczynę w skali 1 mln spraw: czas ładowania 33,8–34,2 min niezależnie od `synchronous_commit`, `shared_buffers` i `max_wal_size`.
3. **Braki w indeksie są losowe** (zero wspólnych identyfikatorów w trzech budowach), więc nie szukać w danych sprawy. Do zbadania przez dwukrotną budowę z powiększonym logiem i porównanie zbiorów.
4. **Weryfikacja końcowa potoku była wadliwa i jest poprawiona:** `pipeline.sh verify` używa `cacheUsage=REFRESH` z warstwą `LUCENE`, przyjmuje oczekiwaną liczbę spraw i kończy się kodem 1 przy wyniku niższym o więcej niż 0,1%; `lu2hgdb-full.sh` nie ogłasza `GOTOWE` po błędzie. Zmiana nie była użyta w tym imporcie (zrobiono ją po jego zakończeniu), więc w następnym imporcie warto ją sprawdzić.
5. **Otwarte:** przyczyna 1 trafienia na węźle (obserwacja 241), przyczyna braków w indeksie (obserwacja 240), `DIFFERENT_RESULTS` 41/41 (zadanie 257), nowe pomiary kalibracji na tym indeksie.

## Ograniczenia

- Jeden przebieg każdej konfiguracji; różnice poniżej kilku procent mieszczą się w rozrzucie.
- Koszt sprawy pochodzi z próbkowanych partii (co 10. partia) i zawiera czas oczekiwania na zasoby serwera.
- Logi węzłów z czasu importu zniknęły po wymianie podów; nie policzono wystąpień `ConcurrentModificationException` ani innych błędów serwera, a wniosek o skuteczności poprawki opiera się na liczbie partii zapisanych sprawa po sprawie w logach ładowarek.
- Ten import nie miał nagrywania JFR; pamięć węzła 1 nie jest zawyżona jak w poprzednim.
- Tempo `bench-lucene.sh calibrate` i porównanie wyników zapytań nie powstały dla tego indeksu.
- Błąd `igo_di_sources_pkey` ma jeden wpis bez znacznika czasu w zebranych danych.

## Dane i skrypty

Skrypty `parse.py` i `analyze-full.py` oraz dane (`groups.csv`, `batches.csv`, `mem-full.log`, `progress.log`, `vers.csv`, `types-time.csv`, `db-types.csv`, `idx-types.txt`, `missing-in-index.txt`, `missing-by-type.txt`, `pg-*.txt`, `nodes.txt`, `balance.txt`, `data/logs/`) leżą w `tasks/hgdb/263-Bloakada-TypeCaseLogic.update/analiza-importu-2026-12-04/`. Wykresy powstają poleceniem `py -3.12 analyze-full.py` (wymaga `matplotlib`). Dane poprzednich importów są w `analiza-importu-2026-12-03/` (3.0.4.68), `analiza-importu-2026-12-02/`, `analiza-importu-2026-12-01/` i w `tasks/hgdb/257-Test-porównawczy-dla-indeksu-Lucene-9/analiza-importu/`.
