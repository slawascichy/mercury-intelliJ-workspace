# Instrukcja krok po kroku: ładowanie danych z indeksu Lucene do bazy (`lu2hgdb`)

Narzędzie `mercury-lu2hgdb` (repozytorium `mercury-cmd`, katalog `mercury-lu2hgdb`, zadanie **257**, etap 0) czyta **istniejący indeks Lucene** z danymi produkcyjnymi (u nas kopię indeksu INEA, model wyszukiwania 3.0, Lucene 7.5.0, ok. 22 mln dokumentów), **anonimizuje** dane, zamienia je na sprawy w formacie XML i ładuje do **bazy Mercury DB** przez serwer. Po załadowaniu indeks Lucene 9 buduje się już z bazy (zob. [procedura-masowy-import-i-indeks-lucene.md](procedura-masowy-import-i-indeks-lucene.md)).

Narzędzie składa się z **dwóch programów** połączonych katalogiem z częściami ZIP:

```
indeks Lucene  --(1. lu2hgdb.sh: konwerter)-->  części ZIP  --(2. lu2hgdb-load.sh: ładowarka)-->  serwer Mercury DB --> baza
```

## Zasady, których trzeba przestrzegać

- **Dane źródłowe są prawdziwe, wynik jest zanonimizowany.** Anonimizacja jest zawsze włączona w trybie ZIP i XML (opcja `--no-anonymize` jest zabroniona z `--zip-out` i `--xml-out`; służy tylko do lokalnej diagnostyki z `--check-conversion`).
- Zanonimizowanego zbioru **nie udostępniaj dalej**: wolno go używać w sieci autora (też na wewnętrznym Nexusie), **nigdy w publicznych repozytoriach i artefaktach**. Rozkład wartości bywa sam identyfikujący dla rzadkich wartości.
- Kopię indeksu źródłowego trzymaj tylko do odczytu. Konwerter niczego w nim nie zmienia.
- Zapisuj tylko do `mercury-db` na klastrze testowym, nie na bazach, z których korzystają inni (testy Mercury czyszczą bazę celowo).

## Wymagania

| Element | Wymaganie |
| :--- | :--- |
| Java | JDK 17 (`JAVA_CMD`, domyślnie `java` z `PATH`) |
| Konwerter (`lu2hgdb.sh`) | skrypt bash; Cygwin lub Linux; dystrybucje `lib7` (Lucene 7) i `lib9` (Lucene 8 i 9) |
| Ładowarka (`lu2hgdb-load.sh`) | rozpakowany **pakiet instalacyjny serwera** (`mercury-install-package-<wersja>`, katalogi `lib`, `libExt`, `config`, `bin`) w zmiennej `MERCURY_HOME` |
| Serwer docelowy | działający Mercury DB z dostępem sieciowym do węzła (WS `.../mercury-ws-app/remoting`) i tokenem bezpieczeństwa instancji |
| Miejsce na dysku | części ZIP: ok. 0,74 KB na korzeń (16 129 korzeni = 12 MB); dla ok. 22 mln spraw to przypuszczenie rzędu kilkunastu GB, nie sprawdzone |

## Krok 1: zbuduj narzędzie

Konwerter (z katalogu `mercury-cmd/mercury-lu2hgdb`; moduł jest agregatorem poza głównym reaktorem):

```bash
mvn clean package
```

Wynik: katalog dystrybucji `mercury-lu2hgdb/dist/lu2hgdb/{bin,lib7,lib9}` ze skryptem `bin/lu2hgdb.sh`. (Testy: 47, nie wymagają bazy ani serwera.)

Ładowarka (buduje się względem jarów pakietu instalacyjnego, bo używa tego samego classpathu co `mercury-transfer`):

```bash
cd mercury-lu2hgdb/lu2hgdb-load
./build.sh /ścieżka/do/mercury-install-package-<wersja>
```

Wynik: `mercury-lu2hgdb/dist/lu2hgdb/load/lu2hgdb-load.jar` (wymaga JDK 17 w `JAVA_HOME` lub `PATH`). Skrypt uruchamiający to `load/lu2hgdb-load.sh`.

## Krok 2: przygotuj indeks źródłowy

