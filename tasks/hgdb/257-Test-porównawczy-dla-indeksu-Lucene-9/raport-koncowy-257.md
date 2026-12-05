# Zadanie 257: raport końcowy porównania Lucene 7.5.0 i 9.12.3

Status dokumentu: **uzupełniony 2026-12-05**. Pomiary na pełnej skali (22 mln spraw): kalibracja planów i współbieżność dla Lucene 7.5 (indeks INEA) i Lucene 9.12 (indeks r3 zbudowany z bazy), zgodność wyników, budowa indeksu. Niezbadane: wnioski o `ExactTotalHitsSearch` i `totalHitsThreshold`, porównanie na identycznych danych (indeks 7.5 z tej samej bazy), wykres Ehcache z dwoma serwerami Terracotta.
Raport nie zawiera wartości z danych osobowych; nazwy pól i zapytań z indeksu INEA nie trafiają do tego pliku.

## Wniosek końcowy

**Migracja na Lucene 9.12.3 nie wykazała zysku wydajności ani straty. Ten pomiar nie rozstrzyga o różnicy między wersjami, bo porównywane indeksy mają różne dane.**

- Kalibracja planów na pełnej skali (41 zapytań, 3 powtórzenia): sumy czasów planów są zbliżone (Lucene 7.5 na indeksie INEA: najlepszy plan stały 16,9 s; Lucene 9.12 na indeksie r3: 17,2 s, różnica 1–3%). **To nie jest dowód parytetu:** każdy indeks ma własny zestaw 41 wygenerowanych zapytań (inne pola i wartości), więc sumy zestawiają różne zapytania na różnych danych; mówią o rzędzie wielkości, nie o różnicy wersji. Plan „dziecko najpierw” jest w obu wariantach ok. 9 razy tańszy od „korzenia najpierw”.
- Współbieżność (pulpit 6 paneli): jedyny panel porównywalny między różnymi danymi (P3, grupowanie po mieście) jest w Lucene 9 nieco wolniejszy (p50 358 wobec 334 ms przy 1 kliencie, 767 wobec 574 ms przy 8). Pozostałych paneli nie da się porównać, bo indeksy mają różne dane (INEA oryginalny i r3 zanonimizowany z przesuniętymi datami), więc nie wnioskujemy o zysku ani stracie.
- Zgodność wyników: na próbce 328 tys. spraw oba warianty zwracają te same wyniki; na 22 mln z `maxHits` 1 000 000 w każdym wariancie 41 z 41 zapytań ma zgodne wyniki planów.
- `totalHitsThreshold` (`ExactTotalHitsSearch`) sprawdzono: w 117 153 wywołaniach żadne dziecko nie miało więcej trafień niż `numHits`, więc próg `numHits + 1` nie daje zysku i nie zmienia wyniku (sekcja 4). Kod produkcyjny bez zmian.
- Uzasadnienie migracji należy opierać na wsparciu i bezpieczeństwie bibliotek (Java 17, aktualna linia Lucene), a nie na wydajności. Pomiar nie wykrył szkody, ale z powodu różnych danych nie wyklucza małej różnicy w żadną stronę (jedyny porównywalny panel P3 jest w Lucene 9 o 7–34% wolniejszy). Rozstrzygnąłby go indeks 7.5 zbudowany z tej samej bazy.
- Efekty uboczne zadania: wykryto i naprawiono wyścig na współdzielonym `Calendar` (`SecurityContextHelper`), który powodował ciche braki 19–45 dokumentów w indeksie budowanym z bazy (poprawka na `hgdb-257c`, budowa r3 daje komplet 21 992 610 dokumentów); wykryto błąd opcji `MAX_HITS` w `bench-lucene.sh`, który unieważnił wcześniejsze wnioski „41 z 41 `DIFFERENT_RESULTS`” (obserwacje 240, 243 i 244).

## 1. Pytania zadania i krótkie odpowiedzi

