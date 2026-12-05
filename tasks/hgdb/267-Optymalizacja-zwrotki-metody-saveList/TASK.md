# [267] Optymalizacja zwrotki metody `saveList`

https://github.com/slawascichy/hgdb/issues/267

**Status (2026-12-04):** zadanie założone, analiza niezaczęta. Gałąź `hgdb-267` (w `mercury`, ewentualnie `mercury-lib`) do założenia przed pierwszą zmianą kodu. Powiązania: obserwacje 235, 236 i 238 w `docs/obserwacje.md`, zadanie 263 (import 22 mln spraw, pomiary), raport `docs/2026-12-04-przebieg-importu-22-mln.md`.

## Cel

Obniżyć koszt budowania **odpowiedzi** (zwrotki) metody `saveList`, bez pogorszenia zwykłej pracy serwera. Autor chce optymalizować całą funkcjonalność, a nie tylko import: zmiana ma pomagać zarówno zwykłym zapisom, jak i ładowarce `lu2hgdb-load`, która zwrotkę odrzuca.

## Dlaczego

Profil JFR z `node1` w czasie importu 22 mln spraw na 3.0.4.68 (3.12.2026 ok. 19:00 UTC, 72 s, `jdk.SocketRead`, 169 tys. odczytów z PostgreSQL, 43 s czekania łącznie):

- ok. **17 s (ok. 40% czasu odczytów z bazy)** idzie na budowanie wyniku `saveList`: `transform2MrcObject`, `findFirstReferenceByParentCaseIdAndFieldName`, `findByIdList`, `MQuery.execute`. To odpowiedź, którą ładowarka importu odrzuca,
- 6 s na `flush` przy `insert`, 3,1 + 1,0 s na `CaseDAO.find`, 1,9 s na `TypeCodeDAO.find`,
- blokad monitorów (`JavaMonitorEnter`) brak.

Do tego pozostałe odczyty na sprawę (próbka 48 zapisów `FsmAgreement` na `node1`, 3.0.4.67): po ok. 12 odczytów `igo_adm_users` i `igo_da_groupcases`, 5,3 `igo_da_types`, 4,6 `igo_da_typecode`, 7,0 `igo_da_cases`, 4,1 `igo_da_case2subs` (obserwacja 235).

Pełny import na 3.0.4.68 nie skrócił się mimo spadku liczby zapytań (okno ładowania 6,38 h wobec 6,06 h na 3.0.4.65), więc zysk z odczytów trzeba **mierzyć w pełnej skali** (6 wątków, trzy węzły), a nie na jednym wątku.

## Kierunki do rozważenia (przypuszczenia, nic nie zbadano)

1. Dyrektywa „bez wyniku” w żądaniu zapisu (ładowarka jej używa, zwykły klient nie musi).
2. Tańszy wynik budowany z danych, które serwer ma już w pamięci po zapisie (bez ponownych odczytów z bazy i bez `MQuery.execute`).
3. Wspólny bufor odczytów użytkowników, grup i typów w obrębie jednego `saveList` (obserwacja 235).
4. Niezmieniona zwrotka dla istniejących klientów (zgodność wsteczna API SOAP/REST; po zmianie `I*Action`/`I*ExtRest` sprawdzić tłumaczenia OpenAPI).

## Pomiar i kryterium sukcesu

- Punkt odniesienia: import 22 mln na 3.0.4.68 (okno ładowania 6,38 h, koszt sprawy `L0` 14,5 ms, `R` 16,1 ms) i profil JFR z 3.12 (skrypty `jfrtime.py`, `jfrsites.py`).
- Pomiary: liczba zapytań na sprawę (`pg_stat_user_tables`, `measure-l1.sh`), JFR na jednym węźle, potem pełny import.
- Zwykły zapis (`saveList` z wynikiem) ma zwracać to samo co dotąd; test porównawczy odpowiedzi przed i po zmianie.

## Do ustalenia

- Czy zwrotka ma zmienić się dla wszystkich klientów, czy tylko dla wywołań z dyrektywą.
- Zakres: `mercury` (serwis zapisu, `CaseBusiness`), `mercury-lib` (API/DTO), `hgdb-client-open` i `mercury-cmd` (ładowarka).
- Moment pomiaru w pełnej skali: klaster jest zajęty importem 3.0.4.70 (start 4.12 16:18 UTC), wolny po ok. 23:00 UTC i budowie indeksu.
