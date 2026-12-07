# Co zmieniło się w Mercury DB od 2022: lista dla klientów upgrade (szkic, 2026-12-07)

Adresaci materiału: obecni klienci (INEA, Fiberhost i inni telekomy) z wersjami z 2022 r. i wcześniejszych, oraz nowi klienci (integracje z IBM BAW i użycie samodzielne). Dokument zbiera **tylko to, co da się wskazać w repozytoriach i raportach zadań**. Każdy wiersz ma źródło i oznaczenie: **zmierzone** (liczby z raportu), **wydane** (jest w kodzie, bez pomiaru) albo **do potwierdzenia** (status w zadaniu niejasny lub nieaktualny).

## Co jest tu niewiadome (do uzupełnienia przez autora)

- **Wersja bazowa klientów (podana przez autora 2026-12-07).** INEA i Fiberhost stoją na gałęzi `v3.0.1.20210709` (katalog `D:\workspace\git\mercury-v3.0.1.20210709`, poza listą dozwolonych repozytoriów, więc go nie czytałem). Używają **modelu indeksu Lucene 2.0** i **modelu API 2.0** (parametry usług `arg0`, `arg1`, … z generowanych interfejsów). W `mercury` są tagi `v3.0.1.20210709` (lipiec 2021; gałąź utrzymywana do 2025-04, `.178`), `3.0.4.1` (2023-01-10) oraz seria `3.0.4.2` … `3.0.4.74` (od 2026-10-18). Kolumna „co zyskujesz” liczy się więc od wydania z lipca 2021.
- **Dlaczego klienci nie przechodzą (relacja autora, 2026-12-07).** Używają SOAP na własnej szynie; problemem są: zmiana API, zmiana id sprawy z `Long` na `String` i zmiana modelu. Autor rozważa aplikację proxy z tablicą mapującą id. Analiza i porównanie kodu: `docs/migracja-z-3-0-1-na-3-0-5.md`.
- **Ścieżka migracji (przypuszczenie, do weryfikacji na kodzie).** Upgrade wymienia cały serwer, bez okresów przejściowych i bez warstwy zgodności. Ponieważ klienci mają modele 2.0, wchodzi w grę:
  - **Indeks:** model 2.0 jest utrzymywany w `master` tylko dla zgodności wstecznej (te same powiązania `<pole>_<id>`, różnią się tylko nazwy pól). Starego indeksu (Lucene 7.x, format `subCaseIds`) nowy serwer nie otworzy (`IndexFormatTooOldException`): **indeks trzeba zbudować od nowa z bazy** (zadanie 75), ewentualnie nadal w modelu 2.0 (`mercury.lucene.model.version=2`), co zachowuje nazwy pól w zapytaniach klientów. Do ustalenia: czy klienci chcą zostać na nazwach 2.0, czy przejść na 3.0. Czas przebudowy z pomiarów: 22 mln spraw w ok. 57 min na klastrze testowym (indeks 5,4 GB), więc to nie jest przeszkoda.
  - **API:** w `master` są moduły `mercury-ws-server-api20` i `mercury-ws-server-api20-generator` (interfejsy zgodne z 2.0 generowane z interfejsów 3.0). **Do potwierdzenia**, czy serwer 3.0.5 wystawia je w stanie gotowym do podmiany u klienta z `arg0`, oraz które usługi są pokryte. To jest kluczowe dla opowieści „upgrade bez zmian w integracjach”.
  - **Identyfikator sprawy:** `Long` → `String` (zadanie 169, 2023-01). Klienci 2.0 tego nie zmieniali; sprawdzić wpływ na integracje.
  - **Format XML:** niezgodny wstecznie od 3.0.4.2; klienci SOAP aktualizowani razem z serwerem.
  - **Baza:** PostgreSQL 14 i Java 17 (wcześniej Java 8); zakres zmian schematu bazy do sprawdzenia (czy 2021 → 3.0.5 wymaga migracji danych).
