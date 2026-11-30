# [263] Blokada `TypeCaseLogic.update`

https://github.com/slawascichy/hgdb/issues/263

**Status (2026-11-29):** zadanie otwarte. Szybka poprawka (zabezpieczenie, workaround) jest zrobiona w ramach zadania 260 (gałąź `hgdb-260`); naprawa przyczyny jest do zaprojektowania tutaj. Powiązania: obserwacja 230 w `docs/obserwacje.md`, zadanie 257 (import 22 mln spraw, w którym błąd wystąpił), zadanie 260 (szybka poprawka).

## Co wykryto

Import ok. 22 mln spraw na klastrze `mercury-cluster` (zadanie 257) stanął na ok. 14 godzin: od 2026-11-28 19:31 UTC (start grup warstwy L1) do 2026-11-29 09:35 UTC. Pętle `pipeline.sh` nie zgłosiły błędu (brak pliku `FAILED`), bo procesy ładowarek żyły, a w logach serwera nie było błędów ani ostrzeżeń. W runnerze działały dwie z trzech ładowarek (węzły 1 i 2, stan `S`), loader węzła 3 nie miał już procesu (przyczyny jego zniknięcia nie ustalono).

Diagnoza (tylko odczyt, 2026-11-29):

- **PostgreSQL (`mercury-db`):** 7 sesji czekało na blokadach od 14 godzin, w tym jedna `idle in transaction` (pid 23677, węzeł 2) po `update IGO_DA_TYPESUBS set CASE_TYPE_ID=…`. Pozostałe sześć czekało bezpośrednio lub pośrednio na niej (`update IGO_DA_TYPES` z węzłów 1, 2 i 3).
- **Zrzut wątków węzła 2 (`jcmd Thread.print`):** wątek `MercuryPool-3-Th-74` w stanie `BLOCKED` na monitorze w `TypeCaseLogic.update` (linia 449). Monitor `updateLock` trzymał wątek, który w tej samej metodzie (linia 450) wykonywał `TypeCaseLogicHelper.update` → `insertWithParams` → `MDictDAOSupport.insert` → `flush` (zapis do bazy czekający na blokadę wiersza).

## Na czym polega problem

`TypeCaseLogic.update` serializuje aktualizacje typów monitorem JVM:

```java
final Object updateLock = LockGeneratorUtils.generateLock(this, "update", getSpringBeanName());
synchronized (updateLock) {
    updateResult = TypeCaseLogicHelper.update(...);   // find(forUpdate=true), insert, flush
}
```

Monitor ma zakres **jednego wywołania metody**, a blokady wierszy w bazie żyją **do końca transakcji**. Transakcja obejmuje całą partię: `CaseDependencySaverCallable.runInTransaction` w pętli po zmienionych typach (`type2Update`) woła `typeCaseLogic.update` dla każdego z nich (linia 269). Wniosek ze stosu (nie zweryfikowany eksperymentem):

- **Wątek B:** pierwsze wywołanie `update` zmienia typ (nowa wersja, przepięcie `IGO_DA_TYPESUBS.CASE_TYPE_ID`, w bazie blokada `FOR KEY SHARE` klucza obcego na wierszu typu). Monitor zwalnia na końcu metody, a blokady wierszy zostają. Kolejne wywołanie w tej samej transakcji czeka na monitor, trzymając blokady z poprzedniego.
- **Wątek A:** wchodzi w `update` pierwszy, bierze monitor i w środku wykonuje `SELECT … FOR UPDATE` (`find(..., forUpdate=true)`) na tym samym wierszu typu, który B ma zablokowany.
- B robi **baza → monitor**, A robi **monitor → baza**. Cykl przebiega przez JVM i bazę, więc PostgreSQL go nie wykrywa i nie przerywa żadnej transakcji (`deadlock_timeout` dotyczy tylko cykli w samej bazie).
- Pozostałe wątki z węzłów 1 i 3 czekały na tych samych wierszach.

To **niespójność zasady synchronizacji**, a nie błąd jednej linii: dwa mechanizmy blokowania (monitor JVM i wiersze w bazie) o różnym zakresie, bez ustalonej kolejności. Wyzwalacz w imporcie: równoczesny start grup warstwy L1 na trzech węzłach (każdy z trzema wątkami), czyli pierwsze zapisy spraw kilku nowych typów (`isTypeIsChanged()`). Występuje losowo (wcześniejsze grupy i warstwa L0 przeszły), ale może się zdarzyć w każdej współbieżnej pracy ze zmianą typu, nie tylko w imporcie. Dodatkowo `find(..., forUpdate=true)` wykonuje się zawsze dla typu w tej samej wersji, także gdy nic się nie zmienia (zapis `update` tylko przy zmianach), co niepotrzebnie zwiększa rywalizację.