Argument modelu przyjmuje `2.0` albo `3.0`. Całe nasze użycie (INEA, ładowanie, anonimizacja, status) dotyczy modelu **3.0**; model 2.0 (powiązania w starym formacie `subCaseIds`) nie był sprawdzany z ładowarką. Wskaż katalog `Case` indeksu, np. kopię roboczą `F:\mercury-indexes\20190705_Case_3.0\Case` (kopia z `H:\mercury`; nie modyfikuj oryginału).

Wersja Lucene indeksu wybiera zestaw bibliotek: `7` dla indeksów Lucene 7.x, `9` dla indeksów Lucene 8 i 9.

## Krok 3: (opcjonalnie) raport pól

Raport w Markdown (same nazwy pól i liczby, bez wartości) pokazuje, jakie pola ma indeks i jak zostaną zanonimizowane:

```bash
mercury-lu2hgdb/dist/lu2hgdb/bin/lu2hgdb.sh 3.0 7 F:/mercury-indexes/20190705_Case_3.0/Case --report raport.md
```

Opcja `--sample N` (domyślnie 400) określa, ile dokumentów próbkuje narzędzie, by wykryć pola przechowywane. Wzorcowy raport dla INEA: `tasks/hgdb/257-*/raport-pol-inea-3.0.md` i `.properties` (konfiguracja typów po anonimizacji).

Konfigurację anonimizacji (typy atrybutów po zmieszaniu, pola dat) można podać plikiem `--anonymize-config <plik>`. Format pliku (klucze `pesel.type`, `mix.number.default`, `mix.number.S|N|T|D`, `mix.string.default`, `mix.string.S|N|T|D`, `date.fields`, `date.seconds`): zob. `raport-pol-inea-3.0.properties`. Bez pliku obowiązują ustawienia domyślne, bezpieczne (mieszane są wszystkie pola tekstowe poza białą listą: daty, `*Id`, `*Counter`/`*Count`, `status`).

## Krok 4: skonwertuj indeks do części ZIP

```bash
export JAVA_CMD=/ścieżka/do/jdk-17/bin/java
export LU2HGDB_JAVA_OPTS=-Xmx2g
mercury-lu2hgdb/dist/lu2hgdb/bin/lu2hgdb.sh 3.0 7 F:/mercury-indexes/20190705_Case_3.0/Case \
    --zip-out D:/dane/zip --anonymize-key "<wspólny klucz>" > konwersja.log 2>&1
```

Opcje wyboru danych:

| Opcja | Znaczenie |
| :--- | :--- |
| `--zip-out <katalog>` | zapis części ZIP w `<katalog>/<typ>/part-NNNNNN-<uuid>.zip` (pakowanie w locie) |
| `--part-size N` | spraw w jednej części (domyślnie 10000) |
| `--root-fraction F` | tylko ułamek (0..1) **korzeni** wybranych po haszu identyfikatora (deterministycznie), razem z całym poddrzewem podspraw; domyślnie 1.0 (wszystkie) |
| `--root-from F` | początek przedziału haszu `[od, od+ułamek)`; pozwala wybrać **rozłączne** podzbiory (np. po jednym na węzeł): `--root-from 0.0025 --root-fraction 0.0015` |
| `--max-documents N` | górny limit skonwertowanych spraw (bieżący korzeń jest kończony) |
| `--anonymize-key <tekst>` | klucz anonimizacji: ten sam klucz i te same dane dają ten sam wynik; bez klucza narzędzie losuje klucz. **Dla zbiorów ładowanych w kilku przebiegach używaj stałego klucza** |
| `--anonymize-config <plik>` | konfiguracja anonimizacji (zob. krok 3) |
| `--date-rescheduling <tygodnie>` | przesunięcie wszystkich dat o pełne tygodnie, w czasie lokalnym (zob. niżej, tabela opcji konwertera); `--analyze` podpowiada wartość |
| `--xml-out <katalog>` | zamiast ZIP: pojedyncze pliki `<caseId>.xml` (zawsze zanonimizowane) |
| `--check-conversion` | tylko próbna konwersja w pamięci i liczniki, bez zapisu |

Co robi konwersja:

- tworzy z dokumentów indeksu **korzenie z podsprawami** (jeden typ korzenia na część ZIP), pomija puste korzenie i puste podsprawy (w naszych próbach kilkadziesiąt podspraw),
- dokłada **status sprawy** do nagłówka XML (`N` zakończona, `A` aktywna, `O` odłożona, `Z` przerwana): status jest w indeksie tylko indeksowany (pole `mrc_status`, termy małymi literami), więc czytnik buduje raz tablicę statusów (ok. 22 MB pamięci dla 22 mln dokumentów),
- **anonimizuje** wartości (zob. niżej), zostawiając nazwy pól, strukturę JSON, ID, daty i liczniki,
- każda część ZIP zawiera pliki `<uuid>.xml` i `manifest.txt` (nagłówek, `type=`, `count=`, nazwy wpisów w kolejności ładowania). Część powstaje przez plik `.tmp` i przeniesienie po zamknięciu, więc nie ma niedokończonych części.

Anonimizacja (skrót):

- tekst jest mieszany deterministycznie z kluczem (szyfrowanie z zachowaniem formatu, `Fpe`); **maskowane są tylko litery ASCII a–z i A–Z** (wielkość liter zostaje, a to samo słowo w różnej wielkości liter mapuje się spójnie), litery z ogonkami zostają bez zmian na swoich miejscach i dzielą słowo,
- **prefiks 4 znaków słowa jest zachowany** (od 2026-11-28, `Anonymizer.mapTextWord`): słowa o tym samym początku (do czterech znaków, bez względu na wielkość liter) mają po
  zmieszaniu ten sam początek, więc zapytania z wildcardem na końcu (`Poz*` i `Zar*`) dają tyle samo trafień, a kształt słownika terminów indeksu zostaje. Dalsza część słowa jest mieszana jedną permutacją
  zależną od prefiksu (różnowartościowo). Prefiksy dłuższe niż 4 znaki, wildcardy w środku i na początku oraz liczby (zakresy, sortowanie) nie odpowiadają oryginałowi;
  litery spoza ASCII dzielą słowo, więc `Poznań` i `Poznan` mają wspólny początek, ale różne końcówki,
- wartości JSON (obiekt albo tablica): mieszane są tylko wartości tekstowe i liczbowe, nazwy pól i struktura zostają,
- PESEL i daty mają osobne reguły (konfigurowalne), pola dat w sekundach (10 cyfr) są rozpoznawane i przy ładowaniu mnożone przez 1000,
- kryterium: niezanonimizowane zostaje to, co nie wskazuje jednoznacznie osoby (ID, daty, liczniki, statusy).

Dla pierwszego etapu użyliśmy próbki `--root-fraction 0.001` (16 129 korzeni, 23 218 spraw: A 14 402, N 995, Z 732 korzeni). Pełny zbiór: bez `--root-fraction`.

Weryfikacja wyniku: katalog `D:/dane/zip` ma podkatalogi typów (u INEA 34 typy), w każdym `part-*.zip`. Plik `konwersja.log` podsumowuje liczniki. Niezależna kontrola manifestów i XML (w naszej próbie: 0 problemów) jest opisana w `TASK.md`.

## Krok 5: przygotuj konfigurację ładowarki

Plik `.properties` jak w `mercury-transfer` (`transfer.properties`):

```properties
mercury.cmd.name=lu2hgdb-load
mercury.ws.service.list=target
target.ws.security.enabled=true
target.ws.security.identifier=<identyfikator instancji>
target.ws.security.token=<token bezpieczeństwa instancji>
target.ws.url=http://<węzeł>:<port>/mercury-ws-app/remoting
```

- `identifier` i `token` pochodzą z konfiguracji instancji (u nas identyfikator `mercury`, token z ConfigMapy `SECURITY_TOKEN`). **Nie wpisuj tokenów do repozytorium.**
- `target.ws.url`: adres węzła. W klastrze testowym ładowarki łączyły się **bezpośrednio z węzłami** przez NodePorty (po jednej ładowarce na węzeł).
- Instancję można nazwać inaczej niż `target`; wtedy użyj `--instance <nazwa>`.

## Krok 6: wstrzymaj indeksowanie na węzłach docelowych

Przed ładowaniem większego zbioru wykonaj `index-hold` na każdym węźle przyjmującym zapisy (opis i skutki: [procedura-masowy-import-i-indeks-lucene.md](procedura-masowy-import-i-indeks-lucene.md), krok 1). Bez tego każdy zapis trafia do bufora indeksu i obciąża sekretarza.

## Krok 7: załaduj części ZIP

```bash
export MERCURY_HOME=/ścieżka/do/mercury-install-package-<wersja>
export JAVA_CMD=/ścieżka/do/jdk-17/bin/java
mercury-lu2hgdb/dist/lu2hgdb/load/lu2hgdb-load.sh D:/dane/zip \
    --config load-node1.properties --batch-size 100 --threads 4 --keep > ladowanie.log 2>&1
```

