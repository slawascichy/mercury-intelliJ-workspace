# Mapa demo wydania 3.0.5.1 (szkic, 2026-12-07)

Cel: **jedna historia do pokazania w 10 minut**, a nie lista funkcji. Adresaci: (1) starzy klienci (INEA, Fiberhost, telekomy: duże wolumeny, zapytania, pulpity), (2) integratorzy IBM BAW, (3) użytkownicy samodzielni (np. RFI z 25.11.2026: repozytorium spraw i dokumentów z wersjonowaniem, BPMN, raporty Excel, indeks pełnotekstowy). Rozmiary prac to **szacunki**, nie pomiary.

## Historia przewodnia (propozycja)

> „22 mln spraw, odpowiedź w sekundach, a na dodatek możesz zapytać o nie po polsku.”

Dane do demo: zanonimizowany zbiór INEA „r3” (22 mln spraw) na klastrze trzywęzłowym. **Uwaga:** dane INEA, nawet zanonimizowane, wolno pokazywać tylko w sieci autora (decyzja z notatek); pokaz zewnętrzny, wideo albo materiał publiczny wymaga osobnej decyzji (inne dane albo zgoda).

## Sceny

| # | Scena (czas) | Co widzi widz | Stan dziś | Czego brakuje | Praca (szacunek) |
|---|---|---|---|---|---|
| 1 | **Zapytanie na 22 mln spraw** (2 min) | Tester zapytań: zapytanie Lucene, podpowiedzi pól, wynik JSON/Excel JSON, plan wykonania i statystyki; przełączenie węzła | **Działa lokalnie** (268); import 22 mln na klastrze zrobiony (6.12) | wdrożenie 3.0.5.1 na klaster; indeks na wolumenach klastra po imporcie 3.0.4.74 (węzeł 1 z 1 trafieniem po wymianie indeksu, obserwacja 241) | mała (wydanie i weryfikacja) |
| 2 | **Dashboard** (2 min) | Wykres liczby spraw w czasie i podział po typie/mieście na żywo z HgDB | **Brak** w kompozycji; wtyczka z 2022 r. nie działa w Grafanie 12 | Grafana w kompozycji; źródło danych (tania ścieżka: gotowa wtyczka JSON/Infinity wołająca `dateMetricQuery`/`groupByQuery`, **do sprawdzenia**; pełna: nowa wtyczka React) | tania: mała–średnia; pełna: duża |
| 3 | **„Zapytaj po polsku”** (2 min) | Pytanie w języku naturalnym → asystent składa zapytanie, wywołuje API, pokazuje sprawy z odnośnikami | **Brak**; klocki są: `searchByQuery`, metryki, OpenAPI typów, metadane pól z `casePath` | narzędzia asystenta (np. MCP) nad istniejącym API; model i prompt systemowy; **brak decyzji o modelu** | średnia (wariant bez wektorów) |
| 4 | **API-first** (1,5 min) | Swagger UI typu sprawy (PL/EN), ten sam wynik w CCRTO, eksport 200 000 wierszy poniżej minuty | OpenAPI i eksport **działają**; CCRTO **nie istnieje** | zadanie 269 (REST i SOAP, opis standardu w docusaurus-hgdb) | średnia–duża (269) |
| 5 | **Klaster i operowalność** (1 min) | trzy węzły na Kubernetesie, panel sekretarzy, rejestr zapytań, kontrola wersji węzłów | **Działa** | obejrzeć spójność po imporcie; skrypt odtwarzający odstępstwa od chartu | mała |
| 6 | **IBM BAW** (1,5 min, wariant dla integratorów) | zadania BPM i ich narracje w indeksie, wyszukiwanie z poziomu BPM | indeksacja zadań BPM **jest** (158, 2022); nowa komunikacja BPM→HgDB (215) **not now**; `mercury-client` zamrożony | decyzja, czy pokazywać BAW w 3.0.5.1 | zależna od decyzji |

Razem: 10 minut przy scenach 1–5 (scena 6 zamiast 4 dla integratorów).

## Minimalny pakiet „wow” (wersja realna na tydzień)

1. **Scena 1** w pełni (268, wydanie, klaster) i **scena 5**.
2. **Scena 3 w wariancie (a)** bez wektorów: asystent z narzędziami nad istniejącym API. To najtańszy sposób na efekt „AI”, a wektory można ogłosić jako kierunek.
3. **Scena 2 w tanim wariancie** (Grafana w kompozycji + źródło JSON), pod warunkiem że sprawdzimy w poniedziałek, że istniejące usługi metryk da się tak podpiąć. Jeśli nie, scena 2 przechodzi do 3.0.5.2, a w demo zostaje statyczny wykres z Testera.
4. **Scena 4** bez CCRTO (OpenAPI + eksport), CCRTO jako zapowiedź.

## Co odłożyć albo zmienić

- **Wektory:** nie pokazywać w 3.0.5.1 (brak kodu; decyzje o embeddingach i indeksie niezamknięte; GPU wymaga Lucene 10.2).
- **Raporty Jasper z kreatorem:** nie pokazywać; zdecydować, czy dalej inwestować, czy opierać raportowanie na widokach, `EXCEL_JSON` (kolumny z typu, działa) i Grafanie.
- **Wtyczka Grafany z pełnym kreatorem zapytań:** osobne wydanie.

## Ryzyka dema

- Demo na żywo na 22 mln spraw zależy od stanu indeksu na węzłach (obserwacja 241: węzeł może wystartować z przestarzałym wpisem NFS). Trzeba mieć sprawdzony, nagrany zapas.
- Asystent AI zmyśla: scena 3 wymaga ograniczenia do zapytań tylko do odczytu i pokazywania zapytania Lucene, które powstało (Tester zapytań to już ma w zakładce „Żądanie”).
- Dane INEA: patrz wyżej.
- **Klienci z modelami 2.0 (INEA, Fiberhost: `v3.0.1.20210709`, indeks 2.0, API 2.0 z `arg0`).** Dla nich najmocniejszy „wow” to nie nowa funkcja, tylko **bezbolesny upgrade**: ten sam model nazw (indeks 2.0 budowany z bazy), integracje bez zmian (API 2.0), a w zamian zmierzone zyski (plan zapytań 7,6×, import, eksport). Brak sprawdzonej ścieżki migracji unieważnia całe demo, więc pokaz „przed/po” na ich modelu 2.0 jest ważniejszy niż asystent AI. Wymaga to ustalenia, co dokładnie wystawia serwer 3.0.5 w API 2.0 (patrz `docs/zmiany-od-2022-dla-klientow.md`, sekcja niewiadomych).

## Decyzje do podjęcia w poniedziałek

1. Zakres demo: minimalny pakiet powyżej czy szerszy?
2. Grafana: tania ścieżka (JSON datasource) czy nowa wtyczka React?
3. Asystent: model (lokalny czy zewnętrzny API), język, tryb tylko do odczytu.
4. Dane do demo zewnętrznego.
5. Czy pokazać scenę „upgrade z `v3.0.1.20210709` (modele 2.0) na 3.0.5.1” i czy mogę porównać kod z `mercury-v3.0.1.20210709` (katalog poza listą dozwolonych)?
