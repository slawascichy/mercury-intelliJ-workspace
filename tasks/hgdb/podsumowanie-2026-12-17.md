# Podsumowanie 2026-12-17

Dzień: zadanie **279** (wydanie 3.0.5.1): lokalne wydania pakietów, obrazy dev w Nexusie, smoke test na świeżej kompozycji, poprawki znalezione w tym teście, porządki w Nexusie, charty Helm i kopia zapasowa klastra przed aktualizacją. Gałąź `hgdb-279` (`mercury`, `mercury-cmd`, `mercury-docker`; `docker-openldap` zmergowany do `main`). Szczegóły stanu: `279-Wydanie-3.0.5.1/TASK.md`.

## Wydanie i test CLI

- Pakiet instalacyjny 3.0.5.1 (tylko sterownik PostgreSQL, `jdbcdrivers/README.txt`, pamięciowy JNDI zamiast fscontext) sprawdzony po zbudowaniu: brak obcych sterowników i `fscontext`/`providerutil` w `lib`, `libExt`, `lib20`, WAR-ach i zipie.
- Test CLI (`jdbc-test`, `validate-entities Case` na `mercury-db-test`) wykrył błąd: `command-local-context.xml` pobierał nieistniejący `${schelper.naming.provider.url}`. Naprawione, `mercury-cmd` 3.1.5.1 wydany ponownie.
- Testy `MERC_0168_Scenarios`/`MrcTypeGeneratorScenario` przywracają `EntityManager` sekretarzy typów po teście (`getEm()` w `ICaseTypesSecretaryAction`, `IDocumentTypesSecretaryAction`); `SrvTest` przechodzi.

## Obrazy, rejestry, OpenLDAP

- Skrypty `mercury-docker/bin/release`: `registry-lib.sh`, `build-and-push-images.sh --env dev|prd`, `upload-packages.sh --env dev|prd` (pauza i kod 3 po błędzie HTTP 429), dane w `registry_credentials.txt` (poza gitem). Przestrzeń nazw `scisoftware/`, znaczniki `mercury-hgdb-3.0-<wersja produktu>` dla obrazów pomocniczych (postgres 17, activemq 5.19.12, ehcache 3.10.8, poi-server 4.1.0.5).
- Obrazy dev wysłane do `nexus.scisoftware.local:5000`; `mercury` przebudowany trzykrotnie (poprawki niżej), ostatni digest `sha256:c9b87e78…`.
- **OpenLDAP** (`docker-openldap`, bez odniesień do Mercury): przypięta baza Ubuntu 26.04, schemat tagu `<wersja slapd>-ubuntu-<wersja systemu>`; obraz `scisoftware/openldap:2.6.13-ubuntu-26.04` wysłany do dev i na Docker Hub, `latest` przestawiony. Stary tag `ubuntu-24.04` na Hubie wskazuje nadal obraz z 2024 r.
- Publikacja prd pozostałych obrazów i pakietów: **jeszcze nie wykonana**.

## Smoke test `compose279` i poprawki

Smoke test (`bin/release/smoke-test.sh`, single-node, obrazy z dev, porty +10000, osobny katalog danych) przeszedł z błędami=0. Po drodze:

- **`SECURITY_TOKEN`:** pusty token w `mercury-hgdb.env` zatrzymywał start kontenera; smoke test generuje teraz losowy token w izolowanej kopii. Usunięto też `ENV SECURITY_TOKEN=<wartość>` z `mercury-3.0/Dockerfile`.
- **Pierwszy start na pustej bazie:** `gl Case` wołany przed utworzeniem schematu dawał `relation "igo_da_cases" does not exist`. Opcja `mercury-cmd gl --skip-without-schema` (`CommandLineFactory.defaultDbTableExists`, sprawdzenie przed ładowaniem kontekstu) pomija generowanie i zakłada pusty indeks (`createEmptyIndex`), bo bez niego wyszukiwanie dawało `IndexNotFoundException`. Pierwsza wersja sprawdzała tabelę przez JNDI przed jego zbindowaniem (pomyłka w kolejności, wykryta dopiero w smoke teście); druga zostawiała katalog bez `segments_1`. Wersja końcowa: log pierwszego startu czysty, `CaseRest/searchByLuceneId` zwraca 200.
- Poprawiona została też wcześniejsza pomyłka w raportowaniu: twierdzenie o niezatwierdzonych zmianach nie było sprawdzone (po wydaniach były zatwierdzone).

## Nexus

Wysyłka warstw padała z `timeout awaiting response headers`: blobstore `default` miał 86 MB wolnego (494 GB; ok. 193 GB usuniętych, ale nieskompaktowanych blobów). Brakowało zadania kompaktowania. Utworzono ręczne zadanie „Admin - Compact blob store default (reczne)” (`blobstore.compact`) i uruchomiono: 304 GB zajęte, **190 GB wolne**. Duże repozytoria: `docker-hosted` 170 GB (193 obrazy, głównie inne projekty), `ai-models-raw` 117,6 GB; decyzja o czyszczeniu należy do autora.

## Charty Helm i klaster

- Charty (`single-node`, `three-node-cluster`): `postgres.storage.type` (`pvc`|`hostPath`), `postgres.storage.hostPath`, `postgres.nodeSelector`, `postgres.extraArgs`; plik `values-klaster-testowy.yaml` odtwarza ustawienia klastra (hostPath na `k8s-worker4-ai`, rejestr Nexusa dev, sekret `nexus-registry`). `single-node/Chart.yaml` na `apiVersion: v2`. `helm lint` i `helm template` (helm 3.22.2 pobrany z weryfikacją sumy) przechodzą; domyślne wartości dają ten sam manifest co wcześniej.
- Klaster `mercury-cluster`: release `mercury`, rewizja 20, węzły `3.0.4.90.2`, Postgres 17 na hostPath. **Kopia zapasowa** (`bin/release/k8s-backup-before-upgrade.sh`): `/home/scichy/backup-mercury-db/upgrade-20261217-2051` na masterze (dump `mercury-db` 1,49 GB, pozostałe bazy, LDIF, zasoby, historia helma; sumy zgodne), druga kopia dumpów na workerze obok `pgdata`. Dump 19 GB przez `kubectl exec` zrywał się (`i/o timeout`), więc dump idzie w podzie na hostPath i jest przenoszony przez ssh.
- `helm upgrade` nie został wykonany (robi autor).

## Stan na koniec dnia

- Lokalnie działa kompozycja `compose279` (projekt `compose279`, dane `D:\mercury-compose279\data`, porty +10000).
- Zatwierdzone przez autora (stan sprawdzony `git status` wieczorem): `mercury-docker` (charty, `values-klaster-testowy.yaml`, `k8s-backup-before-upgrade.sh`), `mercury-cmd`, workspace (`TASK.md`). Niezatwierdzone: w `mercury` trzy zmodyfikowane `mercury-server/IBPM/mercury/config/ehcache-*-ext-3.5.xsd` (pochodzenie nieustalone, nie moje) oraz te dwa pliki (podsumowanie i plan).
- Pozostałości do sprzątnięcia: pobrana binarka `helm` i pliki renderów w katalogu roboczym sesji; kopia dumpów na `k8s-worker4-ai:/var/lib/hgdb/postgres-db/backup-upgrade-20261217-2051`.

## Otwarte (na jutro)

Zobacz `plan-2026-12-18.md`.
