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
8. **Typ wartości tylko się poszerza** (STRING do TEXT, DECIMAL do STRING; SELECT i SUBCASE rozstrzygane strukturą, pole pojedyncze a lista: zasada 17), nowa wersja tylko przy poszerzeniu; różnice samych metadanych (tytuły, opisy, parametry GUI) nie tworzą wersji.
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

- **Zasada 17 (zatwierdzona przez autora 2026-12-02): pole pojedyncze a lista, dla wszystkich rodzajów wartości** (podsprawy, wartości proste, daty). To samo pole bywa przesłane raz jako pojedyncza wartość, raz jako lista (konwerter importu: jedno dziecko albo kilka), a definicja przełączała się wtedy między polem pojedynczym a listą (`SUBCASE` i `SELECT/SUBCASE`), tworząc wersję typu przy każdej zmianie (`FSMServiceOrderExtendedDetails`: 454 wersje przy niezmiennym zbiorze pól). Zasady: (1) przychodzi pojedyncza wartość dla nowego pola: od teraz pole jest pojedyncze; (2) przychodzi lista dla pola pojedynczego: od teraz pole jest listą (poszerzenie, jedna nowa wersja typu); (3) przychodzi pojedyncza niepusta wartość dla pola, które jest już listą: pozostaje listą, wartość jest listą jednoelementową, bez nowej wersji. Zawężanie listy do pola pojedynczego jest zabronione. Pusta wartość pola listowego zostaje przy istniejącej logice przywracania typu. Wdrożenie: `SingleValueListNormalizer` (opakowanie w `CaseBusiness.addParams` przed przemapowaniem pozycji), test `DeclaredTypeScenario`. Macierz: `docs/macierz-identyfikacji-typu-atrybutu.md`, sekcja „Pole pojedyncze a lista”.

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

### Etap C – druga część: wspólne definicje pól (2026-11-30)

- Przyczyna klasy 4 z obserwacji 233 (234 przejścia z tymi samymi polami, inną wersją definicji): reguły "lepkich" definicji (zawężenie pomijane, poszerzenie tylko gdy wartość się nie mieści) działały tylko dla pól już obecnych w zidentyfikowanym typie (`oldDefinitions`). Dla pola spoza typu `prepareTypeParam` szukał definicji dokładnie po (nazwa, typ, podtyp) i tworzył nową wersję definicji, choć szersza definicja o tej nazwie już istniała; definicje są wspólne dla typów.
- Poprawka (`CaseBusiness.addParams`): pole spoza zidentyfikowanego typu dostaje jako punkt odniesienia najnowszą definicję o tej nazwie (`findLastVersionByDefinitionName`), więc obowiązują te same reguły co dla pól typu. Dotyczy też nowych typów (definicja wspólna z innymi typami).
- Test (`DeclaredTypeScenario`, kroki `SharedDef*`, `SharedNum*`): String/Text/Integer w trzech typach daje jedną definicję `STRING/String`; Integer i Decimal całkowity w dwóch typach: jedna definicja `INTEGER/Integer`; Decimal ułamkowy: druga definicja `DECIMAL/Decimal`. Bez poprawki test pada, z poprawką `SrvTest` przechodzi (27 scenariuszy).
- Koszt: jedno zapytanie o najnowszą definicję na pole spoza typu przy zapisie sprawy; po przejściu na typy będące nadzbiorem takich pól jest mało. Do zmierzenia w teście obciążeniowym.
- Zostaje z etapu C: nic z poszerzania wartości; dalej unikalność (nazwa, wersja) i prefaza (etap D i reguła 11).

### Etap D – unikalność typu: wycofana (2026-11-30)

Próba: indeks unikalny `IGO_DA_TYPES_CODE_VER_UQ (AE_TYPE_CODE, VERSION, VERSION_MINOR)` w `TypeCase` (`mercury-lib`) i skrypt aktualizacyjny `mercury-docker/postgresql/upgrade/263-types-unique-version-postgresql.sh`. **Wycofane przez autora jako nieuzasadnione:** rozkład danych w klastrze jest skutkiem błędu importu (zobacz niżej), więc z niego nie wynika, że taki klucz powinien istnieć. Reguła 9 ("unikalne (nazwa, wersja)") zostaje otwarta; uzasadnienie musiałoby wynikać z modelu (wersja i podwersja jako identyfikator typu w obrębie kodu), nie z danych. Kod i skrypt usunięte, niezacommitowane.

**Co pokazały dane klastra (opis błędu, nie wymaganie):**
- `ae_type_code` zawsze równe `name`; 1994 wiersze typów.
- 325 par (kod, wersja) z kilkoma wierszami; w 189 grupach (480 wierszy) także ta sama podwersja: 148 grup wersji głównej (minor 0, 377 wierszy), 41 grup podwersji (103 wiersze). Pozostałe 136 grup to różne podwersje tej samej wersji.
- W grupach duplikatów w większości inne zestawy nazw pól (156 z 189), czyli to różne typy z jednym kluczem, nie kopie. Czas utworzenia: 148 grup w obrębie 5 s (równoległe zapisy), 32 w obrębie 10 min, 9 dłużej.
- Podwersje: 336 wierszy w 35 kodach, tylko wartość 0.0001 (maksymalnie 0.0004), 231 wersji głównych z podwersjami. W 25 kodach kilka wierszy z `is_latest_version`.
- Z kodu: nowa podwersja powstaje tylko, gdy dopasowanie (`checkAllVersionsOfTypeCode`, najlepszy wynik) trafia na wersję, która nie jest najnowsza, i jest liczona jako podwersja dopasowanego wiersza + 0.0001 (`createNewMinorVersion`), a nie jako największa istniejąca podwersja tej wersji. Dwa różne warianty tej samej wersji dostają więc tę samą podwersję. Nowa wersja główna to wersja dopasowanego wiersza + 1 (`createNewLatestVersion`); przy odczycie nieaktualnego stanu (blokada, pamięć podręczna transakcji) dwa wątki tworzą tę samą wersję.

**Co zamiast indeksu (propozycje do decyzji, niezrealizowane):** (1) podwersja jako największa istniejąca dla (kod, wersja) + krok; (2) po przejęciu blokady wiersza kodu typu odświeżyć wiersze typów tego kodu z bazy (stan w pamięci długiej transakcji partii może być nieaktualny, w tym `is_latest_version`); (3) przy typie jako nadzbiorze (etap C) podwersje przestają być potrzebne poza starymi typami.

### Lokalny test współbieżny i jego wnioski (2026-11-30)

Test: `TypeCaseConcurrentSaveTest#concurrentSavesOfFieldSubsetsShareFewTypeVersions` (`mercury-ws-server`, stos deweloperski, `mercury-db-test`): 8 wątków x 12 zapisów spraw jednego nowego typu z losowymi podzbiorami i kolejnościami 12 pól, jak import konwertera. Asercje: wszystkie zapisy się udają, brak duplikatów (wersja, podwersja), wersji typu najwyżej tyle co pól, flaga najnowszej tylko przy największej wersji.

