#!/bin/bash
# unitae/services.sh: the integration job's services (continuous-integration.yml:143-161) on the CI ports; refuses if
# another app's containers hold them (apps run one at a time).
for c in $(docker ps --format '{{.Names}}'); do case $c in un-*) ;; *) docker port $c 2>/dev/null | grep -qE ':(5432|6379)$' && { echo "port held by $c: refused"; exit 3; };; esac; done
docker inspect un-pg >/dev/null 2>&1 || docker run -d --name un-pg -e POSTGRES_USER=unitae -e POSTGRES_PASSWORD=unitae -e POSTGRES_DB=unitae_test -p 127.0.0.1:5432:5432 postgres:17-alpine >/dev/null
docker inspect un-redis >/dev/null 2>&1 || docker run -d --name un-redis -p 127.0.0.1:6379:6379 redis:7-alpine >/dev/null
docker start un-pg un-redis >/dev/null 2>&1
for i in $(seq 1 300); do PGPASSWORD=unitae psql -h localhost -U unitae -d unitae_test -qAtc 'select 1' >/dev/null 2>&1 && { echo "unitae services up"; exit 0; }; sleep 0.2; done
echo "un-pg did not start"; exit 1
