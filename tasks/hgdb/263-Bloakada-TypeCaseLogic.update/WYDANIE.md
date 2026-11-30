# [263] Przygotowanie wydania (2026-11-30)

Stan: **wydanie ROBOCZE, zakres zadania niepełny** (zostaje m.in. poszerzanie typów wartości, unikalność typu, prefaza konwertera, test obciążeniowy; zob. TASK.md). Obraz 3.0.4.59 jest w Nexusie, ale nie jest przeznaczony na klaster do czasu zamknięcia zakresu. Niewydane w sensie wdrożenia. Nic nie zostało zacommitowane, otagowane ani wysłane do Nexusa. Kolejność kroków i
numery poniżej; kroki 2–7 wykonuje autor albo Claude na wyraźne polecenie.

## Numery wersji

Autor podbił numery po poprzednim wydaniu, więc w repozytoriach są już numery tego wydania:

| Repozytorium | Gałąź | Wersja wydania | Poprzednie wydanie | Uwagi |
|---|---|---|---|---|
| `mercury-lib` | `hgdb-263` (założona dziś z `master`) | **3.0.4.33** | 3.0.4.32 | nowy wpis `SaveRequestContext.SEQUENCE_INTERVAL` |
| `mercury` | `hgdb-263` | **3.0.4.59** | 3.0.4.58 (ostatni tag w Nexusie: `mercury-hgdb-3.0.4.58`, 59 wolny) | `mercury.static.version` w `pom.xml` nadal 3.0.4.32, do podbicia na 3.0.4.33 |
| `mercury-cmd` | `hgdb-263` (założona dziś z `master`) | **3.1.4.37** | 3.1.4.36 | ładowarka `--sequence-interval`; `mercury.srv.version` 3.0.4.58 -> 3.0.4.59, `mercury.lib.version` 3.0.4.32 -> 3.0.4.33 (robi `set-versions.sh`) |
| `mercury-docker` | (bieżąca) | obraz `3.0.4.59` | 3.0.4.58 | `set-versions.sh --srv 3.0.4.59 --lib 3.0.4.33` zmienia 16 pozycji (Dockerfile, kompozycje, Helm, README, `mercury-cmd/pom.xml`) |
| `docusaurus-hgdb` | `hgdb-263` | bez numeru | | dokumentacja: parametr `saveRequestContext.sequenceInterval`, `--sequence-interval`, sekcja o modelu danych |

`minor_version.txt` w trzech repozytoriach to zmiany autora (niezacommitowane); nie ruszałem ich.

## Co wchodzi do wydania

**`mercury-lib` 3.0.4.33**
- `SaveRequestContext.SEQUENCE_INTERVAL` (`saveRequestContext.sequenceInterval`): dyrektywa zwiększająca na czas importu przedział numerów sekwencji.

**`mercury` 3.0.4.59** (zadanie 263)
- Identyfikacja typów: `typeId` honorowany tylko przy zgodnej nazwie typu (`TypeIdentification`); przy `forceChangeType=false` zapis z niepustym polem spoza typu jest odrzucany.
- Typ jako nadzbiór: pozycje pól przypisuje serwer po nazwie (`TypePositionRemapper`, `TypeFieldLayout`), pola typu nieobecne w żądaniu zostają, wartości pominiętych pól przy niezmienionym typie z bazy (`keepValuesOfFieldsAbsentInRequest`, flaga zadania 56 bez zmian).
- Blokady: `TypeCaseLogic.update` blokuje wiersz kodu typu w bazie tylko przy możliwej nowej wersji (szybka ścieżka dla typu bez zmian); typy partii w stałej kolejności (`CaseDependencySaverCallable`); `CaseUpdateLock` (`tryLock` z limitem `mercury.case.update.lockTimeoutSeconds`, 30 s) zamiast monitora w aktualizacji sprawy.
- Sekwencje: przedział numerów "na żądanie" (`MSequenceSupport.requestInterval`, `SequenceIntervalHint`, dzierżawa `mercury.sequence.interval.leaseSeconds`, 30 s).
- Nowe właściwości serwera (wszystkie opcjonalne): `mercury.case.update.lockTimeoutSeconds`, `mercury.sequence.interval.leaseSeconds`; dotychczasowe: `mercury.typeCase.update.lockTimeoutSeconds`, `mercury.sequence.interval`.