**Odkrycia (na stanie sprzed poprawek, następnie po kolejnych poprawkach):**
1. **Blokada wiersza kodu typu z etapu D niczego nie blokowała.** `TypeCodeDAO.find(context, id, boolean)` ma trzeci argument `loadAllDependecies` (zwykłe `em.find`), a nie `forUpdate`. Tak samo `TypeCaseDAO.find(…, boolean)`: wszystkie wywołania `find(…, /* forUpdate */ true)` w kodzie nie blokują. Naprawa: `ITypeCodeDAO.lockForUpdate` (`PESSIMISTIC_WRITE`). Testy sekwencyjne tego nie wykrywały.
2. **Wyścig przy tworzeniu definicji pól:** 12–15 z 96 zapisów kończyło się naruszeniem `igo_da_parameter_definitions_pkey`; `lockMethod` w `ParamDefinitionLogic` nie serializuje (flaga bez oczekiwania). Naprawa: `IParamDefinitionDAO.lockByName` (PostgreSQL: `pg_advisory_xact_lock(hashtext(...))`, do końca transakcji, kolejność po nazwie przy listach; inne bazy bez zmian). Po niej 96/96 zapisów udanych.
3. **Szybka ścieżka** w `TypeCaseLogic.update` sprawdza teraz świeży stan wersji z bazy (`ITypeCaseDAO.findVersionState`), a nie tylko pamięć podręczną typów; po blokadzie `ITypeCaseDAO.refreshTypesOfCode` odświeża encje i wpisy pamięci.
4. **Numeracja podwersji:** największa istniejąca + krok (`maxMinorVersion`), test jednostkowy `TypeCaseLogicHelperMinorVersionTest`.

**Co zostaje (test nadal czerwony: np. 25 wersji typu, 11 duplikatów (wersja, podwersja), 17 wierszy z flagą najnowszej przy 96 udanych zapisach):** log ścieżek `update` pokazał, że **typ jest ustalany przed blokadą**. (a) Wątki, które nie widzą jeszcze niezatwierdzonego typu, budują każdy własny nowy typ z wcześniej przydzielonym id; `checkMinorVersion` dla encji z id, której nie ma w bazie, zwraca "brak" i wstawia wersję 1 (w teście 7 wersji 1 tego samego kodu). (b) Wątki, które zidentyfikowały wersję N, a po blokadzie wersja N nie jest już najnowsza, tworzą kolejne podwersje N, każda z własnym podzbiorem pól i własnymi pozycjami, a nie nadzbiór. Blokada na końcu przetwarzania serializuje tylko zapis, ale pozycje pól i wartości sprawy zostały już policzone na nieaktualnej wersji typu.

**Propozycja (do decyzji, niezrealizowana): optymistyczne ponowienie.** Gdy po `addParams` wiadomo, że typ się zmienia (nowe pole lub nowy typ), przed zapisem przejąć blokadę wiersza kodu, odświeżyć wersje typu z bazy i, jeśli najnowsza wersja różni się od tej, na której oparto budowę, powtórzyć identyfikację i `addParams` dla tej sprawy (raz). Zmiany typu są rzadkie po stabilizacji, więc koszt jest mały; blokada trzyma do końca transakcji partii (u ładowarki sto spraw, sekundy). Zmiana dotyka `CaseBusiness.transform2Cases` (ścieżka wspólna dla wszystkich zapisów), więc wymaga ostrożnego testowania i oceny ryzyka.

### Optymistyczne ponowienie i wyniki lokalnego testu (2026-11-30)

**Wdrożone (`mercury`, `hgdb-263`, niezacommitowane):**
- Zapis zależności (`CaseDependencySaverCallable`, osobny wątek i krótka transakcja) ustawia w kontekście `TypeCaseLogic.PROP_CHECK_BASIS`. `TypeCaseLogic.update` po przejęciu blokady kodu i odświeżeniu wersji z bazy sprawdza (`basisIsStale`), czy typ zbudowano na aktualnej wersji: nowy typ jest nieaktualny, gdy typ o tym kodzie już istnieje; typ zbudowany na najnowszej wersji, gdy ta przestała być najnowsza. Wtedy zgłasza `TypeBasisStaleException`.
- `CaseBusiness.save` i `saveList` (`transformAndSaveWithTypeRetry`): po tym wyjątku odświeżają wersje typu w głównej transakcji (`ITypeCaseDAO.refreshTypesOfCode`) i powtarzają identyfikację typu i zapis partii, najwyżej 8 razy.
- Blokada kodu typu na PostgreSQL: `pg_advisory_xact_lock(hashtext('typeCode:' + kod))` (działa też bez wiersza kodu, nie koliduje z kluczem obcym wstawianych wersji); na innych bazach blokada wiersza (`PESSIMISTIC_WRITE`). Blokady definicji: `pg_advisory_xact_lock` po nazwie definicji. Kolejność blokad w wątku zapisu zależności: definicje (po nazwie), potem typy (po kodzie); transakcja główna blokad nie trzyma.
- `TypeCaseLogicHelper.demoteOlderLatestVersions`: nowa wersja główna gasi flagę najnowszej we wszystkich starszych wierszach tego kodu (dotąd tylko w dopasowanym), co tłumaczy 25 kodów z kilkoma "najnowszymi" w bazie klastra.

**Wynik testu współbieżnego** (`TypeCaseConcurrentSaveTest#concurrentSavesOfFieldSubsetsShareFewTypeVersions`, 8 wątków x 12 zapisów, 12 pól, `-Dtypecase.subsets.warmup=true`: jeden zapis sekwencyjny zakłada magazyn i grupę jak ładowarka z `--create-stores/--create-groups`):
- stan wyjściowy (blokada nie blokowała, brak ponowienia): 12 wersji, 6 duplikatów (wersja, podwersja), 9 "najnowszych", 12 zapisów nieudanych (klucz definicji);
- po zmianach, 3 przebiegi: **96/96 zapisów, 0 duplikatów, jedna wersja najnowsza, 7 / 12 / 12 wersji typu** (13–23 ponowień na 96 zapisów);
- bez rozgrzewki (zupełnie nowy kod bez magazynu): początkowo ok. 7 z 96 zapisów padało na kluczu obcym `igo_da_store2type`. **Przyczyna to błąd ponowienia, nie mechanizm magazynów:** `step6TryIdentifyStore` (krok 4) zapisuje przygotowany nowy magazyn w kontekście (`CONTEXT_STORE_PROP`), a krok 3.1 przy następnej identyfikacji bierze go stamtąd, nie oznaczając jako nowy; po wycofanej próbie (`TypeBasisStaleException`) magazyn nie został wstawiony, a para magazyn-typ (dodawana od razu przy `forceAddStore2Type=true`) wskazywała go. Poprawka: `transformAndSaveWithTypeRetry` zapamiętuje `storeInContext` sprzed pierwszej próby i przywraca go przy każdym ponowieniu. Po poprawce, 2 przebiegi bez rozgrzewki: **96/96 zapisów, 0 duplikatów, 1 najnowsza, 5 i 8 wersji typu** (17 i 26 ponowień). Regresja po poprawce: 39 testów w `mercury-srv` (w tym `SrvTest`) przechodzi.

**Regresja:** `SrvTest` (27 scenariuszy), `TypeCaseLogicHelperMinorVersionTest`, `TypeCaseLogicUpdateLockTest`, `CaseUpdateLockTest`, `TypeFieldLayoutTest`, `TypeIdentificationTest` (39 testów) oraz `WsServerTest.testMERC_0168_Scenarios` przechodzą. Uwaga techniczna: lista `-Dtest` mieszająca klasy z `Klasa#metoda` psuje wszystkie wpisy w tym Surefire (`StringIndexOutOfBoundsException`), więc uruchamiać osobno.

**Ograniczenia i ryzyka:**
- Blokady doradcze działają tylko na PostgreSQL; na Oracle, MySQL, MSSQL, HSQL zostaje wcześniejsze zachowanie (bez serializacji definicji, blokada wiersza kodu).
- Wersji typu jest co najwyżej tyle co pól (12 z 12 w dwóch przebiegach): każde nowe pole przy dużej współbieżności może utworzyć własną wersję; to nadzbiór, ale nie "jedna wersja".
- Ponowienie powtarza identyfikację i zapis całej partii; przy dużej kontencji (do 23 ponowień na 96 zapisów w teście skrajnym) kosztuje czas. Przy imporcie po ustabilizowaniu typów powinno być rzadkie, ale tego nie zmierzono.
- Test na jednej JVM; zachowanie na klastrze trzech węzłów (Ehcache, osobne JVM) niesprawdzone.
- Zmiany dotykają `mercury-dao-api`, `mercury-dao`, `mercury-srv` (nowe metody DAO), więc wymagają instalacji tych modułów przed budową obrazu.