| Pytanie (z `TASK.md`) | Odpowiedź | Źródło / stan |
| :--- | :--- | :--- |
| Czy zapytania zwracają te same wyniki? | **Tak.** Na zbiorze 328 039 spraw tak (40 zapytań). Na 22 mln spraw 41 z 41 `DIFFERENT_RESULTS` z wcześniejszych pomiarów było błędem skryptu (limit 10000 zamiast 500 000, obserwacja 243); po poprawce i z `maxHits` 1 000 000: 41 z 41 OK w obu wariantach (przy limicie 500 000 dwa zapytania z korzeniem 550 981 trafień, obserwacja 244). | `porownanie-lucene-7-vs-9-2026-11-27.md`; `TASK.md` (ocena po imporcie 3.0.4.63, wpis w `tasks/hgdb/263-*/TASK.md`); `263-*/analiza-importu-2026-12-03/bench-lc-report.txt`. Wyjaśnione (sekcja 3 i 4) |
| Czy zapytania są szybsze, czy wolniejsze? | **Brak wykazanej różnicy (nie rozstrzygnięte).** 22 mln: sumy czasów planów zbliżone (1–3%), ale z różnych zestawów zapytań na różnych danych; panel P3 w Lucene 9 nieco wolniejszy; pozostałe panele nieporównywalne (różne dane). Mały zbiór: kalibracja (c) ok. 9% szybsza. | `porownanie-lucene-7-vs-9-2026-11-27.md`. Sekcja 4 raportu (kalibracja, `node1`, współbieżność) |
| Ile trwa budowa indeksu i ile zajmuje? | 22 mln spraw (3.0.4.58): 4 802 s (1 h 20 min), 5 384 MB, 25 segmentów, `CheckIndex` w porządku. | `TASK.md`, sekcja „Indeks z bazy dla 22 mln spraw”. Na 3.0.4.68: 3455 s (58 min), 5574 MB, 21 992 584 dokumenty (sekcja 5). Indeks r3 na 3.0.4.70: 3404 s (57 min), 5374 MB, 149 plików, 21 992 610 dokumentów (komplet), `CheckIndex` w porządku. Porównania budowy z Lucene 7.5 na tych samych danych nie wykonano |
| Czy trzeba przestroić `CostOptimizer`, `maxHits`, pamięć? | **`CostOptimizer`:** nie ma powodu do zmian na podstawie parytetu wydajności (kalibracja na r3 daje `recommended.properties`, decyzję o ich przyjęciu podejmuje autor). **`maxHits`:** pomiary wymagają limitu powyżej liczności największego korzenia (ok. 551 tys.); `lucene.query.maxHits` w obrazie Docker (500 000) jest poniżej niej, więc plan „korzeń najpierw” może obcinać zbiór największego korzenia (do decyzji autora). **Pamięć:** bez zmian (węzły do 5,55 GB w imporcie, sterta testów 6 GB wystarcza). | decyzja po pomiarze; zob. `maxhits-mercury-vs-lucene` (efektywny limit = min dwóch parametrów) |

## 2. Dane i metoda

- Źródło: indeks INEA 3.0 (Lucene 7, 22 028 880 dokumentów, 624 pola; `raport-pol-inea-3.0.md`) zanonimizowany i załadowany do HgDB narzędziem `mercury-lu2hgdb`;
  indeks Lucene 9 budowany z bazy (`generate-lucene Case`). Indeksu źródłowego Lucene 9 nie otworzy (`IndexFormatTooOldException`), więc porównanie idzie przez bazę.
- Zmienne: wersja Lucene (7.5.0 / 9.12.3) i JDK (8 / 17). Wersje serwera: 3.0.4.44 (Java 17 + Lucene 7.5.0) i 3.0.4.45 i nowsze (Lucene 9.12.3).
- Zbiory: (1) próbka 328 039 spraw (`porownanie-lucene-7-vs-9-2026-11-27.md`), (2) pełny import 21 992 600 spraw (28–29.11, 3.0.4.58), (3) kolejne pełne importy
  1–2.12 (3.0.4.63), 2–3.12 (3.0.4.65), 3–4.12 (3.0.4.68). Porównanie importów: `docs/2026-12-04-przebieg-importu-22-mln.md`.
- Zapytania: 41 z kalibracji zadania 119 (`queries.txt`), tryby planu `cost`, `rootFirst`, `none`; współbieżność: `LuceneConcurrencyPerfTest`.
- Warunki pomiaru:
  - **Porównanie (b) i (c) na komputerze lokalnym** (Maven, `mvn -o test -pl mercury-lucene-indexes -am`, lokalne kopie indeksów na dysku `F:`):
    `-Dperf.query=true -Dperf.maxResults=1000000 -Duser=scichy`, JVM testu `-Xmx6g`, `-Dmercury.config.file=/properties/scichy/test-mercury3.properties`,
    `-Dsclogger.config.file=/properties/scichy/sclogger.properties`. Konfiguracja Lucene: (b) `test-lucene-inea-maxhits1m.properties`, (c)
    `test-lucene-hgdb257-r3.properties` (oba z `lucene.query.maxHits=1000000`; „maxhits1m” oznacza ten limit zamiast domyślnego 10 000);
    dla (c) dodatkowo `-Dperf.typeCodeCaseSensitive=true` (indeks z bazy zachowuje wielkość liter w kodach typów).
    Kalibracja: `-Dperf.cal.generate=41 -Dperf.cal.runs=3`; współbieżność: `-Dperf.rounds=10 -Dperf.clients=1,4,8`. Przebiegi (b) i (c) szły
    na zmianę (kalibracja b, c, współbieżność b, c); skrypt `cmp-lucene.sh`.
  - **`ExactTotalHitsSearch`:** te same flagi i konfiguracja (c), tryby `-Dperf.ets.mode=EXACT|N1|CHECK` w kopii kodu z instrumentacją.
  - **Benchmarki na klastrze** (`bench-lucene.sh calibrate`, indeks r3 na węźle, `-Xmx6g` narzędzia): `MAX_HITS=500000`, wpisywane do
    `config/mercury.properties` na czas pomiaru, bo limit Dockera wynosi 10000 (obserwacja 243); największy korzeń ma 550 981 trafień, więc przy
    500 000 dwa zapytania dają różnice planów (obserwacja 244), a przy 1 000 000 ich nie ma.
  - Nie zapisano: pamięci RAM i procesora komputera lokalnego oraz wersji JDK poszczególnych przebiegów (do uzupełnienia, jeśli
    mają wejść do publikacji).

