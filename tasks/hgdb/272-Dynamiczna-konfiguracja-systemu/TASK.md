# [272] Dynamiczna konfiguracja systemu

https://github.com/slawascichy/hgdb/issues/272

**Status (2026-12-08):** projekt uzgodniony, kodu jeszcze nie ma. Gałąź `hgdb-272` w `mercury-lib` i `mercury` zostanie założona po zamknięciu zadania 268 (rytuał: push, PR, merge, `pull` na `master`) albo za zgodą autora z `hgdb-268`.

## Cel

Ustawienia zmieniane w locie (dziś pliki `lucene.properties`, `mercury.properties` i `-D`/`JAVA_OPTS` na każdym węźle osobno, wymagające restartu) mają leżeć w bazie wspólnej dla węzłów, z powiadamianiem węzłów o zmianie, pamięcią podręczną i panelem GUI. Zadanie wyrosło z potrzeby listy pól kodów dla grupowania (obserwacja 262, opcja B), która ma być ustawiana dynamicznie.

## Decyzje autora (2026-12-08)

1. **Interfejs (ewentualnie klasa abstrakcyjna)** w `mercury-core`, pakiet `pro.ibpm.mercury.config` (repozytorium `mercury-lib`; nowa wersja `mercury-lib` jest akceptowana). Obsługuje pozycje o polach: `name`, `category`, `isSecret`, `value`.
2. **Moduł indeksera Lucene** (`mercury-lucene-indexes-api`) nie komunikuje się z bazą: ma implementację plikową (obecna logika `LuceneProperty`: nadpisanie w procesie, `lucene.properties`, `-D`). `LuceneProperty` zostaje fasadą (14 miejsc wywołania w kodzie produkcyjnym się nie zmienia).
3. **Encja w `mercury-entities`**, zgodnie z konwencją, związana z bazą **Common** (nie Default): pakiet `pro.ibpm.mercury.entities.common`, tabela `COM_…`, wzorzec `WsClient` z zadania 260 (interfejs `M…` w `mercury-core`, DAO w `mercury-dao-api`/`mercury-dao`, `dao-context.xml`, logika w `mercury-srv`, `logic-context.xml`, skrypty `db/common/*_{hsql,mssql,mysql,oracle,postgresql}.sql`).
4. **`mercury-srv`** łączy bazę i Lucene: konfiguracja Springa podmienia implementację plikową na dynamiczną (z bazy).
5. **`category`** służy do grupowania w panelu.
6. **Kolumna z nazwą węzła** (`NODE_NAME`): wartość `*` albo pusta oznacza wszystkie węzły. W bazie zapisywane jest zawsze `*` (`NOT NULL DEFAULT '*'`; REST i panel zamieniają puste na `*`), kluczem unikalnym jest (`NAME`, `NODE_NAME`). Uzasadnienie normalizacji: PostgreSQL i MySQL dopuszczają wiele wierszy z `NULL` w kluczu złożonym, a Oracle zamienia pusty napis na `NULL`, więc `''` i `NULL` są nieodróżnialne (nie chodzi o duplikaty w Oracle: tam klucz złożony z częściowym `NULL` duplikaty odrzuca).

## Projekt