### Faza pre importu: skan modeli i `initModel` (2026-11-30)

**Dowód koncepcji na serwerze** (`TypeCaseConcurrentSaveTest`, `-Dtypecase.subsets.initModel=true`: `initModel` z 12 polami na pozycjach 4, 8, ..., 48, potem 8 wątków x 12 zapisów losowych podzbiorów pól): **jedna wersja typu, zero ponowień**, 95 z 96 zapisów (jeden padł na wyścigu o źródło `igo_di_sources_pkey` przy zakładaniu grupy, który w imporcie wyklucza `--create-groups`). Dla porównania bez `initModel`: 5-12 wersji typu i 13-26 ponowień.

**Konwerter `lu2hgdb` (`mercury-cmd`, `hgdb-263`):**
- `IndexSource.forEachDocument` (Lucene 7 i 9): przejście po wszystkich dokumentach, także podsprawach (`forEachRoot` widzi tylko korzenie).
- `ModelScanner`: unia atrybutów każdego typu (postać `_S`, `_N`, `_T` i konfiguracja jak w `CaseTreeBuilder`, bez anonimizacji, która nie zmienia typu), najszerszy typ wartości (Integer < Decimal < String < Text; data i JSON tylko same ze sobą, w mieszaninie String albo Text), **typ pola wspólny dla wszystkich typów sprawy** (definicje pól na serwerze są wspólne po nazwie), pozycje alfabetycznie od 1 z krokiem `max(1, min(4, 96 / liczba_pól))`, limit 128 pól. Powiązania z podsprawami i pola JSON nie wchodzą do modelu (serwer doda je później na pozycjach za modelem).
- `--model-out <dir>`: `<Typ>.model.xml` (`CaseXmlRenderer.renderModel`: `withRequiredPosition="true"`, atrybut `position`) i `models.txt`. `ModelScannerTest` (10 testów), konwerter: 66 testów.
- `lu2hgdb-load --init-models <dir>`: `initModel` dla każdego pliku, bezpieczne do powtórzenia. `pipeline.sh`: w prefazie po założeniu magazynów skan i `--init-models` (`INIT_MODELS`, domyślnie `1`; `MODELS_DIR`).

**REST `initModelXML`** (`mercury-ws-app`, `CaseBusinessExtRest`, `/rest/service/CaseBusinessExtRest/initModelXML`): wariant `initModel` przyjmujący sprawę jako XML w polu `caseXML` (obok `context` i `forceAddStore2Type`), bo logiczny JSON musi zgadywać typy wartości, a XML niesie typy, pozycje i `withRequiredPosition` jawnie; ten sam format co SOAP `initModelXML` i `--model-out`. Parser bez DOCTYPE (XXE), klasa `InitModelXmlSupport` + test (7), klucze OpenAPI en i pl (`openapi-docs_*.properties`; es, fr, ko, de do uzupełnienia projektem tłumaczeń), `ExtRestOpenApiTest` i `OpenApiResourcesTest` przechodzą (30 testów).

**Nie sprawdzono:** `--init-models` na działającym serwerze z nowym kodem (dev Tomcat ma starszy build; test serwera przeszedł w JVM), `initModelXML` przez HTTP, przejścia `pipeline.sh` w klastrze.

### Koszt czasu: skan modeli i `forceChangeType` (pomiary 2026-11-30)

**Skan modeli** (`--model-out`, indeks 22 028 880 dokumentów): jednowątkowo ok. 7 tys. dokumentów/s (próbka 2 mln: 287 s), czyli ok. 50 min dla całego indeksu. Wielowątkowo (`--model-threads`, domyślnie 8; zakresy po 50 tys. dokumentów w segmentach, `IndexSource.forEachDocument(threads, consumer)`): **2 mln dokumentów w 68 s (4,2 raza szybciej)**, czyli ok. 12 min dla całego indeksu. Podział "model przed każdą warstwą" (L0..R) odpada: warstwa wynika z głębokości w drzewie spraw, którą konwerter zna dopiero przy składaniu drzewa, więc skan per warstwa powtarzałby przebieg po indeksie. Sam skan nie skraca importu (dodaje czas przed pierwszym ładowaniem); zysk jest jakościowy.

**Koszt jednej sprawy** (`TypeCaseConcurrentSaveTest#perCaseCostWithAndWithoutForceChangeType`: typ z `initModel` (12 pól), losowe podzbiory 3-8 pól, `saveList` po 50, jeden wątek, lokalna baza, 1500 spraw na tryb, dwa przebiegi):

| | `forceChangeType=true` | `false` |
|---|---|---|
| przebieg 1 | 6,35 ms/sprawę (157/s) | 5,57 ms (179/s) |
| przebieg 2 | 6,41 ms (156/s) | 5,75 ms (174/s) |
| identyfikacja typu (krok 2) | 0,89 ms | 0,85 ms |
| obsługa typu (`addParams`, porównanie typu, albo `setParams`) | 0,56 ms | 0,06 ms |

Wnioski: (1) `false` oszczędza 0,66-0,78 ms na sprawę (ok. 10-12% ścieżki lokalnej), prawie całość to obsługa typu (`addParams` i głębokie porównanie `sameObjectVersion` dla każdej sprawy, nawet bez zmiany typu). (2) **Identyfikacja typu kosztuje tyle samo w obu trybach (ok. 0,87 ms, 14% czasu) i `initModel` jej nie skraca**: sprawa z podzbiorem pól ma inną sumę kontrolną niż pełny model, więc `step2TryIdentifyType` schodzi do wyszukania po nazwie. Oszczędność na identyfikacji wymaga osobnej optymalizacji (np. pamięć podręczna najnowszej wersji typu po nazwie, gdy sprawa mieści się w typie). (3) Reszta (ok. 4,8 ms: zapis sprawy, historia, bufor indeksu) nie zależy od typów. (4) Na klastrze średni czas wątku na sprawę to ok. 15 ms (608 spraw/s, 9 wątków), więc oszczędność rzędu 0,8 ms to ok. 5% czasu pracy importu; przy zdalnej bazie zapytania identyfikacji mogą kosztować więcej niż lokalnie, ale tego nie zmierzono.
- **Warunek dla `forceChangeType=false` w imporcie:** model musi zawierać też powiązania z podsprawami i pola JSON, bo przy `false` sprawa z niepustym polem spoza typu jest odrzucana; dziś model (`--model-out`) ich nie zawiera.

**Decyzja autora (2026-11-30):** `forceChangeType=false` nie wchodzi do importu (zysk ok. 10-12% ścieżki lokalnej, rzędu kilku procent na klastrze, nie uzasadnia pracy nad relacjami i polami JSON w modelu; zob. wyżej). Wniosek o możliwym zysku wydajnościowym zamrożonego modelu, za cenę elastyczności, dopisany do artykułu o zmieniającym się modelu danych (`docs/001_intro.mdx`, pl i en) wraz z liczbami i zastrzeżeniami (pomiar lokalny, jeden wątek, mniejszy udział na produkcji).

### Identyfikacja typu z pamięci podręcznej `ICaseTypesManager` i korekta wniosku o `forceChangeType` (2026-11-30)

**Diagnoza.** `ICaseTypesManager` (lista najnowszych wersji typów spraw z w pełni zainicjalizowanymi parametrami, odświeżana przez sekretarza) był używany w identyfikacji (`findLatestTypeInCache`, zadanie 219a) tylko dla **dokładnie tej samej sumy kontrolnej**. Sprawa z podzbiorem pól typu ma inną sumę, więc pamięć zwracała `null`, a `step2TryIdentifyType` wykonywał zapytanie `findByNameAndSumControl`, potem `findAllVersionByTypeName` (wszystkie wersje typu z bazy) i głęboką kopię (ok. 0,87 ms na sprawę).

