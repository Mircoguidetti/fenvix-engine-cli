#!/bin/bash
# services.sh : after a container restart, bring the machine prerequisites and the job's two services back (the
# containers keep their data: the test database is recreated by every run, durability settings are in the data dir).
# Exits non-zero when either service does not answer within 60 s.
H=$(cd $(dirname $0)/.. && pwd); bash $H/prereqs.sh >/dev/null || exit 1
docker start rk-pg rk-redis >/dev/null 2>&1
for i in $(seq 1 300); do
  PGPASSWORD=rekey psql -h 127.0.0.1 -U rekey -d rekey -qAtXc 'select 1' >/dev/null 2>&1 && docker exec rk-redis valkey-cli ping 2>/dev/null | grep -q PONG && { echo "services up"; exit 0; }
  sleep 0.2
done
echo "services DOWN" >&2; exit 1
