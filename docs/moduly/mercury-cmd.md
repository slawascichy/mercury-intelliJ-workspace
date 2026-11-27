# mercury-cmd – narzędzia linii komend

| | |
|---|---|
| Lokalizacja | `D:\workspace\git\mercury-cmd` |
| GAV | `io.hgdb.mercury:mercury-cmd:3.1.4-SNAPSHOT` (pom) |
| Java | 17 |
| Opis z POM | System uniwersalnego źródła danych. |

Narzędzia administracyjne serwera Mercury DB: polecenia CLI, transfer danych między
instancjami, testy wydajności i pakiet instalacyjny serwera. Moduły mają GAV
`io.hgdb.mercury:<moduł>:3.1.4-SNAPSHOT`.

Projekt korzysta z wydanych wersji pozostałych repozytoriów, a nie z bieżących snapshotów:
`mercury.lib.version=3.0.4.28` (`mercury-lib`), `mercury.srv.version=3.0.4.45` (serwer i wersja pakietu), `hgdb-client.version=3.4.28.45` (stan 2026-11-25, zadanie 191; 2026-11-13 było 3.0.4.24, 3.0.4.25 i 3.1.4.20; 2026-10-28 było 3.0.4.18, 3.0.4.10 i 3.1.4.19; wcześniej jedna właściwość `mercury.static.version=3.0.3.2.12` dla serwera i `mercury-lib`).

## Moduły

| Moduł | Typ | Pliki Java (main / test) | Główne pakiety | Opis |
|---|---|---|---|---|
| `mercury-srv-cmd` | jar | 28 / 1 | `org.mercury.cmd`, `org.mercury.cmd.commands`, `pro.ibpm.mercury.cmd`, `org.mercury.cmd.config` | Polecenia CLI serwera (`org.mercury.cmd.MercuryCmd`, picocli 4.7.7; zadanie hgdb-utils 11, etap 1). Działa lokalnie, na bibliotekach serwera (`command-local-context.xml`), albo zdalnie, przez klienta (`command-remote-context.xml`). |
| `mercury-transfer` | jar | 5 / 3 | `org.mercury.transfer.cmd` | Kopiuje dane wybranego typu między dwiema instancjami Mercury DB, wielowątkowo (`TransferThread`). |
| `mercury-benchmark` | jar | 1 / 6 | `org.mercury.benchmark` | Testy wydajności. Właściwy kod jest w testach (`BenchmarkTest`, `SequenceTest`, wątki wyszukiwania Lucene). `App.java` to szablon „Hello world”. |
| `mercury-install-package` | pom | – | – | Buduje pakiet instalacyjny serwera (`maven-antrun-plugin`, `build-installation.xml`). |

### Polecenia `mercury-srv-cmd`

Polecenia to podpolecenia picocli (`mercury-cmd <polecenie> [opcje]`, pomoc `--help`, język pomocy: opcja `--lang`, potem zmienne `LC_ALL`/`LC_MESSAGES`/`LANG`, potem JVM; en, pl, de, es, fr, ko,
pakiet zasobów `org/mercury/cmd/CmdMessages*.properties`). Dawne flagi (`-ep`, `-gl`, ...) zastąpiły podpolecenia bez myślnika.

| Polecenie (alias) | Akcja | Opis |
|---|---|---|
| `encode-password` (`ep`) | `EncodePasswordAction` | Kodowanie hasła do plików konfiguracyjnych. |
| `sync-types` (`ts`) | `TypesSynchronization` | Synchronizacja typów dokumentów z repozytorium (wymaga integracji CMIS). |
| `generate-lucene` (`gl`) | `GenerateLuceneAction` | Generowanie indeksu Lucene dla encji `Case` albo `GroupCase`, opcja `--threads`. |
| `reindex-cases` (`ric`) | `ReindexCaseAction` | Ponowne indeksowanie spraw w zakresie numerów SCN. |
| `validate-entities` (`vl`) | `GenerateLuceneAction` (walidacja) | Walidacja encji o podanej nazwie, opcja `--threads`. |
| `reload-predefined` (`rpd`) | `ReloadPredefinedParamDefinitionsAction` | Przeładowanie predefiniowanych definicji parametrów. |
| `jdbc-test` (`jdbctest`) | `JdbcConnectionAction` | Test połączenia z bazą SQL. |
| `lucene-calibration` (`lc`) | `LuceneCalibrationAction` | Kalibracja `lucene.query.cost.childFirstRatio` i `probeLimit` na indeksie węzła (zadanie 209): zapytania z pliku i/lub z generatora, tylko odczyt indeksu, raport i fragment `lucene.properties` bez zmiany konfiguracji. |