**Zmiana (`mercury-core-server`, `mercury-dao`, `mercury-srv`):** `ICaseTypesManager.getLatestVersionByName(context, nazwa)` zwraca `CachedLatestType` (najnowsza wersja i zbiór nazw jej pól). Indeks po nazwie (`LatestTypeIndex`: wśród wierszy z flagą najnowszej wygrywa większa wersja, potem podwersja) jest budowany raz na przebudowę listy (nowa lista unieważnia indeks, tak samo `insert`, `remove`, `cleanList`). `step2TryIdentifyType` pyta najpierw menedżera i bierze najnowszą wersję o tej nazwie, gdy jej pola obejmują pola sprawy (ta sama suma albo podzbiór, `CachedLatestType.covers`); dopiero potem schodzi do dotychczasowych prób z bazą. Semantyka zmienia się tylko w rzadkim przypadku, gdy sprawa jest podzbiorem najnowszej wersji, a istnieje starsza wersja o dokładnie tym zestawie pól (dotąd wygrywała starsza, teraz najnowsza, zgodnie z regułą nadzbioru). Testy: `LatestTypeIndexTest` (5), `SrvTest` 27/27 i 39 testów jednostkowych przechodzą.

**Pomiar A/B** (ta sama cicha maszyna, `perCaseCostWithAndWithoutForceChangeType`, 1500 spraw na tryb):

| | bez zmiany | z pamięcią podręczną | zmiana |
|---|---|---|---|
| `forceChangeType=true` | 6,00 ms (167/s) | 4,99 ms (200/s) | −1,01 ms (−17%) |
| `forceChangeType=false` | 5,16 ms (194/s) | 4,94 ms (202/s) | −0,22 ms (−4%) |
| różnica `true` − `false` | 0,84 ms | 0,05 ms | |

**Korekta wcześniejszego wniosku.** Wcześniej (pomiar 6,35-6,41 vs 5,57-5,75 ms) `forceChangeType=false` dawał 10-12% przewagi. Po tej zmianie różnica między trybami zniknęła (0,05 ms, w granicach szumu), więc przewaga trybu zamrożonego dotyczyła starej identyfikacji i nie jest już prawdziwa. Hipoteza (niezweryfikowana): typ z pamięci ma zainicjalizowane parametry, więc `extractMapsOfTypeMetadata` nie czyta typu ponownie z bazy/pamięci dla każdej sprawy, co wcześniej kosztowało w trybie `true`. Artykuł w Docusaurusie poprawiony (wybór trybu to polityka, nie wydajność).

**Skan modeli** (pełny indeks, 22 028 880 dokumentów, 85 typów, 630 pól łącznie, najwięcej 25 pól w typie, dwa typy z jednym pominiętym polem JSON): jednowątkowo 48 min, wielowątkowo (8 wątków) **697 s (11,6 min), wynik identyczny** (`diff -rq` pusty, 86 plików). W bazie po imporcie było 92 typy, w indeksie 85 klas (różnica 7 niewyjaśniona; prawdopodobnie typy tworzone poza danymi indeksu).

**Ryzyko do sprawdzenia na klastrze:** lista menedżera jest statyczna per JVM i odświeżana flagą oraz co 2 h; zmiany typu z innego węzła muszą ją unieważniać (nie sprawdzono w układzie wielowęzłowym). Przy nieaktualnej liście sprawa może trafić do starszej wersji typu, a przy potrzebie zmiany typu zadziała sprawdzenie nieaktualnej podstawy i ponowienie.

### Reguły 15 i 10, przegląd blokad, regresja (2026-11-30)

**Reguła 15 (`typeId` przy `forceChangeType=true`)** – `TypeIdentification.typeIdVersionFits`, użyte w `step2TryIdentifyType`: wersja wskazana przez `typeId` jest podstawą zapisu tylko wtedy, gdy zawiera wszystkie pola sprawy (albo model jest zamrożony, `false`); inaczej `typeId` jest ignorowany, a wersję wybierają pola (najnowsza o tej nazwie). Test scenariuszowy (`DeclaredTypeScenario`, `LocalTypeId.<kod>`): sprawa mieszcząca się w wersji ze `typeId` zostaje w niej; sprawa spoza v1, ale mieszcząca się w v2, trafia do v2 bez nowej wersji (to robiło już istniejące dopasowanie wersji po zbiorze pól); sprawa niemieszcząca się w żadnej tworzy wersję jako nadzbiór **najnowszej**. Przed poprawką ta ostatnia wersja powstawała ze starszej podstawy i gubiła pole nowszej wersji (`{a, b, d}` zamiast `{a, b, c, d}`). Testy jednostkowe w `TypeIdentificationTest`.

**Reguła 10 (zabezpieczenia przed rozrostem typu)** – `TypeFieldLayout.exceedsAutoLimit/isAboveWarningLevel/occupiedPercent`, wywołane na końcu `addParams` (tylko gdy zapis powiększa typ i nie jest `initModel`): limit pól dopisywanych automatycznie `mercury.type.autoFields.limit` (domyślnie 120 z 128 pozycji); po przekroczeniu zapis jest odrzucany z komunikatem (typ, liczba pól, limit, wskazówka `initModel`); powyżej 80% zajętych pozycji (dokładnie: `pola * 100 > 80 * 128`, od 103 pól) ostrzeżenie w logu. Zapis niepowiększający typu jest dozwolony nawet ponad limitem (typ zdefiniowany przez `initModel`). Test scenariuszowy (limit 4: cztery pola przechodzą, piąte odrzucone bez nowej wersji, zapis niepowiększający typu przechodzi) i testy jednostkowe. **Nie zrobiono:** metryki "zajęte pozycje / 128" i liczby martwych pól w narzędziu administracyjnym (brak istniejącego punktu wejścia na statystyki typów; "martwe" pola wymagają danych o wartościach w sprawach). Do osobnej decyzji.

**Przegląd blokad, korekta.** Tworzenie użytkownika i roli (`getOrCreateUser/Role`) **już działa w autonomicznej transakcji** w osobnym wątku (`UserInfoSecretary`, `RoleInfoSecretary`: wątek czeka na wynik, a transakcja kończy się przed powrotem), więc ryzyko opisane w przeglądzie z 2026-11-30 (niezatwierdzony wiersz w transakcji wywołującego plus monitor) nie występuje; propozycja `REQUIRES_NEW` bez zmian w kodzie. Pozostaje wyścig między węzłami przy pierwszym utworzeniu tego samego użytkownika (jeden wątek dostaje błąd klucza unikalnego, jednorazowo). **Pula połączeń** (tylko odczyt na klastrze): `max_connections` 400, pule na węzeł 85 (główna) + 25 (wspólna) + 15 (LDAP) = 125, razem 375 (zapas 25); jednocześnie w imporcie 9 wątków na 3 węzły i 3-4 połączenia na zapis, więc zapasu w puli głównej jest dużo; w teście lokalnym wyczerpanie puli (`maxActive=8`) zawiesiło wątki, na klastrze to nie grozi. Przy zwiększeniu liczby wątków ładowarek powyżej ok. 20 na węzeł sprawdzić ponownie.

**Regresja po wszystkich zmianach:** `SrvTest` (27 scenariuszy), 46 testów jednostkowych `mercury-srv`, `WsServerTest.testMERC_0168_Scenarios`; test współbieżny 8 wątków x 12 zapisów: z rozgrzewką 96/96 zapisów, 8 wersji, 0 duplikatów; bez rozgrzewki 96/96, 9 wersji, 0 duplikatów; z `initModel` 96/96, **1 wersja**.

