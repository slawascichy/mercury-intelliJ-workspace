# Zadanie 257: porównanie Lucene 7.5.0 (b) i Lucene 9.12.3 (c), 2026-11-27

Raport z pierwszego pomiaru wariantów (b) i (c) z `TASK.md` na zanonimizowanych danych INEA załadowanych do bazy narzędziem `mercury-lu2hgdb`. Dane liczbowe w plikach `porownanie-lucene-7-vs-9-2026-11-27.csv` (kalibracja, mediany z trzech przebiegów) i `porownanie-lucene-7-vs-9-2026-11-27-wspolbieznosc.csv`. Zapytania zredukowano do nazw pól (bez wartości).

**Wniosek w jednym zdaniu:** na tym (małym) zbiorze Lucene 9 zwraca **dokładnie te same wyniki** co Lucene 7.5, a czasy są **zbliżone** (kalibracja: (c) ok. 9% szybszy w planach najlepszych; współbieżność: (c) ok. 10–20% wolniejszy przy 4 i 8 klientach, w granicach szumu między przebiegami). Na tej podstawie **nie można** podjąć decyzji o progach `CostOptimizer` ani wykluczyć regresji na pełnym zbiorze (22 mln spraw).

## Co mierzono i na czym

| Element | Wariant (b) | Wariant (c) |
| :--- | :--- | :--- |
| Lucene | 7.5.0 | 9.12.3 |
| Java | 17 | 17 |
| Kod | commit `147a8de8b` repozytorium `mercury` (rodzic migracji na Lucene 9 z zadania 191), wypakowany `git archive` | bieżąca gałąź `hgdb-257` (3.0.4.47) |
| Indeks (baza -> `generate-lucene Case`) | 328 039 spraw, 103 MB, 7 segmentów, `CheckIndex` bez problemów | 328 039 spraw, 91 MB (po starcie węzła 1 usunięty 1 dokument, 7 segmentów), `CheckIndex` bez problemów |
| Zbiór zapytań | te same 40 zapytań (generator kalibracji `QueryGenerator` na indeksie (c), seed 42, plik `queries.txt`) | j.w. |
| Test | `LuceneCalibrationPerfTest`, `LuceneConcurrencyPerfTest` (`mercury-lucene-indexes`) | j.w. |

Warunki: komputer autora (Windows, JDK 17, `-Xmx6g`), indeksy na dysku NVMe `F:`, Terracotta i ActiveMQ uruchomione. Brak izolacji zasobów (inne procesy mogą działać), więc pomiary są **orientacyjne**. Przebiegi (b) i (c) wykonywano **na zmianę** (b, c, b, c, b, c), żeby wyrównać wpływ stanu maszyny.

**Dane nie są tym samym co baseline (a) z zadania 119.** Indeks powstał z bazy (tylko pola `stored`, dane zanonimizowane, faza 1 INEA 0,1% korzeni plus zbiory testowe: 328 039 spraw wobec 22 mln w oryginale). Porównania z `baseline-2026-10-25.csv` nie robiono.

## Budowa indeksu z bazy

Obie budowy: `mercury-cmd generate-lucene Case --threads 16` w podzie węzła 1 na lokalnym dysku poda, ta sama baza (328 039 spraw).

| | (b) Lucene 7.5.0 | (c) Lucene 9.12.3 |
| :--- | :--- | :--- |
| Czas | ok. 2,7 min (13:00:51 do ok. 13:03:35) | ok. 2,7 min (11:58:08 do ok. 12:00:50) |
| Rozmiar | 103 MB | 91 MB (o 12% mniej) |

Dla (b) w podzie użyto jarów serwera 3.0.4.44 i Lucene 7.5.0 (katalog `lib44` zamiast `lib`), konfiguracja i baza jak dla (c). Jeden przebieg każdy, więc różnicy czasu budowy nie rozstrzygam; rozmiar jest zgodny z oczekiwaniem (nowsze kodeki Lucene 9 są zwięźlejsze, przypuszczenie).

## Zgodność wyników

