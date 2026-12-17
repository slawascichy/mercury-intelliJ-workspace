# [279] Wydanie 3.0.5.1

Pod-zadanie do zadania [211](https://github.com/slawascichy/hgdb/issues/211) 
https://github.com/slawascichy/hgdb/issues/279

- Artykuły o testerach (en, pl): czekają na Twój przegląd. Publikacja docusaurus-hgdb ma iść razem z wydaniem, potem 
sprawdzam linki pomocy testerów.
- 211b: wydanie ostateczne, czyli obrazy, kompozycje i chart.
- Materiał dla klientów: zmiany-od-2022-dla-klientow.md, mapa-demo-3-0-5-1.md, migracja-z-3-0-1-na-3-0-5.md.
- Obserwacja 260 (rola runnera, mercury-cmd w osobnym podzie): decyzja z 9.12 to „przemyśleć”. Wymaga rozmowy, nie kodu.
- Obserwacja 215 - zostaje tylko biblioteka postgresql, pozostałe usunąć, dodac do dokumentacji skąd można ściągnąć 
  sterowniki od innych dostawców. Chodzi o to by nie być posądzonym o dystrybucję sterowników, które nie są open-source. 

Wydanie zawiera kroki:
- mercury-lib: wydanie 3.0.5.1, zmiana major version z 3.0.4-SNAPSHOT na 3.0.5-SNAPSHOT
- mercury: snapshoty zainstalowane (3.0.5-SNAPSHOT) (`mvn clean install -Dmaven.test.skip`)
- mercury: zmiana zależności do mercury-lib wydanie 3.0.5.1, zmiana major version z 3.0.4-SNAPSHOT na 3.0.5-SNAPSHOT
- hgdb-client-open: wydanie 3.5.1.1.1 (zmiana zależności do mercury-lib oraz mercury)
- mercury-cmd: wydanie 3.1.5.1 (zmiana zależności do mercury-lib, mercury oraz hgdb-client-open)

Chodzi o to by release trafił do publicznych repozytoriów, a nie tylko do lokalnego nexus'a.
- przebuduj obrazy z nowymi build'ami wypchnij do nexus'a lokalnego
- przebuduj obrazy z nowymi build'ami wypchnij do nexus'a wypchnij do https://nexusrepo.scisoftware.pl/
- przebuduj obrazy z nowymi build'ami wypchnij do nexus'a wypchnij do dockerhub'a scisoftwarepl

## Obserwacja 215: sterowniki JDBC i JNDI (stan 2026-12-15, gałąź hgdb-279)

Decyzja autora: `fscontext` i `providerutil` wylatują z projektu, jeżeli da się zastąpić ich funkcję. Zastępnik: własny kontekst JNDI w pamięci.

**mercury-lib**
- Nowa klasa `org.mercury.jndi.MemoryInitialContextFactory` (mercury-core, obok `JndiFactory`): wspólna dla procesu mapa powiązań, zachowanie jak kontekst plikowy (`Referenceable` zapisywany jako `Reference`, odtwarzany fabryką z referencji, np. `TObjectReference`/`TFactory`). `java.naming.provider.url` ignorowany. Test: `MemoryInitialContextFactoryTest` (5 testów, zielone).
- `pom.xml`: usunięte zależności i właściwości `fscontext`, `providerutil`; 4 pliki `test*.properties` (jenkins, scichy/test-mercury, test.properties) wskazują nową fabrykę.

**mercury** (testy, scope test)
- `pom.xml`: usunięte zależności; w 60 plikach testowych (konteksty `Ejb*`/`Srv*`/`WsServer*`/`MockScenario*`/`AuthTest`, `test-mercury*.properties`, `commandLine.properties` jenkins) fabryka zamieniona na `org.mercury.jndi.MemoryInitialContextFactory`.
- Serwer (Tomcat) nie korzysta z `fscontext` (w `mercury.properties` obrazu fabryka jest zakomentowana).

**mercury-cmd**
- Usunięte: zależności w `pom.xml` i `mercury-srv-cmd/pom.xml`, pliki `mercury-install-package/libExt/fscontext-*.jar` i `providerutil-*.jar`, kopiowanie `libExt` w `build-installation.xml`, katalog `JNDI-Directory`, linie `schelper.naming.provider.url` w `commandLine.properties`.
- `CommandLineHelper`: domyślna fabryka `org.mercury.jndi.MemoryInitialContextFactory`.
- Sterowniki: z `mercury-srv-cmd` usunięte zależności `ojdbc6` i `mysql-connector-java`. `CommandLineFactory` tworzy źródła Oracle/MySQL/MSSQL przez `BasicDataSource` z nazwą klasy sterownika (bez zależności kompilacji; MySQL: `com.mysql.cj.jdbc.Driver`). Nie sprawdzone na Oracle i MySQL (brak sterowników i baz).
- `build-installation.xml`: po skopiowaniu z serwera dev usuwa sterowniki Oracle/MySQL/MSSQL/jTDS z `lib` i `jdbcdrivers`, a cel `verify` (krok 5a) przerywa budowanie, gdy w pakiecie jest cokolwiek poza `postgresql-*.jar`. Do `jdbcdrivers` trafia `README.txt` (skąd pobrać sterowniki, gdzie je położyć).

**mercury-docker**: `Dockerfile` bez `JNDI-Directory`, `commandLine.properties` z nową fabryką.

**Zostaje do zrobienia**
- Wydanie `mercury-lib` 3.0.5.1 (bez niego mercury i mercury-cmd nie zobaczą nowej klasy), potem testy modułów z JNDI w `mercury` i uruchomienie CLI (`index-backup`) w podzie.
- Profile lokalne (`.gitignore`) do ręcznej zmiany: `mercury-lib/mercury-core/.../scichy/test.properties`, `scichy` i `scichy-test` w modułach `mercury` (fabryka `com.sun.jndi.fscontext.RefFSContextFactory` → `org.mercury.jndi.MemoryInitialContextFactory`).
- Zależności testowe `ojdbc6`, `mysql-connector-java`, `mssql-jdbc` w `mercury-lib` i `mercury` (scope test, do pakietu nie trafiają): decyzja autora, zostawić czy usunąć razem z testami dialektów.
- Dokumentacja (docusaurus): załącznik „Annex 1 Third Party Software” (en, pl) wymienia sterowniki Oracle, Microsoft i MySQL jako dostarczane w `jdbcdrivers`; poprawić i dopisać sekcję, skąd pobrać sterowniki.
- Obserwacja 215 oznaczę ✅ po wydaniu i weryfikacji.

### Stan 2026-12-17 (po lokalnych wydaniach)

**Zrobione**
- Lokalne wydania (autor): `mercury-lib` 3.0.5.1, `mercury` 3.0.5.1, `hgdb-client-open` 3.5.1.1.1, `mercury-cmd` 3.1.5.1; zmiany zatwierdzone.
- Testy z pamięciową fabryką JNDI: `MemoryInitialContextFactoryTest` (5), `WsServerTest` (5, w tym `testMERC_0168_Scenarios`), `mercury-dao` (19) i `mercury-mock` (2) bez błędów; `SrvTest` przechodzi (autor).
- `SrvTest` wykrył osobny błąd testów: `MERC_0168_Scenarios` i `MrcTypeGeneratorScenario` podmieniały `EntityManager` w singletonach sekretarzy typów i nie przywracały go po zamknięciu (kolejny scenariusz kończył się „Session/EntityManager is closed”). Naprawione: `getEm()` w `ICaseTypesSecretaryAction` i `IDocumentTypesSecretaryAction`, przywracanie w `finallyAction`.
- Pakiet instalacyjny `mercury-install-package-3.0.5.1` (zip `...POSTGRESQL.20261217.zip`) zbudowany, `verify` (w tym 5a) przechodzi. Sprawdzone osobno: `jdbcdrivers` ma tylko `postgresql-42.7.14.jar` i `README.txt`; w `lib`, `libExt`, `lib20`, `jdbcdrivers`, czterech WAR-ach i zipie nie ma sterowników Oracle/MySQL/MSSQL/jTDS ani `fscontext`/`providerutil`; `commandLine.properties` ma `MemoryInitialContextFactory`.
- Zależności testowe `ojdbc6`, `mysql-connector-java`, `mssql-jdbc`: decyzja autora, zostają (scope test).

**Zostaje do zrobienia**
- Test CLI (`index-backup`) z pakietu 3.0.5.1 (wymaga bazy i Terracotty uruchomionych przez autora).
- Obrazy Docker z wydanych wersji i konfiguracja rejestrów (czeka na odpowiedzi autora); skrypty publikacji przygotuję, uruchamia autor.
- Profile lokalne (`.gitignore`) z `RefFSContextFactory`: `mercury-lib/.../scichy/test.properties` i profile `scichy` w `mercury`.
- Dokumentacja (docusaurus): „Annex 1 Third Party Software” (en, pl) i sekcja, skąd pobrać sterowniki.
- Obserwacja 215 oznaczę ✅ po wydaniu i weryfikacji.

**Uwaga o `.m2`**: po `install` rodzica POM-y `mercury-lib-3.0.5.1` i `hgdb-client-open-3.5.1.1.1` w `D:\workspace\.m2` bywają archiwami ZIP (błąd „Non-parseable POM”); naprawa: wypakować `META-INF/maven/io.hgdb.mercury/<artefakt>/pom.xml` nad plik `.pom`.

### Obrazy i rejestry (stan 2026-12-17)

- **Test CLI** z pakietu 3.0.5.1 wykrył błąd: `command-local-context.xml` (mercury-srv-cmd) pobierał `${schelper.naming.provider.url}`, którego już nie ma w `commandLine.properties`. Naprawione (usunięta właściwość `java.naming.provider.url`), autor wydał mercury-cmd 3.1.5.1 ponownie; pakiet zip 3.0.5.1 ma poprawkę. `jdbc-test` i `validate-entities Case` na pamięciowym JNDI przechodzą (baza `mercury-db-test`).
- **Dane rejestrów**: plik `mercury-docker/registry_credentials.txt` (w `.gitignore`; wzór `registry_credentials_example.txt`), klucze `HGDB_REGISTRY_<DEV|PRD>_{NAMESPACE,DOCKER,DOCKER_USER,DOCKER_PASSWORD,PACKAGES,PACKAGES_USER,PACKAGES_PASSWORD}`. DEV: Nexus wewnętrzny (`nexus.scisoftware.local:5000`, pakiety `:8081/repository/mercury-docker-packages`); PRD: Docker Hub (`docker.io/`, przestrzeń `scisoftware`) i pakiety `nexusrepo.scisoftware.pl/repository/mercury-docker-packages`.
- **Skrypty** (`mercury-docker/bin/release`): `registry-lib.sh` (odczyt pliku wiersz po wierszu), `build-and-push-images.sh --env dev|prd [--build-from dev|prd] [--all]` (budowa raz, wysyłka do wybranego rejestru; prd po dev: `--env prd --no-build`), `upload-packages.sh --env dev|prd`. Wysyłki prd uruchamia autor.
- **Nazwy i znaczniki**: `<przestrzeń>/<obraz>`; serwer `mercury-hgdb-<wersja>`, pomocnicze `mercury-hgdb-3.0-<wersja produktu>` (postgres `17`, activemq `5.19.12`, ehcache `3.10.8`, poi-server `4.1.0.5`; mercury-lb `mercury-hgdb-3.0`). Kompozycje, charty (`image.registry: scisoftware/`, nowe `postgresTag`, `poiServerTag`) i README zaktualizowane; domyślny `PACKAGES_URL` w Dockerfile'ach to publiczne repozytorium raw. `HGDB_VERSION` = `3.0.5.1.POSTGRESQL.20261217`.
- **Stan (2026-12-17, wieczór)**: po restarcie Nexusa wysłano pakiet instalacyjny 3.0.5.1 do dev (`upload-packages.sh --env dev`; skrypt ma pauzę i kończy się kodem 3 po błędzie HTTP 429) i zbudowano oraz wysłano obrazy dev (`build-and-push-images.sh --env dev --all`, kod 0): `scisoftware/mercury:mercury-hgdb-3.0.5.1`, `mercury-lb:mercury-hgdb-3.0`, `postgres:mercury-hgdb-3.0-17`, `activemq:mercury-hgdb-3.0-5.19.12`, `ehcache:mercury-hgdb-3.0-3.10.8`, `poi-server:mercury-hgdb-3.0-4.1.0.5`, `openldap:ubuntu-24.04` (kopia z Docker Hub). Katalog rejestru potwierdza te tagi.
- **Nieprzetestowane**: charty Helm (brak `helm` lokalnie; `helm template` na k8s-master), publikacja prd.
- **OpenLDAP (2026-12-17)**: obraz w dev i na Docker Hub był przestarzały (dev: z 2026-11-23, sprzed poprawki SIGTERM; Hub: z 2024-11-16; tag `ubuntu-24.04` nie zgadzał się z zawartością: Ubuntu 26.04). W `docker-openldap` (gałąź `hgdb-279`) przypięto bazę (`ARG UBUNTU_VERSION=26.04`) i opisano schemat tagu `<wersja slapd>-ubuntu-<wersja systemu>` (bez odniesień do Mercury). Zbudowano `scisoftware/openldap:2.6.13-ubuntu-26.04` (slapd 2.6.13, `docker stop` 1 s, kod 0, w logu `SIGTERM: zamykam slapd...`) i wysłano do dev. Referencje w `mercury-docker` (kompozycje, charty, README, `openldap-dev-start.sh`) zmienione na nowy tag; `build-and-push-images.sh` buduje obraz z `OPENLDAP_DIR` (domyślnie `../docker-openldap`, opcja `--only openldap`). Wysyłka na Docker Hub nie powiodła się: logowanie odrzucone (`PRD_DOCKER_USER`/`PRD_DOCKER_PASSWORD` w `registry_credentials.txt` wyglądają na wartości przykładowe); do powtórzenia: `build-and-push-images.sh --env prd --all --only openldap --no-build`.