### Plan testu na klastrze trzech węzłów (do wykonania po wydaniu)

Klaster `mercury-cluster` działa na 3.0.4.58 (przed zmianami zadania 263). **Wymaga:** (1) wydania `mercury` z tymi zmianami (podbicie numeru, `install` modułów, lokalne wydanie pakietu instalacyjnego: kroki autora, jak przy 3.0.4.59), (2) zgody autora na `kubectl set image` na `mercury-node1..3` (bez `helm upgrade`) i na założenie w `mercury-db` nowych typów testowych `ClusterRace*` (kilka tysięcy spraw; po teście zapytanie SQL do usunięcia), (3) pakiet i obraz robi Claude (`upload-packages.sh`, `build-and-push-images.sh`).
Przebieg: (a) trzy ładowarki naraz, po jednej na węzeł (`load-node1..3.properties`), po 3 wątki, syntetyczne części ZIP nowego typu z losowymi podzbiorami i kolejnościami 12 pól: bez `initModel` (wyścig o nowy typ między węzłami: duplikaty wersji, nieudane zapisy, ponowienia w logach węzłów); (b) to samo po założeniu typu przez REST `initModelXML` z pliku `--model-out` (przy okazji test usługi REST przez HTTP); (c) widoczność typu między węzłami: typ założony na węźle 1, od razu zapis podzbioru pól na węźle 2 i 3 (pamięć `ICaseTypesManager` jest statyczna per JVM; oczekiwane: identyfikacja bez nowej wersji). Kryteria: 0 duplikatów (kod, wersja, podwersja), jedna wersja najnowsza, liczba wersji nie większa niż liczba pól, 0 zapisów utraconych (nieudane partie wracają przez zapis pojedynczy), a w logach węzłów brak zakleszczeń i `TypeBasisStaleException` ponad limitem ponowień.

### Test na klastrze trzech węzłów (2026-11-30, wdrożenie 3.0.4.60)

**Wdrożenie.** `mercury-hgdb-3.0.4.60` (pakiet z Nexusa `mercury-install-package-3.0.4.60.POSTGRESQL.20261130.zip`) wypchnięty do `nexus.scisoftware.local:5000`; na klastrze **tylko `kubectl set image`** na `mercury-node1`, potem `node2` i `node3` (strategia `Recreate`, po jednym węźle, kontrola `rollout status`, `HGDB_VERSION` w podach); baza, Ehcache, ActiveMQ, balanser i ustawienia nie były ruszane. Wpis `ERROR /ehcache.properties (No such file or directory)` w logu aplikacji występuje też na 3.0.4.58 (nie jest regresją). Nowy JAR ładowarki (`--init-models`, `--sequence-interval`) w runnerze (`/work/tools/lu2hgdb/load/lu2hgdb-load.jar`, stary: `.bak-3.0.4.58`); skrypty testu w `/work/test263/` (`gen263.py`, `run263.sh`), weryfikacja `verify263.sh`.

**Dane testowe** (nowe typy, magazyny i grupy; dane importu nietknięte): `ClusterSmokeA`, `ClusterRaceA..E` (razem ok. 6,5 tys. spraw). Wyniki (trzy ładowarki naraz, po jednej na węzeł, 3 wątki, partie po 20):

| Typ / wariant | Spraw | Wersji typu (pól) | Duplikaty (wersja, podwersja) | Najnowsze | Nieudane partie |
|---|---|---|---|---|---|
| `ClusterSmokeA`, bez `initModel`, 3x30 | 90/90 | 5 (4, 6, 7, 10, 12) | 0 | 1 | 0 (1 zakleszczenie, zob. niżej) |
| `ClusterRaceA`, bez `initModel`, 3x300 | 900/900 | 4 (6, 9, 10, 12) | 0 | 1 | 0 |
| `ClusterRaceB`, z `--init-models`, 3x300 | 900/900 | **1** (12, pozycje 1, 5, ..., 45) | 0 | 1 | 0 |
| `ClusterRaceD`, widoczność (węzeł 1 zakłada 4 pola, węzły 2 i 3 podzbiory 1-3) | 81/81 | **1** | 0 | 1 | 0 |
| `ClusterRaceE`, bez `initModel`, 3x1500 | 4500/4500 | 4 (7, 9, 11, 12) | 0 | 1 | 0 |

Wniosek: między węzłami nie powstają duplikaty wersji, jest zawsze jedna wersja najnowsza, wersje rosną jako nadzbiór, typ założony na jednym węźle jest od razu widoczny na pozostałych (bez nowej wersji), a `initModel` daje jedną wersję z pozycjami z lukami. Liczba wersji bez `initModel` to 4-5 przy 12 polach (import z `initModel` w fazie pre: 1).

**Ustalenia (wady znalezione testem):**
1. **Zakleszczenie dwóch blokad doradczych** (`ERROR: deadlock detected`, jednorazowo w teście przeglądowym; PostgreSQL przerwał jedną transakcję, ładowarka zapisała partię ponownie, 0 utraconych): `CaseDependencySaverCallable` aktualizował definicje po jednej w kolejności mapy, a blokada po nazwie definicji trwa do końca transakcji, więc dwie transakcje z tymi samymi dwiema definicjami w odwrotnej kolejności blokowały się wzajemnie. **Naprawione:** definicje w pętli są sortowane po nazwie (jak typy po kodzie, a w `updateList` już wcześniej).
2. **`duplicate key … igo_da_typecode_pkey`** (jednorazowo, wyścig przy zakładaniu tego samego nowego kodu typu na dwóch węzłach): kod typu był aktualizowany w kroku 3 zapisu zależności, po typach, i nie był objęty blokadą kodu, gdy typ się nie zmieniał. **Naprawione:** przed typami blokady kodów typów (suma kodów typów do zmiany i kodów do aktualizacji) w kolejności alfabetycznej, po definicjach; `TypeCaseLogic.update` bierze ją ponownie w tej samej transakcji. Jeden globalny porządek blokad w transakcji zapisu zależności: definicje (po nazwie), kody (alfabetycznie).
3. **Identyfikacja po samej sumie kontrolnej łamie zasadę 0 (nazwa typu ma najwyższy priorytet)**, istniejące zachowanie, niezmienione: model `ClusterRaceB` (12 pól) został dopasowany do typu `ClusterRaceA` o tej samej sumie kontrolnej, a nowy typ `ClusterRaceB` powstał jako kopia z przepisanym numerem wersji (4) i czasem utworzenia typu `ClusterRaceA`. Funkcjonalnie wynik jest poprawny (900 spraw w nowym typie), ale rodowód wersji jest mylący. Do decyzji: ograniczyć próby identyfikacji po samej sumie i po samym kodzie do przypadków bez nazwy klasy (zasada 0).
4. **Błędy widoków** (istniejące, poza zadaniem): `cannot change data type of view column "f05" from character varying(4000) to character varying` przy `CREATE OR REPLACE VIEW T_<Typ>` (widok tworzony przy nowej wersji typu, gdy kolumna zmienia typ). Nie sprawdzano wpływu na zapytania po widokach.

**Do wykonania po wydaniu poprawek (1, 2):** wdrożenie `kubectl set image` (jak wyżej) i powtórzenie `run263.sh race` (liczba zakleszczeń i `typecode_pkey` w logu PostgreSQL powinna być 0), z mierzeniem w logu bazy: `kubectl logs deploy/postgres-db --since=30m | grep -c "deadlock detected"`.
**Sprzątanie danych testowych** (po akceptacji autora): usunięcie spraw, wersji typów, kodów typów, magazynów, powiązań magazyn-typ i grup typów `ClusterSmokeA`, `ClusterRaceA..E` (nie wykonano).

