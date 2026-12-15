# [278] Zamykanie kontenera (SIGTERM)

https://github.com/slawascichy/hgdb/issues/278

**Status (2026-12-15):** gotowe i zweryfikowane na klastrze (wydanie obrazu 3.0.4.90.2). Do PR i merge przez autora. Wynika z obserwacji 267 (zadanie 276).

## Problem

Pod `mercury-node3` usunięty 2026-12-13 zamykał się 31 s przy `terminationGracePeriodSeconds=30`, czyli kończył go SIGKILL. PID 1 kontenera to `/bin/bash bin/mercury-server.sh startInContainer` z maską `SigCgt=0x10002` (tylko SIGINT i SIGCHLD, bez SIGTERM), więc SIGTERM od kubeleta był ignorowany (PID 1 nie ma domyślnej reakcji). `trap 'cleanup' SIGTERM` stał na końcu skryptu (nieosiągalny, bo `startInContainer` kończy się blokującym `process.sh`), a funkcji `cleanup` nie było. Tomcat nie dostawał `shutdown.sh`: bez zamknięcia kontekstu Springa, `NodeStatusChecker.close()`, sekretarzy i `IndexWriter` Lucene.

## Zmiany (`mercury-docker`)

- `mercury-3.0/docker-init-config/bin/mercury-server.sh`: funkcja `cleanup()` (trap SIGTERM ustawiony przed `case`; woła `stop` tylko gdy istnieje plik PID Tomcata, potem kończy `process.sh` i `exit 0`); `process.sh` uruchamiany w tle i `wait` (trap w bashu działa dopiero po poleceniu pierwszoplanowym); `stop()` czyta liczbę obrotów z `STOP_TIMEOUT` (domyślnie 66 jak dotąd; `cleanup` ustawia 22, czyli ok. 110 s, żeby zmieścić się w 120 s).
- `terminationGracePeriodSeconds: 120` w `charts/mercury-three-node-cluster/templates/09_mercury-node-deployment.yaml` i `charts/mercury-single-node/templates/09_mercury-node1-deployment.yaml`.
- `stop_grace_period: 120s` dla usług `mercury-nodeN` w `docker-compose.yml` (single 1, three-node 3, two-node 2).

## Sprawdzone

- `bash -n` bez błędów.
- Układ jak w skrypcie uruchomiony jako PID 1 w kontenerze (obraz mercury, `docker stop -t 15`): stary układ 16 s i kod 137 (SIGKILL), nowy 2 s i kod 0 z wykonanym `cleanup`.
- **Nie sprawdzone:** prawdziwy Tomcat (czy `stop()` w kontenerze kończy się w ok. 110 s i czy log zawiera `NodeStatusChecker: close()` i `Destroying ProtocolHandler`).

## Wynik wdrożenia (2026-12-15)

- Obraz `mercury-hgdb-3.0.4.90.2` (piąty człon wersji, bo w `mercury` nic się nie zmieniło, a wydanie było potrzebne pod Docker). Wypchnięty do Nexusa (pierwsza próba: `timeout awaiting response headers` przy jednej warstwie, ponowienie z `--no-build` przeszło), digest `sha256:a98c8315…`. Pakiet instalacyjny wysłany do `mercury-docker-packages`.
- Wymiana węzłów jednym `kubectl patch` na węzeł (obraz + `terminationGracePeriodSeconds: 120`), bez `helm upgrade` (zasada klastra). Węzły 1-3 `Running` na 3.0.4.90.2.
- Pomiar `kubectl delete pod` na `mercury-node3`: **7 s** (poprzednio 31 s i SIGKILL). Log zamykania: `SIGTERM: zamykam serwer Mercury...`, `Shutdown Apache Tomcat Server...`, `Tomcat stopped.`, `Waiting for shutdown... done` (skrypt czeka na `Destroying ProtocolHandler`, więc Tomcat zamknął się czysto). Nowy pod wstał. Kodu wyjścia 0 nie dało się odczytać na klastrze (pod znika), potwierdza go tylko test w kontenerze.
- Błąd `set-versions.sh` przy wersji czteroczłonowej: w `Dockerfile` wpisał `3.0.4.90.2.2` (podwójna podmiana); poprawione ręcznie, skrypt bez zmian (do osobnej obserwacji, jeśli będzie potrzeba).

## Pozostałe obrazy (rozpoznanie i poprawki)

Sprawdzone przez `/proc/1/status` (`SigCgt`) działających podów oraz przegląd skryptów:

| Obraz | PID 1 | Stan | Działanie |
|---|---|---|---|
| `mercury-lb` (nginx) | `/bin/bash startServer.sh`, `SigCgt=0x10002` | ta sama wada | `exec /usr/sbin/nginx -g "daemon off;"` (`mercury-lb/service/startServer.sh`); test: 16 s i 137 → 1 s i 0 |
| `poi-server` | `/bin/bash startServer.sh startOnConsole`, `SigCgt=0x10002` | ta sama wada | `exec $JAVA_CMD …` w `startOnConsole` (`poi-server/bin/startServer.sh`); test JDK z obrazu jako PID 1: 16 s i 137 → poniżej 1 s i 143 (normalne zakończenie JVM po SIGTERM). Pełnego `poi-server` nie dało się przetestować bez brokera ActiveMQ |
| `activemq` | skrypt kończy się `exec bin/activemq console` | bez wady | bez zmian |
| `ehcache` 3.10.8 | skrypt ma `trap … TERM INT` i `wait` | bez wady | bez zmian |
| `openldap` | `/bin/sh -c /opt/service/startServer.sh`, `SigCgt=0x10002` | ta sama wada (dodatkowo `sh` = dash jako PID 1) | repozytorium `docker-openldap` (gałąź `hgdb-278`, za zgodą autora): `trap` na TERM w `service/startServer.sh` (slapd w tle, `wait`, zamknięcie slapd) i `CMD ["/opt/service/startServer.sh"]` w postaci exec w `Dockerfile`. Test na obrazie `scisoftware/openldap:ubuntu-24.04` z podmontowanym skryptem: 16 s i kod 137 (też z samym trap, bo PID 1 zostawał `sh -c`) → 1 s i kod 0, log `slapd stopped.` |

Poprawki `mercury-lb`, `poi-server` i `openldap` wejdą do klastra przy najbliższej przebudowie tych obrazów (`openldap`: obraz publikowany z repozytorium `docker-openldap`, przebudowa i publikacja po stronie autora) (znacznik `mercury-hgdb-3.0`); nie przebudowywałem ich w tym zadaniu.
