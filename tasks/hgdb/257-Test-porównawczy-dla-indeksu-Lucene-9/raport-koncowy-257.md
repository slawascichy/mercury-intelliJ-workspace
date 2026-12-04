# Zadanie 257: raport końcowy porównania Lucene 7.5.0 i 9.12.3 (SZKIELET)

Status dokumentu: **częściowo uzupełniony 2026-12-04** danymi z importu 22 mln spraw na 3.0.4.68 (3–4.12, [raport importu](../../../docs/2026-12-04-przebieg-importu-22-mln.md)):
zgodność wyników, budowa indeksu i kalibracja. Miejsca oznaczone **[DO UZUPEŁNIENIA]** wymagają jeszcze pomiarów (wydajność per zapytanie na `node1`, wykres Ehcache
na wolnym klastrze) albo decyzji o progach i parametrach.
Raport nie zawiera wartości z danych osobowych; nazwy pól i zapytań z indeksu INEA nie trafiają do tego pliku.

## 1. Pytania zadania i krótkie odpowiedzi

| Pytanie (z `TASK.md`) | Odpowiedź | Źródło / stan |
| :--- | :--- | :--- |
| Czy zapytania zwracają te same wyniki? | Na zbiorze 328 039 spraw tak (40 zapytań). Na 22 mln spraw: **41 z 41 `DIFFERENT_RESULTS`** (także w imporcie 3.0.4.68), przyczyna niezbadana. | `porownanie-lucene-7-vs-9-2026-11-27.md`; `TASK.md` (ocena po imporcie 3.0.4.63, wpis w `tasks/hgdb/263-*/TASK.md`); `263-*/analiza-importu-2026-12-03/bench-lc-report.txt`. **[DO UZUPEŁNIENIA]**: wyjaśnienie rozbieżności albo wniosek, że to różnica między budowami indeksu, nie wersjami Lucene |
| Czy zapytania są szybsze, czy wolniejsze? | Na małym zbiorze zbliżone (kalibracja: wariant (c) ok. 9% szybszy w planach najlepszych). | `porownanie-lucene-7-vs-9-2026-11-27.md`. **[DO UZUPEŁNIENIA]**: pomiar na indeksie 22 mln (`bench-lucene.sh`, node1) |
| Ile trwa budowa indeksu i ile zajmuje? | 22 mln spraw (3.0.4.58): 4 802 s (1 h 20 min), 5 384 MB, 25 segmentów, `CheckIndex` w porządku. | `TASK.md`, sekcja „Indeks z bazy dla 22 mln spraw”. Na 3.0.4.68: 3455 s (58 min), 5574 MB, 21 992 584 dokumenty (sekcja 5). **[DO UZUPEŁNIENIA]**: porównanie z Lucene 7.5 na tych samych danych (jeśli wykonywane) |
| Czy trzeba przestroić `CostOptimizer`, `maxHits`, pamięć? | **[DO UZUPEŁNIENIA]** | decyzja po pomiarze; zob. `maxhits-mercury-vs-lucene` (efektywny limit = min dwóch parametrów) |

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
- Do pomiarów na węzłach: w imporcie 3.0.4.68 **węzeł 1 nie przeładował indeksu** (zwraca 1 trafienie), a w 3.0.4.65 węzeł 3. Przed `bench-lucene.sh` na `node1` trzeba sprawdzić, czy węzeł widzi pełny indeks.
- **[DO UZUPEŁNIENIA]**: tabela per zapytanie (liczba trafień (b) i (c), bez treści zapytań).

## 4. Wydajność zapytań

**[DO UZUPEŁNIENIA]**: tabela czasów per zapytanie i tryb (wariant (a) z `119-*/baseline-2026-10-25.csv`, (b), (c)), współbieżność (zapytań/s przy 1, 4, 8 wątkach),
wnioski o `ExactTotalHitsSearch`, `totalHitsThreshold` i progu `CostOptimizer`.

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

1. Progi `CostOptimizer`: **[DO UZUPEŁNIENIA]** (zostają / rekalibracja `kalibracja-przelicz.py` z 119).
2. Zmiany parametrów (`maxHits`, pamięć): **[DO UZUPEŁNIENIA]**.
3. Poprawki wynikające z pomiaru (osobne małe zmiany, po zatwierdzeniu): **[DO UZUPEŁNIENIA]**.

## 8. Efekty uboczne zadania (poza porównaniem Lucene)

Zadanie 257 dostarczyło infrastrukturę, z której korzystają kolejne zadania:
- `mercury-lu2hgdb` (konwerter, anonimizacja, ładowarka, potok na klastrze) z `eta.py` i `bench-lucene.sh`;
- wstrzymanie indeksowania na czas importu (`index-hold`, `index-release`);
- statystyki importu i model kosztu sprawy (`docs/2026-11-28-przebieg-importu-22-mln.md` i kolejne);
- ustalenia dotyczące serwera z importów (zadanie 263): zator blokad, wersje typów, odwołania do podspraw, historia.

## 9. Otwarte kwestie

- 41 z 41 `DIFFERENT_RESULTS` na 22 mln spraw: przyczyna.
- Braki dokumentów w indeksie względem bazy (45, 19, 25) i brak przeładowania indeksu na węźle przy komunikacie `GOTOWE` (węzeł 3 w 3.0.4.65, węzeł 1 w 3.0.4.68; obserwacje 239 i 240).
- Wpływ zmian parametrów wirtualek (kolejki kart sieciowych, firewall, CPU) na pomiary z 29.11: powtórzenie.

Źródła: `TASK.md` (257), `porownanie-lucene-7-vs-9-2026-11-27.md/.csv`, `raport-pol-inea-3.0.md`, `docs/2026-12-03-przebieg-importu-22-mln.md`, `docs/2026-12-04-przebieg-importu-22-mln.md`.