## 3. Zgodność wyników

- Próbka 328 039 spraw: te same wyniki w (b) i (c) (`porownanie-lucene-7-vs-9-2026-11-27.md`).
- 22 mln spraw: 41 z 41 `DIFFERENT_RESULTS` także po poprawkach zadania 263 (test na 3.0.4.63; czas 86 s wobec 90,5 s). Drugi plan daje prawie te same trafienia,
  pierwszy waha się między budowami indeksu i jest mniejszy; hipoteza: różnica semantyki albo limitów planów, nie danych. **Nie zbadano.**
- Braki w indeksie względem bazy: 45 spraw (import 3.0.4.63), 19 spraw (3.0.4.65), 25 spraw (3.0.4.68; głównie `FsmGpsPosition` 12), za każdym razem inne identyfikatory,
  przyczyny niewyjaśnione (zob. obserwacja 240 i `TASK.md` zadania 263).
- `bench-lucene.sh calibrate` po imporcie 3.0.4.68 (te same 41 zapytań, kopia indeksu w podzie): 89,2 s, **41 z 41 `DIFFERENT_RESULTS`**
  (poprzednio 86,3 s i 90,5 s). Różnice liczby trafień między planami są duże (np. 5 i 956; 10 294 i 10 000), więc nie wynikają z zaokrągleń. Pełny wynik: `263-*/analiza-importu-2026-12-03/bench-lc-report.txt`.
- **Korekta (5.12.2026, obserwacje 243 i 244):** wynik „41 z 41 `DIFFERENT_RESULTS`” w trzech powyższych pomiarach był skutkiem błędu skryptu, nie indeksu: opcja `MAX_HITS` nie działała, więc `Context.maxResults` zostawało na 10000 (`mercury.query.maxHits` w podzie), a plan „korzeń najpierw” obcinał zbiór korzeni do 10000 (np. 23 wobec 574 trafień). Po poprawce `bench-lucene.sh` (limit 500000 wpisywany do `config/mercury.properties` na czas pomiaru) na indeksie r3 (21 992 610 dokumentów, komplet względem bazy): **39 OK i 2 `DIFFERENT_RESULTS`** (116 029 wobec 116 036 i 234 143 wobec 234 257 trafień, `truncated=true`; przyczyna do zbadania, obserwacja 244). Wcześniejsze wnioski o `DIFFERENT_RESULTS` 41/41 uznać za nieważne.
- Do pomiarów na węzłach: po podmianie indeksu na r3 węzły 1 i 2 zwracają 21 992 610, a **węzeł 3 pracuje na `Case.old-full`** (JVM ma zmapowane pliki ze starego katalogu, 21 992 578 trafień; restart nie pomógł, przyczyna nieznana). Przed pomiarami na węźle trzeba sprawdzić `verify`.
- **Trafienia i plany per zapytanie** (kalibracja 41 zapytań, `-Dperf.cal.generate=41`, bez treści zapytań). **Uwaga:** zapytania
  kalibracji są generowane z danych danego indeksu (inne wartości i inne pola w (b) i (c): szablony nie zgadzają się dla żadnego z 41
  numerów), więc wiersze o tym samym numerze **nie są tym samym zapytaniem** i tabel nie wolno zestawiać wiersz do wiersza. Tabele
  pokazują, że w obu indeksach wszystkie 41 zapytań ma zgodne plany (`OK`), a żadne nie jest obcięte; porównanie (b) i (c) działa więc
  na sumach czasów (sekcja 4), nie na zapytaniach.

  Tabela (c): Lucene 9.12.3, indeks r3 z bazy (21 992 610 spraw), limit 1 000 000:

| Q | Status planów | Trafienia | Obcięte | rootFirst [ms] | childFirst [ms] | najlepszy stały plan [ms] | korzenie @1 mln | dzieci @1 mln |
|---|---|---|---|---|---|---|---|---|
| Q01 | OK | 527 | false | 3711 | 46 | 46 | 224803 | 576 |
| Q02 | OK | 2343 | false | 5792 | 63 | 63 | 379595 | 2232 |
| Q03 | OK | 7591 | false | 8592 | 103 | 103 | 550981 | 10895 |
| Q04 | OK | 7124 | false | 8649 | 190 | 190 | 550981 | 53375 |
| Q05 | OK | 108310 | false | 9135 | 1211 | 1211 | 550981 | 116063 |
| Q06 | OK | 37085 | false | 9122 | 929 | 929 | 550981 | 236398 |
| Q07 | OK | 137666 | false | 4618 | 1656 | 1656 | 224803 | 239354 |
| Q08 | OK | 2270 | false | 2954 | 540 | 540 | 44725 | 236398 |
| Q09 | OK | 10221 | false | 3131 | 569 | 569 | 18322 | 239354 |
| Q10 | OK | 290 | false | 2815 | 518 | 518 | 5283 | 239354 |
| Q11 | OK | 375 | false | 16643 | 244 | 244 | 541 | 143038 |
| Q12 | OK | 442 | false | 203 | 517 | 203 | 512 | 239354 |
| Q13 | OK | 940 | false | 3644 | 27 | 27 | 224803 | 642 |
| Q14 | OK | 2940 | false | 3603 | 41 | 41 | 224803 | 2130 |
| Q15 | OK | 4694 | false | 5643 | 50 | 50 | 379595 | 4601 |
| Q16 | OK | 15371 | false | 5700 | 132 | 132 | 379595 | 14924 |
| Q17 | OK | 49380 | false | 3900 | 521 | 521 | 224803 | 65618 |
| Q18 | OK | 115484 | false | 4511 | 1419 | 1419 | 224803 | 201632 |
| Q19 | OK | 21591 | false | 3678 | 728 | 728 | 201632 | 236398 |
| Q20 | OK | 19539 | false | 3397 | 638 | 638 | 33043 | 239354 |
| Q21 | OK | 12034 | false | 1430 | 559 | 559 | 12044 | 184624 |
| Q22 | OK | 1524 | false | 1328 | 465 | 465 | 1845 | 184624 |
| Q23 | OK | 484 | false | 133 | 359 | 133 | 512 | 133568 |
| Q24 | OK | 338 | false | 397 | 457 | 397 | 344 | 184624 |
| Q25 | OK | 696 | false | 3595 | 26 | 26 | 224803 | 529 |
| Q26 | OK | 2389 | false | 3647 | 38 | 38 | 224803 | 2017 |
| Q27 | OK | 2960 | false | 3680 | 47 | 47 | 224803 | 5195 |
| Q28 | OK | 8952 | false | 3794 | 111 | 111 | 224803 | 13371 |
| Q29 | OK | 62672 | false | 3917 | 531 | 531 | 224803 | 62672 |
| Q30 | OK | 208391 | false | 4565 | 1834 | 1834 | 224803 | 133568 |
| Q31 | OK | 101056 | false | 2576 | 1217 | 1217 | 128611 | 184624 |
| Q32 | OK | 38479 | false | 2305 | 732 | 732 | 40127 | 184624 |
| Q33 | OK | 1400 | false | 1620 | 334 | 334 | 8154 | 143038 |
| Q34 | OK | 3631 | false | 1415 | 339 | 339 | 4076 | 133568 |
| Q35 | OK | 8 | false | 24 | 278 | 24 | 512 | 108162 |
| Q36 | OK | 0 | false | 15 | 201 | 15 | 0 | -1 |
| Q37 | OK | 494 | false | 3600 | 22 | 22 | 224803 | 504 |
| Q38 | OK | 1845 | false | 3617 | 32 | 32 | 224803 | 1845 |
| Q39 | OK | 6580 | false | 3663 | 61 | 61 | 224803 | 4852 |
| Q40 | OK | 12044 | false | 3655 | 92 | 92 | 224803 | 12044 |
| Q41 | OK | 43392 | false | 3886 | 376 | 376 | 224803 | 44725 |

  Tabela (b): Lucene 7.5.0, indeks INEA (22 028 880 dokumentów), limit 1 000 000 (konfiguracja `maxhits1m`):

| Q | Status planów | Trafienia | Obcięte | najlepszy stały plan [ms] |
|---|---|---|---|---|
| Q01 | OK | 2832 | false | 74 |
| Q02 | OK | 18155 | false | 158 |
| Q03 | OK | 7591 | false | 112 |
| Q04 | OK | 6952 | false | 209 |
| Q05 | OK | 99678 | false | 1082 |
| Q06 | OK | 37085 | false | 847 |
| Q07 | OK | 137666 | false | 1555 |
| Q08 | OK | 42452 | false | 796 |
| Q09 | OK | 86 | false | 543 |
| Q10 | OK | 1236 | false | 556 |
| Q11 | OK | 557 | false | 461 |
| Q12 | OK | 558 | false | 296 |
| Q13 | OK | 864 | false | 27 |
| Q14 | OK | 2343 | false | 32 |
| Q15 | OK | 5241 | false | 45 |
| Q16 | OK | 15371 | false | 96 |
| Q17 | OK | 237995 | false | 1457 |
| Q18 | OK | 219569 | false | 1434 |
| Q19 | OK | 21591 | false | 696 |
| Q20 | OK | 2270 | false | 512 |
| Q21 | OK | 7056 | false | 419 |
| Q22 | OK | 3631 | false | 326 |
| Q23 | OK | 156 | false | 228 |
| Q24 | OK | 309 | false | 140 |
| Q25 | OK | 691 | false | 23 |
| Q26 | OK | 2940 | false | 34 |
| Q27 | OK | 10515 | false | 65 |
| Q28 | OK | 15289 | false | 105 |
| Q29 | OK | 40690 | false | 225 |
| Q30 | OK | 115484 | false | 1140 |
| Q31 | OK | 89896 | false | 745 |
| Q32 | OK | 38479 | false | 627 |
| Q33 | OK | 553 | false | 433 |
| Q34 | OK | 466 | false | 202 |
| Q35 | OK | 927 | false | 388 |
| Q36 | OK | 378 | false | 287 |
| Q37 | OK | 981 | false | 25 |
| Q38 | OK | 923 | false | 27 |
| Q39 | OK | 2299 | false | 42 |
| Q40 | OK | 1724 | false | 43 |
| Q41 | OK | 49390 | false | 404 |