## Test klastrowy na 3.0.4.61 (2026-11-30)

Wdrożenie: `kubectl set image` na `mercury-node1..3`. Poprawki względem 3.0.4.60: definicje sortowane po nazwie, blokady kodów typów w jednej kolejności w transakcji zapisu.

| Typ | Wariant | Spraw | Wersji typu | Duplikaty (wersja, podwersja) | Wiersze „najnowsze” |
|---|---|---|---|---|---|
| ClusterRaceF | race 3×1500 | 4500 | 4 | 0 | 1 |
| ClusterRaceG | race 3×1500 | 4500 | 7 | 0 | 1 |
| ClusterRaceH | initModel 3×300 | 2700 | 1 | 0 | 1 |
| ClusterRaceI | visible | 81 | 1 | 0 | 1 |

- Wszystkie ładowarki: `failed batches 0`, rejected 0.
- Log PostgreSQL od startu testu: `deadlock detected` 0, `typecode_pkey` 0, `parameter_definitions_pkey` 0, błędy widoków 0.
- Logi aplikacji: `deadlock` 0, `lockTimeout` 0; ponowień po `TypeBasisStaleException` 11/9/6 (node1/2/3), wszystkie zakończone sukcesem.
- Dane testowe `ClusterSmokeA`, `ClusterRaceA..I` zostają w `mercury-db` do zgody autora na sprzątanie.

## Ponowny import na klastrze (start 2026-11-30 20:59 UTC)

- Czyszczenie: `mercury-node1..3` zatrzymane (`kubectl scale`), baza `mercury-db` usunięta i założona od nowa (schemat: `hbm2ddl=update`), przywrócone z dumpa `igo_adm_roles` (4), `igo_adm_users` (5), `igo_da_typeparameterroles` (2), `igo_da_license_keys` (1); `mercury-ldap`: tokeny OAuth usunięte, konfiguracja i usługi (5/2) zostają; `mercury-common` bez zmian. Kopie: `~/bak263` na masterze (`/tmp/bak263`).
- Indeksy: zawartość `index/`, `index2/`, `backup/` na `mercury-lucene-1..3` usunięta (po 5,4 GB na wolumen; w `index/` mógł być `Case.old257`), pliki licencji i `*.lucene7` zostają. Terracotta (`ehcache-node1..3`) zrestartowana.
- Węzły 3.0.4.61, narzędzia 3.1.4.39 (archiwum `lu2hgdb-run-3.1.4.39`), `LOAD_CLIENT_TOKEN` z `bootstrapClients`, `INIT_MODELS=1`, `SEQUENCE_INTERVAL=10000`, 44 fragmenty, `screen` `lu2hgdb` na masterze.

## Przerwany import (2026-12-01 10:00 UTC): eksplozja wersji typów mimo `initModel`

- Start 2026-11-30 21:35 UTC; do zatrzymania załadowano 6,14 mln spraw (27,9%), tempo spadło z ok. 500 do ok. 150 spraw/s (od ok. 02:30 w warstwie R).
- `igo_da_types`: **5983** wersji (po starcie 91). `FsmAgreement` 3138, `FSMServiceOrderExtendedDetails` 1298, `FsmAcceptanceProtocol` 1123, `SlmAddress` 170, `SlmAppMobileDetails` 120. Przyrost ok. 1400 wersji na godzinę (od 00:56).
- `FsmAgreement`: wersja 1 z `initModel` ma 8 pól; wersja 2 dokłada `address`@30 i `serviceList`@31 (pól spoza modelu: skaner pomija JSON i relacje); 3137 kolejnych wersji ma identyczny zestaw 10 pól i identyczną sumę kontrolną `980b29f7…`. Każdy zapis zakłada kolejną kopię zamiast trafić w istniejący typ (przyczyna niezbadana; przypuszczenie: identyfikacja nie rozpoznaje typu z polami JSON i relacjami poza modelem).
- Skutek uboczny: każda nowa wersja bierze blokadę kodu typu (`pg_advisory_xact_lock`) do końca transakcji; w warstwie R trzy ładowarki piszą ten sam typ (`SlmAddress`), więc czekają na siebie (8 sesji na blokadzie, partia 40 spraw ok. 780 ms).
- Odrzucone przez serwer: 5020 spraw (przyczyny nie zbadane).
- Dane do analizy: `~/bak263/analiza-typy-20261201.sql` na masterze (`igo_da_types`, `igo_da_typeparameters`, `igo_da_parameter_definitions`, `igo_da_typecode`, `igo_da_store2type`, `igo_da_type2source`).
- Baza `mercury-db` wyczyszczona jak poprzednio (węzły 3.0.4.61 działają, 9 typów predefiniowanych). Import nie jest uruchomiony; stan poda do `reset` przed następnym startem.
- Poprawka skanera: typy bez pól nie dostają pliku modelu (`Lu2Hgdb.java`, niezbudowana).

## Przyczyna eksplozji wersji typów (2026-12-01) i poprawka

- **Odtworzenie na klastrze** (`/work/test263/runsub3.sh`, `gensub.py`; typy `ClusterSub*`, jedna ładowarka, jeden wątek, węzeł 1; bez współbieżności): typ z polami prostymi i dwiema relacjami (`address`, `serviceList`), sprawy zapisywane jako korzenie z odwołaniami do podspraw (układ `--layout refs`, ładowarka `--with-ids`). Wyniki: relacje zawsze obecne, pola zmienne: **2 wersje**; pola stałe, relacje raz obecne, raz nieobecne: **18 wersji na 100 spraw**; pola i relacje zmienne: **202 wersje na 300 spraw** (3 różne sumy kontrolne).
- **Mechanizm:** `TypeCase.copy()` jest płytką kopią (bez parametrów i podtypów). W `CaseBusiness.addParams` lista podtypów jest zerowana (`identifiedType.setSubTypes(null)`), a podtypy powstają w `extractSubType` tylko dla relacji obecnych w żądaniu. Parametry typu nieobecne w żądaniu są przywracane (typ jest nadzbiorem, zasada 5), ich podtypy nie. Sprawa bez relacji daje więc wersję typu z kompletem parametrów, ale bez podtypu, a `TypeCase.sameObjectVersion` wymaga identycznych podtypów (`compareSubTypesList`), więc każda sprawa z inną obecnością relacji tworzy nową wersję (w bazie: 16 wersji z 1 podtypem zamiast 2). Typ `FsmAgreement` w imporcie: 3138 wersji.
- **Poprawka:** `CaseBusiness.addParams` zapamiętuje podtypy zidentyfikowanego typu przed wyzerowaniem listy, a przy przywracaniu parametru nieobecnego w żądaniu (SUBCASE albo SELECT/SUBCASE) dołącza także jego podtyp (`keepSubTypeOfAbsentRelation`, z zapasowym odczytem z bazy). Skutek uboczny dawnych wersji: nowa wersja bez podtypu nie jest już możliwa.
- **Test regresji:** `DeclaredTypeScenario` (typ `SubcaseT`, podzbiory pól, relacje jako odwołania, 30 zapisów). Lokalnie (`single.node`) przechodzi też bez poprawki, czyli lokalnie błędu nie odtwarza (wersji stale 2); rozstrzygnie dopiero powtórzenie odtworzenia na klastrze po wdrożeniu poprawki (oczekiwane: 2 wersje typu w wariantach `varyrel` i `vary`).
- Dlaczego test klastrowy 263 tego nie wykrył: zapisy z relacjami i bez nich nie były w nim mieszane (dane testowe miały same pola proste).

## Weryfikacja poprawki na klastrze (2026-12-01, mercury 3.0.4.62)

