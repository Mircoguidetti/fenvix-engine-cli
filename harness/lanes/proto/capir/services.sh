#!/bin/bash
# capir/services.sh: the backend job's lab-postgres service (postgres:18-alpine, ci.yml:405-419) on the CI port;
# refuses if another app's containers hold it (apps run one at a time).
for c in $(docker ps --format '{{.Names}}'); do case $c in cp-*) ;; *) docker port $c 2>/dev/null | grep -qE ':5432$' && { echo "port held by $c: refused"; exit 3; };; esac; done
docker inspect cp-pg >/dev/null 2>&1 || docker run -d --name cp-pg -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=lab-ci-only -e POSTGRES_DB=lab_regression_ci -p 127.0.0.1:5432:5432 postgres:18-alpine >/dev/null
docker start cp-pg >/dev/null 2>&1
for i in $(seq 1 300); do PGPASSWORD=lab-ci-only psql -h localhost -U postgres -d lab_regression_ci -qAtc 'select 1' >/dev/null 2>&1 && { echo "capir services up"; exit 0; }; sleep 0.2; done
echo "cp-pg did not start"; exit 1