- **Pomiary na danych klientów.** Liczby niżej pochodzą z indeksu INEA 3.0 (22 mln spraw, zanonimizowany i załadowany do HgDB) i z klastra testowego. Nie są pomiarami u klienta.

## 1. Wydajność i skala (zmierzone)

| Obszar | Wynik | Zadanie / źródło |
|---|---|---|
| Zapytania Lucene na indeksie INEA (41 zapytań) | suma czasów planu `cost` **48,6 s → 6,4 s** (ok. 7,6×); zapytania lekkie 105 → 15 ms; zapytania spełniające kryterium wydajności 28 → **39 z 41**; wyniki identyczne we wszystkich trybach | 119, 39, 121, 171: `tasks/hgdb/119-…/podsumowanie-koncowe-2026-10-26.md` |
| Pulpit wielu paneli (6 paneli odświeżanych równolegle) | p95 odświeżenia przy 1 / 4 / 8 klientach: **1,2 / 1,6 / 2,0 s** (przed pulą czytników 2,0 / 2,9 / 4,5 s) | 119 (W8, W12) |
| Grupowanie po miesiącu na całym indeksie | 476 ms | 119 (W6) |
| Eksport do pliku | 200 000 wierszy × 6 kolumn **poniżej minuty** (odczyt i zapis, CSV) | 219 |
| Odczyt wielu spraw (`findByIdList`, 100 spraw) | 51 ms → **23–27 ms**; 1 sprawa 48 → 13 ms | 267: `tasks/hgdb/267-…/TASK.md` |
| Pełny import 22 mln spraw na klastrze 3 węzłów | okno ładowania **6,38 h → 5,39 h (−15,5%)**; 21 992 599 spraw; indeks 5,4 GB budowany z bazy w ok. 57 min | 267, 257 (zastrzeżenie: w 3.0.4.74 jednocześnie wyłączono cache L2 Hibernate, więc udziału samej zmiany nie wyodrębniono) |

**Nie obiecywać szybszej wersji Lucene.** Raport 257 mówi wprost: migracja na Lucene 9.12.3 **nie wykazała zysku wydajności ani straty**, a uzasadnienie migracji to wsparcie i bezpieczeństwo bibliotek. Zyski wydajności z tabeli powyżej pochodzą z optymalizacji kodu (plan zapytań, DocValues, pula czytników, wsady), nie ze zmiany wersji silnika.

## 2. Platforma i bezpieczeństwo (wydane)

| Zmiana | Po co klientowi | Zadanie |
|---|---|---|
| Java 17 (serwer, Terracotta, POI Server) i Lucene 9.12.3 | wsparcie platformy i bibliotek; koniec Javy 8 | 191, 256, 257 |
| PostgreSQL 14 (koniec wsparcia starszej wersji 2026-11-12 w zadaniu) | wsparcie bazy | 232 |
| Logback zamiast starego logowania | dynamiczna zmiana poziomów logowania w locie | 214, 58 |
| Aktualizacje zależności z alertów bezpieczeństwa (m.in. ESAPI 2.6, Spring Web 6.0, sterownik PostgreSQL) | usunięte znane podatności bibliotek | 2024-11/12, tagi `3.0.4.1.x` |
| Kontrola usług SOAP i remoting | bezpieczeństwo usług | 260 (**do potwierdzenia**: status w `TASK.md` to „projekt” z 2026-11-28) |
| Kontrola wersji węzłów klastra | węzły o różnych wersjach nie przekierowują sobie żądań | 3.0.4.2 (`docs/wydanie-3.0.4.2.md`) |

## 3. API, integracje i dokumentacja (wydane lub w toku)

