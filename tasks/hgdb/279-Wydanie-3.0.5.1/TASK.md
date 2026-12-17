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
