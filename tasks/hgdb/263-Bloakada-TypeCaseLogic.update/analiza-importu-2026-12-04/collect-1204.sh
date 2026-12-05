export LC_ALL=C
NS="kubectl -n mercury-cluster"
PG="$NS exec -i deploy/postgres-db -- psql -U postgres -d mercury-db -At -F|"
O=/tmp/c1204; rm -rf $O; mkdir -p $O
$PG -c "select t.name, t.version, coalesce(string_agg(p.parameter_def_name, ',' order by p.parameter_def_name),'') from igo_da_types t left join igo_da_typeparameters p on p.case_type_id=t.id group by t.id, t.name, t.version order by t.name, t.version" > $O/vers.csv </dev/null
$PG -c "select name, version, to_char(from_date, 'YYYY-MM-DD HH24:MI:SS') from igo_da_types order by from_date" > $O/types-time.csv </dev/null
$PG -c "select lower(c.type_code), count(*) from igo_da_cases c group by 1 order by 1" > $O/db-types.csv </dev/null
$PG -c "select (select count(*) from igo_da_cases), (select count(*) from igo_da_case2subs), (select count(*) from igo_da_groupcases), (select count(distinct name) from igo_da_types), (select count(*) from igo_da_types)" > $O/balance.txt </dev/null
$PG -c "select name, setting from pg_settings where source<>'default' and name in ('synchronous_commit','shared_buffers','max_connections','max_wal_size','checkpoint_timeout','wal_compression','maintenance_work_mem','effective_cache_size')" > $O/pg-settings.txt </dev/null
$NS logs deploy/postgres-db --since-time=2026-12-04T16:00:00Z 2>/dev/null | grep -E "ERROR|FATAL|PANIC" | sed -E 's/^[0-9-]+ [0-9:.]+ [A-Z]+ //' | sort | uniq -c | sort -rn > $O/pg-errors.txt
$NS logs deploy/postgres-db --since-time=2026-12-04T16:00:00Z 2>/dev/null | grep -E "checkpoint (complete|starting)" | sed -n '1~40p' > $O/pg-checkpoints.txt
$NS get pods -o wide | grep -E "mercury-node|postgres|ehcache" | awk '{print $1, $4, $5}' > $O/nodes.txt
$NS exec lu2hgdb-runner -- sh -c "/opt/mercury-3.0/java/bin/java -cp /opt/mercury-3.0/lib/lucene-core-9.12.3.jar /work/Count.java /work/gen/Case 2>/dev/null" > $O/idx-types.txt
$NS exec lu2hgdb-runner -- sh -c "/opt/mercury-3.0/java/bin/java -cp /opt/mercury-3.0/lib/lucene-core-9.12.3.jar /work/Ids.java /work/gen/Case mrc_Case_id 2>/dev/null" > /tmp/idx-ids.txt
$NS exec -i deploy/postgres-db -- psql -U postgres -d mercury-db -At -c 'copy (select id from igo_da_cases order by id collate "C") to stdout' > /tmp/db-ids.txt </dev/null
wc -l /tmp/idx-ids.txt /tmp/db-ids.txt > $O/ids-wc.txt
comm -23 /tmp/db-ids.txt /tmp/idx-ids.txt > $O/missing-in-index.txt
comm -13 /tmp/db-ids.txt /tmp/idx-ids.txt > $O/extra-in-index.txt
# braki wg typu
$PG -c "select lower(type_code), id from igo_da_cases where id in ($(sed "s/.*/'&'/" $O/missing-in-index.txt | paste -sd, -))" </dev/null | cut -d'|' -f1 | sort | uniq -c | sort -rn | awk '{print $2"|"$1}' > $O/missing-by-type.txt
tar czf /tmp/c1204.tgz -C /tmp c1204; ls -la $O
