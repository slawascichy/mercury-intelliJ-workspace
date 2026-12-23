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
- **OpenLDAP (2026-12-17)**: obraz w dev i na Docker Hub był przestarzały (dev: z 2026-11-23, sprzed poprawki SIGTERM; Hub: z 2024-11-16; tag `ubuntu-24.04` nie zgadzał się z zawartością: Ubuntu 26.04). W `docker-openldap` (gałąź `hgdb-279`) przypięto bazę (`ARG UBUNTU_VERSION=26.04`) i opisano schemat tagu `<wersja slapd>-ubuntu-<wersja systemu>` (bez odniesień do Mercury). Zbudowano `scisoftware/openldap:2.6.13-ubuntu-26.04` (slapd 2.6.13, `docker stop` 1 s, kod 0, w logu `SIGTERM: zamykam slapd...`) i wysłano do dev. Referencje w `mercury-docker` (kompozycje, charty, README, `openldap-dev-start.sh`) zmienione na nowy tag; `build-and-push-images.sh` buduje obraz z `OPENLDAP_DIR` (domyślnie `../docker-openldap`, opcja `--only openldap`). Po uzupełnieniu danych PRD obraz wysłano też na Docker Hub (`scisoftware/openldap:2.6.13-ubuntu-26.04`) i przestawiono tag `latest` na ten sam obraz (stary tag `ubuntu-24.04` na Hubie wskazuje nadal obraz z 2024 r.).

### Smoke test, Nexus, charty, klaster (stan 2026-12-17, wieczór)

- **Smoke test** (`bin/release/smoke-test.sh --registry nexus.scisoftware.local:5000 --port-offset 10000 --data-root <katalog> --keep`) na świeżej kompozycji `compose279` (single-node, obrazy z dev): błędy=0 (REST, token OAuth, 401 bez tokenu, brak błędów w logach, Lucene). Skrypt sam generuje `SECURITY_TOKEN` w izolowanej kopii (wzorcowy `mercury-hgdb.env` ma go pusty; bez tokenu kontener kończy start błędem).
- **Poprawki znalezione w smoke teście**: (1) usunięto `ENV SECURITY_TOKEN=<wartość>` z `mercury-3.0/Dockerfile` (domyślny token w obrazie); (2) pierwszy start na pustej bazie zgłaszał `relation "igo_da_cases" does not exist` (`gl Case` przed utworzeniem schematu przez serwer): `mercury-cmd gl --skip-without-schema` sprawdza tabelę (`CommandLineFactory.defaultDbTableExists`, własne połączenie przed ładowaniem kontekstu) i przy jej braku zakłada pusty indeks (`createEmptyIndex`, `segments_1`), bo bez indeksu wyszukiwanie dawało `IndexNotFoundException`; `mercury-server.sh` używa tej opcji. Obraz dev: `scisoftware/mercury:mercury-hgdb-3.0.5.1`, digest `sha256:c9b87e78…`.
- **Nexus (`nexus.bojano.local` = `nexus.scisoftware.local`)**: push warstw padał z `timeout awaiting response headers`, bo blobstore `default` miał 86 MB wolnego (494 GB, ok. 193 GB nieskompaktowanych usuniętych blobów). Dodano zadanie ręczne „Admin - Compact blob store default (reczne)” (`blobstore.compact`, 0 dni), po uruchomieniu: 304 GB zajęte, 190 GB wolne. Duże repozytoria: `docker-hosted` 170 GB (193 obrazy, głównie inne projekty), `ai-models-raw` 117,6 GB; decyzja o czyszczeniu należy do autora.
- **Charty Helm** (`mercury-docker/charts`): nowe wartości `postgres.storage.type` (`pvc`|`hostPath`), `postgres.storage.hostPath`, `postgres.nodeSelector`, `postgres.extraArgs`; przy `hostPath` PV i PVC bazy nie powstają. Plik `mercury-three-node-cluster/values-klaster-testowy.yaml` odtwarza ustawienia klastra (hostPath `/var/lib/hgdb/postgres-db` na `k8s-worker4-ai`, rejestr `nexus.scisoftware.local:5000/scisoftware/`, sekret `nexus-registry`). `mercury-single-node/Chart.yaml`: `apiVersion: v2`. `helm lint` i `helm template` (helm 3.22.2, lokalnie, bez klastra) przechodzą; domyślne wartości dają ten sam manifest co przed zmianą.
- **Klaster `mercury-cluster`**: release helm `mercury`, rewizja 20 (chart appVersion 3.0.4.45), węzły na `3.0.4.90.2`, Postgres 17 na hostPath. Kopia zapasowa przed aktualizacją (`bin/release/k8s-backup-before-upgrade.sh`, dump w podzie na hostPath i przeniesienie na mastera): `/home/scichy/backup-mercury-db/upgrade-20261217-2051` (mercury-db 1,49 GB, pozostałe bazy, LDIF openldap, zasoby, historia helma, sumy zgodne; druga kopia dumpów na `k8s-worker4-ai:/var/lib/hgdb/postgres-db/backup-upgrade-20261217-2051`). Dump przez `kubectl exec` zrywał się (`i/o timeout`) dla 19 GB.
- **`helm upgrade`** (do wykonania przez autora, `--reset-then-reuse-values -f values-klaster-testowy.yaml`, najpierw `--dry-run=server`, bez `--atomic`): zmieni węzły na 3.0.5.1 i openldap na `2.6.13-ubuntu-26.04` (zgodność starych danych LDAP nie była sprawdzana).
- **Do zrobienia**: publikacja prd (pakiety `upload-packages.sh --env prd`, potem obrazy `build-and-push-images.sh --env prd --build-from prd`), kontrola kompozycji dwu- i trzywęzłowej (smoke test objął tylko single-node), Annex 1 Third Party Software w docusaurusie (en, pl) i sekcja o sterownikach JDBC, lokalne profile `scichy` z `RefFSContextFactory`, ✅ przy obserwacji 215 po publikacji.