## 4. Wydajność zapytań

**Kalibracja planów na indeksie r3 (21 992 610 spraw, Lucene 9, 41 zapytań wygenerowanych z indeksu, ziarno 42, 3 powtórzenia, `maxHits` 500000), 39 zapytań z jednoznacznym wynikiem:**

| Miejsce pomiaru | Czas pomiaru | Suma `rootFirst` | Suma `childFirst` | Suma najlepszego planu stałego | Suma wyborów optymalizatora (próg `ratio` 1024) |
|---|---|---|---|---|---|
| kopia indeksu na dysku poda runnera | 261,5 s | 57,0 s | 18,0 s | 14,9 s | 18,1 s |
| `node1`, indeks na NFS (sterta 2 GB) | 282,1 s | 57,3 s | 20,5 s | 16,5 s | 20,6 s |

- Plan „dziecko najpierw” jest ok. 3 razy tańszy od „korzeń najpierw” na tym zbiorze; optymalizator (próg `ratio` 1024) spełnia kryterium regretu (≤ 1,25 lub różnica ≤ 100 ms) dla 33 z 39 zapytań, po złagodzeniu 39 z 39; mediana regretu 1,02, maksimum 11,5.
- NFS i serwer obok dają ok. 10% więcej niż kopia lokalna (najlepszy plan 16,5 wobec 14,9 s).
**Współbieżność (`LuceneConcurrencyPerfTest`, pulpit 6 paneli, 10 odświeżeń na klienta, indeks r3 na lokalnym dysku, jeden przebieg, 5.12.2026; `pomiar-wspolbieznosc-r3-2026-12-05.csv`), p50 / p95 w ms:**

| Panel | 1 klient | 4 klientów | 8 klientów |
|---|---|---|---|
| P1 miesiąc FSO 365d | 34 / 83 | 34 / 123 | 40 / 180 |
| P2 dzień FSO 30d | 29 / 70 | 37 / 111 | 40 / 135 |
| P3 miasto adresów 365d | 385 / 514 | 547 / 669 | 833 / 1027 |
| P4 suma ceny FSO 7d | 34 / 88 | 33 / 122 | 39 / 118 |
| P5 tabela Poznań+Rfs | 21 / 55 | 24 / 120 | 33 / 112 |
| P6 tabela Leszno+Vrf | 23 / 77 | 25 / 103 | 32 / 104 |
| **Pulpit (całe odświeżenie)** | 544 / 849 | 754 / 906 | 1058 / 1283 |

- Bez błędów. Czas całego testu danej liczby klientów: 5,7 s (1), 7,7 s (4), 11,1 s (8), czyli 8 klientów zrobiło 8 razy więcej pracy w niecałe dwa razy dłuższym czasie.
- Dominuje panel P3 (grupowanie po mieście, setki tysięcy trafień): ok. 385 ms przy jednym kliencie, 833 ms przy ośmiu; pozostałe panele zostają poniżej 40 ms (p50) przy 8 klientach.
- Na próbce 328 tys. spraw (27.11) P3 miał p50 ok. 42 ms, więc 22 mln daje ok. 9 razy dłuższy czas tego panelu.
- Pojedynczy przebieg (drugi przebieg tego samego kodu i indeksu, przeplatany z pomiarem 7.5, w tabeli niżej).

**Porównanie Lucene 7.5.0 i 9.12.3 na indeksach 22 mln spraw (5.12.2026, ten sam komputer, te same testy `LuceneCalibrationPerfTest` i `LuceneConcurrencyPerfTest`, przebiegi na zmianę, `maxHits` 1 000 000, Xmx 6 GB):**

- **(b) Lucene 7.5.0:** kod z commitu `147a8de8b` (ostatni przed migracją, zbudowany w osobnym katalogu `D:\Temp\Local\hgdb257-l7src` z własnym `project.local.repo`), indeks **oryginalny INEA** `F:\mercury-indexes90705_Case_3.0` (22 028 880 dokumentów, dane niezanonimizowane, format Lucene 7, którego Lucene 9 nie otwiera).
- **(c) Lucene 9.12.3:** kod `hgdb-257c`, indeks **r3** (21 992 610 dokumentów, dane zanonimizowane, zbudowany z bazy).
- **Zastrzeżenie:** to nie są te same dane. Wartości pól są zanonimizowane, a daty przesunięte (`DATE_RESCHEDULING=399`), więc rozkłady trafień i zapytania wygenerowane z indeksu różnią się. Porównujemy zagregowane czasy i wzorce, nie poszczególne zapytania.