## Co zrobiono w ramach zadania 260 (szybka poprawka, zabezpieczenie, workaround)

- **Obejście na klastrze (2026-11-29 ok. 09:35 UTC, za zgodą autora):** `pg_terminate_backend(23677)`, czyli przerwanie jednej zawieszonej transakcji (`idle in transaction`). Łańcuch się odblokował, ładowarki przeszły do warstwy L2 i import trwa (przy ok. 8,6 mln spraw o 11:36 i 10,3 mln o 12:06).
- **Monitor importu z wykrywaniem zastoju:** co 10 minut odczyt postępu; alarm `ZASTOJ`, gdy liczba załadowanych spraw nie zmienia się przez 30 minut, oraz `FAILED` i `ALL_LOADED`.
- **Poprawka w `TypeCaseLogic.update` (`mercury-srv`, gałąź `hgdb-260`, niezacommitowana, niewdrożona na klastrze):** `synchronized` zastąpiony `ReentrantLock.tryLock(timeout)`; klucz blokady ten sam (`LockGeneratorUtils.generateLock`), wejście ponowne jak dotąd, limit z `mercury.typeCase.update.lockTimeoutSeconds` (domyślnie 30 s, minimum 1 s). Po przekroczeniu limitu: ostrzeżenie w logu, `MercuryException` (`InternalErrorException.ERROR_CODE`), wycofanie transakcji i zwolnienie blokad wierszy, więc cykl rozpada się po co najwyżej limicie zamiast trwać bez końca. Przerwanie wątku w oczekiwaniu przywraca flagę przerwania i też rzuca wyjątek. Pakietowa metoda `lockWithTimeout(lock, timeout)` dla testów.
- **Testy jednostkowe** `TypeCaseLogicUpdateLockTest` (`mercury-srv`, bez bazy, 4 zielone): model odwrócenia blokad (blokada wiersza bez limitu czasu kontra blokada aktualizacji typu): wątek B po limicie dostaje wyjątek, zwalnia „wiersz”, A kończy; wolna blokada i wejście ponowne; przekroczenie limitu; przerwanie oczekiwania.
- **Test integracyjny** `TypeCaseConcurrentSaveTest` (`mercury-ws-server`, stos deweloperski, baza `mercury-db-test`, profil `scichy-test`): zapisy nowych typów z wielu wątków przez `ICaseBusiness.save` przy limicie 3600 s (stare zachowanie). **Zakleszczenia z klastra nie odtworzył** (8 wątków zawiesiło się na puli połączeń DBCP `maxActive=8`, nie w `TypeCaseLogic`; po powiększeniu puli do 60 trzy przebiegi po 6 wątków przeszły bez zawieszenia; tryb współdzielonych typów kończył się `TypeCodeUniqueConstraintUpdateException` i został usunięty). Test zostaje jako test dymny.
- **Zmiany pomocnicze w testach:** pula `maxActive=60` w `WsServer-POSTGRESQL-Test-context.xml`; wiersz `1;admin;Administrator` w `mercury-mock/.../tSystemUser.csv` przemianowano na `mockadmin` (kolidował z predefiniowanym `SystemUser` `admin`, id -2; klucze obce spraw testowych bez zmian).
- **Opis w dokumentacji:** obserwacja 230 w `docs/obserwacje.md`, wrzutka w `tasks/hgdb/260-…/TASK.md`.

**Czego ta poprawka nie robi.** Nie usuwa przyczyny (odwrócona kolejność blokad), tylko ogranicza skutek do jednego nieudanego zapisu zamiast zawieszenia. Zapis zostanie odrzucony (ładowarka przejdzie na zapis pojedynczy, a przy kolejnym błędzie sprawa trafi do pliku odrzuconych). Samo oczekiwanie na blokady w bazie nadal nie ma limitu, ale wątek nie trzyma już monitora, więc cykl się nie zamyka. Nie zweryfikowano jej na prawdziwej bazie z obciążeniem odtwarzającym błąd; dowodem są testy jednostkowe i zrzut wątków z klastra. Poprawki nie ma jeszcze na klastrze (obraz 3.0.4.53), więc do czasu wdrożenia zastój wykrywa monitor, a obejściem jest przerwanie transakcji `idle in transaction`.

## Do zrobienia (naprawa przyczyny)