Wydanie 3.0.4.62 (pakiet instalacyjny do `mercury-docker-packages`, obraz `ibpm/mercury:mercury-hgdb-3.0.4.62` w Nexusie, `mercury-docker` podbity skryptem `set-versions.sh`), wdrożenie na `mercury-node1..3` przez `kubectl set image`. Powtórzone odtworzenie (`runsub3.sh`, `runsub2.sh`, 300 spraw):

| Wariant | Przed poprawką (3.0.4.61) | Po poprawce (3.0.4.62) |
|---|---|---|
| relacje raz są, raz ich nie ma (jedna ładowarka) | 18 wersji na 100 spraw | **2 wersje** |
| pola i relacje zmienne (jedna ładowarka) | 202 wersje na 300 spraw | **3 wersje** |
| pola i relacje zmienne, trzy ładowarki naraz | 27 wersji na 900 spraw | **2 wersje** |

Najnowsze wersje mają komplet 2 podtypów. Log PostgreSQL: `deadlock detected` i `_pkey` – 0. Dane testowe `ClusterSub*` zostają w bazie do czyszczenia przed importem.

## Kolizje numerów sekwencji w imporcie (2026-12-01, 3.0.4.62): utrata relacji

- **Objaw (import 13:22 UTC, zatrzymany 17:20 po załadowaniu 5,3 mln spraw):** od 16:30, gdy ruszyły warstwy z relacjami, w logu PostgreSQL 5826 błędów `duplicate key … igo_da_case2subs_pkey` (rosnąco: 1844, potem 4032 na pół godziny), tylko z węzłów 2 i 3 (`Case2SubCaseInserterCallable`). Wstawienie relacji jest asynchroniczne, więc sprawa się zapisywała, a jej relacja nie: w próbkach rodzic istnieje, a pary w `igo_da_case2subs` brak (relacje utracone). Tempo spadło do 120 spraw/s. Typy: 109 (start 91), czyli poprawka podtypów działa.
- **Przyczyna:** `SequenceIntervalOptimizer.generate` w gałęzi inicjalizacji (pierwsze użycie sekwencji w danym węźle) przesuwał wartość w bazie o przyrost generatora (domyślnie 100, `howMuch2Add` = 1), a nie o zamówiony przedział. `MSequenceSupport.incremetSequenceId` liczy początek przedziału wstecz od zwróconej wartości (`koniec - przedział + 1`). Przy dyrektywie `saveRequestContext.sequenceInterval` = 10 000 pierwszy przedział każdego węzła sięgał 9900 numerów wstecz, poza zarezerwowany zakres, i nakładał się na przedziały pozostałych węzłów. Późniejsze zamówienia liczą `howMuch2Add` poprawnie. Wada istniała od zadania 219a (`mercury.sequence.interval` większe niż 100), dyrektywa z zadania 263 ją ujawniła; moje testy klastrowe nie używały `--sequence-interval`.
- **Odtworzenie:** na klastrze (`runsub4.sh`: trzy ładowarki, typ z relacjami, `--sequence-interval 10000`): 4 błędy `case2subs_pkey`, dwie ładowarki z nieudanymi partiami, 623 relacje zamiast ok. 1260. Bez dyrektywy (wcześniejszy test) błędów nie było. Jednostkowo: `SequenceIntervalOptimizerTest` (symulacja tabeli sekwencji i dwóch węzłów) przed poprawką zawodzi (`[11568101, 11578100]` i `[11568201, 11578200]`).
- **Poprawka:** w gałęzi inicjalizacji `howMuch2Add = max(1, howMuch)` przed `getNextValue`; test jednostkowy przechodzi, `MSequenceSupportTest` i `SequenceIntervalLeaseTest` bez zmian.
- **Skutki dla danych:** załadowane 5,3 mln spraw ma utracone relacje (nie wiadomo ile, co najmniej kilka tysięcy), więc import trzeba powtórzyć od czystej bazy po wdrożeniu poprawki. Niezbadane: czy nakładające się przedziały dotknęły też innych sekwencji (inne tabele bez unikalnego klucza na numerze, np. numery zmian).

### Ponowny import 22 mln na 3.0.4.63 i ocena (2026-12-02)

Raport z wykresami: `docs/2026-12-01-przebieg-importu-22-mln.md` (dane: `analiza-importu-2026-12-01/`).

