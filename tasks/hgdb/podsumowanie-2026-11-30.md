# Podsumowanie 2026-11-30

Dzień upłynął na zadaniu **263** („Blokada `TypeCaseLogic.update`”): naprawa blokad, test na klastrze trzech węzłów i start ponownego importu 22 mln spraw. Nic nie jest zacommitowane (commity robi autor).

## Zrobione

- **Blokady (`mercury`, `CaseDependencySaverCallable`):**
  - Definicje parametrów aktualizujemy w stałej kolejności (po nazwie), a kody typów blokujemy alfabetycznie przed typami. Dzięki temu dwie transakcje nie blokują tych samych zasobów w odwrotnej kolejności.
  - Test na 3.0.4.60 pokazał jeszcze jedno zakleszczenie (definicje w kolejności mapy) i jedno naruszenie `igo_da_typecode_pkey` (kod zakładany w kroku 3 bez blokady). Obie poprawki weszły do **3.0.4.61**.
- **Wydania lokalne:** `mercury` 3.0.4.60 i 3.0.4.61, `mercury-cmd` 3.1.4.38 i 3.1.4.39. Obraz `ibpm/mercury:mercury-hgdb-3.0.4.61` jest w Nexusie, a `mercury-docker` ma niezacommitowane podbicie do tej wersji.
- **Test klastrowy na 3.0.4.61** (wdrożenie przez `kubectl set image` na `mercury-node1..3`, bez `helm upgrade`):

  | Typ | Wariant | Spraw | Wersji typu | Duplikaty wersji |
  |---|---|---|---|---|
  | ClusterRaceF | race 3×1500 | 4500 | 4 | 0 |
  | ClusterRaceG | race 3×1500 | 4500 | 7 | 0 |
  | ClusterRaceH | `initModel` 3×300 | 2700 | 1 | 0 |
  | ClusterRaceI | widoczność między węzłami | 81 | 1 | 0 |

  Wszystkie ładowarki bez nieudanych partii. W logu PostgreSQL: `deadlock detected` 0, `typecode_pkey` 0, `parameter_definitions_pkey` 0. Ponowień po `TypeBasisStaleException` było 11, 9 i 6 (węzły 1–3), wszystkie zakończone sukcesem. Szczegóły w `263-…/TASK.md`.
- **Decyzje autora:**
  - Identyfikacja po samej sumie kontrolnej zostaje jako wyjątek od reguły 0 (przykład: `ZpiAddress` i `FsmAddress` o tym samym zestawie pól; w skrajnym przypadku nowy typ powstaje jako kopia z kolejnym numerem wersji).
  - Sprzątanie klastra przez usunięcie bazy, nie przez `DELETE`.
- **Obserwacja 234:** błędy `cannot change data type of view column` przy `CREATE OR REPLACE VIEW T_<Typ>` (istniały przed zadaniem; wpływ na zapytania niesprawdzony).
- **Sprzątanie klastra:**
  - Węzły zatrzymane, `mercury-db` usunięta i założona od nowa, przywrócone z dumpa `igo_adm_roles` (4), `igo_adm_users` (5), `igo_da_typeparameterroles` (2), `igo_da_license_keys` (1). `mercury-ldap`: tokeny OAuth usunięte, konfiguracja zostaje. `mercury-common` bez zmian (sekwencje).
  - Wyczyszczone `index/`, `index2/`, `backup/` na `mercury-lucene-1..3` (po 5,4 GB). **Uwaga:** `index/` usunąłem w całości bez wylistowania, a README przewiduje tam `Case.old257`. Nie wiem, czy ten katalog istniał.
  - Terracotta (`ehcache-node1..3`) zrestartowana, węzły na 3.0.4.61.
- **Ponowny import (start 20:59 UTC):** narzędzia 3.1.4.39 w podzie `lu2hgdb-runner`, `LOAD_CLIENT_TOKEN` z `bootstrapClients`, `INIT_MODELS=1`, `SEQUENCE_INTERVAL=10000`, 44 fragmenty, `DO_INDEX=1`. Działa w `screen` `lu2hgdb` na masterze.
- **Pamięć:** uwaga o deklarowaniu interfejsów zamiast implementacji (nowy kod; istniejącego nie poprawiamy).

## Otwarte

- Brak metryki zajętości pozycji i martwych pól w narzędziu administracyjnym.
- Różnica 7 typów (92 w bazie, 85 w indeksie) po poprzednim imporcie jest niewyjaśniona.
- Unieważnianie listy `ICaseTypesManager` między węzłami sprawdzone tylko testem „visible”.
- Cache L2 Hibernate na węzłach nie jest wyłączony (uwaga z `preflight`). Zostawione bez zmian.
- Brak podsumowań dni 27–29.11 (wiadomo, nie uzupełniamy).

Źródło: rozmowa z 2026-11-30, `tasks/hgdb/263-Bloakada-TypeCaseLogic.update/TASK.md`, `docs/obserwacje.md` (234).