### Aktualizacja klastra `mercury-cluster` (2026-12-22)

- **Wykonana** `helm upgrade mercury` (rewizja 20 → 21; `--reset-then-reuse-values -f values-klaster-testowy.yaml`, bez `--atomic`) z `helm` 3.22.2 zainstalowanego na masterze (`~/k8s-test/helm-20261222/bin/helm`, chart w `~/k8s-test/helm-20261222/`). Przed nią świeża kopia (`/home/scichy/backup-mercury-db/upgrade-20261222-1139`, sumy zgodne) i `--dry-run=server`.
- **Dry-run wykrył błąd chartu w zastosowaniu:** nowy wolumen `lucene-backup` brał ścieżkę domyślną (`/mnt/shared/...`), której serwer NFS (master, eksport `/srv/nfs/kubedata`) nie ma, więc węzły utknęłyby w `ContainerCreating`. Dodano `nfsVolumes.mercury.luceneBackup.path: /srv/nfs/kubedata/three-node/mercury-lucene-backup` do `values-klaster-testowy.yaml` i utworzono katalog na masterze (777). Przy kolejnych klastrach katalog trzeba założyć przed `helm upgrade`.
- **Wynik:** 12 podów `1/1 Running`, 0 restartów; węzły `scisoftware/mercury:mercury-hgdb-3.0.5.1`, openldap `2.6.13-ubuntu-26.04` (13 wpisów LDAP jak w kopii), PostgreSQL 17.11 na hostPath `k8s-worker4-ai` (21 992 610 spraw), `JAVA_OPTS` (`remote.percent=50`) zachowane, brak `ERROR`/`SEVERE` w logach węzłów, REST: `openapi.json` 200, token OAuth, `TypeCodeRest/findAll` 200 z tokenem i 401 bez, `CaseRest/searchByLuceneId` bez błędu, `lucene/backup` zapisywalny na node1–3.
- **Usunięte przez helm:** stary PV i PVC bazy (`mercurythreenode-postgres-db`, polityka `Retain`, dane NFS zostają), `Deployment` i `Service` `ehcache-node3` (nieobecne już w chartcie).
- **Profile lokalne** `scichy` i `scichy-test` (`mercury-lib`, `mercury-core-server`, `mercury-dao`) używają już `MemoryInitialContextFactory`; `mercury-cmis-client` ma `org.jnp.interfaces.NamingContextFactory` (poza zakresem 215).
- **Do sprzątnięcia:** kopie dumpów na `k8s-worker4-ai:/var/lib/hgdb/postgres-db/backup-upgrade-*` (17 i 22.12) oraz katalogi kopii na masterze (po akceptacji klastra).

