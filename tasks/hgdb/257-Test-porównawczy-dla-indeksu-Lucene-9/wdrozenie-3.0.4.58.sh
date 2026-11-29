#!/bin/bash
# Wdrożenie 3.0.4.58 (zadanie 260) na klaster mercury-cluster, krok 2 z listy po imporcie 257.
# Uruchom NA STANOWISKU z dostępem ssh do mastera:   ssh scichy@k8s-master 'bash -s' < wdrozenie-3.0.4.58.sh
# (kubectl właściwego klastra jest tylko na masterze). Skrypt jest wznawialny. Token klastra nie jest wypisywany.
#
# 1. skrypt upgrade bazy (konto lu2hgdb w realmie i SystemUser; idempotentny)
# 2. nowy losowy SECURITY_TOKEN w ConfigMapie mercury-hgdb (dotychczasowy to publicznie znany przykład z README: 3e67...)
# 3. kolejno node1 (MASTER), node2, node3: set image na 3.0.4.58 i czekanie na gotowość (strategia Recreate)
# 4. kontrola: wersja, bootstrap klientów usług, błędy startu
set -u
K="kubectl -n mercury-cluster"
IMG=nexus.scisoftware.local:5000/ibpm/mercury:mercury-hgdb-3.0.4.58

echo "== 1. upgrade bazy (realm i SystemUser)"
$K exec -i deploy/postgres-db -- env PGUSER=mercury bash -s <<'UPGRADE'
#!/bin/bash
#
# Zadanie 260: uzupełnienie istniejącej instalacji (PostgreSQL) o dane, które nowa instalacja dostaje ze skryptów
# docker-entrypoint-initdb.d (02, 04). Skrypt można uruchamiać wielokrotnie: niczego nie nadpisuje.
#
#   - baza realmu (mercury-ldap): konto technicznego klienta `lu2hgdb` (bez możliwości logowania hasłem: hash z samych zer)
#     z rolami mrc-user i mrc-admin;
#   - baza danych (mercury-db): wiersze tabeli SystemUser (igo_adm_users) dla `lu2hgdb` i `admin` (id -1 i -2).
#
# Tabelę klientów com_ws_clients tworzy serwer przy starcie (hibernate.hbm2ddl.auto=update, tak jest w obrazie Docker).
# Przy innej konfiguracji (hbm2ddl wyłączone) użyj skryptu mercury/db/common/01_ws_clients_postgresql.sql na bazie "common".
# Klientów serwera (admin, lu2hgdb-load) tworzy przy pierwszym starcie WsClientBootstrap z mercury.ws.security.bootstrapClients
# (token trafia do pliku ws-clients-bootstrap.txt w katalogu konfiguracji), albo ręcznie strona "WS clients" w GUI.
#
# Użycie: PGHOST=... PGPORT=5432 PGUSER=mercury PGPASSWORD=... ./260-ws-clients-realm-postgresql.sh
# Nazwy baz: LDAP_DB (domyślnie mercury-ldap), DATA_DB (domyślnie mercury-db).

set -e
LDAP_DB="${LDAP_DB:-mercury-ldap}"
DATA_DB="${DATA_DB:-mercury-db}"
PSQL=(psql -v ON_ERROR_STOP=1 -X -q)

echo "Realm ($LDAP_DB): konto lu2hgdb i role"
"${PSQL[@]}" -d "$LDAP_DB" <<'SQL'
insert into MRC_LDAP_INT_USERS (user_name, full_name, passwd, expiry_date)
select 'lu2hgdb', 'Konto techniczne lu2hgdb-load (import danych testowych)', '0000000000000000000000000000000000000000', 2004682620000
where not exists (select 1 from MRC_LDAP_INT_USERS where user_name = 'lu2hgdb');

insert into MRC_LDAP_INT_ROLES_MAP (paricipant_name, paricipant_type, role_name)
select v.n, 'U', v.r from (values ('lu2hgdb','mrc-user'), ('lu2hgdb','mrc-admin')) as v(n, r)
where exists (select 1 from MRC_LDAP_INT_USERS where user_name = v.n)
  and not exists (select 1 from MRC_LDAP_INT_ROLES_MAP m where m.paricipant_name = v.n and m.paricipant_type = 'U' and m.role_name = v.r);
SQL

echo "Dane ($DATA_DB): SystemUser lu2hgdb i admin"
"${PSQL[@]}" -d "$DATA_DB" <<'SQL'
insert into public.igo_adm_users (id, fullname, is_active, is_technical, locale, time_zone, username)
select v.id, v.fullname, true, v.tech, 'en_PL', 'Europe/Warsaw', v.username
from (values (-1::int8, 'lu2hgdb-load', true, 'lu2hgdb'),
             (-2::int8, 'Domyślny administrator systemowy', false, 'admin')) as v(id, fullname, tech, username)
where not exists (select 1 from public.igo_adm_users u where u.username = v.username or u.id = v.id);
SQL
echo "Gotowe."
UPGRADE

echo "== 2. nowy token klastra w ConfigMapie (wartość nie jest wypisywana)"
NEW=$(openssl rand -hex 32)
$K patch configmap mercury-hgdb --type merge -p "{\"data\":{\"SECURITY_TOKEN\":\"$NEW\"}}" > /dev/null && echo "token zmieniony (dlugosc ${#NEW})"
unset NEW

echo "== 3. wymiana obrazu node po node"
for n in 1 2 3; do
  echo "-- mercury-node$n"
  $K set image deploy/mercury-node$n mercury-node$n=$IMG
  $K rollout status deploy/mercury-node$n --timeout=600s || { echo "BŁĄD: node$n nie wstał, przerywam"; exit 1; }
  # MASTER musi odpowiadać, zanim wystartują SLAVE-y (pierwszy klucz licencji zapisuje MASTER)
  for i in $(seq 1 60); do
    $K exec deploy/mercury-node$n -c mercury-node$n -- curl -s -f -o /dev/null --max-time 5 http://127.0.0.1:8080/mercury-ws-app/rest/openapi.json && break
    sleep 10
  done
done

echo "== 4. kontrola"
for n in 1 2 3; do
  echo "node$n: $($K get deploy mercury-node$n -o jsonpath='{.spec.template.spec.containers[0].image}')"
  $K exec deploy/mercury-node$n -c mercury-node$n -- bash -c 'grep -a -c "refus\|Set mercury.ws.security.token" /opt/mercury-3.0/logs/mercury-ws-app.log 2>/dev/null; ls -l /opt/mercury-3.0/config/ws-clients-bootstrap.txt 2>&1 | cut -c1-60'
done
$K exec deploy/postgres-db -- psql -U mercury -d mercury-common -At -c "select client_name||'|'||account_name||'|'||is_active from com_ws_clients"
$K get pods | grep mercury-node
echo "Tokeny klientów startowych: w podzie node1, /opt/mercury-3.0/config/ws-clients-bootstrap.txt (0600). Zapisz je i usuń plik."
