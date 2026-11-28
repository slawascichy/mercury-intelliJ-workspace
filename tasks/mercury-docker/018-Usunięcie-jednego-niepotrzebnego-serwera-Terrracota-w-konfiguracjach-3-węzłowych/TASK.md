# [18] Usunięcie jednego niepotrzebnego serwera Terracota w konfiguracjach 3-węzłowych

https://github.com/SciSoftwareSlawomirCichy/mercury-docker/issues/18

Propozycja: dwa serwery, aktywny i pasywny
- Co zmienić w mercury-docker:
    - Kompozycja i .env: usunąć serwis ehcache-node3, ustawić HGDB_NODES=2, skrócić listę w EHCACHE_TERRACOTA_CONNECTION i depends_on.
    - Chart: pętla w 06_ehcache-deployment.yaml po 1..2, lista w 09_mercury-node-deployment.yaml i waitFor węzła 3. Dodałbym też ehcache.servers: 2 w values.yaml.
    - Dokumentacja: README.md kompozycji i chartu, ehcache/README.md, docs/moduly/mercury-docker.md, strony Kubernetes i Docker w docusaurus.
- Oszczędność na kompozycji i chartcie: jeden serwer, czyli request 1,5 GiB i limit 3 GiB pamięci na pod. W konfiguracji to 1024 MB offheap primary-server-resource i 96 MB secondary-server-resource.
- Nie zmieniam klastra testowego mercury-cluster, bo trwa import. Zmiany w chartcie to tylko edycja plików. Przetestowałbym je lokalnie na kompozycji (start, zabicie aktywnego serwera, sprawdzenie przejęcia i ponownego połączenia klientów).

## Wykonanie (2026-11-28, gałąź hgdb-018 w mercury-docker)

- `HGDB_NODES` oznacza też liczbę węzłów Mercury (ActiveMQ, nginx, `mercury-server.sh`), więc dla Ehcache wprowadzono osobną zmienną `EHCACHE_SERVERS` (kompozycja, domyślnie 2) i `ehcache.servers` (chart, domyślnie 2). Obraz Ehcache bez zmian (`conf/2` już istnieje).
- Kompozycja: usunięty `ehcache-node3`, listy `EHCACHE_TERRACOTA_CONNECTION` mają dwa wpisy, zależności węzła 3 wskazują `ehcache-node2`; `docker compose config` przechodzi.
- Chart: pętla po `ehcache.servers`, lista połączeń budowana z tej wartości, oczekiwanie węzła/POI N na `ehcache-node(min(N, servers))`; `helm template` daje 2 Deploymenty i 2 Service Ehcache (z `--set ehcache.servers=3` trzy).
- Dokumentacja: README kompozycji, `ehcache/README.md`, `charts/README.md`, `docs/moduly/mercury-docker.md`.
- Docusaurus: `Kubernetes_installation` (en i pl) opisuje dwa serwery Terracotta, `ehcache.servers` i ok. 22,5 GiB żądań (gałąź hgdb-018 w docusaurus-hgdb).
- Test lokalny (2026-11-28): dwa serwery z obrazu `ibpm/ehcache:mercury-hgdb-3.0-3.10.8`, `HGDB_NODES=2`; zabicie aktywnego -> pasywny aktywny po ok. 36 s; powrót zabitego jako `PASSIVE-STANDBY`. Nie sprawdzono ponownego połączenia węzłów Mercury (pełna kompozycja). Obrazy bez zmian, wydanie nie jest potrzebne.
- Kompozycja dwuwęzłowa bez zmian. Klaster `mercury-cluster` nie zmieniony (trwa import); wdrożenie charta po imporcie.
