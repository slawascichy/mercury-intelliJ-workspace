with v as (
  select t.id, t.name, t.version, row_number() over (partition by t.name order by t.version, t.id) rn from igo_da_types t
), p as (
  select case_type_id,
         array_agg(parameter_def_name order by parameter_def_name) names,
         array_agg(parameter_def_name || '#' || parameter_def_version order by parameter_def_name) defs
  from igo_da_typeparameters group by case_type_id
), j as (
  select cur.name, cur.rn, cur.id cur_id, pr.id prev_id,
         coalesce(pc.names, '{}') cn, coalesce(pp.names, '{}') pn, coalesce(pc.defs, '{}') cd, coalesce(pp.defs, '{}') pd
  from v cur join v pr on pr.name = cur.name and pr.rn = cur.rn - 1
  left join p pc on pc.case_type_id = cur.id left join p pp on pp.case_type_id = pr.id
), c as (
  select name,
    cardinality(array(select unnest(cn) except select unnest(pn))) added,
    cardinality(array(select unnest(pn) except select unnest(cn))) removed,
    (cn = pn and cd <> pd) defchg,
    (cd = pd) same_defs
  from j
)
select case
  when same_defs then '0 te same pola i definicje (zmiana tylko metadanych lub podtypow)'
  when added > 0 and removed = 0 then '1 tylko dodane pola (rozszerzenie)'
  when added = 0 and removed > 0 then '2 tylko usuniete pola (zmniejszenie)'
  when added > 0 and removed > 0 then '3 dodane i usuniete jednoczesnie (inny podzbior)'
  when defchg then '4 te same pola, inna wersja definicji pola (zmiana typu wartosci)'
  else '5 inne' end as klasa, count(*) przejsc, round(avg(added),1) sr_dodanych, round(avg(removed),1) sr_usunietych
from c group by 1 order by 1;