**`mercury-cmd` 3.1.4.37**
- `lu2hgdb-load`: `--sequence-interval <n>`, `--total-cases <n>`; `pipeline.sh`: zmienna `SEQUENCE_INTERVAL` (domyślnie 10000, `0` wyłącza); README i `cluster/README.md`.

## Zmiany zachowania, o których warto pamiętać przy wdrożeniu

- Nowe wersje typów powstają rzadziej (nadzbiór), ale **kolejność pól w nowych wersjach typów nie jest już kolejnością z żądania** (pozycje po nazwie, stałe).
- Dyrektywa `sequenceInterval` zostawia luki w numeracji po restarcie węzła w trakcie ładowania (zarezerwowane, niewykorzystane numery); ładowarka zmniejsza przedział ku końcowi importu.
- Stary serwer ignoruje nieznaną dyrektywę, więc nowa ładowarka działa ze starym serwerem (bez przyspieszenia).

## Kroki wydania (kolejność ma znaczenie)

1. **Gotowe (2026-11-30, stos deweloperski, `mercury-db-test`, profil `scichy-test`):** `SrvTest` 27/27, testy jednostkowe (`CaseUpdateLockTest`, `TypeCaseLogicUpdateLockTest`, `TypeFieldLayoutTest`, `TypeIdentificationTest`, `SequenceIntervalLeaseTest`, `MSequenceSupportTest`), **`WsServerTest.testMERC_0168_Scenarios` przechodzi** (reaktor `mercury-core-server` + `mercury-srv` + `mercury-ws-server`, bez instalacji), kompilacja `mercury-lib`, budowa ładowarki.
2. `mercury-lib`: `mvn clean install -Dmercury.static.version=3.0.4.33 -Ddatabse.provider=POSTGRESQL -Dmaven.test.skip` (oraz pozostałe dostawcy bazy, jeśli publikujesz je do Nexusa przez `deploy.sh`).
3. `mercury`: `mercury.static.version` w `pom.xml` na 3.0.4.33; `mvn -U clean install -Dmaven.test.skip=true`; sprawdzić nagłówek `PK` rodzica w `.m2` (pułapka z notatki o ZIP-ie rodzica).
4. `mercury-docker/bin/release/set-versions.sh --srv 3.0.4.59 --lib 3.0.4.33` (najpierw próbnie, potem `--apply`).
5. `mercury-cmd`: budowa pakietu instalacyjnego 3.0.4.59; ładowarka `lu2hgdb-load.sh/jar` do pakietu (`build.sh`).
6. `build-and-push-images.sh` (obraz `ibpm/mercury:mercury-hgdb-3.0.4.59` do `nexus.scisoftware.local:5000`), `upload-packages.sh`, `smoke-test.sh`.
7. Wdrożenie na klaster: `kubectl set image` na `mercury-nodeX` (bez `helm upgrade`), tylko za zgodą autora. Potem ponowny import (zadanie 263, ocena skuteczności).
8. Commity, PR-y i merge robi autor (gałąź `hgdb-263` w `mercury`, `mercury-lib`, `mercury-cmd`, `docusaurus-hgdb`); po nich podbicie numerów.

## Czego nie sprawdzono

- Przebiegu na klastrze i w prawdziwym imporcie (to jest cel kroku 7).
- `TypeCaseConcurrentSaveTest` i testów klastrowych (wymagają dodatkowego stosu); porównanie liczby wersji typów z bazową (1994) czeka na ponowny import.
- Zachowanie dyrektywy przy kilku węzłach: dzierżawa jest lokalna dla węzła, który obsługuje żądanie (założenie: ładowarka każdej grupy wysyła żądania do jednego węzła).
