# Propozycja zmian w dokumentacji (docusaurus-hgdb) po wydaniu 3.0.5.1

Stan: 2026-12-22. Przeszukane: `docs/` (en) i `i18n/pl/docusaurus-plugin-content-docs/current/` (pl), bez `docs/.history`.
**Wykonane 2026-12-22 (gałąź `hgdb-279` w docusaurusie, niezatwierdzone): zob. TASK.md, sekcja „Dokumentacja docusaurus”. Korekta tej propozycji: Annex 1 „Third Party Software” istnieje (wtyczka `tech`: `tech/003_Licenses/`), a licencja Terracotty jest w nim podana; punkt 2b i pytanie o Terracottę były oparte na niepełnym przeszukaniu (pominąłem katalog `tech/`).** Pierwotnie: **Nic nie zostało zmienione w repozytorium docusaurusa.** Zmiany robię po Twojej akceptacji (osobno en i pl, ten sam zakres).

## 1. Co jest nieaktualne

| # | Plik (en; pl ma te same miejsca) | Linie | Problem | Proponowana zmiana |
|---|---|---|---|---|
| 1 | `005_Configuration/Kubernetes_installation.mdx` | 303 | „By default the chart pulls the images `ibpm/mercury`, `ibpm/postgres`… from Docker Hub (the secret `docker-hub` of the chart)”. Domyślny prefiks w chartcie to `scisoftware/`, obrazy są publiczne. | Nazwy `scisoftware/mercury`, `scisoftware/postgres`, `scisoftware/activemq`, `scisoftware/ehcache`, `scisoftware/poi-server`, `scisoftware/mercury-lb` (+ `scisoftware/openldap`); dopisać, że obrazy są publiczne i pobierają się bez logowania. |
| 2 | to samo | 391, 430 | Przykład wartości: `registry: nexus.example.local:5000/ibpm/` | `nexus.example.local:5000/scisoftware/` (spójnie z `values.yaml` i skryptami wydania). |
| 3 | to samo | 393–396 | `hgdbTag: mercury-hgdb-3.0.4.54`; `openldap: …/openldap:ubuntu-24.04` (tag usunięty z Docker Hub 2026-12-22) | `hgdbTag: mercury-hgdb-3.0.5.1`; `openldap: nexus.example.local:5000/scisoftware/openldap:2.6.13-ubuntu-26.04`. |
| 4 | to samo | 399 | „The OpenLDAP image is by default pulled from Docker Hub (`scisoftware/openldap:ubuntu-24.04`)” | `scisoftware/openldap:2.6.13-ubuntu-26.04`. |
| 5 | to samo | 403 | „From version 3.0.4.45 … Java 17 (Eclipse Temurin)” | Prawda dla serwera, ActiveMQ i Terracotty, ale **poi-server jest na Temurin 8** (Dockerfile `eclipse-temurin:8-jdk-ubi9-minimal`). Poprawić zdanie: serwer, ActiveMQ i Terracotta na Javie 17, POI Server na Javie 8. |
| 6 | `005_Configuration/PostgreSQL_upgrade.mdx` | 20 | „The image of the database (`ibpm/postgres:mercury-hgdb-3.0`)” | `scisoftware/postgres:mercury-hgdb-3.0-17` (znacznik z wersją główną PostgreSQL; ruchomy `mercury-hgdb-3.0` bywał nieaktualny, obserwacja 231). |
| 7 | `003_Architecture/index.mdx` | 55 | Link do dokumentacji klastra Ehcache: `…/documentation/3.5/clustered-cache.html`, a w obrazie jest kit 3.10.8. | `…/documentation/3.10/clustered-cache.html` (adres odpowiada, sprawdzone 2026-12-22). Ten sam link w README obrazu `ehcache` już poprawiłem. |
| 8 | `005_Configuration/Kubernetes_installation.mdx` | 414 | `git clone https://github.com/SciSoftwareSlawomirCichy/mercury-docker.git` | Link działa (repozytorium publiczne od 2026-12-22). Bez zmian. |

W bieżących dokumentach **nie ma** linków do pobierania pakietów instalacyjnych (`nexusrepo…`, `mercury-install-package…zip`), więc „linki do pakietów” w sensie plików do pobrania nie wymagają poprawy. Pakiety są w prywatnym repozytorium; publiczne są obrazy Docker Hub. Dokumentacja powinna to wprost powiedzieć (pkt 2).

## 2. Czego brakuje

### 2a. Strona „Docker images and compositions” (nowa, en + pl)

Dziś obrazy i kompozycje są opisane tylko w README repozytorium. Proponuję stronę `005_Configuration/Docker_images.mdx` i link w `005_Configuration/index.mdx`. Szkic (en):