Kalibracja planów (41 zapytań wygenerowanych z każdego indeksu, 3 powtórzenia, wszystkie ze statusem OK, 0 `DIFFERENT_RESULTS`):

| Wariant | Czas pomiaru | Suma `rootFirst` | Suma `childFirst` | Suma najlepszego planu stałego |
|---|---|---|---|---|
| (b) 7.5.0 + INEA | 568,7 s | 158,0 s | 17,7 s | 16,9 s |
| (c) 9.12.3 + r3 | 563,2 s | 162,3 s | 18,3 s | 17,2 s |

- Sumy czasów planów są **zbliżone** (różnica 1–3%), ale to sumy różnych zapytań na różnych danych (zob. sekcja 3), więc nie dowodzą równości wydajności. Plan „dziecko najpierw” jest ok. 9 razy tańszy od „korzenia najpierw” w obu wariantach.
- Z limitem `maxHits` 1 000 000 oba warianty mają 41 z 41 zapytań OK. Dwa zapytania z różnymi wynikami planów z pomiaru przy limicie 500 000 (obserwacja 244) przestają się różnić, bo ich zbiór korzeni (550 981 trafień) przekraczał 500 000.

Współbieżność (pulpit 6 paneli, 10 odświeżeń na klienta; p50 / p95 w ms; pliki `pomiar-wspolbieznosc-lucene75-inea-2026-12-05.csv` i `...-lucene9-r3-przebieg2-2026-12-05.csv`):

| Panel | 1 klient 7.5 | 1 klient 9 | 4 klientów 7.5 | 4 klientów 9 | 8 klientów 7.5 | 8 klientów 9 |
|---|---|---|---|---|---|---|
| P1 miesiąc FSO 365d | 255 / 391 | 25 / 73 | 314 / 416 | 29 / 73 | 448 / 615 | 35 / 149 |
| P2 dzień FSO 30d | 77 / 102 | 26 / 85 | 92 / 137 | 32 / 85 | 129 / 179 | 35 / 144 |
| P3 miasto adresów 365d | 334 / 404 | 358 / 577 | 443 / 561 | 518 / 640 | 574 / 745 | 767 / 874 |
| P4 suma ceny FSO 7d | 117 / 179 | 31 / 51 | 143 / 209 | 29 / 69 | 182 / 296 | 33 / 145 |
| P5 tabela Poznań+Rfs | 154 / 330 | 20 / 44 | 178 / 253 | 22 / 67 | 264 / 372 | 27 / 98 |
| P6 tabela Leszno+Vrf | 33 / 89 | 20 / 47 | 36 / 65 | 23 / 68 | 42 / 94 | 26 / 135 |
| **Pulpit** | 1013 / 1498 | 493 / 879 | 1237 / 1497 | 690 / 831 | 1648 / 2136 | 1013 / 1119 |
| Czas testu | 10,7 s | 5,4 s | 12,7 s | 7,2 s | 17,0 s | 10,2 s |