- **Nazwa encji** (propozycja, do potwierdzenia): `SystemSetting`, tabela `COM_SYSTEM_SETTINGS`. Pola: `NAME`, `CATEGORY`, `NODE_NAME` (domyślnie `*`), `IS_SECRET`, `VALUE` (do 4000 znaków; w Oracle semantyka znakowa, nie bajtowa), `VERSION`, `UPDATED_BY`, `UPDATED_AT`.
- **Kolejność odczytu:** wiersz dla własnego węzła, potem wiersz `*`, potem `-D`, potem plik, potem wartość domyślna z katalogu. Kolejność dynamic -> `-D` -> plik (decyzja autora 2026-12-08). Nazwę węzła zna `NodeConfigProperties.getNodeName()` (`mercury-core-server`); w instalacji niezgrupowanej obowiązują tylko wiersze `*`.
- **Katalog ustawień w kodzie:** nazwa, kategoria, wartość domyślna, opis, walidacja, znacznik wrażliwości. Baza trzyma tylko nadpisania (pusta tabela = wartości domyślne), więc upgrade nie ładuje wierszy predefiniowanych.
- **Odczyt na ścieżce zapytań** (`LuceneProperty.get`) bierze niezmienną migawkę z pamięci, wymienianą po powiadomieniu; bez zapytania do bazy przy odczycie.
- **Powiadamianie:** `mercury-srv` podłącza JMS (Virtual Topic bez wygasania komunikatów, wzorzec `LicenseKeyChangesSender`/`Receiver`); implementacja w bazie udostępnia tylko `reload()` i sprawdzenie wersji. Dodatkowo okresowe porównanie wersji (np. co minutę) na wypadek zgubionego komunikatu.
- **`isSecret`:** maskowanie w REST i panelu, wartość nigdy w logach; szyfrowania w bazie na razie nie ma.
- **Nie wszystko jest przenoszone:** połączenie z bazą, adresy Terracotty i ActiveMQ zostają w plikach. Do bazy trafiają tylko ustawienia zmieniane w locie.
- **Zasady:** nowe klasy w pakiecie `org.mercury` tam, gdzie to możliwe; zmiana API REST wymaga uzupełnienia kluczy `openapi-docs_*.properties`; zmiana schematu bazy idzie ze skryptami dla wszystkich dostawców.

## Etapy

1. **Interfejs, implementacja plikowa, fasada `LuceneProperty`** (bez bazy i panelu). Wymaga wydania `mercury-lib` i podbicia jej wersji w `mercury`. Na tym etapie można zrobić opcję B z obserwacji 262: właściwość `lucene.query.groupby.codefields` (lista pól indeksu) i bufor „porządek DocValues → wartość stored” w `GroupByFieldReader` z zabezpieczeniem próbkowym (stored czytane przy pierwszych 3 trafieniach na wartość; różnica wyłącza bufor dla pola).
2. **Encja, DDL, DAO, logika, implementacja z bazy, podmiana w `mercury-srv`, pamięć podręczna i powiadamianie JMS.**
3. **REST i panel GUI** (wzorce: `LoggerLevelsExtRest` i `loggers.jsp`, `WsClientAdminController`): przegląd i ustawianie pozycji, grupowanie po `category`, nadpisania per węzeł.
4. **Stopniowe przenoszenie istniejących właściwości** (najpierw `lucene.query.groupby.*` i `mercury.query.parallel.*`, dziś ustawianych przez `JAVA_OPTS`).

## Otwarte

- Potwierdzenie nazwy encji (`SystemSetting`).
- Termin założenia gałęzi `hgdb-272` (po zamknięciu 268 czy z `hgdb-268`).
- Skąd bierze się dostawca nazwy węzła dla interfejsu w `mercury-core` (parametr czy dostawca).

## Podpięcie do `MercuryConfig` (decyzja autora 2026-12-08)

- Nazwa encji `SystemSetting` (tabela `COM_SYSTEM_SETTINGS`) potwierdzona. Gałąź `hgdb-272` założona w `mercury` i `mercury-lib` (z `master` po merge 268).
- Dynamika wpinana w `MercuryConfig` (`mercury-lib/mercury-core`, 98 miejsc użycia `MercuryConfig.getInstance().get`): interfejs dostawcy w `pro.ibpm.mercury.config`, punkt podpięcia w `MercuryConfig`, domyślnie bez dostawcy (implementacja plikowa). `mercury-srv` rejestruje dostawcę z bazy Common (węzeł, potem `*`).
- **Kolejność:** dynamic -> `-D` -> plik. Dziś `MercuryConfig.get` czyta `-D` przed plikiem, więc dochodzi tylko dostawca na początku. `LuceneProperty` (dziś: nadpisanie, `lucene.properties`, `-D`) ma korzystać z `MercuryConfig` po `lucene.properties`.
- Uwagi: pola statyczne z cache w `MercuryConfig` (`getDateFormat` itd.) nie będą dynamiczne (w katalogu „wymaga restartu”); parametry połączenia z bazą nie mogą iść z dostawcy bazodanowego (dostawca zgłasza „niegotowy”); `getPropertyList()` ma maskować `isSecret`.

