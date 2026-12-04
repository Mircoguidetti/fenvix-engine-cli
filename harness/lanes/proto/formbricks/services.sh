#!/bin/bash
# formbricks/services.sh: the integration job's service containers at the CI digests (integration-tests.yml:42-57), on
# the CI ports (5432, 6379). Apps run one at a time on this machine: if another app's containers hold those ports, the
# script refuses (exit 3) instead of stopping them.
PG=pgvector/pgvector@sha256:9ae02a756ba16a2d69dd78058e25915e36e189bb36ddf01ceae86390d7ed786a
VK=valkey/valkey@sha256:169567d6288e5f08aa141847c0c3e0864a32e727682ca6f052a20567c7103ef8
for c in $(docker ps --format '{{.Names}}'); do case $c in fb-*|formbricks-authzed-ci) ;; *) docker port $c 2>/dev/null | grep -qE ':(5432|6379)$' && { echo "port held by $c: refused"; exit 3; };; esac; done
docker inspect fb-pg >/dev/null 2>&1 || docker run -d --name fb-pg -e POSTGRES_DB=postgres -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres -p 127.0.0.1:5432:5432 $PG >/dev/null
docker inspect fb-valkey >/dev/null 2>&1 || docker run -d --name fb-valkey -p 127.0.0.1:6379:6379 $VK >/dev/null
docker start fb-pg fb-valkey >/dev/null 2>&1
for i in $(seq 1 300); do PGPASSWORD=postgres psql -h localhost -p 5432 -U postgres -d postgres -qAtc 'select 1' >/dev/null 2>&1 && { echo "formbricks services up"; exit 0; }; sleep 0.2; done
echo "fb-pg did not start"; exit 1