1. **Zasada synchronizacji.** Nie trzymać monitora JVM w kodzie, który w transakcji wchodzi do bazy. Jedyną kolejnością blokad powinna być kolejność w bazie, wtedy PostgreSQL sam wykrywa cykle (`deadlock_timeout`) i przerywa jedną transakcję błędem zamiast zawieszać wszystko.
2. **`TypeCaseLogic.update`.** Zastąpić monitor blokadą wiersza w bazie w ustalonej kolejności dla wszystkich wątków (np. wiersz kodu typu `TypeCode`, który istnieje przed kolejną wersją typu; działa też między węzłami klastra, w odróżnieniu od monitora per JVM). Sprawdzić: czy wiersz kodu typu jest zawsze tworzony przed typem, jak zachowuje się `SELECT … FOR UPDATE` na wszystkich 5 bazach (PostgreSQL, Oracle, MySQL, MSSQL, HSQL), co z przypadkiem nowego typu bez wiersza.
3. **Szybka ścieżka bez blokady.** Dla typu w tej samej wersji i bez zmian pominąć blokadę i `find(..., forUpdate=true)` (zwraca wynik dopiero po odczycie bez blokady; `checkMinorVersion` już dziś czyta typ z bazy przez DAO bez `forUpdate`). Uwaga: `copyExternalInfo` modyfikuje zarówno przysłany typ, jak i typ z bazy (m.in. ustawia źródła domyślne), więc pominięcie wywołania zmieni zachowanie; pracować na kopii i najpierw zmierzyć, jak często `update` niczego nie zmienia.
4. **Przegląd pozostałych miejsc z tym samym wzorcem** (`LockGeneratorUtils.generateLock` i `synchronized` wokół operacji bazodanowych): `CaseLogic` linia 1278, `ModifyInfoHelperImpl` linie 260 i 281 (`getOrCreateUser`, `getOrCreateRole`), `MSequenceSupport` linia 62, `CaseTransactionManager` (linie 265, 436, 513), `AttributeTypeParameterFactory` (87, 112), `CaseLogicHelperService` (418), `SecurityContextHelper` (85). Dla każdego ocenić, czy monitor otacza dostęp do bazy w transakcji dłuższej niż jego zakres, i zapisać wniosek.
5. **Scenariusz odtwarzający na prawdziwej bazie.** Ładowarka `lu2hgdb-load` w układzie `refs` na kompozycji lokalnej (pusta baza, kilka typów w warstwie L1, 6–9 wątków). Najpierw z limitem 3600 s (oczekiwane zawieszenie, zrzut wątków i `pg_stat_activity`), potem z poprawką docelową. To jedyny sposób na dowód, że poprawka naprawia przyczynę.
6. **Wdrożenie na klaster** po zakończeniu importu: wydanie `mercury`, obraz, `kubectl set image` (bez `helm upgrade`); do tego czasu obowiązują monitor zastoju i obejście `pg_terminate_backend`.

## Ograniczenia pracy

- Klaster `mercury-cluster` jest zajęty importem (zadanie 257): bez zmian i testów na nim do jego końca; testy lokalnie i na kompozycji.
- Przed pracą na pojedynczych modułach `mercury` uprzedzić autora o `mvn clean install -Dmaven.test.skip` (snapshoty).
- Testy integracyjne wyłącznie na bazie `mercury-db-test` (profil `scichy-test`); testy czyszczą bazę.

- 2026-11-29 16:58: kolejny zator na klastrze (import 257): sesja 27767 `idle in transaction` od 14 min (`update IGO_DA_TYPESUBS`) blokowała dwie aktywne (`update IGO_DA_TYPES`); przerwana `unlock.sh` (zgodnie z wcześniejszym poleceniem autora), po 25 s 0 oczekujących, postęp 21 126 806 → 21 145 933. Klaster nadal bez poprawki `tryLock`.

## Rozszerzenie zakresu (2026-11-29): algorytm identyfikacji typów

Decyzja autora: w tym zadaniu, obok naprawy blokady, zmieniamy algorytm identyfikacji typów, tak by import nie tworzył nadmiarowych wersji (obserwacja 233: 1994 wersje w 92 typach po imporcie 22 mln spraw). **Wersje typów jako nadzbiór pól**, z wyjątkiem metody `initModel` (tam dane testowe klienta mają dać dokładny model, nadmiarowe pola można wyrzucić). Wstępne budowanie pełnych typów w imporcie na razie nie (import ma odwzorowywać rzeczywisty przepływ, a błędy korygować automatycznie); zadanie 193 (porównanie wektorowe) zostaje „not now”, bo deterministyczne reguły (nadzbiór, poszerzanie typu wartości) wystarczą do ograniczenia wersji. Na końcu zadania: ponowny import i ocena obu poprawek (zatory, wersje typów, czas pracy, `DIFFERENT_RESULTS` w `lc`), potem powrót do 257.

Stan wyjściowy do porównania: `tasks/hgdb/257-…/analiza-importu/` (`vers.csv`: pola każdej wersji typu po imporcie, `verdiff.sql`: klasyfikacja przejść, `metrics.json`: czas pracy 10,05 h, 608 spraw/s). Plan prac: `tasks/hgdb/plan-2026-11-30.md`.