## Etap 1: stan (2026-12-08, gałąź `hgdb-272`, niezacommitowane)

- **`mercury-lib/mercury-core`:** `IConfigSetting` (nazwa, kategoria, `isSecret`, wartość), `IConfigValueProvider` (`find(name)`), w `MercuryConfig`: `setValueProvider`, `getDynamic`, `get` w kolejności dynamic -> `-D` -> plik (błąd dostawcy i brak wartości przechodzą do `-D`). Test `MercuryConfigDynamicTest` (4 testy) przechodzi.
- **`mercury/mercury-lucene-indexes-api`:** `LuceneProperty.get`: nadpisanie w procesie -> `MercuryConfig.getDynamic` -> `-D` -> `lucene.properties` (dotąd plik był przed `-D`). Wymaga nowego `mercury-core`, więc `mercury` skompiluje się dopiero po lokalnym wydaniu `mercury-lib` z tą zmianą.
- **Zostaje w etapie 1:** maskowanie `isSecret` w `MercuryConfig.getPropertyList()` (po wprowadzeniu encji), katalog ustawień (domyślne wartości, kategorie, „wymaga restartu”) i test `LuceneProperty` z dostawcą dynamicznym.

**Etap 1, ciąg dalszy (2026-12-08):** po wydaniu `mercury-lib` 3.0.4.37 moduły `mercury-lucene-indexes-api` i `mercury-lucene-indexes` kompilują się. Test `LucenePropertyTest` (kolejność: nadpisanie, dynamic, `-D`, plik; 2 testy) przechodzi. Do `.m2` skopiowano jar i pom encji `POSTGRESQL-3.0.4.37`, naprawiono pom `mercury-lib-3.0.4.37` (był ZIP) i odświeżono pom rodzica `mercury`.

**Etap 1: katalog ustawień (2026-12-08):** `mercury-core`: `SettingType`, `SettingDefinition` (nazwa, kategoria, typ, domyślna, zakres, `secret`, `restartRequired`, opis, `validate`), `ISettingDefinitionSource` i `SettingsCatalog` (zbiera źródła przez `ServiceLoader`, plik `META-INF/services/pro.ibpm.mercury.config.ISettingDefinitionSource` w każdym module); `MercurySettingDefinitions` (kategoria `Mercury`, 3 ustawienia). `mercury-lucene-indexes-api`: `LuceneSettingDefinitions` (kategoria `Lucene`, 12 ustawień zapytań). Test `SettingsCatalogTest` (3 testy) przechodzi. Klasy Lucene skompilują się po ponownym wydaniu `mercury-lib` 3.0.4.37. Brak wartości domyślnej `lucene.query.maxHits` w katalogu (do ustalenia z `LuceneConfig`).

## Etap 2: stan (2026-12-08, niezacommitowane, `mercury` jeszcze nie kompilowane)

