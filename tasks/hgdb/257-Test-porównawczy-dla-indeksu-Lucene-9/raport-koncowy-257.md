# Zadanie 257: raport końcowy porównania Lucene 7.5.0 i 9.12.3

Status dokumentu: **uzupełniony 2026-12-05**. Pomiary na pełnej skali (22 mln spraw): kalibracja planów i współbieżność dla Lucene 7.5 (indeks INEA) i Lucene 9.12 (indeks r3 zbudowany z bazy), zgodność wyników, budowa indeksu. Niezbadane: wnioski o `ExactTotalHitsSearch` i `totalHitsThreshold`, porównanie na identycznych danych (indeks 7.5 z tej samej bazy), wykres Ehcache z dwoma serwerami Terracotta.
Raport nie zawiera wartości z danych osobowych; nazwy pól i zapytań z indeksu INEA nie trafiają do tego pliku.

## Wniosek końcowy

**Migracja na Lucene 9.12.3 nie poprawia wydajności zapytań, ale jej nie pogarsza: parytet, bez zysku.**

- Kalibracja planów na pełnej skali (41 zapytań, 3 powtórzenia): sumy czasów planów różnią się o 1–3% (Lucene 7.5 na indeksie INEA: najlepszy plan stały 16,9 s; Lucene 9.12 na indeksie r3: 17,2 s), czyli w granicach szumu. Plan „dziecko najpierw” jest w obu wariantach ok. 9 razy tańszy od „korzenia najpierw”.
- Współbieżność (pulpit 6 paneli): jedyny panel porównywalny między różnymi danymi (P3, grupowanie po mieście) jest w Lucene 9 nieco wolniejszy (p50 358 wobec 334 ms przy 1 kliencie, 767 wobec 574 ms przy 8). Pozostałych paneli nie da się porównać, bo indeksy mają różne dane (INEA oryginalny i r3 zanonimizowany z przesuniętymi datami), więc nie wnioskujemy o zysku ani stracie.
- Zgodność wyników: na próbce 328 tys. spraw oba warianty zwracają te same wyniki; na 22 mln z `maxHits` 1 000 000 w każdym wariancie 41 z 41 zapytań ma zgodne wyniki planów.
- Nie sprawdzono potencjalnego zysku Lucene 9 z `totalHitsThreshold` (nasze zapytania wymagają dokładnej liczby trafień, więc przypuszczalnie go nie ma).
- Uzasadnienie migracji należy więc opierać na wsparciu i bezpieczeństwie bibliotek (Java 17, aktualna linia Lucene), a nie na wydajności; pomiar potwierdza, że migracja nie szkodzi.
- Efekty uboczne zadania: wykryto i naprawiono wyścig na współdzielonym `Calendar` (`SecurityContextHelper`), który powodował ciche braki 19–45 dokumentów w indeksie budowanym z bazy (poprawka na `hgdb-257c`, budowa r3 daje komplet 21 992 610 dokumentów); wykryto błąd opcji `MAX_HITS` w `bench-lucene.sh`, który unieważnił wcześniejsze wnioski „41 z 41 `DIFFERENT_RESULTS`” (obserwacje 240, 243 i 244).

## 1. Pytania zadania i krótkie odpowiedzi

| Pytanie (z `TASK.md`) | Odpowiedź | Źródło / stan |
| :--- | :--- | :--- |
| Czy zapytania zwracają te same wyniki? | **Tak.** Na zbiorze 328 039 spraw tak (40 zapytań). Na 22 mln spraw 41 z 41 `DIFFERENT_RESULTS` z wcześniejszych pomiarów było błędem skryptu (limit 10000 zamiast 500 000, obserwacja 243); po poprawce i z `maxHits` 1 000 000: 41 z 41 OK w obu wariantach (przy limicie 500 000 dwa zapytania z korzeniem 550 981 trafień, obserwacja 244). | `porownanie-lucene-7-vs-9-2026-11-27.md`; `TASK.md` (ocena po imporcie 3.0.4.63, wpis w `tasks/hgdb/263-*/TASK.md`); `263-*/analiza-importu-2026-12-03/bench-lc-report.txt`. Wyjaśnione (sekcja 3 i 4) |
| Czy zapytania są szybsze, czy wolniejsze? | **Zbliżone (parytet).** 22 mln: kalibracja planów 1–3% różnicy w granicach szumu; panel P3 w Lucene 9 nieco wolniejszy; pozostałe panele nieporównywalne (różne dane). Mały zbiór: kalibracja (c) ok. 9% szybsza. | `porownanie-lucene-7-vs-9-2026-11-27.md`. Sekcja 4 raportu (kalibracja, `node1`, współbieżność) |
| Ile trwa budowa indeksu i ile zajmuje? | 22 mln spraw (3.0.4.58): 4 802 s (1 h 20 min), 5 384 MB, 25 segmentów, `CheckIndex` w porządku. | `TASK.md`, sekcja „Indeks z bazy dla 22 mln spraw”. Na 3.0.4.68: 3455 s (58 min), 5574 MB, 21 992 584 dokumenty (sekcja 5). Indeks r3 na 3.0.4.70: 3404 s (57 min), 5374 MB, 149 plików, 21 992 610 dokumentów (komplet), `CheckIndex` w porządku. Porównania budowy z Lucene 7.5 na tych samych danych nie wykonano |
| Czy trzeba przestroić `CostOptimizer`, `maxHits`, pamięć? | **`CostOptimizer`:** nie ma powodu do zmian na podstawie parytetu wydajności (kalibracja na r3 daje `recommended.properties`, decyzję o ich przyjęciu podejmuje autor). **`maxHits`:** pomiary wymagają limitu powyżej liczności największego korzenia (ok. 551 tys.); `lucene.query.maxHits` w obrazie Docker (500 000) jest poniżej niej, więc plan „korzeń najpierw” może obcinać zbiór największego korzenia (do decyzji autora). **Pamięć:** bez zmian (węzły do 5,55 GB w imporcie, sterta testów 6 GB wystarcza). | decyzja po pomiarze; zob. `maxhits-mercury-vs-lucene` (efektywny limit = min dwóch parametrów) |

