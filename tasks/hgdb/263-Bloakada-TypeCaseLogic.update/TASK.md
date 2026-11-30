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


## Identyfikacja typów: stan kodu i projekt (2026-11-30, bez dostępu do klastra)

### Stan kodu (zweryfikowany w źródłach)

- **Suma kontrolna nie zawiera kolejności.** `MTypeCaseUtils.calculateSumControl(List<String>)` sortuje nazwy (`Strings.sort`) i liczy MD5 z `#a#b#c#`, więc to tożsamość **zbioru** nazw pól. `step1TryReadCaseHeader` liczy ją z nazw pól przesłanego obiektu, `step2TryIdentifyType` szuka kolejno: w paczce nowych typów, po `typeId`, po nazwie klasy i sumie (najnowsza wersja o tej sumie), po samej nazwie (najnowsza wersja). Dopasowanie jest więc dokładne co do zbioru.
- **Pozycje pól przychodzą od klienta.** `addParams` czyta pozycję z obiektu (`val.getPosition()`, `rootCase.setParameter(position, …)`), a parametr typu to para (pozycja, definicja); wartości sprawy leżą w kolumnach parametrów 1..128 (`BObjectWithParams.MAX_PARAM_POSITION`). Typ to zatem odwzorowanie **pozycja → definicja**, a nie sam zbiór nazw.
- **`addParams` buduje listę parametrów od zera** (`identifiedType.setTypeParams(null)`, potem pętla po przesłanych polach); przy `forceChangeType=true` (domyślnie) każde odchylenie od typu (inny zbiór pól, inne pozycje, inna definicja) kończy się nową wersją.
- **Konwerter `lu2hgdb`** (`CaseTreeBuilder`): atrybuty w `TreeMap` (alfabetycznie), potem relacje w `TreeMap` (alfabetycznie), ale `position` rośnie **tylko dla pól obecnych w sprawie** (`position++` w pętli). Pole `b` występuje więc na pozycji 2 w sprawie z polami `a,b,c` i na pozycji 2 w sprawie z `a,c` (tam pozycję 2 ma `c`).

### Wniosek (hipoteza, do potwierdzenia na danych klastra)

Główna przyczyna 1060 przejść „dodane i usunięte jednocześnie” to **przesuwanie pozycji przy brakujących polach**: sprawa bez pola `b` ma inne odwzorowanie pozycja → definicja niż sprawa z `b`, więc dla serwera jest innym typem. Sama zasada „nadzbiór pól” tego nie naprawi, jeśli nadal ufamy pozycjom z żądania. Do sprawdzenia po starcie klastra: czy to samo pole ma w różnych wersjach `FsmCustomer` różne `position` (zapytanie na `igo_da_typeparameters`), oraz czy kolejność pól jest spójna między wersjami.

### Projekt (do uzgodnienia z autorem)

1. **Sygnatura typu = uporządkowana lista nazw pól** (`,name,surname,…,`), zapisana w typie (nowa kolumna albo zamiast MD5; upgrade liczy ją dla istniejących wersji). Kolejność jest kolejnością pozycji w typie.
2. **Dopasowanie = podciąg.** Pola sprawy (w kolejności z żądania) muszą być podciągiem sygnatury typu (wzorzec jak `*,name,*surname,*account,*`). W kodzie test O(n+m) po wersjach typu o danej nazwie z pamięci podręcznej; `LIKE` w bazie tylko jako filtr zapasowy (potrzebuje `ESCAPE` dla `_` i `%`).
3. **Pozycje nadaje serwer po nazwie.** Po dopasowaniu wartość pola trafia do pozycji, którą ma to pole w znalezionym typie, niezależnie od pozycji z żądania. To usuwa efekt przesuwania pozycji u klientów, którzy numerują pola kolejno.
4. **Brak dopasowania = nowa wersja jako scalenie** sygnatury najbliższego typu (największy wspólny podciąg, najmniej pól dodatkowych) z nowymi polami, wstawionymi przy sąsiadach z żądania; wersja jest nadzbiorem. Wyjątek: `initModel` (dane testowe klienta definiują model dokładnie, nadmiarowe pola mogą być usunięte).
5. **Konflikt kolejności** (te same pola, inna kolejność niż w typie; możliwe u klientów, w imporcie nie): propozycja: dopasować po zbiorze, bez nowej wersji (decyzja autora).
6. **Typ wartości tylko się poszerza** (STRING do TEXT, DECIMAL do STRING; SELECT i SUBCASE rozstrzygane strukturą), nowa wersja tylko przy poszerzeniu; różnice metadanych nie tworzą wersji.
7. **Unikalność** (nazwa, wersja) w bazie i blokada per typ przy tworzeniu wersji (naprawa duplikatów numerów wersji).
8. **Faza pre importu** (decyzja autora 2026-11-30): przed ładowaniem definiujemy typy przez `initModel` albo metody biznesowe `TypeCase` z pełnym, uporządkowanym zbiorem pól (alfabetycznie, jak już robi konwerter) i najszerszymi typami wartości; konwerter nadaje wtedy pozycje **globalne** (indeks pola w typie, z lukami), a nie kolejne dla obecnych pól. Do ustalenia: skąd faza pre zna unię pól wszystkich spraw typu (przebieg analizy indeksu, którego dziś nie ma; `analyze` zbiera tylko typy korzeni).

### Dostępność

Klaster i indeks źródłowy są w biurze, więc do powrotu: czytanie kodu (`prepareTypeParam`, `TypeCaseLogicHelper.update`, `initModel`), projekt, testy jednostkowe i scenariuszowe na lokalnym stosie. Potwierdzenie hipotezy, pomiar przed i po oraz ponowny import po powrocie do biura.