- **Zatory: 0** (poprzednio 4 zatory, 15,4 h). Czas ładowania 10,45 h zegarowych (poprzednio 10,05 h pracy), koszt sprawy +2%. 0 błędów `case2subs_pkey`. Bilans jak poprzednio (684 odrzucone `CrsInitCase`).
- **Wersje typów: 756 wobec 1994** w 92 typach (−62%), ale `FSMServiceOrderExtendedDetails` ma 454 wersje (424 z nich w oknie `L2`, co tłumaczy też droższą warstwę `L2`: 69 ms wobec 51 ms; przypuszczenie poparte zgodnością w czasie).
- **Przyczyna 454 wersji:** to samo pole (`acceptance`, `diagnosticsDataList`) bywa przesłane raz jako pojedyncza podsprawa, raz jako lista (konwerter: jedno dziecko albo kilka). `prepareTypeParam` porównuje rodzaj i podtyp definicji i przy niezgodności bierze najnowszą definicję o danym rodzaju, więc definicja przełącza się między `SUBCASE` a `SELECT/SUBCASE` (po dwie wersje definicji), a każde przełączenie to nowa wersja typu.
- **Poprawka (zasada 17; decyzja autora: pojedyncze → lista OK, odwrotnie zabronione, po prostu listy jednoelementowe, dla wszystkich typów, także prostych):** `SingleValueListNormalizer` w `mercury-srv` opakowuje pojedynczą niepustą wartość (podsprawa, wartość prosta, data) w listę jednoelementową, gdy typ (albo najnowsza definicja o tej nazwie) ma dla pola listę (`SELECT`); wywołanie w `CaseBusiness.addParams` przed przemapowaniem pozycji. Lista przesłana dla pola pojedynczego poszerza definicję raz. Test: kroki w `DeclaredTypeScenario` (podspraw: `SingleListT`, `ListFirstT`; proste: `SimpleSingleFirstT`, `SimpleListFirstT`, `NumListFirstT`); bez poprawki zawodzi (`lista, potem pojedyncza: expected 1 but was 2`), z poprawką `SrvTest` przechodzi. Uwaga: naprzemienne zapisy w teście jednowątkowym nie odtwarzają eksplozji 454 wersji (tu wersje się nie mnożą też bez poprawki), więc skuteczność wobec importu potwierdzi dopiero kolejny import albo zapis współbieżny.
- **Koszt odwołania do podsprawy (wątek 1, 2026-12-02):** lokalnie zapis korzenia kosztował ok. 75 ms bez odwołań i rósł liniowo o ok. 24 ms na odwołanie (1: 85, 3: 133, 8: 268 ms). Statystyki `pg_stat` na odwołanie: ok. 29 skanów `igo_adm_users`, 12 `igo_da_types`, 12 `igo_da_typecode`, 8 `igo_da_cases`, 8 `igo_da_groupcases`, 4 `igo_da_stores`. Profil JFR (150 zapisów z 8 odwołaniami, `jfr print` + analiza stosów): **57% czasu zapisu** (89 z 156 próbek) było pod `CaseBusiness.extractSubCaseInSameThread`, a z tego 70% w `Case.fullCopyTo` wołanym dla istniejącej podsprawy (ścieżka „tylko nagłówek”). `fullCopyTo` ładuje leniwie historię, komentarze, zadania, dokumenty, uczestników grupy i użytkowników, a po tej gałęzi czytane są tylko `subCase.getId()` i kod typu. **Poprawka:** kopia samego identyfikatora i typu (`exists.getType().copy()`) zamiast `fullCopyTo`; zapis z 8 odwołaniami **305 → 180 ms** (−41%), `SrvTest` bez zmian. Po poprawce pod `extractSubCaseInSameThread` zostaje 33% próbek (39 z 117), z czego 69% to `SubTypeDAO.findByTypeAndFieldName` wołane przy każdym odwołaniu (to samo zapytanie 8 razy na zapis; możliwy zysk ok. 20% czasu zapisu), a reszta to `CaseLogic.find` dziecka (ok. 6%). Do rozważenia osobno: pamięć podręczna podtypu na czas jednego zapisu. Na klastrze indeks `igo_da_c2s_field_indx` (po samym `field_name`) przeczytał 3,14 mld krotek w 221 tys. skanów; zapytania aplikacji o relacje mają dobre plany, więc źródło tych skanów jest nieustalone (nie zbadano, czy to autovacuum, kopie zapasowe albo inny proces).
- **Odczyty na sprawę (wątek 1, ciąg dalszy, 2026-12-02):** (1) ok. 13 „odczytów” `igo_adm_users` na sprawę to nie zapytania aplikacji (`getOrCreateUser` działa przez cache): to dołączenia `EAGER` `createdBy` i `lastModifiedBy` przy każdym wczytaniu `Case` (2 skany tabeli o 5 wierszach, 0,001–0,012 ms każdy) oraz ok. 2,8 kontroli kluczy obcych przy `INSERT` (`igo_da_cases`, `igo_da_groupcases`); szacunkowo ok. 1% czasu sprawy. (2) `igo_da_cases_pkey`: 4,3 skanu na sprawę, z czego 1,0 to kontrola klucza obcego z `igo_da_case_roots`, a ok. 3,3 to odczyty aplikacji i Hibernate; w ścieżce zapisu pewne są wczytania dziecka na odwołanie (`CaseLogic.find` w `extractSubCaseInSameThread`, ok. 1,7 odczytu z gniazda na odwołanie, lokalnie bez indeksowania). Reszty nie przypisano (stos JFR nie niesie typu encji). (3) **Prawdopodobnie większy składnik kosztu sprawy:** powtarzane na każdą sprawę odczyty danych słownikowych: `CaseLogic.insert` odświeża typ, magazyn i powiązanie magazyn-typ (`typeCaseDAO.find`, `storeDAO.find`, `store2TypeDAO.find`), `CaseDependencySaverCallable` wczytuje `Source` dla każdej grupy; na klastrze to ok. 5,8 skanu `igo_da_types`, 3,5 `igo_da_stores`, 3,5 `igo_di_sources`, 2,6 `igo_da_typecode` i 5,4 `igo_da_groupcases` na sprawę. Lokalnie zapis sprawy bez odwołań to ok. 34 odczytów z gniazda PostgreSQL (bez indeksowania), z czego sporo to te odczyty; przy opóźnieniu sieci do bazy na klastrze (rzędu 0,3 ms na zapytanie, przypuszczenie, nie mierzone) może to być większość z ok. 8,6 ms na sprawę. Hipoteza do zmierzenia: pamięć podręczna danych słownikowych (typ, magazyn, źródło, powiązanie magazyn-typ) na czas jednego zapisu lub partii. Mapowanie `EAGER` użytkownika nie jest warte przebudowy ze względu na wydajność importu.
- **Ocena danych po imporcie 3.0.4.63 (2026-12-02, przed czyszczeniem klastra):** (1) `bench-lucene.sh calibrate` na kopii indeksu w podzie (te same 41 zapytania co w przebiegu `l9-22m-runner`, plik `queries.txt`): **nadal 41 z 41 `DIFFERENT_RESULTS`**, czas 86 s wobec 90,5 s; poprawki zadania 263 tego wskaźnika nie zmieniły. Drugi plan daje prawie te same trafienia co wcześniej (956 i 956, 2335 i 2343, 4682 i 4694), a pierwszy waha się między budowami indeksu (34 i 24, 86 i 68, 133 i 118) i jest wyraźnie mniejszy, co sugeruje różnicę w semantyce albo limitach planów, a nie w danych. Przyczyny nie zbadano. Raporty: `analiza-importu-2026-12-01/bench-lc-*.txt`. (2) **45 spraw jest w bazie, a nie ma ich w indeksie** (indeks 21 992 555 dokumentów, baza 21 992 600; w drugą stronę 0). Identyfikatory: `analiza-importu-2026-12-01/indeks-brakujace-id.txt`. Rozkład: `CrsService` 21, `FsmGpsPosition` 8, `FsmService` 6, `Offer` 3, `FsmAgreement`, `FsmNotification`, `FsmOrderForward` po 2, `FSMServiceOrderExtendedDetails` 1; typy `CmisFolder` i pozostałe zgadzają się co do sztuki. Wspólnej cechy nie znaleziono: rozmiar wiersza średni (ok. 400 znaków), daty utworzenia od 2025-10 do 2026-11, część to korzenie bez relacji, część dzieci, część korzenie z dziećmi. Log budowy indeksu nie zawiera błędów, ale w podzie nie było skonfigurowanego logowania (`StatusLogger: Log4j2 could not find a logging implementation`), więc błędy `Pominięto aktualizację indeksu lucene dla obiektu …` z `LuceneIndexFullBuilderThread` mogły zniknąć. Nie wiadomo, czy poprzedni indeks miał te same braki (nie liczono). (3) Sprawy `FSMServiceOrderExtendedDetails` (128 611) rozkładają się na **wszystkie 454 wersje typu** (`igo_da_cases.case_type_id`; najliczniejsza wersja 3: 37 092 spraw, 35: 18 110, 1: 8 072).
- **Rywalizacja o wpisy słowników: `getOrCreate` (2026-12-02):** przy próbce 1 mln spraw ładowarki (po jednej na węzeł) znów przegrały wyścig przy zakładaniu `Source` `lu2hgdb-load` (`igo_di_sources_pkey`; drugi raz, wcześniej 12-01 18:47); ten sam wzorzec „znajdź, a jeśli brak, wstaw” jest w serwerze w `CaseDependencySaverCallable`, `ReportImportDataInitializerCallable` i `BpmDataTransformationHelperService`, a wcześniej dawał `igo_da_parameter_definitions_pkey` (10 błędów 28.11). **Decyzja autora:** metoda `getOrCreate`, analogiczna do `getOrCreateUser`, dla wszystkich encji `pro.ibpm.mercury.entities.dict` (`InitStatus`, `ParticipantKind`, `Role`, `Source`, `TypeKind`). **Wdrożenie:** interfejs `MDictGetOrCreate` i metoda w `MDictLogicSupport` (dziedziczą wszystkie logiki słowników, bez zmiany `mercury-lib`, bo `MDictLogic` i `ISourceLogic` leżą w bibliotece): blokada lokalna (`LockGeneratorUtils`), `find`, wstawienie w autonomicznej transakcji (`TransactionTemplate`, `REQUIRES_NEW`, nie unieważnia transakcji wywołującej), a przegrany wyścig (także z innym węzłem) kończy się odczytem wpisu zwycięzcy w osobnej transakcji tylko do odczytu (odporność na `REPEATABLE READ`, np. MySQL; nie testowane na MySQL). Metoda ma `@Transactional(REQUIRED)`. Trzy miejsca serwera używają `getOrCreate`. Test: krok w `DeclaredTypeScenario` (8 wątków zakłada ten sam `Source`: bez błędu, jeden wiersz, istniejący wpis zwracany bez zmian); `SrvTest` przechodzi. Ścieżka przegranego wyścigu między węzłami nie ma bezpośredniego testu (w jednej JVM serializuje ją blokada lokalna). Bezpiecznik w ładowarce (`ensureSource` w `Lu2HgdbLoad`: po błędzie wstawienia sprawdza, czy wpis istnieje) zostaje w `mercury-cmd` na serwery bez tej poprawki, wejdzie w wydanie 3.1.4.43.
