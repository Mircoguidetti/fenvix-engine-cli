#!/bin/sh
# fp2.sh HOST PORT SUPERUSER SHAREDDB  -> database fingerprint v2 (base: ../dbfp/fp.sh)
# Output:
#   "<db> <hash> unlogged=<n>"  one line per connectable database (shared catalogs hashed only in SHAREDDB)
#   "server <hash>"             settings + postgresql.auto.conf + prepared xacts + replication slots + subscriptions
#   "seqio <db> <seq> <n>"      per sequence, blks_hit+blks_read from pg_statio_all_sequences: sequence ACCESS
#                               counters, printed separately and NOT part of any hash above
# FP_DETAIL=1 also prints every hashed item ("item <db> <name> <md5>") so a change can be traced to one line.
H=$1; P=$2; SU=${3:-postgres}; SDB=${4:-postgres}
Q="psql -h $H -p $P -U $SU -qAtX"
GEN="select string_agg(q, ' union all ') from (
 select format('select %L||%L||md5(coalesce(string_agg(t::text, %L order by t.ctid),%L)) from %s t', c.oid::regclass::text, ' ', '|', '', c.oid::regclass) q
   from pg_class c join pg_namespace n on n.oid=c.relnamespace
  where c.relkind in ('r','m') and n.nspname not in ('pg_catalog','information_schema','pg_toast') and c.relpersistence='p'
 union all
 select format('select %L||%L||last_value::text||is_called::text from %s', c.oid::regclass::text, ' ', c.oid::regclass)
   from pg_class c where c.relkind='S' and c.relpersistence='p'
 union all
 select format('select %L||%L||md5(coalesce(string_agg(r, %L order by r),%L)) from (select (%s)::text r from %s) s', c.relname, ' ', '|', '',
        coalesce((select string_agg(quote_ident(a.attname), ',' order by a.attnum) from pg_attribute a where a.attrelid=c.oid and a.attnum>0 and not a.attisdropped
           and a.attname not in ('relpages','reltuples','relallvisible','relfrozenxid','relminmxid','datfrozenxid','datminmxid')), 'null'), c.oid::regclass)
   from pg_class c where c.relnamespace='pg_catalog'::regnamespace and c.relkind='r' and c.relname not in ('pg_statistic','pg_statistic_ext_data')
     and (c.relisshared = false or current_database()=$(printf "'%s'" "$SDB"))
) x"
UNL="select count(*) from pg_class where relpersistence='u'"
SRV="select 'settings '||md5(string_agg(name||'='||setting, ',' order by name)) from pg_settings
 union all select 'autoconf '||md5(pg_read_file('postgresql.auto.conf'))
 union all select 'prepared_xacts '||md5(coalesce(string_agg(gid||'/'||database||'/'||owner, ',' order by gid),'')) from pg_prepared_xacts
 union all select 'repl_slots '||md5(coalesce(string_agg(slot_name||'/'||slot_type||'/'||coalesce(database::text,''), ',' order by slot_name),'')) from pg_replication_slots
 union all select 'subscriptions '||md5(coalesce(string_agg(s::text, ',' order by s.oid),'')) from pg_subscription s"
SIO="select schemaname||'.'||relname||' '||(coalesce(blks_hit,0)+coalesce(blks_read,0)) from pg_statio_all_sequences order by 1"
DBS=$($Q -d $SDB -c "select datname from pg_database where datallowconn order by 1")
for db in $DBS; do
  sql=$($Q -d $db -c "$GEN"); items=$($Q -d $db -c "$sql" | sort)
  [ -n "$FP_DETAIL" ] && echo "$items" | sed "s/^/item $db /"
  echo "$db $(echo "$items" | md5sum | cut -c1-12) unlogged=$($Q -d $db -c "$UNL")"
done
srv=$($Q -d $SDB -c "$SRV")
[ -n "$FP_DETAIL" ] && echo "$srv" | sed "s/^/item server /"
echo "server $(echo "$srv" | md5sum | cut -c1-12)"
for db in $DBS; do $Q -d $db -c "$SIO" | sed "s/^/seqio $db /"; done