Opcje:

| Opcja | Znaczenie |
| :--- | :--- |
| `<katalog>` | katalog z `<typ>/part-*.zip` z kroku 4 |
| `--config <plik>` | konfiguracja z kroku 5 |
| `--instance` | nazwa instancji z konfiguracji (domyślnie `target`) |
| `--batch-size N` | spraw w jednym wywołaniu `saveList` (domyślnie 100) |
| `--threads N` | części ładowane równolegle (domyślnie 4) |
| `--max-cases N` | zatrzymanie po ok. N korzeniach (pilotaż); 0 = wszystkie |
| `--keep` | zachowaj załadowane części i pliki postępu (domyślnie część jest **usuwana** po załadowaniu) |
| `--dry-run` | tylko czyta części i parsuje XML, bez połączenia i zapisu |
| `--with-ids` | zostaw ID spraw z XML (domyślnie serwer nadaje nowe ID) |
| `--return-saved` | serwer zwraca zapisane sprawy (domyślnie `maxResults=0`) |
| `--bpm-id-new-id` | zamień `bpmProcessId` każdej sprawy na nową wartość z sekwencji serwera (`--bpm-id-sequence`, `--bpm-id-block`); domyślnie wyłączone |
| `--keep-dates` | daty utworzenia i ostatniej modyfikacji z nagłówka XML zamiast czasu zapisu (parametr `saveRequestContext.setCustomModifyDate`); serwer 3.0.4.53 lub nowszy honoruje go dla roli `mrc-admin` (loader ją wysyła). Zachowane daty nie mają milisekund |
| `--skip-last-modification` | bez zapisu do bufora „ostatnio zmienionych spraw” (parametr `saveRequestContext.skipLastModificationRegistry`); historia i indeks działają normalnie. Serwer 3.0.4.49 lub nowszy |
| `--sequence-interval <n>` | zadanie 263: zamawia u serwera do `<n>` numerów sekwencji na odczyt z bazy na czas ładowania (dyrektywa `saveRequestContext.sequenceInterval`, na żądanie, bez restartu węzła); ze znaną liczbą spraw maleje ku wartości systemowej pod koniec; w `pipeline.sh` sterowane zmienną `SEQUENCE_INTERVAL` (domyślnie `10000`, `0` wyłącza) |
| `--total-cases <n>` | liczba spraw głównych tej instancji dla `--sequence-interval` (domyślnie liczona z części) |
| `--model-out <dir>` | konwerter, faza pre (zadanie 263): skan WSZYSTKICH dokumentów indeksu, po jednym pliku `<Typ>.model.xml` na typ (unia atrybutów, najszerszy typ wartości wspólny dla wszystkich typów, pozycje alfabetycznie z lukami, `withRequiredPosition="true"`) i `models.txt`; powiązania z podsprawami i pola JSON nie wchodzą do modelu |
| `--init-models <dir>` | ładowarka, faza pre (zadanie 263): zakłada typy z plików `*.model.xml` przez `initModel` przed ładowaniem; można powtarzać. W `pipeline.sh` sterowane zmienną `INIT_MODELS` (domyślnie `1`). Ten sam XML przyjmuje usługa REST `CaseBusinessExtRest/initModelXML` |
| `--rejected-out <plik>` | sprawy odrzucone przez serwer trafiają do pliku (część, partia, wpis, typ, komunikat), a ładowanie idzie dalej: nieudana partia jest zapisywana sprawa po sprawie. Błąd połączenia nadal kończy partię porażką. Bez tej opcji nieudana partia zatrzymuje część |
| `--max-rejected N` | z `--rejected-out`: po N odrzuconych w jednym uruchomieniu partia kończy się błędem (domyślnie 1000) |
| `--create-stores <plik>` | zamiast ładowania tworzy magazyny z pliku `Typ=id` (`--analyze` konwertera) przez API serwera |
| `--create-groups <plik>` | zamiast ładowania tworzy grupy spraw z listy identyfikatorów (`--groups-out` konwertera) paczkami po 500, z pominięciem istniejących; `--threads` wątków |

Jak działa ładowanie:

- sprawy części są dzielone na partie po `--batch-size` jednego typu, każda partia to jedno `ICaseBusiness.saveList`,
- **pierwsza partia każdego typu jest zapisywana sekwencyjnie** (serwer tworzy typ ze struktury danych), potem pracują wątki,
- obok każdej części powstaje plik `.progress` (pierwsza linia `batch-size=N`, potem numery zapisanych partii). **Po awarii uruchom to samo polecenie jeszcze raz:** zapisane partie są pomijane, bez duplikatów. Zmiana `--batch-size` bez usunięcia pliku `.progress` jest błędem,
- końcowe podsumowanie: `Done: cases N in M batches, failed batches K, elapsed S s, X cases/s`.

Kilka ładowarek równolegle (zmierzone: 3 węzły ok. 294–384 spraw/s, w zależności od układu bazy): przygotuj **rozłączne podzbiory** (`--root-from` i `--root-fraction`, albo podział części ZIP na katalogi) i uruchom po jednej ładowarce na węzeł z osobnym plikiem `--config` (inny `target.ws.url`).

## Układ `refs`, grupy i magazyny (zadanie 257, od 2026-11-28)

Domyślny układ konwertera (`--layout nested`) zagnieżdża podsprawy w korzeniu, więc **podsprawa wspólna dla kilku rodziców jest powtórzona w każdym** (w danych INEA
ok. 4% podspraw jest wspólnych) i ładowana wielokrotnie. Dla dużych zbiorów służy układ `refs`: każda podsprawa jest osobną sprawą zapisaną raz, a rodzic ma tylko nagłówek
wskazujący na nią (serwer rozpoznaje to jako odwołanie: pusta suma kontrolna i istniejący `caseId`). Ładuj wtedy z `--with-ids`, żeby odwołania zgadzały się z identyfikatorami.

| Opcja konwertera | Znaczenie |
| :--- | :--- |
| `--date-rescheduling <weeks>` | przesuwa wszystkie daty spraw (nagłówek: utworzenia, modyfikacji, terminu, zakończenia; atrybuty typu data, także w sekundach) o tyle **pełnych tygodni**, w czasie lokalnym strefy `date.rescheduling.zone` (domyślnie Europe/Warsaw), więc dzień tygodnia i godzina lokalna zostają jak w źródle; nadpisuje klucz `date.rescheduling` z `--anonymize-config` (domyślnie 0). Daty w tekstach i JSON nie są przesuwane. `--analyze` wypisuje zakres dat i sugerowaną liczbę tygodni (`<katalog>/dates.txt`) |
| `--layout <nested\|refs>` | układ wyjścia `--zip-out`; `refs` zapisuje każdą podsprawę raz i warstwy `L<wysokość>` (podsprawy) oraz `R` (korzenie z odwołaniami) |
| `--phase <children\|roots\|both>` | z `refs`: tylko podsprawy, tylko korzenie albo oba w jednym skanie |
| `--registry <plik>` | z `refs`: rejestr podspraw zapisanych we wcześniejszych przebiegach (czytany na starcie, uzupełniany po sukcesie): podsprawa wspólna dla fragmentów powstaje raz |
| `--analyze <katalog>` | analiza indeksu: liczy korzenie wg typów i zapisuje `<katalog>/stores.map` (jeden magazyn na typ korzenia), po czym kończy |
| `--store-map <plik>` | mapa `Typ=id`: korzeń i jego podsprawy dostają magazyn typu korzenia (`storeId` w nagłówku); magazyny muszą istnieć (`lu2hgdb-load --create-stores`) |
| `--store-id-base N` | najmniejszy identyfikator magazynu dla nowego typu przy `--analyze` (domyślnie 100000) |
| `--groups-out <plik>` | identyfikatory grup użytych przez sprawy (z `--group-id-offset`); grupy muszą istnieć (`lu2hgdb-load --create-groups`) |
| `--groups-registry <plik>` | z `--groups-out`: rejestr grup już wypisanych; grupa wspólna dla fragmentów jest tworzona raz |
| `--group-id-offset N` | liczba dodawana do identyfikatora grupy ze źródła (`mrc_grGroupCase_id`), żeby grupy nie kolidowały z numerowanymi przez serwer (domyślnie 1000000000) |

Kolejność dla pełnego importu (robi ją `lu2hgdb-full.sh`, zob. `mercury-cmd/mercury-lu2hgdb/cluster/README.md`):