### Korekta projektu (2026-11-30): `SUM_CONTROL` bez zmian

Autor: `SUM_CONTROL` (MD5 z posortowanych nazw) miała od początku służyć do szybkiego wyłuskania kandydatów o **tym samym zbiorze pól, niekoniecznie w tej samej kolejności**. Dlatego punkt 1 projektu powyżej (sygnatura jako uporządkowana lista zapisana w typie, w tym zmiana liczenia sumy) **nie obowiązuje**. Ograniczenie długości: ciąg nazw dla 128 pól po 80 znaków to do 10 369 znaków, za dużo na kolumnę z indeksem (Oracle `VARCHAR2` 4000 bajtów, indeksy B-drzewa ok. 2,7–3 KB), więc ciągu nazw nie zapisujemy.

Obowiązujące warstwy (bez zmian schematu i bez upgrade'u sum):

1. **Ścieżka szybka:** bez zmian, kandydaci po `(NAME, SUM_CONTROL)` albo `(AE_TYPE_CODE, SUM_CONTROL)`, czyli ten sam zbiór pól.
2. **Ścieżka podzbioru (nowa):** gdy brak kandydata o tym samym zbiorze, wersje typu o danej nazwie (z pamięci podręcznej, nazwy pól z `igo_da_typeparameters` posortowane po pozycji) i sprawdzenie w pamięci, czy pola sprawy są podciągiem pól typu (O(n+m) na wersję). Trafienie = ta wersja, bez nowej wersji. Przy kilku trafieniach najnowsza.
3. **Scalanie:** dopiero gdy żadna wersja nie zawiera pól sprawy, nowa wersja jako nadzbiór (istniejące pola zostają, nowe wstawione przy sąsiadach z żądania); wyjątek `initModel`.
4. **Pozycje nadaje serwer po nazwie** z wybranej wersji (a nie z żądania), co usuwa nowe wersje wywołane przesunięciem pozycji u klientów numerujących pola kolejno.

Opcja na później: sygnatura jako maska bitowa po pozycjach (128 bitów, 16 bajtów, `BITAND`), wymagająca stałych pozycji pola w całej rodzinie wersji typu; tylko jeśli ścieżka podzbioru w pamięci okaże się za wolna.

### Pozycje i luki (2026-11-30, uwagi autora)

- **`initModel` zachowuje pozycje z żądania** (kolejność programisty, schema XML, GUI); serwer nie sortuje. Alfabetycznie układa pola tylko konwerter `lu2hgdb` (`TreeMap`), bo sam jest klientem importu. Wcześniejszy zapis „układamy pozycje alfabetycznie z lukami” (faza pre) dotyczy wyłącznie konwertera.
- **Pozycja jest dziś jednocześnie kolejnością, numerem kolumny `parameterN` (1..128) i kluczem `TypeParamPK(typ, pozycja)`.** Rozmiar użycia (mercury, mercury-lib, hgdb-client-open, mercury-cmd, bez `target` i `generated`): `getPosition()` 165 wystąpień w 63 plikach, `setParameter(` 336/69, `getParameter(` 103/37, `TypeParamPK` 133/43, `getId().getPosition` 73/27, `ParamPosition` 35/13; `BObjectWithParams` ma 128 getterów i setterów.
- **Etap 1 (w tym zadaniu, bez zmian schematu):** (1) pozycja istniejącego pola nie zmienia się w żadnej wersji typu; (2) nowe pole dostaje najbliższą wolną pozycję między sąsiadami z żądania, a gdy luk brak, pierwszą wolną za ostatnią zajętą (kolejność „najlepsza możliwa”); (3) `initModel` bierze pozycje z żądania, konwerter w fazie pre nadaje pozycje z krokiem `min(4, 128 / liczba_pól)` (luki na późniejsze pola); (4) ograniczenie: pola razy krok nie mogą przekroczyć 128, wiersz ma i tak 128 kolumn, więc puste kolumny kosztują prawie nic.
- **Etap 2 (osobne zadanie, jeśli kolejność nowych pól okaże się ważna):** `p_index` w `TypeParam` (kolumna fizyczna 1..128, stała dla pola w całej rodzinie wersji typu), `position` tylko jako kolejność. Migracja: `p_index = position` dla istniejących typów, metoda `columnIndex()`, potem wymiana miejsc dostępu do kolumn plik po pliku z testami scenariuszowymi.


## Zasady identyfikacji i ewolucji typów (obowiązujące od 2026-11-30)

Ta sekcja zastępuje wcześniejsze propozycje z sekcji „Identyfikacja typów: stan kodu i projekt”, „Korekta projektu” i „Pozycje i luki” w tym, w czym się z nią różnią (w szczególności: zmiana liczenia `SUM_CONTROL` i zapis ciągu nazw **nie obowiązują**). Uzasadnienie i zebrane dane: obserwacja 233 w `docs/obserwacje.md`, stan kodu w sekcji „Identyfikacja typów: stan kodu i projekt”.

### Zatwierdzone przez autora

1. **Wersje typów są nadzbiorem pól.** Wyjątek: `initModel`, gdzie dane testowe klienta definiują model dokładnie, a nadmiarowe pola można usunąć.
2. **`initModel` zachowuje pozycje z żądania** (kolejność programisty, schema XML); serwer niczego nie sortuje. Alfabetycznie układa pola tylko konwerter importu.
3. **`SUM_CONTROL` bez zmian** (MD5 z posortowanych nazw): szybkie wyłuskanie kandydatów o tym samym zbiorze pól, kolejność nieistotna. Ciągu nazw nie zapisujemy (do 10 369 znaków przy 128 polach po 80 znaków: za dużo na kolumnę z indeksem).
4. **Trzy warstwy identyfikacji:** (a) ścieżka szybka po `SUM_CONTROL` (ten sam zbiór pól, jak dziś); (b) ścieżka podzbioru: pola sprawy są podciągiem pól wersji typu o danej nazwie (sprawdzenie w pamięci, nazwy pól z `igo_da_typeparameters` w kolejności pozycji, O(n+m) na wersję, przy kilku trafieniach najnowsza wersja); (c) scalanie: nowa wersja tylko wtedy, gdy żadna wersja nie zawiera pól sprawy, jako nadzbiór (istniejące pola zostają, nowe wstawione przy sąsiadach z żądania).
5. **Pozycje nadaje serwer po nazwie** z wybranej wersji, a nie z żądania (usuwa nowe wersje wywołane przesunięciem pozycji u klientów numerujących pola kolejno, jak konwerter importu).
6. **Stabilność pozycji.** Pozycja istniejącego pola nie zmienia się w żadnej wersji typu. W **automatycznym przydziale** serwera pozycja usuniętego pola nie jest używana ponownie. Nowe pole dostaje najbliższą wolną pozycję między sąsiadami z żądania, a gdy luk brak, pierwszą wolną za ostatnią zajętą (kolejność nowych pól „najlepsza możliwa”). Limit pozostaje 128 (`BObjectWithParams.MAX_PARAM_POSITION`).
7. **Luki przy tworzeniu modelu.** `initModel` bierze pozycje z żądania. Konwerter w fazie pre nadaje pozycje z krokiem `max(1, min(4, 96 / liczba_pól))`, czyli początkowy układ zajmuje najwyżej 75% pozycji (96), a reszta zostaje wolna na późniejsze pola; dla więcej niż 96 pól luk nie ma.
8. **Typ wartości tylko się poszerza** (STRING do TEXT, DECIMAL do STRING; SELECT i SUBCASE rozstrzygane strukturą), nowa wersja tylko przy poszerzeniu; różnice samych metadanych (tytuły, opisy, parametry GUI) nie tworzą wersji.
9. **Unikalność (nazwa, wersja)** w bazie i blokada per typ przy tworzeniu wersji (naprawa duplikatów numerów wersji, powiązana z naprawą blokady `TypeCaseLogic.update`).
10. **Defragmentacja** (poziomy):
    - domyślnie brak ponownego użycia pozycji (stabilne pozycje między wersjami);
    - **defragmentacją jest `initModel`**: świadoma redefinicja modelu daje nową wersję z pozycjami z żądania, bez martwych; stare sprawy zostają na starej wersji i migrują przy aktualizacji istniejącym mechanizmem „zmiana tylko typu”;
    - zabezpieczenia: metryka „zajęte pozycje / 128” i liczba martwych pól typu w narzędziu administracyjnym, ostrzeżenie w logu powyżej 80% zajętych, konfigurowalny limit pól dopisywanych automatycznie (po przekroczeniu zapis odrzucony z czytelnym komunikatem).
11. **Faza pre importu** definiuje typy przed ładowaniem (`initModel` albo metody biznesowe `TypeCase`). **Decyzja autora (2026-11-30): faza pre przechodzi cały indeks** (unia pól każdego typu i najszersze typy wartości, żeby modele były zainicjalizowane poprawnie, w tym rzadkie pola i rzadkie długie wartości, które w próbce by umknęły), a **próbka ustala kolejność pól** (czyli pozycje). Konwerter nadaje pozycje globalne z lukami wg punktu 7. Wdrożenie wymaga przebiegu po indeksie źródłowym (po powrocie do biura); koszt do zmierzenia (dla porównania: konwersja wszystkich 44 fragmentów trwała ok. 3,2 h, a analiza typów korzeni 3 min).
12. **Porównanie wektorowe (zadanie 193) zostaje „not now”:** deterministyczne reguły wystarczą; ewentualnie później jako wykrywanie literówek w nazwach pól (nowe pole z nazwą podobną do istniejącego).
13. **Etap 2 (osobne zadanie, tylko jeśli kolejność nowych pól okaże się ważna):** `p_index` w `TypeParam` (kolumna fizyczna 1..128 niezależna od pozycji, stała dla pola w rodzinie wersji, `position` tylko jako kolejność). Rozmiar zmiany: ok. 60–70 plików w `mercury` i `mercury-lib` (`getPosition()` 165 wystąpień w 63 plikach, `setParameter(` 336/69, `TypeParamPK` 133/43).

### Do rozstrzygnięcia

- Konflikt kolejności (te same pola, inna kolejność niż w typie): propozycja: dopasować po zbiorze, bez nowej wersji.
- Nazwa flagi i zachowanie przy `forceChangeType=false`; wpływ na klienta `hgdb-client-open`.
- ~~Czy faza pre opiera się na przebiegu po całym indeksie (unia pól), czy na próbce~~: rozstrzygnięte 2026-11-30 (cały indeks dla unii pól i typów wartości, próbka dla kolejności pól, punkt 11).

### Atuty rozwiązania względem istniejących systemów

Porównanie (z pamięci, bez weryfikacji w sieci): Protocol Buffers (stałe numery tagów), Apache Iceberg (`field-id` niezależny od nazwy i pozycji), Confluent Schema Registry (zgodność wersji, kanoniczna postać schematu), Spark i Delta Lake (`mergeSchema`, kratka typów), Elasticsearch (dynamic mapping), Salesforce (kolumny elastyczne `Value0…N` z metadanymi).

- **Zero zmian schematu i danych w etapie 1.** Protobuf i Iceberg wymagają stałych identyfikatorów od początku; my wchodzimy w istniejący model (pozycja = kolumna `parameterN`), bez migracji istniejących spraw i bez zmiany API klientów.
- **Przyjmujemy niepełne i nieuporządkowane dokumenty.** Schema Registry i Elasticsearch odrzucają niezgodne dane, Spark domyślnie wymaga zgodnego schematu lub włączenia scalania; Mercury ma przyjąć sprawę z podzbiorem pól (typowe w BPM) i dopasować ją do istniejącej wersji, a nie utworzyć nową.
- **Szybkie wyszukiwanie kandydatów istniejącym indeksem.** Ścieżka szybka (`SUM_CONTROL`) pozostaje jednym odczytem po indeksie; wolniejsza ścieżka podzbioru działa w pamięci na kilku wersjach, a nie na `LIKE` po długim ciągu.
- **Odczyt starych spraw bez przepisywania danych** (jak Iceberg): każda sprawa jest czytana przez mapowanie swojej wersji typu, więc nowa wersja nie dotyka istniejących wierszy.
- **Stałe położenie fizyczne pola** między wersjami (jak kolumny elastyczne w Salesforce): aktualizacja starej sprawy do nowej wersji nie przenosi wartości, a zapytania SQL na kolumnach mają to samo znaczenie w całej rodzinie wersji.
- **Automatyczna ewolucja z ręcznym wyjściem awaryjnym.** Systemy są albo w pełni automatyczne (Delta `mergeSchema`), albo w pełni ręczne (rejestr); u nas serwer ewoluuje typ sam (import i BPM nie mogą czekać na człowieka), a `initModel` jest jawną redefinicją modelu i zarazem defragmentacją.
- **Deterministyczność i wyjaśnialność.** Decyzja (zawieranie zbioru, poszerzenie typu) jest powtarzalna i do prześledzenia w logu; nie potrzebuje miary podobieństwa ani progów. Porównanie wektorowe zostaje tylko jako dodatek na literówki.
- **Ograniczony i widoczny wzrost.** Limit 128 pozycji, metryka zajętych pozycji, ostrzeżenie i limit pól dopisywanych automatycznie (Elasticsearch ma podobny limit, `total_fields.limit`), zamiast cichego rozrostu.

Ograniczenia, które trzeba uczciwie zapisać: pozycja pozostaje jednocześnie kolejnością i numerem kolumny (do czasu `p_index`), więc kolejność nowych pól jest „najlepsza możliwa”; limit 128 jest twardy; poszerzanie typu wartości nigdy nie zwęża (po jednym rekordzie z krótką wartością typ nie wraca do STRING).

### Uzupełnienie zasad (2026-11-30)

- **Zasada 14 (zatwierdzona):** konflikt kolejności (te same pola w innej kolejności niż w typie) dopasowujemy **po zbiorze, bez nowej wersji**; pozycje nadaje serwer po nazwie, więc kolejność z żądania nie wpływa na zapis.
- **`forceChangeType=false` (do doprecyzowania, wypowiedź autora urwana):** jeśli istnieje model, którym bez utraty danych odwzorujemy sprawę, używamy go bez tworzenia nowej wersji; alternatywnie: utwórz sprawę w ostatniej wersji, bo programiści zaszywają w kodzie identyfikatory typów. Dziś (zadanie 193) przy `false` nowe pole jest pomijane. Otwarte: sprawa z polem, którego nie ma w żadnej wersji (odrzucić z błędem, zapisać w ostatniej wersji z ostrzeżeniem i pominąć pole, czy mimo to utworzyć wersję); rekomendacja: odrzucić.

- **Zasada 15 (propozycja, do potwierdzenia): `forceChangeType`.** Tło (autor): klienci zaszywają w kodzie identyfikatory typów (`typeId`; nie wiadomo, gdzie ich używają: zapytania, formularze) i po zapisie z flagą oczekują, że sprawa będzie znaleziona; dlatego trzeba minimalizować śmieciowe wersje. Praktyka stabilizacji: środowisko deweloperskie `forceChangeType=true`, produkcyjne `false`, a zmiana typu dopiero przez `initModel`. Uwaga autora (2026-11-30): `false` na produkcji **nie jest wymogiem produktu**, to nasze (albo właściciela systemu) ograniczenie, ale bywają systemy, które muszą nie przyjmować wszystkiego, co klient przyśle; w dokumentacji opisujemy to jako opcjonalną politykę, nie jako obowiązkowe ustawienie produkcyjne.
  - **`false` (model zamrożony):** (1) podane `typeId` jest honorowane dokładnie (sprawa zapisana w tej wersji, bez przepięcia na nowszą), bez `typeId` ostatnia wersja typu o tej nazwie; (2) warunek bez utraty danych: wszystkie pola sprawy z niepustą wartością są polami typu (po zbiorze, zasada 14), pola spoza typu, ale puste, są ignorowane; (3) niezgodność (niepusta wartość w polu spoza typu): zapis **odrzucony** z czytelnym błędem (nazwy pól, `typeId`, wskazówka `initModel` albo `true` na rozwoju) zamiast dzisiejszego cichego pomijania pola (**zatwierdzone przez autora 2026-11-30**); (4) jedyna droga zmiany typu to `initModel`.
  - **`true`:** ewolucja według zasad 1–10; dodatkowo, gdy podano `typeId` i sprawa mieści się w tej wersji, używamy właśnie jej (bez nowej wersji i bez przepinania); nową wersję tworzymy dopiero, gdy sprawa się w niej nie mieści (w hierarchii zasady 0 jest to punkt 2: `typeId` wskazuje wersję w obrębie nazwy).

- **Zasada 16 (propozycja, do potwierdzenia): `typeId` honorowany tylko przy zgodnej nazwie typu.** Przypadek autora: XML sprawy z DEV (z `type_id` = `x`) przeklejony na PROD, gdzie `x` może być innym typem. Dziś `step2TryIdentifyType` robi `find(context, typeId)` i przy znalezieniu przypisuje typ **bez sprawdzenia nazwy** (zweryfikowane w kodzie), a identyfikator z kontekstu (`LocalTypeId.<kodTypu>`) ma pierwszeństwo przed nagłówkiem. Nowa reguła: `typeId` jest honorowany, gdy typ istnieje **i** jego nazwa zgadza się z nazwą typu sprawy (nazwa klasy z nagłówka, a gdy brak, kod typu); brak typu o tym `typeId` traktujemy jak niepodany `typeId`; typ o innej nazwie: `typeId` ignorujemy (identyfikacja po nazwie i polach) z ostrzeżeniem w logu (typeId, nazwa w bazie, nazwa w żądaniu). Dotyczy też `LocalTypeId.*` i działa niezależnie od `forceChangeType`. Alternatywa do rozważenia: odrzucać zapis przy niezgodnej nazwie.

- **Zasada 0 (naczelna, autor 2026-11-30): nazwa typu ma najwyższy priorytet w identyfikacji modelu.** Hierarchia: (1) **nazwa typu** (nazwa klasy z nagłówka, a gdy brak, kod typu) wyznacza rodzinę wersji i nic nie może przenieść sprawy do typu o innej nazwie; (2) **`typeId`** (nagłówek albo `LocalTypeId.*` z kontekstu) jest tylko doprecyzowaniem wersji **wewnątrz** tej rodziny, a gdy typu o tym identyfikatorze nie ma albo należy do typu o innej nazwie, jest ignorowany (ostrzeżenie w logu przy niezgodnej nazwie): nazwa wygrywa, zapisu nie odrzucamy (to rozstrzyga zasadę 16); (3) **pola sprawy** (zasady 4–6 i 14) wybierają wersję w rodzinie, gdy `typeId` jej nie wskazał albo sprawa się w niej nie mieści; (4) **`forceChangeType`** (zasada 15) decyduje, czy w rodzinie można utworzyć nową wersję. Nazwa bez istniejącego typu tworzy nowy typ niezależnie od `typeId`; brak nazwy i kodu typu zostawia dzisiejszy mechanizm (nazwa generowana z nazwy obiektu i sumy), a wtedy `typeId`, jeśli istnieje, jest jedyną wskazówką.

## Stan prac (2026-11-30, gałąź `hgdb-263` w `mercury`, niezacommitowane)

**Zrobione (jednostkowo przetestowane, 26 testów `TypeFieldLayoutTest` i `TypeIdentificationTest`, `mercury-srv` się kompiluje):**

- `org.mercury.logic.attr.TypeFieldLayout` (czyste reguły): podciąg w kolejności pozycji, `match` (`SUBSEQUENCE`, `SET_OUT_OF_ORDER`, `NEW_FIELDS`), `assignPositions` (stałe pozycje, luki, nowe pole w najbliższej wolnej pozycji), układ początkowy do 75% pozycji.
- `org.mercury.logic.attr.TypeIdentification`: `typeIdMatchesName` (zasada 0 i 16) i `fieldsOutsideType` (zasada 15).
- `CaseBusinessSupport.step2TryIdentifyType`: `typeId` honorowany tylko przy zgodnej nazwie typu, inaczej ignorowany z ostrzeżeniem w logu (obejmuje `LocalTypeId.*`).
- Zamrożony model: `CaseBusiness.transform2Cases` przekazuje do `setParams` flagę, a `rejectFieldsOutsideFrozenType` odrzuca zapis z niepustym polem spoza typu przy jawnym `forceChangeType=false` (nie dla typów predefiniowanych, które były i są zamrożone bez błędu).

**Odkrycia z kodu (ważne dla dalszych etapów):**

- **Ścieżka `forceChangeType=false` (`setParams`) już dziś jest po nazwie:** iteruje po parametrach typu (`fieldName2typeParamMap`), pobiera wartości przez `entityObject.getBasePropertyValues(nazwa)` i zapisuje je na pozycji parametru **typu** (`tp.getId().getPosition()`), ignorując pozycje z żądania. To jest dokładnie reguła „pozycje nadaje serwer po nazwie” (zasada 5). Pola spoza typu były po cichu pomijane (stąd utrata danych), teraz są odrzucane.
- **`MrcObject` wiąże klucz właściwości z pozycją** (`encodePropertyName(nazwa, id)`, gdzie przy braku `id` jest nim pozycja; `usedPositions` pilnuje kolizji; `getPropertyNames()` sortuje po pozycji). Przepisanie pozycji w obiekcie byłoby inwazyjne (przebudowa `MrcObject`, także zagnieżdżonych), więc **nie robimy go**: wystarczy użyć ścieżki `setParams` (po nazwie) także w trybie `true`, gdy znaleziona wersja zawiera pola sprawy.

**Plan integracji (kolejne etapy):**

1. **Etap B (największy zysk, ok. 70% przejść z obserwacji 233):** w `step2TryIdentifyType` po nieudanym wyszukaniu po `SUM_CONTROL` szukamy najnowszej wersji typu o tej nazwie, której pola (z `igo_da_typeparameters`) zawierają pola sprawy (`TypeFieldLayout.match`, zasada 14: dopasowanie po zbiorze); w `transform2Cases` dla `true` przy takim dopasowaniu wołamy `setParams` zamiast `addParams` (bez przebudowy typu, bez nowej wersji).
2. **Etap C:** gdy żadna wersja nie zawiera pól sprawy, `addParams` buduje wersję jako nadzbiór (istniejące parametry zostają na swoich pozycjach, nowe z `TypeFieldLayout.assignPositions`) zamiast `setTypeParams(null)`; poszerzanie typu wartości w `prepareTypeParam` (dziś definicja jest dopasowywana po (nazwa, typ atrybutu, podtyp), więc STRING i TEXT to różne definicje).
3. **Etap D:** unikalność (nazwa, wersja) i blokada per typ; naprawa blokady `TypeCaseLogic.update` (punkty 1–5 z „Do zrobienia”).
4. Testy scenariuszowe na bazie (`mercury-db-test`, Terracotta 9510, ActiveMQ 51616): wymagają stosu deweloperskiego uruchamianego przez autora.

### Etap B – próba i wniosek (2026-11-30)

- Etap A zweryfikowany: `SrvTest` (27 scenariuszy na `mercury-db-test`) przechodzi, testy `TypeFieldLayoutTest` i `TypeIdentificationTest` przechodzą.
- Próba: dla nowej sprawy, której pola typ już w całości zawiera, zapis przez `setParams` zamiast `addParams`. **Wycofana.** Scenariusz `declaredTypeScenario` (zasady „lepkich” definicji pól: Boolean → String `abc` daje nową wersję, INTEGER → TEXT jest odrzucane) przestał przechodzić. `setParams` nie analizuje typów wartości, więc sama zgodność nazw pól nie wystarcza.
- Wniosek: pominięcie `addParams` nie jest drogą. Poprawka musi działać wewnątrz `addParams` (etap C): analiza definicji zostaje, a typ powstaje jako nadzbiór wersji zidentyfikowanej (pola typu nieobecne w żądaniu zostają na swoich pozycjach, nowe pola dostają pozycje z `TypeFieldLayout.assignPositions`). Nowa wersja powstaje tylko wtedy, gdy zmienia się definicja pola lub dochodzi pole.

### Etap C – pierwszy przyrost (2026-11-30)

- `TypePositionRemapper` (nowy): przed budową typu w `addParams` przepisuje pola żądania do `MrcObjectWithRequiredPosition` z pozycjami po nazwie (znane pola zostają, nowe przez `TypeFieldLayout.assignPositions`). Pola wielokrotne i brak wolnych pozycji: dotychczasowe zachowanie.
- Dzięki temu istniejąca gałąź `MrcObjectWithRequiredPosition` w `addParams` zachowuje pola typu nieobecne w żądaniu (nadzbiór): podzbiór pól i inna kolejność nie tworzą nowej wersji.
- `keepValuesOfFieldsAbsentInRequest` (`CaseBusiness`): przy niezmienionym typie pola pominięte w żądaniu dostają wartości z bazy, chyba że włączono flagę zadania 056 (scenariusz `reducedParamsScenario` przechodzi).
- Test: `DeclaredTypeScenario` rozszerzony o kroki `LayoutT` (podzbiór/kolejność = 1 wersja, stałe pozycje, nowe pole = 2 wersje). `SrvTest` 27/27, `TypeFieldLayoutTest`, `TypeIdentificationTest` przechodzą.
- Zostaje: poszerzanie typów wartości w definicjach (`prepareTypeParam`), unikalność (nazwa, wersja) i blokada per typ (etap D).

### Etap D – blokada typu i przegląd (2026-11-30)

**Zmiany w kodzie (`mercury`, niezacommitowane):**
- `TypeCaseLogic.update`: globalny `ReentrantLock` zastąpiony blokadą **wiersza kodu typu** (`TypeCode`, `SELECT … FOR UPDATE` przez `ITypeCodeDAO.find(…, forUpdate=true)`), trzymaną do końca transakcji, a więc działającą także między węzłami klastra; cykle widzi sama baza. Blokada jest brana tylko wtedy, gdy zapis może utworzyć nową wersję (`typeChangeIsPossible`: typ z bazy o tym samym id i kodzie, niezgodny wg `sameObjectVersion`, albo brak typu). Typ w tej samej wersji idzie szybką ścieżką bez blokady. Gdy wiersza kodu jeszcze nie ma (nowy kod), zostaje dotychczasowa blokada JVM z limitem czasu (`mercury.typeCase.update.lockTimeoutSeconds`).
- `TypeCaseLogicHelper.applySumControl`: wydzielone liczenie sumy kontrolnej (to samo co w `update`), używane przez szybką ścieżkę.
- `CaseDependencySaverCallable`: typy partii przetwarzane w stałej kolejności (po kodzie typu), więc dwie partie blokują wiersze kodów w tej samej kolejności.
- Testy: `SrvTest` 27/27 (na `mercury-db-test`), `TypeCaseLogicUpdateLockTest`, `TypeFieldLayoutTest`, `TypeIdentificationTest` zielone (31 testów).

**Przegląd `TypeParam` i `ParamDefinition` (na prośbę autora, bo w imporcie był podobny przypadek):**
- `ParamDefinitionLogic.update/updateList`: używa `lockMethod(key)` z `LogicSupport`. To **flaga bez oczekiwania** (zwraca `false`, gdy zajęta; wynik jest ignorowany), więc niczego nie serializuje i **nie może zakleszczyć**. Skutek uboczny: równoległe tworzenie tej samej nowej wersji definicji nie jest serializowane w JVM, więc kolizję klucza głównego (nazwa, wersja) rozstrzyga baza (druga transakcja czeka na pierwszą i dostaje błąd; to ścieżka do zakleszczenia widocznego dla bazy, a nie zawieszenia). Ryzyko do zmierzenia w teście obciążeniowym; ewentualne dalsze kroki: unikalność (nazwa, wersja) z powtórzeniem po błędzie.
- `TypeParamDAO` (`synchronized` w liniach 81, 91, 113, 182): tylko mapy w pamięci (`baseInfoMapByParamName*`), bez dostępu do bazy. Bezpieczne.
- `AttributeTypeParameterFactory.getAttributeType`: `synchronized` na kluczu nazwy wokół `parameterLoader.load` (odczyt `ParamDefinitionDAO` w transakcji wątku, bez osobnego połączenia). Na PostgreSQL odczyt nie czeka na blokady wierszy, więc cyklu z blokadami bazy nie ma. Zastrzeżenia: (1) na MSSQL/HSQL odczyt może czekać na niezatwierdzony zapis, więc wzorzec trzeba by tam ocenić osobno; (2) `removeLock` w `finally` pozwala dwóm wątkom przejść na różnych obiektach blokady dla tej samej nazwy (tylko utrata wyłączności, nie zakleszczenie).
- Ścieżka zapisu `TypeParam` (`TypeCaseLogicHelper.insertWithParams`, `TypeCodeLogic`, `TypeParamActionLogic`): zapisy w jednej transakcji z typem, chronione teraz blokadą wiersza kodu typu.

**Co zostaje:** pozostałe miejsca z punktu 4 „Do zrobienia” (`CaseLogic` 1278, `ModifyInfoHelperImpl` 260/281, `MSequenceSupport` 62, `CaseTransactionManager`, `CaseLogicHelperService` 418, `SecurityContextHelper` 85), scenariusz odtwarzający na prawdziwej bazie (punkt 5; nie ma gwarancji, że wyzwoli przypadek z klastra), oczekiwanie na blokadę wiersza kodu bez limitu czasu (rozważyć `lock_timeout` w PostgreSQL), unikalność (nazwa, wersja) typu, poszerzanie typów wartości (etap C).

### Przegląd punktu 4: pozostałe miejsca z monitorem (2026-11-30, tylko odczyt kodu)

Kryterium: czy monitor JVM otacza dostęp do bazy w transakcji dłuższej niż jego zakres (wzorzec z obserwacji 230: baza → monitor w jednym wątku, monitor → baza w drugim, cykl niewidoczny dla bazy).

| Miejsce | Co chroni | Wniosek |
|---|---|---|
| `CaseLogic.simpleUpdate` (1278) i `CaseLogicHelperService.update` (418) | monitor per id sprawy (`generateLockByClass(CaseLogicHelper.class, "update", id)`) wokół `updateCaseWithHistory` (odczyt sprawy bez `forUpdate`, potem zapis) | **Ryzyko niskie do średniego, ten sam wzorzec.** Cykl wymaga, by ta sama sprawa była zmieniana dwa razy w jednej transakcji (po pierwszej zmianie transakcja trzyma blokadę wiersza), podczas gdy druga transakcja trzyma monitor tej sprawy i czeka w bazie na jej wiersz. W imporcie id spraw są unikalne, ale sprawa współdzielona (np. odwołanie w układzie `refs`) może być zmieniana wielokrotnie. Zalecenie: ta sama poprawka co w `TypeCaseLogic` (`tryLock` z limitem czasu, wyjątek zamiast zawieszenia) albo blokada wiersza sprawy na początku metody. |
| `ModifyInfoHelperImpl.getOrCreateRole` / `getOrCreateUser` (260, 281) | monitor per nazwa roli / login wokół „znajdź lub utwórz” w bazie, w transakcji wołającego | **Ryzyko niskie.** Dotyczy tylko pierwszego utworzenia użytkownika lub roli (potem trafienie w pamięci podręcznej). Wątek B może trzymać monitor i czekać na niezatwierdzony wiersz wątku A (klucz unikalny), a A wróci po ten sam monitor, jeśli pamięć podręczna jeszcze nie ma wpisu. Zalecenie: tworzenie w osobnej, krótkiej transakcji (`REQUIRES_NEW`) albo powtórzenie po błędzie klucza unikalnego. |
| `MSequenceSupport.incremetSequenceId` (62, 75) | monitor per sekwencja i monitor obiektu sekwencji wokół pobrania przedziału z bazy | **Brak zakleszczenia z blokadami wierszy.** `SequenceIntervalGenerator` pobiera przedział przez `createIsolationDelegate().delegateWork(...)`, czyli na osobnym połączeniu, z natychmiastowym zatwierdzeniem; żadna blokada wiersza nie przechodzi do transakcji wołającego. **Ryzyko innego rodzaju:** wymaga drugiego połączenia z puli, więc przy puli nie większej niż liczba wątków zapisu wątki zajmują połączenia i czekają na monitor, a posiadacz monitora nie dostanie połączenia (tak zawiesiło się 8 wątków w teście przy DBCP `maxActive=8`). Zalecenie: sprawdzić `maxActive` na klastrze i w kompozycjach (musi być większe niż liczba wątków zapisu + zapas). |
| `CaseTransactionManager` (265, 338, 421, 436, 513) | monitory per transakcja i per sprawa wokół operacji na pamięci podręcznej Terracotta | **Brak dostępu do bazy pod monitorem.** Kolejność blokad stała: transakcja → sprawa (`closeLocalTransaction` → `endSubTransaction`); ścieżka rejestracji bierze monitor transakcji i sprawy osobno, bez zagnieżdżenia odwrotnego. Koszt: operacja Terracotty pod monitorem wydłuża sekcję krytyczną (13–15 ms na kliencie Windows), ale to nie zakleszczenie. |
| `SecurityContextHelper.getSecurityContext` (85) | monitor wokół budowy kontekstu bezpieczeństwa (natywne zapytanie tylko do odczytu) | **Bezpieczne na PostgreSQL** (odczyt nie czeka na blokady wierszy). Na MSSQL/HSQL odczyt może czekać na niezatwierdzony zapis, więc ocenić tam osobno. |

**Zależność z etapem D.** Transakcja zmieniająca typ blokuje najpierw wiersz kodu typu, potem wiersz typu (`find(forUpdate)` w `CaseLogicHelperService.update`, gdy `typeIsValid=false`, i w `TypeCaseLogicHelper.update`). Zwykłe zapisy spraw (`typeIsValid=true`) nie blokują wiersza typu (tylko klucz obcy). Kolejność kod → typ jest więc stała. Pozostaje cykl widoczny dla bazy między partiami zmieniającymi różne typy w odwrotnej kolejności: ogranicza go sortowanie typów partii po kodzie, a resztę wykryje PostgreSQL (jedna transakcja dostaje błąd, ładowarka powtarza zapis pojedynczo).

**Propozycje (do decyzji autora):** (1) `tryLock` z limitem w `CaseLogic`/`CaseLogicHelperService` (najtańsze, jak w `TypeCaseLogic`); (2) `REQUIRES_NEW` albo powtórzenie przy `getOrCreateUser/Role`; (3) kontrola `maxActive` puli połączeń względem liczby wątków zapisu.

### Blokada spraw i przedział sekwencji "na żądanie" (2026-11-30)

**`tryLock` zamiast monitora w aktualizacji sprawy** (propozycja 1 z przeglądu, zrobiona):
- `CaseUpdateLock` (nowa klasa, `org.mercury.logic.heplers`): blokady pasowe (4096, bez wycieku pamięci dla milionów spraw), `tryLock` z limitem `mercury.case.update.lockTimeoutSeconds` (domyślnie 30 s), wyjątek `MercuryException` zamiast zawieszenia, obsługa przerwania wątku. Użyta w `CaseLogic.simpleUpdate` i `CaseLogicHelperService.update` w miejsce `synchronized` na `LockGeneratorUtils.generateLockByClass`.
- Testy: `CaseUpdateLockTest` (4), `SrvTest` 27/27, `TypeCaseLogicUpdateLockTest` zielone.

**Dyrektywa żądania zwiększająca przedział sekwencji (bez restartu węzła):**
- Stan wyjściowy: przedział numerów pobieranych z bazy (`MSequenceObject.interval`, domyślnie 100) był `static final`, czytany raz z `mercury.sequence.interval`, więc zmiana wymagała restartu.
- `MSequenceSupport.requestInterval(long)` / `currentInterval()`: dzierżawa przedziału na węźle (ważna `mercury.sequence.interval.leaseSeconds`, domyślnie 120 s, odnawiana kolejnymi żądaniami; największa z aktywnych; górna granica 1 000 000; wartość nie większa od bazowej ignorowana). `incremetSequenceId` czyta `currentInterval()` przy każdym pobraniu z bazy. Wartość bazowa i właściwość `mercury.sequence.interval` bez zmian.
- `SequenceIntervalHint` (nowa klasa w `mercury-core-server`, wzór: `ContextQueryHint`): odczyt właściwości żądania `requestContext.sequenceInterval` z `context.requestProperties` (klient ustawia ją jak inne wskazówki; bez zmian w `mercury-lib`). Wywołana na początku `CaseBusiness.save` i `saveList`.
- Cena: luki w numeracji po restarcie serwera (zarezerwowane, niewykorzystane numery przepadają); sekwencja jest buforem węzła, więc dyrektywa działa na węźle, który obsługuje żądanie.
- Testy: `SequenceIntervalLeaseTest` (5) w `mercury-core-server`.
- **Do zrobienia:** `mercury-srv` kompiluje się dopiero po zainstalowaniu `mercury-core-server` (`mvn clean install -Dmaven.test.skip`, snapshot 3.0.4); po instalacji ponowić `SrvTest`. Rozważyć wpis dyrektywy w `SaveRequestContext` (`mercury-lib`, tylko za zgodą autora) i obsługę w `lu2hgdb-load` (parametr rozmiaru przedziału).

**Malejący przedział w końcówce importu (pomysł autora, 2026-11-30):** cena dyrektywy (luki w numeracji po restarcie) zależy od bufora niewykorzystanych numerów, więc import, który zna liczbę pozostałych spraw (ETA), wysyła wartość malejącą ku systemowej. Po stronie serwera: dzierżawa skrócona do 30 s (`mercury.sequence.interval.leaseSeconds`), żeby obniżenie wartości obowiązywało szybko, oraz wartość `0` w dyrektywie kończy dzierżawę od razu (`MSequenceSupport.releaseInterval()`), do wysłania w ostatnim żądaniu importu. Test: `SequenceIntervalLeaseTest` (6). Propozycja wzoru dla ładowarki (do wdrożenia w `lu2hgdb-load`, `mercury-cmd`, po zgodzie autora): `interval = clamp(pozostałe_sprawy_na_węzeł / 10, bazowy, maksimum)`, czyli bufor nie przekracza ok. 10% tego, co zostało, i maleje geometrycznie do wartości systemowej przy ok. 1000 pozostałych spraw na węzeł. Bufor niewykorzystany po normalnym zakończeniu importu nie przepada (zostaje w pamięci węzła i służy kolejnym zapisom), przepada tylko przy restarcie.