- Dla **wszystkich 40 zapytań** status i liczba trafień są identyczne w obu wariantach i we wszystkich sześciu przebiegach (0 rozbieżności).
- 37 zapytań wykonało się poprawnie (z tego 33 mają trafienia, 4 mają 0). 3 zapytania kończą się błędem w **obu** wariantach (`NumberFormatException` na polu `sla`): w testowym mapperze (`FakeCaseMapper`, opis pól z `LuceneSearchableFields.json` dla INEA) pole `sla` jest liczbowe, a po anonimizacji ma wartości tekstowe. To artefakt uprzęży testowej i anonimizacji, nie różnica Lucene.
- Czego ten test **nie sprawdza**: wartości `score`, listy słów pomijanych `StandardAnalyzer` (od Lucene 8), `totalHits` jako dolnego ograniczenia po przekroczeniu progu. Te znane zmiany zachowania Lucene 9 (zob. `TASK.md`) wymagają osobnych testów na zapytaniach z tekstem pełnotekstowym.

## Czasy zapytań (kalibracja, 37 zapytań OK)

Sumy czasów (ms) z trzech przebiegów (5 powtórzeń każdego zapytania w przebiegu):

| Plan | (b) przebiegi 1/2/3 | (c) przebiegi 1/2/3 | mediana (c)/(b) |
| :--- | :--- | :--- | :--- |
| korzeń najpierw (`rootFirst`) | 3417 / 3442 / 3434 | 3508 / 3445 / 3708 | 1,02 |
| dziecko najpierw (`childFirst`) | 2524 / 2602 / 2548 | 2234 / 2240 / 2328 | 0,88 |
| najlepszy ze stałych planów | 2147 / 2204 / 2161 | 1976 / 1971 / 2065 | 0,91 |

Dla 29 zapytań, w których najlepszy plan (b) trwa co najmniej 20 ms: mediana stosunku (c)/(b) = **0,94**; (c) szybszy o ponad 10% w 10 zapytaniach, wolniejszy o ponad 10% w 4, bez istotnej różnicy w 15. Największe spowolnienia (c) to ok. 15 ms (43 do 58 ms, zapytanie z `technologyId`). Rozrzut sumy między przebiegami tego samego wariantu to ok. 2% dla (b) i 5% dla (c), więc różnica 9% jest większa od szumu, ale nadal niewielka.

Bezwzględne czasy są małe (typowe zapytanie to kilkadziesiąt milisekund), bo zbiór jest ok. 70 razy mniejszy niż INEA.

## Współbieżność (pulpit 6 paneli, 10 odświeżeń na klienta, mediana z 3 przebiegów)

Czas odświeżenia całego pulpitu (ms), mediana z trzech przebiegów; w nawiasach zakres przebiegów:

| Klienci | p50 (b) | p50 (c) | (c)/(b) | p95 (b) | p95 (c) | (c)/(b) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | 167 (160 do 174) | 166 (164 do 173) | 0,99 | 241 | 253 | 1,05 |
| 4 | 197 (196 do 221) | 218 (198 do 239) | 1,11 | 264 | 317 | 1,20 |
| 8 | 260 (249 do 314) | 287 (263 do 332) | 1,10 | 310 | 380 | 1,23 |

Wszystkie panele (P1 do P6) przy 8 klientach: p50 o ok. 5 do 11% wyższy w (c), p95 o ok. 5 do 20% wyższy. Zakresy przebiegów obu wariantów **zachodzą na siebie** (np. 249 do 314 ms w (b) przy 8 klientach), więc różnica jest na granicy szumu. Wymaga powtórzenia na większym zbiorze i z izolacją zasobów, zanim uzna się ją za regresję.

Zastrzeżenie: panele P5 i P6 filtrują po nazwach miast INEA (Poznań, Leszno), których po anonimizacji nie ma, więc te dwa panele mogą zwracać mało lub nic. Test mierzy więc głównie panele P1 do P4 (zapytania grupujące z zakresem dat). Nie weryfikowano liczności wyników paneli.

## Wnioski