1. `--analyze` → `stores.map`, potem `lu2hgdb-load --create-stores stores.map` (magazyny przez API),
2. dla każdego fragmentu: `--layout refs --phase both --registry … --store-map … --groups-out … --groups-registry …`,
3. `lu2hgdb-load --create-groups <groups.txt>` (grupy fragmentu przez API, zanim ruszą jego sprawy; grupa jest wspólna dla wielu spraw, więc równoległe tworzenie jej
   przez sprawy kolidowało na kluczu głównym),
4. ładowanie warstw rosnąco `L0`, `L1`, …, na końcu `R`, z `--with-ids --keep-dates --skip-last-modification --rejected-out …`.

Wartości tekstowe dłuższe niż 2600 B (UTF-8) na pozycjach parametrów 1–16 (kolumny z indeksem B-tree) serwer 3.0.4.50 i nowszy zapisuje jako LOB (`${LOB:id}`); odczyt zwraca
pełną wartość.

## Krok 8: sprawdź wynik w bazie

```bash
kubectl -n mercury-cluster exec deploy/postgres-db -- psql -U postgres -d mercury-db -At -c "select count(*) from igo_da_cases"
```

Liczba przyrostu powinna odpowiadać sumie `count=` z manifestów części (korzenie plus podsprawy), pomniejszonej o ewentualne puste sprawy pominięte przy ładowaniu. Sprawdź też `failed batches` w podsumowaniu ładowarki i logi serwera (etykiety błędów `[nodeN.<uuid>]`).

Potem zbuduj indeks z bazy zgodnie z procedurą: [procedura-masowy-import-i-indeks-lucene.md](procedura-masowy-import-i-indeks-lucene.md), kroki 3–7.

## Pułapki i najczęstsze błędy

- **Ponowny import tych samych danych do tej samej bazy się nie powiedzie albo zdubluje sprawy.** Serwer pilnuje unikalności `bpmProcessId` wśród spraw aktywnych (status `A` i `O`): przy ponownym ładowaniu spraw `FSMServiceOrder` dostaliśmy `Can't set property bpmProcessId for case ... Exists relationship between other active case ...` i nic się nie zapisało. W danych INEA fazy 1 `bpmProcessId` ma 1 390 spraw (N 816, Z 532, A 42), współdzielony jest jeden identyfikator i żaden wśród `A`/`O`. Do ponownych prób użyj osobnej bazy albo `--bpm-id-new-id` (opcja nie była sprawdzona na serwerze).
- **Status bez wartości = sprawa aktywna.** Pierwszy pilotaż (600 spraw) załadowano bez statusu (wszystkie jako `A`); od zmiany konwertera status jest w nagłówku XML. Takie sprawy mogą dublować korzenie z późniejszych ładowań.
- **`MrcVariableReaderDOM.readMrcObject(Context, String)`** traktuje argument jako ścieżkę pliku albo URL: błąd jest tylko logowany, a wynik pusty. Ładowarka czyta więc ze strumienia i waliduje obiekt (klasa, liczba pól). To znalezisko z pilotażu, nie wymaga działania, ale tłumaczy, czemu `--dry-run` musi sprawdzać strukturę, a nie tylko brak wyjątku.
- **Ładowarka bez `MERCURY_HOME`** kończy się komunikatem `Set MERCURY_HOME to the install package directory`.
- **Cygwin i Windows:** skrypty zamieniają ścieżki przez `cygpath`; pliki `.sh` zapisane z CRLF psują `bash` (usuń `\r`).
- **Odrzucone zapisy przy braku miejsca w bazie, braku tokenu albo adresie** objawiają się jako `FAILED batch N of part-... (<typ>): MercuryException: To jest blad aplikacji ... Blad zostal oznaczony etykieta [...]`; przyczyna jest w logu serwera pod tą etykietą.
- **Brak izolacji zasobów hosta** przy pomiarach: ładowarka na tym samym hoście co węzły zaburza pomiar; wyniki traktuj orientacyjnie.

## Gdzie szukać szczegółów

- `tasks/hgdb/257-*/TASK.md`: przebieg prac, decyzje (układ dwóch programów i części ZIP, anonimizacja, status sprawy, pomiary zapisu).
- `mercury-cmd/mercury-lu2hgdb`: kod (moduły `lu2hgdb-api`, `-core`, `-lucene7`, `-lucene9`, `-load`), `bin/lu2hgdb.sh`, `lu2hgdb-load/build.sh`.
- `docs/moduly/mercury-cmd.md`: opis modułu w analizie.