Polecenia `index-backup` (`ib`), `index-restore` (`ir`, opcja `--backup-id`) i `index-backups` (`ibs`) są pośrednikiem do usługi REST `LuceneIndexBackupExtRest` serwera (token OAuth, zakres `mrc-sysadmin`, opcje `--user`, `--passwd`, `--node`, `--url`; `client_id` i `client_secret` z `commandLine.properties`: `mercury.cmd.rest.*`). Kopię i odtwarzanie wykonuje serwer; szczegóły w `README.md` modułu. Do tej samej usługi należą polecenia `index-hold` (`ih`) i `index-release` (`irl`) (metody `startHold` i `stopHold`): wstrzymanie indeksowania spraw na węźle na czas masowego importu (zadanie 257). Procedura: `index-hold` na każdym węźle, import, `generate-lucene Case` na lokalnym dysku, kopia indeksu na węzły, `index-release`; opis w artykule docusaurus „Lucene index backup”.

Skrypty wywołujące narzędzie (`mercury-server.sh` w `mercury-docker`) używają `ep` i `gl`; komunikaty `Operation finished ...` i `Please press 'Ctrl+C' ...` są niezmienne, bo skrypty filtrują nimi wynik. `mercury-transfer` ma osobny program `org.mercury.transfer.cmd.TransferCmd` (picocli, opcje `-t`, `-s`, `-q`, `--config`, `--lang`; pakiet zasobów `org/mercury/transfer/cmd/TransferMessages*.properties` w sześciu językach).

### Zawartość pakietu instalacyjnego

| Katalog | Zawartość |
|---|---|
| `src/main/bin` | `startup.sh`, `shutdown.sh`, `mercury-server.sh`, `mercury-cmd.sh`, `mercury-transfer.sh`, `mercury-ports.sh` |
| `src/main/config` | Konfiguracja CLI i transferu, logowanie (`logback.xml`), komunikaty i etykiety w sześciu językach (pl, en, de, es, fr, ko) |
| `src/main/scripts` | Skrypty SQL: inicjalizacja baz Mercury, ActiveMQ i LDAP, role i użytkownicy, schematy LDAP (DB2, MySQL, Oracle, PostgreSQL), migracje do 2.0 i z 2.0 do 3.0 |
| `src/main/installableApps` | `setwebconf.sh` |
| `bin/` | Apache Tomcat 8.5.14 i 9.0.123 oraz instalatory JDK 8 (u112 Windows, u131 Linux) |
| `releases/` | Zbudowane pakiety, np. `mercury-install-package-3.0.3.2.11.POSTGRESQL.20221006.zip` |
| `system-config-sample/linux` | Przykładowa konfiguracja systemu |
| `libExt/` (źródło w module) | `fscontext`, `providerutil` (JNDI w systemie plików) |
| `libExt/` (dokładane przy budowaniu pakietu) | `mercury-srv-cmd`, `mercury-transfer`, `hgdb-ws-client-cxf`, `hgdb-multi-client` oraz `picocli` (zależność Maven modułu pakietu, wersja `picocli.version`; bez niej `mercury-cmd` i `mercury-transfer` się nie uruchomią, sprawdza to cel `verify`) |

## Zależności wewnętrzne

```mermaid
flowchart LR
    srv[(mercury:<br/>core-server, dao, lucene,<br/>srv, ws-server, ...)]
    open[(hgdb-client-open:<br/>cxf, multi, mock)]
    srvcmd[mercury-srv-cmd] --> srv
    srvcmd --> open
    transfer[mercury-transfer] --> srvcmd
    transfer --> open
    bench[mercury-benchmark] --> open
    pkg[mercury-install-package] --> srvcmd
    pkg --> transfer
```

## Stos technologiczny

Java 17 (profil z `java.version`), Spring 5.3.21, Hibernate 5.6.14.Final, Lucene 9.12.3, Apache CXF 3.5.10,
Ehcache 3.10.8, POI 5.2.3, OpenCMIS 1.1.0, Jackson 2.18.11, slf4j 1.7.36 + Logback 1.2.13.
Wersja ActiveMQ w pakiecie wynika z `apache-tomcat/mercury/lib` serwera (5.19.12).

## Budowanie

Projekt ma `README.md` w katalogu głównym (moduły, wersje, budowanie, pakiet instalacyjny, weryfikacja). Skrypty `install.sh`, `deploy.sh` i `up_major_version.sh` obsługują wydania. Buduje się go
standardowo, po zainstalowaniu `mercury-lib`, `mercury` i `hgdb-client-open` w wersjach
podanych wyżej:

```bash
mvn clean install -Dmaven.test.skip
```

Testy `mercury-benchmark` i `mercury-transfer` wymagają działającego serwera. Konfiguracja:
`mercury-benchmark/src/test/resources-filtered/properties/<user>/test.properties`
i `test-transfer.properties`.

Źródło: POM-y i kod projektu.
