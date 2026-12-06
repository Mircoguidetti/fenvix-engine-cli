#!/bin/bash
# fulldump.sh KEY OUTDIR PORT : e1 step 2, taken from scan-b RL4 (8f5ac037f, scan-out/rekey-rl4/fulldump.sh), unchanged. From the reset hold's database copy on 127.0.0.1:PORT, every user
# relation of the job's databases (DBNAME, comma-separated) with COPY, and every sequence's last_value and is_called, to
# OUTDIR/<db>.<relation>.copy and OUTDIR/<db>.sequences.txt. Its time in ms to OUTDIR.ms. Connections are named by
# PGAPPNAME (fenvix-harness), set by the caller.
set -u; KEY=$1; O=$2; PORT=$3; t=$(date +%s%N); mkdir -p $O
for db in $(echo $DBNAME | tr ',' ' '); do
  PGPASSWORD=$DBPASS psql -h 127.0.0.1 -p $PORT -U $DBUSER -d $db -qAtX > $O/$db.copy.sql 2>&1 <<SQL
select format('\copy (select * from %s) to %L', c.oid::regclass, '$O/$db.' || replace(c.oid::regclass::text, '"', '') || '.copy')
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
 where c.relkind in ('r','m','p') and n.nspname not in ('pg_catalog','information_schema','pg_toast') order by 1;
SQL
  PGPASSWORD=$DBPASS psql -h 127.0.0.1 -p $PORT -U $DBUSER -d $db -qAtX -f $O/$db.copy.sql > $O/$db.copy.log 2>&1
  PGPASSWORD=$DBPASS psql -h 127.0.0.1 -p $PORT -U $DBUSER -d $db -qAtX > $O/$db.seq.sql 2>&1 <<'SQL'
select string_agg(format('select %L, last_value, is_called from %s', c.oid::regclass::text, c.oid::regclass), ' union all ')
  from pg_class c join pg_namespace n on n.oid = c.relnamespace where c.relkind = 'S' and n.nspname not in ('pg_catalog','information_schema');
SQL
  if [ -s $O/$db.seq.sql ]; then PGPASSWORD=$DBPASS psql -h 127.0.0.1 -p $PORT -U $DBUSER -d $db -qAtX -f $O/$db.seq.sql > $O/$db.sequences.txt 2>&1; fi
done
echo $(( ($(date +%s%N)-t)/1000000 )) > $O.ms