- **`mercury-lib`:** encja `SystemSetting` (`mercury-entities`, `pro.ibpm.mercury.entities.common`, tabela `COM_SYSTEM_SETTINGS`: `ID`, `SETTING_NAME`, `CATEGORY`, `NODE_NAME` (domyślnie `*`), `IS_SECRET`, `SETTING_VALUE` (4000), `UPDATED_BY`, `UPDATED_AT`; unikalny indeks `(SETTING_NAME, NODE_NAME)`); implementuje `IConfigSetting`; `toString` maskuje wartość tajną. Kompiluje się.
- **`mercury/db/common/02_system_settings_{oracle,postgresql,mysql,mssql,hsql}.sql`:** DDL dla pięciu baz (PostgreSQL ma `hbm2ddl=none`, więc skrypt trzeba wykonać ręcznie na bazie common). Oracle: `VARCHAR2(4000 CHAR)` jest ograniczone do 4000 bajtów, więc wartość z wieloma znakami wielobajtowymi może się nie zmieścić.
- **`mercury-dao-api` / `mercury-dao`:** `ISystemSettingDAO` / `SystemSettingDAO` (`findByNameAndNode`, `findMaxId`).
- **`mercury-srv`:** `SystemSettingLogic` (dostawca dynamiczny rejestrowany w `MercuryConfig` w `@PostConstruct`; pamięć podręczna węzła: wiersz własnego węzła przed `*`; ponowna próba wczytania po błędzie co najmniej po 5 s; ochrona przed rekurencją; `save`/`remove` z walidacją przez `SettingsCatalog`, nazwa spoza katalogu jest odrzucana, publikacja zmiany po zatwierdzeniu transakcji); JMS: `SystemSettingChange`, `SystemSettingChangeNotifier`, `SystemSettingChangesSender/Listener/Receiver`, temat `VirtualTopic.mrc-system-setting-changes` w `JmsDestinations`. Testy: `SystemSettingLogicTest` (`resolve`), `JmsDestinationsTest` rozszerzony.
- **Zostaje:** kompilacja i testy po wydaniu `mercury-lib` z encją; wykonanie DDL na bazie testowej; maskowanie `isSecret` w `MercuryConfig.getPropertyList()`; test integracyjny na bazie (zapis, odczyt, komunikat JMS).

**Etap 2: weryfikacja (2026-12-08):** po wydaniu `mercury-lib` 3.0.4.39 `mercury` kompiluje się, `SystemSettingLogicTest` (3) i `JmsDestinationsTest` (4) przechodzą. Nowy test integracyjny `SystemSettingDbTest` (`SystemSettingDbScenario`, profil `scichy-test`, baza `mercury-common`, bez czyszczenia bazy) przechodzi: walidacja względem katalogu, wiersz innego węzła bez wpływu, `*`, wiersz własnego węzła przed `*`, zmiana bez duplikatu, usunięcie przywraca `*` i potem plik. Test wykrył błąd: bean implementujący interfejs i mający `@Transactional` dostaje proxy JDK, więc wstrzyknięcie po klasie w `SystemSettingChangesReceiver` nie działało; `SystemSettingLogic` nie implementuje już `IConfigValueProvider` (rejestruje `this::find`). Nie sprawdzono dostarczenia komunikatu JMS do drugiego węzła (zmiana lokalna przeładowuje pamięć podręczną bezpośrednio). DDL wykonano na `mercury-common` profilu testowego; baza dev Tomcata (JNDI) do sprawdzenia. Klucz `test.skip.package.SystemSettingDbTest=false` dopisany w `scichy-test`; do profilu `scichy` autor dopisuje sam (zalecane `true`).

**Etap 2: maskowanie `isSecret` (2026-12-08, `mercury-lib`, niezacommitowane):** `MercuryConfig.isSecret(name)` (tajne według katalogu `SettingsCatalog` albo dostawcy dynamicznego; błąd dostawcy = tajne), `MercuryConfig.SECRET_MASK` i `getMaskedPropertyList()` (kopia listy z zamaskowanymi wartościami, do panelu i dzienników). `getPropertyList()` zostaje z prawdziwymi wartościami, bo czyta ją budowa pamięci podręcznej (`CacheHelper`). Lista obejmuje klucze z pliku; ustawienia obecne tylko w bazie panel pokaże z `SystemSettingLogic.list`, maskując przez `isSecret`. Test `MercuryConfigDynamicTest` (6 testów) przechodzi. Wymaga ponownego wydania `mercury-lib` (3.0.4.39 albo nowy numer).

## Etap 3: REST i panel (2026-12-08, `mercury-ws-app`, niezacommitowane, kompiluje się, niesprawdzone w przeglądarce)

