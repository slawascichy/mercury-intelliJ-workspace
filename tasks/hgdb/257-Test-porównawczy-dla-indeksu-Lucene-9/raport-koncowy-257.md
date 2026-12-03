# Zadanie 257: raport końcowy porównania Lucene 7.5.0 i 9.12.3 (SZKIELET)

Status dokumentu: **szkielet z 2026-12-03**. Wypełnione są tylko dane, które już mamy i które da się wskazać w plikach zadania. Miejsca oznaczone
**[DO UZUPEŁNIENIA]** czekają na pomiary po imporcie 22 mln spraw na 3.0.4.68 (start 2026-12-03 16:00 UTC, indeks budowany na końcu przebiegu).
Raport nie zawiera wartości z danych osobowych; nazwy pól i zapytań z indeksu INEA nie trafiają do tego pliku.

## 1. Pytania zadania i krótkie odpowiedzi

| Pytanie (z `TASK.md`) | Odpowiedź | Źródło / stan |
| :--- | :--- | :--- |
| Czy zapytania zwracają te same wyniki? | Na zbiorze 328 039 spraw tak (40 zapytań). Na 22 mln spraw: **41 z 41 `DIFFERENT_RESULTS`**, przyczyna niezbadana. | `porownanie-lucene-7-vs-9-2026-11-27.md`; `TASK.md` (ocena po imporcie 3.0.4.63, wpis w `tasks/hgdb/263-*/TASK.md`). **[DO UZUPEŁNIENIA]**: wyjaśnienie rozbieżności albo wniosek, że to różnica między budowami indeksu, nie wersjami Lucene |
| Czy zapytania są szybsze, czy wolniejsze? | Na małym zbiorze zbliżone (kalibracja: wariant (c) ok. 9% szybszy w planach najlepszych). | `porownanie-lucene-7-vs-9-2026-11-27.md`. **[DO UZUPEŁNIENIA]**: pomiar na indeksie 22 mln (`bench-lucene.sh`, node1) |
| Ile trwa budowa indeksu i ile zajmuje? | 22 mln spraw (3.0.4.58): 4 802 s (1 h 20 min), 5 384 MB, 25 segmentów, `CheckIndex` w porządku. | `TASK.md`, sekcja „Indeks z bazy dla 22 mln spraw”. **[DO UZUPEŁNIENIA]**: budowa na 3.0.4.68 i porównanie z Lucene 7.5 na tych samych danych (jeśli wykonywane) |
| Czy trzeba przestroić `CostOptimizer`, `maxHits`, pamięć? | **[DO UZUPEŁNIENIA]** | decyzja po pomiarze; zob. `maxhits-mercury-vs-lucene` (efektywny limit = min dwóch parametrów) |

## 2. Dane i metoda

- Źródło: indeks INEA 3.0 (Lucene 7, 22 028 880 dokumentów, 624 pola; `raport-pol-inea-3.0.md`) zanonimizowany i załadowany do HgDB narzędziem `mercury-lu2hgdb`;
  indeks Lucene 9 budowany z bazy (`generate-lucene Case`). Indeksu źródłowego Lucene 9 nie otworzy (`IndexFormatTooOldException`), więc porównanie idzie przez bazę.
- Zmienne: wersja Lucene (7.5.0 / 9.12.3) i JDK (8 / 17). Wersje serwera: 3.0.4.44 (Java 17 + Lucene 7.5.0) i 3.0.4.45 i nowsze (Lucene 9.12.3).
- Zbiory: (1) próbka 328 039 spraw (`porownanie-lucene-7-vs-9-2026-11-27.md`), (2) pełny import 21 992 600 spraw (28–29.11, 3.0.4.58), (3) kolejne pełne importy
  1–2.12 (3.0.4.63), 2–3.12 (3.0.4.65), 3.12 (3.0.4.68, w toku). Porównanie importów: `docs/2026-12-03-przebieg-importu-22-mln.md`.
- Zapytania: 41 z kalibracji zadania 119 (`queries.txt`), tryby planu `cost`, `rootFirst`, `none`; współbieżność: `LuceneConcurrencyPerfTest`.
- Warunki pomiaru: **[DO UZUPEŁNIENIA]** (węzeł, pamięć, flagi `-Dperf.*`, konfiguracja `maxhits1m`).

## 3. Zgodność wyników

- Próbka 328 039 spraw: te same wyniki w (b) i (c) (`porownanie-lucene-7-vs-9-2026-11-27.md`).
- 22 mln spraw: 41 z 41 `DIFFERENT_RESULTS` także po poprawkach zadania 263 (test na 3.0.4.63; czas 86 s wobec 90,5 s). Drugi plan daje prawie te same trafienia,
  pierwszy waha się między budowami indeksu i jest mniejszy; hipoteza: różnica semantyki albo limitów planów, nie danych. **Nie zbadano.**
- Braki w indeksie względem bazy: 45 spraw (import 3.0.4.63), 19 spraw (3.0.4.65), przyczyny niewyjaśnione (zob. obserwacje i `TASK.md` zadania 263).
- **[DO UZUPEŁNIENIA]**: wynik `bench-lucene.sh calibrate` po imporcie 3.0.4.68; tabela per zapytanie (liczba trafień (b) i (c), bez treści zapytań).

## 4. Wydajność zapytań

**[DO UZUPEŁNIENIA]**: tabela czasów per zapytanie i tryb (wariant (a) z `119-*/baseline-2026-10-25.csv`, (b), (c)), współbieżność (zapytań/s przy 1, 4, 8 wątkach),
wnioski o `ExactTotalHitsSearch`, `totalHitsThreshold` i progu `CostOptimizer`.

## 5. Budowa indeksu

| Zbiór | Wariant | Czas | Rozmiar | Segmenty | Uwagi |
| :--- | :--- | ---: | ---: | ---: | :--- |
| 328 039 spraw | (b) Lucene 7.5 | zob. `porownanie-...-2026-11-27.md` | 103 MB | 7 | |
| 328 039 spraw | (c) Lucene 9.12 | zob. `porownanie-...-2026-11-27.md` | 91 MB | 7 | |
| 21 992 600 spraw (3.0.4.58) | (c) | 4 802 s | 5 384 MB | 25 | 12 wątków, `-Xmx3g`, lokalny dysk poda |
| ok. 22 mln (3.0.4.68) | (c) | **[DO UZUPEŁNIENIA]** | **[DO UZUPEŁNIENIA]** | | część potoku `DO_INDEX=1` |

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
- Braki dokumentów w indeksie względem bazy (45, potem 19) i brak przeładowania indeksu na węźle 3 w imporcie 3.0.4.65 przy komunikacie `GOTOWE`.
- Wpływ zmian parametrów wirtualek (kolejki kart sieciowych, firewall, CPU) na pomiary z 29.11: powtórzenie.

Źródła: `TASK.md` (257), `porownanie-lucene-7-vs-9-2026-11-27.md/.csv`, `raport-pol-inea-3.0.md`, `docs/2026-12-03-przebieg-importu-22-mln.md`.