- **Nie wyciągać z tej tabeli wniosku, że Lucene 9 jest szybszy.** Paneli P1, P2, P4 i P5 (zakresy dat liczone od końca danych, filtry po statusie) dotyczą innych danych: zanonimizowane i przesunięte daty dają inną liczbę trafień niż w oryginale INEA, więc różnica rzędu 10 razy wynika głównie z danych. Pomiar nie rozdziela wpływu wersji Lucene od wpływu danych.
- Panel P3 (grupowanie po mieście, setki tysięcy trafień) jest porównywalny i **w Lucene 9 jest nieco wolniejszy** (p50 358 wobec 334 ms przy 1 kliencie, 767 wobec 574 ms przy 8), podobnie jak w pomiarze na próbce 328 tys. z 27.11 (współbieżność: (c) lekko wolniejszy).
- Aby rozdzielić wersję od danych, trzeba zbudować indeks Lucene 7.5 z tej samej bazy (kod 3.0.4.44, jak w pomiarze z 27.11) i powtórzyć pomiar; tego nie zrobiono.
- **Wniosek:** na kalibracji planów sumy czasów różnią się o 1–3%, ale dotyczą różnych zapytań i danych, więc nie rozstrzygają; na jedynym porównywalnym panelu (P3) Lucene 9 jest niewielko wolniejszy. Rozstrzygnięcie wymaga pomiaru na tych samych danych (indeks 7.5 zbudowany z bazy).
- **`ExactTotalHitsSearch` i `totalHitsThreshold` (5.12.2026, indeks r3, 41 zapytań kalibracji × 3 powtórzenia i pulpit współbieżności):**
  zbadano kopię kodu z instrumentacją (poza repozytorium) w trzech trybach: EXACT (obecny, `totalHitsThreshold = Integer.MAX_VALUE`),
  N1 (próg `numHits + 1`) i CHECK (oba warianty na tym samym zapytaniu, porównanie wyników).

  | Tryb | Wywołania | Z liczbą trafień > `numHits` | Czas wyszukiwania w `ExactTotalHitsSearch` | Różnica wyniku |
  |---|---|---|---|---|
  | EXACT | 117 153 | 0 | 68,9 s | n/d |
  | N1 | 117 153 | 0 | 59,9 s | n/d |
  | CHECK | 117 153 | 0 | EXACT 59,1 s, N1 58,7 s | 0 (liczba trafień i obcięcie) |

  - Funkcja jest wołana tylko dla zapytań zagnieżdżonych (`runNestedQuery`, `collectSubResultsByCollection`), a w żadnym z 117 153
    wywołań dziecko nie miało więcej trafień niż `numHits`. Próg `numHits + 1` nie ma więc czego skracać: ścieżka „dokładna liczba” i „próg”
    liczy tyle samo dokumentów.
  - Różnica 68,9 s wobec 59,9 s to kolejność przebiegów (EXACT szedł pierwszy, zimny), nie zysk: w trybie CHECK, gdzie oba warianty
    liczą się w tym samym przebiegu, wynoszą 59,1 s i 58,7 s (0,6%). Współbieżność (suma p50 paneli): EXACT 1153 ms, N1 1157 ms (1 klient),
    2054 i 2055 ms (8 klientów); CHECK ma niższe wartości (1007 i 1962 ms), co też wynika z kolejności przebiegów, bo różnica jest
    niezależna od wariantu.
  - **Wniosek:** na tym zbiorze zapytań (pulpit Grafany i kalibracja) zmiana `totalHitsThreshold` nie daje zysku i nie zmienia wyniku.
    Zysk byłby możliwy tylko przy rodzicach z bardzo wieloma dziećmi (> `numHits`), a takich zapytań w tych zestawach nie ma.
    Kod produkcyjny zostaje bez zmian. Zmianę należałoby rozważyć dopiero po znalezieniu zapytania z dużym zbiorem dzieci;
    rejestracja obcięcia (`QueryTruncation.register`) wymaga dokładnej liczby tylko wtedy, gdy liczba trafień przekracza limit.

## 5. Budowa indeksu

| Zbiór | Wariant | Czas | Rozmiar | Segmenty | Uwagi |
| :--- | :--- | ---: | ---: | ---: | :--- |
| 328 039 spraw | (b) Lucene 7.5 | zob. `porownanie-...-2026-11-27.md` | 103 MB | 7 | |
| 328 039 spraw | (c) Lucene 9.12 | zob. `porownanie-...-2026-11-27.md` | 91 MB | 7 | |
| 21 992 600 spraw (3.0.4.58) | (c) | 4 802 s | 5 384 MB | 25 | 12 wątków, `-Xmx3g`, lokalny dysk poda |
| 21 989 869 dok. (3.0.4.65) | (c) | 3313 s (3.0.4.63: 3655 s) | 5488 MB | | część potoku `DO_INDEX=1` |
| 21 992 584 dok. (3.0.4.68) | (c) | 3455 s (58 min) | 5574 MB | 92 pliki | część potoku `DO_INDEX=1`, w podzie na dysku lokalnym, `CheckIndex` w porządku; w bazie 25 spraw więcej niż dokumentów |

## 6. Chart Helm z dwoma serwerami Ehcache (Terracotta)

Chart z zadania mercury-docker 018 (`ehcache.servers: 2`, serwer aktywny i pasywny) wdrożono 5.12.2026 na `mercury-cluster`
wybiórczo, bez `helm upgrade` (zmiana `HGDB_NODES` w `ehcache-node1/2`, usunięcie `ehcache-node3`, adres Terracotta w
`mercury-node1..3`, init-container węzła 3 czeka na `ehcache-node2`). Po zmianie wszystkie pody wstały w ok. 4 min.
Test awarii: usunięcie poda aktywnego serwera (`--force`, bez zakończenia sesji).

| Sprawdzenie | Wynik |
|---|---|
| Przejęcie roli przez serwer pasywny | ok. 5–7 s (19:27:28 → 19:27:35; `PASSIVE-STANDBY` → `ACTIVE-COORDINATOR`) |
| Ponowne połączenie węzłów Mercury z nowym aktywnym | **nie następuje**: po ok. 16 s „Lease lost, so closing connection”, potem „reconnection complete connected:false” i zamknięcie klienta Terracotty; okno 120 s serwera kończy się „All dead clients removed” |
| Odpowiedź REST po awarii | węzły odpowiadają (zapytanie zakresowe), ale ich klastrowane cache Ehcache są rozłączone; przywrócenie wymaga restartu węzłów (przypuszczenie: wniosek z logów, bez testu obciążeniowego) |
| Powrót zabitego serwera | **nie następuje**: nowy pod startuje jako niekonfigurowany, `config-tool` kończy się „Detected a mix of activated and unconfigured nodes”, 5 prób, „aktywacja klastra nie powiodła się”; pod i tak zgłasza gotowość (sonda TCP 9410) |