### Publikacja prd (2026-12-22)

- **Pakiety**: autor wysłał 5 plików do prywatnego repozytorium raw `https://nexusrepo.scisoftware.pl/repository/mercury-docker-packages` (pakiet instalacyjny 3.0.5.1, Tomcat 9.0.123, JDK 17.0.21.1+2, ehcache-clustered 3.10.8, poi-toolkit 4.1.0.5) skryptem `bin/release/publish-packages-prd.sh` (dane z `registry_credentials.txt` albo pytanie; kontrola, że anonimowy odczyt jest zablokowany: HTTP 401). Pakiety nie mają być publiczne; publiczne są tylko obrazy. Skrypty działają w Cygwin (`native_path` w `registry-lib.sh` zamienia ścieżki dla natywnego `curl`).
- **Obrazy na Docker Hub** (przestrzeń `scisoftware`, publiczne, anonimowy odczyt manifestów: HTTP 200): `mercury:mercury-hgdb-3.0.5.1`, `mercury-lb:mercury-hgdb-3.0`, `postgres:mercury-hgdb-3.0-17`, `activemq:mercury-hgdb-3.0-5.19.12`, `ehcache:mercury-hgdb-3.0-3.10.8`, `poi-server:mercury-hgdb-3.0-4.1.0.5`; `openldap:2.6.13-ubuntu-26.04` był wysłany wcześniej. Wysłano **te same obrazy**, które przeszły test na klastrze (`--no-build`; digesty zgodne z działającymi podami). Budowa z chronionego prd nie jest możliwa, bo Dockerfile'e pobierają pakiety `curl`-em bez logowania, dlatego publiczne Dockerfile'e można zbudować tylko w sieci z dostępem do pakietów. `poi-server` wymagał kilku prób (`timeout awaiting response headers` na łączu do Docker Hub).
- **Opisy repozytoriów Docker Hub** (Repository overview): `README-DOCKERHUB.md` w katalogach `activemq`, `ehcache`, `poi-server`, `postgresql`, `openldap`, `mercury-lb`, `mercury-3.0` w `mercury-docker`, zweryfikowane z Dockerfile'ami i obrazami (bazy: Temurin 17 UBI 9 dla ActiveMQ i Ehcache, Temurin 8 UBI 9 dla poi-server, AlmaLinux 9 dla serwera i load balancera, Ubuntu 26.04 dla OpenLDAP; wersje, porty, zmienne, wolumeny); autor wkleja je ręcznie do Docker Hub. Adres projektu w linkach: `https://github.com/SciSoftwareSlawomirCichy/mercury-docker` (publiczny od 2026-12-22).
- **Obserwacja 215**: ✅ 2026-12-22 (pakiet bez sterowników własnościowych; w pakiecie tylko `postgresql-42.7.14.jar`).
- **Zostaje**: PR i merge `hgdb-279` w docusaurusie (dokumentacja zrobiona 2026-12-22, zob. „Dokumentacja docusaurus”); commit, PR i merge gałęzi `hgdb-279-compose-tag` w `docker-openldap` (po stronie autora); PR i merge `hgdb-279` po stronie autora.
- **Sprzątanie po wydaniu (2026-12-22)**: usunięto projekt `compose279` (kontenery, wolumeny, sieć; `docker compose -p compose279 down -v`) i jego katalog danych `D:\mercury-compose279` (94 MB); inne projekty Dockera i `D:\mercury` bez zmian. Usunięto duplikaty dumpów z `k8s-worker4-ai:/var/lib/hgdb/postgres-db/backup-upgrade-*` (po 1,5 GB; pliki należały do użytkownika `postgres`, więc usunięte z poziomu poda bazy; `pgdata` nietknięte, 21 992 610 spraw w `mercury-db`, wszystkie pody `Running`). Pełne kopie z sumami SHA-256 (0 niezgodności) zostają na masterze: `~/backup-mercury-db/upgrade-20261217-2051` i `upgrade-20261222-1139` (po 1,5 GB, na masterze wolne 45 GB); do usunięcia po uznaniu aktualizacji za ostateczną.
- **openldap, sprzątanie tagu (2026-12-22)**: usunięto z Docker Hub tag `scisoftware/openldap:ubuntu-24.04` (stary obraz z 2024-11-16, digest `26b857f7cdaf`; zgodnie z poleceniem autora, API Docker Hub, HTTP 204). Zostają `latest` i `2.6.13-ubuntu-26.04` (digest `86e0ca8c372c`). W repozytorium `docker-openldap` na nowej gałęzi `hgdb-279-compose-tag` (z `main`, niezatwierdzona) zmieniono obraz w czterech plikach (`docker-compose.yml`, `docker-compose-with-ldapui.yml`, `docker-compose-with-osixia.yml`, `docker-compose-with-phpldapadmin.yml`) na `scisoftware/openldap:2.6.13-ubuntu-26.04`; po jednej linii w pliku, EOL zgodny z indeksem.
- **Kopie zapasowe usunięte (2026-12-22, na polecenie autora)**: na masterze `~/backup-mercury-db/upgrade-20261217-2051` i `upgrade-20261222-1139` (dumpy baz, `resources.yaml` z hasłami i tokenem klastra, LDIF-y, `SHA256SUMS`); wolne miejsce na masterze 48 GB. Zostały tylko stare `schema-*.sql` (nie moje). Kopii bazy po aktualizacji do 3.0.5.1 już nie ma, więc cofnięcie wymagałoby nowego dumpu z obecnego stanu.
- **Smoke test kompozycji trójwęzłowej (2026-12-22)**: `bin/release/smoke-test.sh --compose mercury-three-node-cluster --port-offset 10000 --data-root /d/mercury-smoke3` na lokalnych obrazach (tych samych co na Docker Hub): **0 błędów**. Sprawdzone: kontenery działają, `openapi.json` bez tokenu 200, token OAuth, usługa REST 200 z tokenem i 401 bez, heartbeaty trzech węzłów (wstawione/odebrane 37/37, 24/24, 23/23), brak błędów krytycznych w logach i błędów zasobów Terracotty; CMIS Basic pominięty (brak klienta OAuth w `.env`). Po teście kontenery i katalog danych usunięte. Dwa błędy skryptu, znalezione i poprawione: (1) domyślny adres bazowy zakładał port 8080 + przesunięcie, a trójwęzłowa publikuje węzeł 1 na 28080; teraz port jest ustalany po starcie z `docker compose port mercury-node1 8080`; (2) kontrola heartbeatów pytała konsolę ActiveMQ z hosta, a ta (`InetAccessHandler`, zadanie 260) przyjmuje tylko loopback, więc zgłaszała fałszywe błędy dla wszystkich węzłów; teraz pyta z wnętrza kontenera `activemq`. Uwaga: port z wartością ze zmiennej (`${HGDB_URL_PORT}:443`, load balancer 1443) nie jest przesuwany przez `--port-offset`.
- **Smoke test kompozycji dwuwęzłowej (2026-12-22)**: `bin/release/smoke-test.sh --compose mercury-two-node-cluster --port-offset 10000 --data-root /d/mercury-smoke2` na lokalnych obrazach: **0 błędów**. Port węzła 1 wykryty automatycznie (18080). Sprawdzone: kontenery, `openapi.json` bez tokenu 200, token OAuth, REST 200 z tokenem i 401 bez, heartbeaty obu węzłów (wstawione/odebrane 27/27 i 16/16), brak błędów krytycznych w logach i błędów zasobów Terracotty; CMIS Basic pominięty (brak klienta OAuth w `.env`). Kontenery i dane testu usunięte. Wszystkie trzy kompozycje (jedno-, dwu- i trzywęzłowa) przeszły smoke test na obrazach 3.0.5.1.