1. **Zgodność:** pełna dla zapytań kalibracyjnych (strukturalne, po polach z danymi). To warunek konieczny, spełniony.
2. **Wydajność:** brak wyraźnej różnicy (kalibracja: (c) lekko szybszy; współbieżność: (c) lekko wolniejszy, w granicach szumu). Nie ma podstaw do pilnych poprawek (np. rezygnacji z `ExactTotalHitsSearch`), ale też nie ma dowodu, że ich nie trzeba na pełnym zbiorze.
3. **Progi `CostOptimizer`:** bez decyzji. Kalibracja progów zależy od bezwzględnych liczności (zob. `TASK.md`, punkt 2 pytań), więc wymaga pełnego zbioru (decyzja D z planu 2026-11-27). Raport kalibracji dla (c) (`recommended.properties`, `report.txt`) zapisano w pliku roboczym, nie jest wnioskiem.
4. **Rozmiar indeksu:** Lucene 9 daje ok. 12% mniejszy indeks (91 wobec 103 MB), czas budowy taki sam.

## Ograniczenia

- Zbiór ok. 70 razy mniejszy niż INEA (328 039 wobec 22 mln spraw): różnice mogą rosnąć lub maleć ze skalą.
- Dane tylko z pól `stored`, zanonimizowane (zachowują strukturę i rozkład licznościowy, nie rozkład wartości).
- Uprząż testowa (`FakeCaseMapper`, `QueryExplainPlan` bez serwera i bazy), nie pełna ścieżka usług.
- Brak izolacji zasobów komputera; trzy pary przebiegów, nie powtórzenia na różnych maszynach.
- Tryb `cost` (wybór planu przez optymalizator) nie był porównywany: kalibracja mierzy `rootFirst`, `childFirst` i najlepszy stały plan.

## Jak powtórzyć

1. Indeksy: `F:\mercury-indexes\hgdb257-lucene7\Case` (Lucene 7.5.0) i `F:\mercury-indexes\hgdb257-lucene9\Case` (Lucene 9.12.3), zbudowane z bazy `mercury-db` komendą `generate-lucene Case` w podzie węzła 1 (procedura: `docs/procedura-masowy-import-i-indeks-lucene.md`; dla (b) w podzie z jarami 3.0.4.44 i Lucene 7.5.0).
2. Konfiguracje Lucene: `mercury-lucene-indexes/src/test/resources/properties/scichy/test-lucene-hgdb257-l7.properties` i `-l9.properties` (jak `test-lucene-inea-maxhits1m.properties`, inny `lucene.base.indexDir`; pliki nieśledzone w `mercury`).
3. Kod (b): `git archive 147a8de8b | tar -x -C <katalog>` w repozytorium `mercury` (nie ruszać gałęzi `hgdb-257`).
4. Uruchomienie (z katalogu wariantu): `mvn -o test -pl mercury-lucene-indexes -am -Dtest=LuceneCalibrationPerfTest -DfailIfNoTests=false -Dperf.query=true -Dperf.typeCodeCaseSensitive=true -Dperf.maxResults=1000000 -DadditionalArgLine=" -Dperf.typeCodeCaseSensitive=true -Dperf.cal.runs=5 -Dperf.cal.out=<katalog> -Dperf.cal.generate=0 -Dperf.cal.queries=<queries.txt> -Dmercury.lucene.config.file=/properties/scichy/test-lucene-hgdb257-l<7|9>.properties -Dmercury.config.file=/properties/scichy/test-mercury3.properties -Dsclogger.config.file=/properties/scichy/sclogger.properties -Xmx6g"`. Dla współbieżności `-Dtest=LuceneConcurrencyPerfTest` z `-Dperf.rounds=10 -Dperf.report=<plik.csv>`.
5. **Pułapki:** (1) flaga `-Dperf.typeCodeCaseSensitive=true` jest **konieczna** dla indeksu z bazy (kody typów zachowują wielkość liter), bez niej wszystkie zapytania dają 0 trafień; wcześniej zapisana flaga `perf.typeCodeLower` nie istnieje w kodzie; (2) **`-am` jest konieczne**, bo bez niego test bierze z lokalnego repozytorium Maven nieaktualny moduł `mercury-lucene-indexes-api` zbudowany pod Lucene 7 (`NoSuchMethodError: TopDocs.getMaxScore()`); (3) przebiegi (b) i (c) wykonuj na zmianę, a nie seriami.