## 2. Dane i metoda

- Źródło: indeks INEA 3.0 (Lucene 7, 22 028 880 dokumentów, 624 pola; `raport-pol-inea-3.0.md`) zanonimizowany i załadowany do HgDB narzędziem `mercury-lu2hgdb`;
  indeks Lucene 9 budowany z bazy (`generate-lucene Case`). Indeksu źródłowego Lucene 9 nie otworzy (`IndexFormatTooOldException`), więc porównanie idzie przez bazę.
- Zmienne: wersja Lucene (7.5.0 / 9.12.3) i JDK (8 / 17). Wersje serwera: 3.0.4.44 (Java 17 + Lucene 7.5.0) i 3.0.4.45 i nowsze (Lucene 9.12.3).
- Zbiory: (1) próbka 328 039 spraw (`porownanie-lucene-7-vs-9-2026-11-27.md`), (2) pełny import 21 992 600 spraw (28–29.11, 3.0.4.58), (3) kolejne pełne importy
  1–2.12 (3.0.4.63), 2–3.12 (3.0.4.65), 3–4.12 (3.0.4.68). Porównanie importów: `docs/2026-12-04-przebieg-importu-22-mln.md`.
- Zapytania: 41 z kalibracji zadania 119 (`queries.txt`), tryby planu `cost`, `rootFirst`, `none`; współbieżność: `LuceneConcurrencyPerfTest`.
- Warunki pomiaru: **[DO UZUPEŁNIENIA]** (węzeł, pamięć, flagi `-Dperf.*`, konfiguracja `maxhits1m`).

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
- **[DO UZUPEŁNIENIA]**: tabela per zapytanie (liczba trafień (b) i (c), bez treści zapytań).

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

- Czasy planów są **praktycznie takie same** (różnica 1–3%, w granicach szumu przy innych zapytaniach). Plan „dziecko najpierw” jest ok. 9 razy tańszy od „korzenia najpierw” w obu wariantach.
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
- **Wniosek wstępny:** na planach zapytań (kalibracja) Lucene 9 jest równoważny 7.5 w granicach 1–3%; różnica wydajności na panelach z grupowaniem (P3) jest niewielka na niekorzyść 9 i wymaga pomiaru na tych samych danych.
- **[DO UZUPEŁNIENIA]**: wnioski o `ExactTotalHitsSearch` i `totalHitsThreshold` (nie badano).

## 5. Budowa indeksu

| Zbiór | Wariant | Czas | Rozmiar | Segmenty | Uwagi |
| :--- | :--- | ---: | ---: | ---: | :--- |
| 328 039 spraw | (b) Lucene 7.5 | zob. `porownanie-...-2026-11-27.md` | 103 MB | 7 | |
| 328 039 spraw | (c) Lucene 9.12 | zob. `porownanie-...-2026-11-27.md` | 91 MB | 7 | |
| 21 992 600 spraw (3.0.4.58) | (c) | 4 802 s | 5 384 MB | 25 | 12 wątków, `-Xmx3g`, lokalny dysk poda |
| 21 989 869 dok. (3.0.4.65) | (c) | 3313 s (3.0.4.63: 3655 s) | 5488 MB | | część potoku `DO_INDEX=1` |
| 21 992 584 dok. (3.0.4.68) | (c) | 3455 s (58 min) | 5574 MB | 92 pliki | część potoku `DO_INDEX=1`, w podzie na dysku lokalnym, `CheckIndex` w porządku; w bazie 25 spraw więcej niż dokumentów |

## 6. Wykres Ehcache z dwoma serwerami

**[DO UZUPEŁNIENIA]**: cel, konfiguracja (dwa serwery Terracotta), pomiar i wykres. Wymaga wolnego klastra (po zakończeniu importu).

## 7. Wnioski i decyzje

1. Progi `CostOptimizer`: bez zmian na podstawie tego porównania (parytet wydajności). Opcjonalna rekalibracja z `recommended.properties` (`~/lu2hgdb-run/bench-lucene/r3-runner-mh500k` na masterze, `kalibracja-przelicz.py` z 119) do decyzji autora.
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