### Dokumentacja docusaurus (2026-12-22, gałąź `hgdb-279`, niezatwierdzona)

- **Poprawki (en i pl)**: `Kubernetes_installation.mdx` (obrazy `scisoftware/` zamiast `ibpm/`, brak sekretu `docker-hub`, `hgdbTag` 3.0.5.1, openldap `2.6.13-ubuntu-26.04`, POI Server na Javie 8), `PostgreSQL_upgrade.mdx` (`scisoftware/postgres:mercury-hgdb-3.0-17`), `Cluster_sessions.mdx` (`scisoftware/mercury`), `003_Architecture/index.mdx` (Ehcache 3.10).
- **Nowa strona** `005_Configuration/Docker_images.mdx` (en, pl): 7 obrazów (trial), pakiety w prywatnym `nexusrepo.scisoftware.pl`, artefakty Maven `io.hgdb.mercury:mercury-entities:<BAZA>-3.0.5.1`, dostęp przez `info@scisoftware.pl` z prefiksem `[HgDB 3.0]`, własny obraz. Wpisy w `005_Configuration/index.mdx`.
- **Sekcja „JDBC drivers”** na końcu `Database_connections.mdx` (en, pl): w pakiecie tylko PostgreSQL, sterowniki Oracle, MSSQL i MySQL od producenta do `jdbcdrivers`.
- **Annex 1** (`tech/003_Licenses`, en i pl; istniał, moja wcześniejsza propozycja błędnie twierdziła, że go nie ma): tabela obrazów (Temurin 8 dla POI Server, OpenLDAP 2.6.13/Ubuntu 26.04), usunięte sterowniki Oracle/Microsoft/MySQL i `fscontext`/`providerutil`, nowa sekcja JDBC, poprawione liczniki. Licencja Terracotty (Terracotta Public License 2.0) była już w Annexie. Lista bibliotek Java nie została odświeżona (obserwacja 271).
- **Sprawdzenie**: wszystkie zmienione pliki `.mdx` kompilują się (`tools/licencje/chk-mdx.mjs`); pełny `docusaurus build` nie był uruchamiany.