- **Zaplecze:** `SystemSettingsPanelController` (`/admin/settings/data`): `GET` zwraca katalog z nadpisaniami i wartością obowiązującą na węźle, który odpowiedział (`source`: `dynamic`, `system`, `file`, `default`, `unset`); `POST` zapisuje nadpisanie (`name`, `node`, `value`), `POST .../remove` usuwa. Rola `mrc-sysadmin` (`AdminAccess.checkSysAdmin`), nagłówek `X-Requested-With`, wartości tajne tylko jako maska. Ścieżka `/admin/settings/*` dopisana w `web.xml`.
- **Strona:** `/admin/settings` (`AdminPagesController`, `pages/admin/settings.jsp`): filtr kategorii, szukanie, „tylko nadpisane”, edycja (węzeł lub puste = `*`, wartość, pole hasła dla ustawień tajnych), usuwanie nadpisań, znacznik „wymaga restartu”. Link na stronie głównej (`index.jsp`).
- **Teksty:** `admin.settings.*` i `app.index.systemSettings` w `WebAppMsg_pl/en.properties` (de/es/fr/ko z łańcucha zapasowego pl, en; do uzupełnienia translatorem).
- **Do sprawdzenia po wdrożeniu na dev:** wygląd i działanie strony, test z dwoma węzłami (komunikat JMS), tabela `COM_SYSTEM_SETTINGS` w bazie common dev Tomcata, `help.path` w `mercury-ui-help.properties` (bez wpisu).

## Etap 4: migracja ustawień do katalogu (2026-12-08, częściowo, niezacommitowane)

- **`lucene.query.maxHits` był tylko plikowy:** `MLuceneIndexerSupport.getMaxHits` czytał `LuceneConfig` bezpośrednio, więc wartość z bazy i `-D` go nie dotyczyły. Teraz czyta `LuceneProperty.get` (dynamic → -D → plik). Zmiana kolejności: dotąd `-D` nie działało dla tego klucza.
- **Katalog Lucene:** dodane `lucene.reader.pool` i `lucene.reader.refreshMs` (czytane przy każdym użyciu przez `LuceneProperty`); razem 14 ustawień.
- **Nowe źródło `ServerSettingDefinitions` (mercury-srv, kategoria „Serwer”, 8 ustawień):** `mercury.case.update.lockTimeoutSeconds`, `mercury.typeCase.update.lockTimeoutSeconds`, `mercury.view.maxPageSize`, `mercury.ws.security.oauthClientId`, `mercury.ws.security.oauthClientSecret` (**secret**; czytany przy każdym żądaniu w `WsContextVerifier`), a z `restartRequired`: `mercury.actionWithReturn.timeout`, `mercury.cache.caseObject.shared.enabled`, `...shared.minCostMs`. Nazwy są literałami (stałe leżą w modułach, od których srv nie zależy); test `ServerSettingDefinitionsTest` (3) przechodzi.
- **Komentarze w `lucene.properties`** (integrations, mercury-srv, mercury-ws-server): „plik ma pierwszeństwo” zastąpione właściwą kolejnością. Kopie w katalogach testowych i `mercury-server` bez zmian.
- **Tłumaczenia panelu** (de/es/fr/ko) przygotował translator Gemini (`localizer.py translate`, walidacja bez błędów), dopisane do `WebAppMsg_*.properties`.
- **Nie zrobione (wymaga wydania mercury-lib):** wpisy „wymaga restartu” dla statycznych ustawień `mercury-core` (formaty dat/liczb, `mercury.lang`, `mercury.territory`, `mercury.timezone`, `cache.*`) i maskowanie kluczy tajnych w `getMaskedPropertyList` poza katalogiem.

### Domknięcie `mercury-lib` przed wydaniem (2026-12-08)