| Zmiana | Po co | Zadanie / stan |
|---|---|---|
| Swagger/OpenAPI usług i **typów spraw** (opisy po kodzie, wersji i języku), lokalizacja opisów i interfejsu | integratorzy dostają dokumentację generowaną z działającego systemu | 133, 192, 208 (wydane) |
| Widoki z eksportem do Excela | gotowe raporty tabelaryczne bez oprogramowania zewnętrznego | 16 (zamknięte 2026-10-29) |
| CMIS (repozytorium dokumentów) | użycie jako repozytorium dokumentów (np. dla DMS, BPM) | 49 (**do potwierdzenia**: w `mercury` jest 47 commitów `hgdb-49`, ale `TASK.md` mówi o implementacji jako niezaczętej) |
| Indeksacja zadań i narracji zadań IBM BPM | wyszukiwanie zadań BPM w HgDB | 158 (2022-07; wydane w `mercury-lib`) |
| Nowa komunikacja IBM BPM → HgDB (zamiast zamrożonego `mercury-client`) | integracja BAW na przyszłość | 215 (**not now**; nie wejdzie do 3.0.5.1 bez decyzji) |
| CCRTO dla usług `CaseBusinessExtRest` (REST i SOAP) | standard wymiany spraw | 269 (**w planie**, nie rozpoczęte) |
| Identyfikator sprawy jako `String` | klucze złożone i zewnętrzne identyfikatory | 169 (2023-01; zmiana niezgodna wstecznie) |

## 4. Operowalność (wydane, zamknięte w zadaniach)

| Zmiana | Po co | Zadanie |
|---|---|---|
| Rejestr i statystyki wykonywanych zapytań Lucene, plan zapytania w usługach | diagnozowanie wolnych zapytań u klienta bez dostępu do kodu | 113 (zamknięte 2026-11-03) |
| Panel monitorowania sekretarzy indeksu, bufor zapisu indeksu | podgląd i kontrola indeksowania w klastrze | 222, 114 |
| **Tester zapytań Lucene** (`/admin/query-tester`): wykonanie zapytania w wybranym formacie odpowiedzi, plan, statystyki, podpowiedzi nazw pól | ćwiczenie i diagnozowanie zapytań w przeglądarce, także na wybranym węźle | 268 (gotowe lokalnie, do wydania) |
| Polecenie kalibracji parametrów indeksu Lucene | strojenie bez specjalistycznej wiedzy | 209 |
| Obrazy Docker, kompozycje i chart Kubernetesa (jedno- i trójwęzłowy), wspólny indeks na NFS | wdrożenie klastra bez ręcznej konfiguracji | 211, 226, 227, 229 |
| Usuwanie wyścigów i zakleszczeń (m.in. wyścig na `Calendar` powodujący ciche braki 19–45 dokumentów w indeksie, błędy zakleszczeń typu i sprawy) | poprawność danych przy dużych importach | 257, 263, 236 |

## 5. Czego nie obiecywać

- **Raporty Jasper/POI z kreatorem:** brak integratora z Jasper Studio; `EXCEL_JSON` i widoki pokrywają tylko część potrzeb.
- **Wyszukiwanie wektorowe i GPU:** brak kodu; Lucene 9.12.3 ma KNN, ale GPU (`cuvs-lucene`) wymaga Lucene 10.2.
- **Grafana:** wtyczka z 2022 r. pod Grafanę 6, nie działa w Grafanie 12.
- **Szybszy silnik Lucene 9:** patrz wyżej.

## 6. Plan uzupełnienia dokumentu

1. Powody niedokonania upgrade'u przez INEA i Fiberhost (wersja bazowa znana: `v3.0.1.20210709`, modele 2.0).
2. Sekcja „Jak przejść” (osobny, krótki dokument): kolejność (indeks od nowa z bazy w modelu 2.0 lub 3.0, API 2.0 przez `mercury-ws-server-api20`, klienci SOAP razem z serwerem), czas, ryzyka, rollback. Wymaga porównania z `mercury-v3.0.1.20210709` (zgoda autora na czytanie tego katalogu).
3. Potwierdzenie statusu: CMIS (49), bezpieczeństwo SOAP/remoting (260), publiczny opis zmian dla klienta (bez numerów zadań wewnętrznych).
4. Pomiar na danych klienta (zanonimizowanych), jeśli klient się zgodzi.