### Blog i dokumentacja REST API (2026-12-23, gałąź `hgdb-279`)

- **Blog**: 48 nowych wpisów (en i pl) w `blog/` i `i18n/pl/docusaurus-plugin-content-blog/`, w chronologii zdarzeń (od 2026-10-18 do 2026-12-17), z tagami serii (`lucene-queries`, `measure-first`, `concurrency`, `hibernate`, `cluster`, `platform`, `api`) i tematów. Tagi są w `blog/tags.yml` i w `tags.yml` wersji pl. Lista tematów i status: `lista-artykulow-blogowych.md`.
- **Przegląd**: wpisy sprawdzono ze źródłami (zadania, obserwacje, podsumowania); usunięto zdania bez pokrycia (szczegóły diagnostyki, które nie były w źródłach), odwołania do treści spoza wpisu i nazwy wewnętrzne. Wpis o imporcie 22 mln spraw (`2026-12-06-Importing-22-million-cases-from-25-hours-to-5-4`) napisano od nowa na podstawie serii `docs/2026-*-przebieg-importu-22-mln.md`, z sześcioma wykresami w `static/img/blog/import-22m/`.
- **A1**: zrzut wątków węzła 2 istniał (linie 449 i 450 w `TypeCaseLogic.update`). Sprzeczne zdanie w `docs/procedura-masowy-import-i-indeks-lucene.md` poprawiono.
- **REST API w docusaurusie**: strona `/rest-api` (Scalar) czyta `static/openapi/openapi_en.json` i `openapi_pl.json`. Te pliki nie miały kontrolerów `*ExtRest`, które serwer dokleja do specyfikacji w czasie działania (`ExtRestOpenApi`). Dodano 10 kontrolerów: 55 ścieżek i 33 schematy, bez zmiany istniejących wpisów.
- **Generowanie offline**: klasa `ExtRestOpenApiExport` (`mercury-ws-app/src/test/java/org/mercury/rest/server/actions/`, tylko źródła testowe) robi to samo co serwer: czyta statyczną specyfikację z zasobów, znajduje kontrolery w classpath i stosuje `ExtRestOpenApi.apply` z katalogiem tłumaczeń języka. Wymaga Javy 17.
- **`mercury/install.sh`**: nowa funkcja `exportOpenApi` (wywołana w `installLibs` przed `versions:revert`) zapisuje pliki do `mercury-server/target/openapi/`; przy ustawionym `DOCS_OPENAPI_DIR` kopiuje je do docusaurusa. Błąd kroku nie przerywa instalacji. Funkcję sprawdzono osobno (pliki identyczne z tymi w docusaurusie); pełnego `install.sh` nie uruchamiano.
- **Interfejs strony**: przyciski zwijania paneli używają `translate()` (klucze `hgdb.rail.*` w `i18n/pl/code.json`).
- **Sprawdzenie**: `npm run build` (en i pl) przechodzi bez ostrzeżeń. Nie sprawdzono w przeglądarce linków `/rest-api?target=...` (przewijanie Scalara do sekcji).