> **Docker images**
> The images are public on Docker Hub (namespace `scisoftware`) and can be pulled without logging in. The installation packages the images are built from are kept in a private repository.
>
> | Image | Tag (release 3.0.5.1) | Content |
> |---|---|---|
> | `scisoftware/mercury` | `mercury-hgdb-3.0.5.1` | server 3.0.5.1 on Apache Tomcat 9.0.123 and Eclipse Temurin 17 (AlmaLinux 9) |
> | `scisoftware/mercury-lb` | `mercury-hgdb-3.0` | Nginx load balancer (AlmaLinux 9) |
> | `scisoftware/postgres` | `mercury-hgdb-3.0-17` | PostgreSQL 17.11 with the initialization of the databases |
> | `scisoftware/activemq` | `mercury-hgdb-3.0-5.19.12` | Apache ActiveMQ 5.19.12 (Temurin 17, UBI 9) |
> | `scisoftware/ehcache` | `mercury-hgdb-3.0-3.10.8` | Terracotta server (Ehcache kit 3.10.8, Temurin 17, UBI 9) |
> | `scisoftware/poi-server` | `mercury-hgdb-3.0-4.1.0.5` | Iron – POI Excel Server 4.1.0.5 (Temurin 8, UBI 9) |
> | `scisoftware/openldap` | `2.6.13-ubuntu-26.04` | OpenLDAP 2.6.13 with the sample entries (Ubuntu 26.04) |
>
> The compositions (single node, two nodes, three nodes) and the Helm charts are in the repository [mercury-docker](https://github.com/SciSoftwareSlawomirCichy/mercury-docker). Every image has a description with its environment variables, ports and volumes on its Docker Hub page: `https://hub.docker.com/r/scisoftware/<image>`.
> The images are built for `linux/amd64`.

Wersje i bazy potwierdzone w Dockerfile'ach i obrazach (2026-12-22).

### 2b. Annex 1 „Third Party Software” (nowa strona, en + pl)

W dokumentacji **nie ma** dziś osobnej strony o oprogramowaniu firm trzecich (grep po `third party` i `annex` nie znajduje nic związanego z licencjami; `licen*` dotyczy kluczy licencyjnych produktu). Licencje trzech komponentów są podane w tekście strony `003_Architecture/index.mdx`: NGINX (BSD), EhCache i ActiveMQ (Apache 2.0). Annex ma je zebrać w jednym miejscu i uzupełnić o resztę. Obserwacja 215 odwoływała się do artykułów „Licencje”, których w docusaurusie nie ma. Proponuję tabelę: komponent, wersja w wydaniu 3.0.5.1, gdzie występuje (obraz/pakiet), licencja. Wersje są pewne (Dockerfile'e, pakiet); licencje podam tylko te, które mogę zweryfikować, resztę oznaczę „do potwierdzenia”:

| Komponent | Wersja | Licencja |
|---|---|---|
| Apache Tomcat | 9.0.123 | Apache License 2.0 |
| Apache ActiveMQ | 5.19.12 | Apache License 2.0 |
| Eclipse Temurin (JDK) | 17.0.21.1+2 (serwer, ActiveMQ, Terracotta), 8 (POI Server) | GPLv2 with Classpath Exception |
| PostgreSQL (serwer) | 17.11 | PostgreSQL License |
| PostgreSQL JDBC | 42.7.14 | BSD-2-Clause |
| OpenLDAP | 2.6.13 | OpenLDAP Public License |
| Nginx | z AlmaLinux 9 | BSD-2-Clause |
| Ehcache | 3.10.8 | Apache License 2.0 (tak podaje strona Architecture) |
| Terracotta (serwer w kicie `ehcache-clustered`) | 3.10.8 | **do potwierdzenia** (licencja serwera Terracotta nie wynika z dokumentacji) |
| Biblioteki w pakiecie serwera (`lib`) | – | lista z POM-ów `mercury`; do wygenerowania i sprawdzenia |

Pakiet 3.0.5.1 zawiera **tylko** sterownik PostgreSQL. Artefakty własnościowe z poprzednich wydań (Oracle `ojdbc6`, Microsoft `sqljdbc4`, MySQL Connector/J, Sun `fscontext` i `providerutil`) zostały usunięte (obserwacja 215).

### 2c. Sekcja „Where to get other JDBC drivers”

Dokumentacja deklaruje wsparcie dla MySQL, PostgreSQL, Oracle, DB2 i MS SQL (`001_intro.mdx` 34, `003_Architecture/index.mdx` 24 i 74), a pakiet zawiera tylko sterownik PostgreSQL. Potrzebna sekcja z instrukcją: skąd pobrać sterownik, gdzie go skopiować (`lib` i `jdbcdrivers` pakietu; w obrazie przez zamontowanie lub własny obraz) i które wersje są sprawdzone.

## 3. Pytania do Ciebie (bez odpowiedzi nie piszę sekcji 2b i 2c do końca)

1. **Które bazy są oficjalnie wspierane w 3.0.5.1?** Pakiet nazywa się `…POSTGRESQL…`, więc buduje się je osobno dla każdej bazy (`-Ddatabse.provider`). Czy dla Oracle/MySQL/MSSQL/DB2 są jeszcze przygotowywane pakiety, i dla których dokumentacja ma podać sterownik?
2. **Gdzie umieszczamy sterowniki** w obrazie Docker: dziś sterownik jest wbudowany w obraz (`postgresql-42.7.14.jar`). Czy dopuszczamy zastąpienie go przez montowanie plików (wolumen), czy zakładamy własny obraz z `FROM scisoftware/mercury`?
3. **Licencja serwera Terracotta** z kitu `ehcache-clustered-3.10.8-kit.zip`: mam sprawdzić pliki licencyjne w pakiecie (są lokalnie w `mercury-docker/ehcache/install`), czy znasz ją i podasz?
4. **Sekret `docker-hub`:** chart nadal domyślnie wskazuje `image.pullSecret: docker-hub` we wszystkich deploymentach. Skoro obrazy są publiczne, sekret nie jest potrzebny do ich pobrania. Czy poprawić chart (domyślnie bez sekretu) i dokumentację, czy zostawić (kosztuje tylko ostrzeżenie o brakującym sekrecie)?
5. **Zakres:** czy zmieniam wszystkie osiem pozycji z sekcji 1 oraz tworzę 2a, 2b i 2c w jednym PR (gałąź `hgdb-279` w docusaurusie), czy 2b i 2c zostawiamy na później?