Dodatkowe ustalenia:

- Adres w `ehcacheDefault.xml` miał postać `terracotta://ehcache-node1:9410/clustered,ehcache-node2:9410/clustered`. Ehcache 3
  oczekuje `terracotta://host1:9410,host2:9410/clustered`. Przy złej postaci klient zna tylko `ehcache-node1`
  (w logu „reconnection … to [ehcache-node1/<unresolved>:9410]”). Po poprawie wartości zmiennej
  `EHCACHE_TERRACOTA_CONNECTION` na `ehcache-node1:9410,ehcache-node2:9410/clustered` klient zna oba serwery, ale ponowne połączenie
  nadal się nie udaje (powyżej: drugi test z 19:32).
- Przypuszczenie (niezweryfikowane): dzierżawa (lease) klienta wygasa po ok. 15 s, a nowy aktywny serwer wchodzi w okno
  ponownego łączenia dopiero po kilku sekundach; klient poddaje się, zanim nawiąże połączenie. Do sprawdzenia: dłuższy `lease`
  w konfiguracji serwera i `connection-timeout` w `<terracotta:connection>`.
- Chart 018 sam w sobie nie daje więc odporności na awarię serwera Ehcache: przejęcie po stronie serwerów działa, po stronie
  klientów (Mercury) nie. Wniosek zapisano jako obserwację 245.
- Stan po teście: `ehcache-node2` niekonfigurowany, węzły Mercury z rozłączonym Ehcache; klaster wymaga restartu (nie robiłem,
  czekam na decyzję). Kopie obiektów sprzed zmiany: `~/k8s-test/backup-018` na masterze.

## 7. Wnioski i decyzje

1. Progi `CostOptimizer`: bez zmian na podstawie tego porównania (nie wykazano różnicy wydajności). Opcjonalna rekalibracja z `recommended.properties` (`~/lu2hgdb-run/bench-lucene/r3-runner-mh500k` na masterze, `kalibracja-przelicz.py` z 119) do decyzji autora.
2. `maxHits`: przy pomiarach ustawiać `mercury.query.maxHits` i `lucene.query.maxHits` powyżej ok. 551 tys. Do rozważenia: podniesienie `lucene.query.maxHits` (500 000 w obrazie Docker) powyżej liczności największego korzenia albo świadoma akceptacja obcięcia w planie „korzeń najpierw”; decyzja autora.
3. Poprawki wynikające z pomiaru: poprawka `Calendar` (`hgdb-257c`) i poprawka `bench-lucene.sh` (`MAX_HITS`, obserwacja 243) gotowe; propozycje dla potoku importu (obserwacja 241) i ewentualne kolejne pomiary (indeks 7.5 z bazy, wykres Ehcache) w osobnych zadaniach.

## 8. Efekty uboczne zadania (poza porównaniem Lucene)

Zadanie 257 dostarczyło infrastrukturę, z której korzystają kolejne zadania:
- `mercury-lu2hgdb` (konwerter, anonimizacja, ładowarka, potok na klastrze) z `eta.py` i `bench-lucene.sh`;
- wstrzymanie indeksowania na czas importu (`index-hold`, `index-release`);
- statystyki importu i model kosztu sprawy (`docs/2026-11-28-przebieg-importu-22-mln.md` i kolejne);
- ustalenia dotyczące serwera z importów (zadanie 263): zator blokad, wersje typów, odwołania do podspraw, historia.

## 9. Otwarte kwestie

- 41 z 41 `DIFFERENT_RESULTS` z wcześniejszych pomiarów wyjaśnione (obserwacja 243), a 2 z 41 przy limicie 500 000 wyjaśnione limitem (obserwacja 244: przy `maxHits` 1 000 000 wszystkie 41 OK).
- Porównanie 7.5 i 9 na tych samych danych (indeks 7.5 zbudowany z bazy kodem 3.0.4.44): oba warianty mierzyliśmy na różnych zbiorach (INEA i r3).
- Braki dokumentów w indeksie względem bazy (45, 19, 25) i brak przeładowania indeksu na węźle przy komunikacie `GOTOWE` (węzeł 3 w 3.0.4.65, węzeł 1 w 3.0.4.68; obserwacje 239 i 240).
- Wpływ zmian parametrów wirtualek (kolejki kart sieciowych, firewall, CPU) na pomiary z 29.11: powtórzenie.

Źródła: `TASK.md` (257), `porownanie-lucene-7-vs-9-2026-11-27.md/.csv`, `raport-pol-inea-3.0.md`, `docs/2026-12-03-przebieg-importu-22-mln.md`, `docs/2026-12-04-przebieg-importu-22-mln.md`.
