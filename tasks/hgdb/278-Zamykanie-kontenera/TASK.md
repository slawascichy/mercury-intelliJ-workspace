# [278] Zamykanie kontenera (SIGTERM)

https://github.com/slawascichy/hgdb/issues/278

**Status (2026-12-13):** poprawka w gałęzi `hgdb-278` (`mercury-docker`), niezacommitowana, niewdrożona (wymaga nowego wydania obrazu). Wynika z obserwacji 267 (zadanie 276).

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

## Do zrobienia

1. Wydanie obrazu z nową wersją skryptu (skrypt jest w obrazie `mercury-3.0`), wdrożenie na klaster `kubectl set image`.
2. Na klastrze chart nie jest stosowany przez `helm upgrade` (zasada klastra): `terminationGracePeriodSeconds: 120` ustawić ręcznie (`kubectl patch deployment mercury-nodeN`) i dopisać do `klaster-reczne-odstepstwa-od-chartu` (pamięć).
3. Pomiar: `kubectl delete pod` na jednym węźle, czas zamknięcia i log zamykania (`catalina.out`, `mercury-ws-app.log`); oczekiwane: kilkadziesiąt sekund, kod wyjścia 0, brak SIGKILL.
4. Sprawdzić, czy w obrazach `ehcache`, `poi-server`, `activemq`, `openldap` jest ten sam problem (PID 1 powłoki bez trap); poza zakresem tego zadania, tylko rozpoznanie.
