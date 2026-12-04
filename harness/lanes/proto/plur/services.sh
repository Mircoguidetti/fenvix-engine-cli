#!/bin/bash
# plur/services.sh: the test job's postgres service (pgvector/pgvector:pg16, ci.yml) on the CI port; refuses if another
# app's containers hold it (apps run one at a time). PLPORT: another host port for a lane-only check (the lanes reach
# the copy through the proxy on 5432 whatever the host port is).
PLPORT=${PLPORT:-5432}
for c in $(docker ps --format '{{.Names}}'); do case $c in pl-*) ;; *) docker port $c 2>/dev/null | grep -qE ":$PLPORT\$" && { echo "port held by $c: refused"; exit 3; };; esac; done
docker inspect pl-pg >/dev/null 2>&1 || docker run -d --name pl-pg -e POSTGRES_USER=plur_test -e POSTGRES_PASSWORD=plur_test_only -e POSTGRES_DB=plur_test -p 127.0.0.1:$PLPORT:5432 pgvector/pgvector:pg16 >/dev/null
docker start pl-pg >/dev/null 2>&1
for i in $(seq 1 300); do PGPASSWORD=plur_test_only psql -h localhost -p $PLPORT -U plur_test -d plur_test -qAtc 'select 1' >/dev/null 2>&1 && { echo "plur services up"; exit 0; }; sleep 0.2; done
echo "pl-pg did not start"; exit 1