- **Katalog `Mercury`:** 11 ustawień czytanych raz i trzymanych w pamięci procesu, z `restartRequired`: `mercury.lang`, `mercury.territory`, `mercury.timezone`, `date.format.short/long/logger`, `mercury.logger.addDate`, `number.format.number/currency/currency.code/integer`. Domyślne z `MercuryConfigConst`. Test `SettingsCatalogTest.testStaticSettingsRequireRestart`.
- **Maskowanie spoza katalogu:** `MercuryConfig.isSecret` uznaje za tajne nazwy zawierające `password`, `passwd`, `secret` albo kończące się na `token` (np. hasła JDBC w plikach, których nie ma w katalogu); ustawienie z katalogu rozstrzyga samo. `isSecret(null)` zwraca `false`. Test `testSecretLookingNameOutsideCatalogIsMasked`.
- `cache.*`, `BQueryManager.*` itd. świadomie poza katalogiem (konfiguracja EhCache budowana ze wszystkich właściwości).

### Proaktywne wczytanie ustawień (2026-12-08)

`SystemSettingLogic.register()` po rejestracji dostawcy uruchamia daemonowy wątek `system-settings-loader`: wczytuje ustawienia z bazy zaraz po starcie i ponawia próbę do skutku (5 s, podwajane do 60 s), gdy baza jest niedostępna; kończy się po pierwszym udanym wczytaniu (także pustej tabeli) lub w `@PreDestroy`. Odczyt leniwy w `find` zostaje jako zapas. Powód: ustawienia mają być dostępne także wtedy, gdy nikt przed pierwszym użyciem nie zapytał o konfigurację. Test: `SystemSettingLogicTest.retryDelayGrowsAndIsCapped`; sam wątek niesprawdzony na działającym serwerze (log: `Loaded N setting(s) ... (start)`).

### Dwie instancje beana w jednej aplikacji (2026-12-08, log dev)

Log dev pokazał dwie rejestracje `SystemSettingLogic` w odstępie ok. 5,6 s w `mercury-ws-app` (oba razy `Loaded 1 setting(s) ... (start)`, czyli proaktywne wczytanie działa). Przyczyna: bean jest skanowany z `logic-context.xml`, a ten plik ładują co najmniej dwa konteksty (kontekst webowy i kontekst warstwy Logic budowany przez `LogicRegistry`); nie sprawdzono, który z nich jest którym. Skutek bez poprawki: osobne pamięci podręczne, dostawca w `MercuryConfig` = ostatnio zarejestrowana instancja, a zapis z panelu i komunikat JMS (kolejka wirtualnego tematu może trafić tylko do jednego odbiorcy) odświeżałyby niekoniecznie tę instancję. Poprawka: pamięć podręczna, czas ostatniej próby, blokada i wątek wczytujący są statyczne (wspólne dla aplikacji), wątek startuje raz, a `@PreDestroy` przerywa tylko wątek uruchomiony przez własną instancję.

### Wdrożenie na klaster i test (2026-12-08)

- **Wydanie:** mercury 3.0.4.83 (lib 3.0.4.41), `mercury-docker` podbity `set-versions.sh --srv 3.0.4.83 --lib 3.0.4.41` (14 plików; niezacommitowane). Pakiet `mercury-install-package-3.0.4.83.POSTGRESQL.20261208.zip` i obraz `ibpm/mercury:mercury-hgdb-3.0.4.83` wysłane do Nexusa (konto claude, hasło podane przez autora w rozmowie, nie zapisane).
- **DDL:** `com_system_settings` utworzona w bazie `mercury-common` na `mercury-cluster` (`02_system_settings_postgresql.sql`, 0 wierszy).
- **Wdrożenie:** `kubectl set image` node1 → node2 → node3, rollouty OK, bez `helm upgrade`. Log node1: `Loaded 0 setting(s) for node node1 (start)`.
- **Test propagacji (curl na NodePort 31444, sesja formularzowa `admin`, `?n=nodeX`):** zapis `mercury.view.maxPageSize=777` dla wszystkich węzłów na node1 był widoczny na node2 i node3 (`source=dynamic`, `effective=777`) po ok. 2 s (pierwszy odczyt po sondowaniu co 2 s); usunięcie nadpisania wróciło na node2 i node3 do wartości domyślnej 1000 w tym samym czasie. Komunikat JMS dociera więc do pozostałych węzłów.
