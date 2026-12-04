#!/bin/bash
# toy/services.sh: the toy suite's Postgres (postgres:16-alpine as toy-pg on 127.0.0.1:25432), started if absent.
docker inspect toy-pg >/dev/null 2>&1 || docker run -d --name toy-pg -e POSTGRES_USER=toy -e POSTGRES_PASSWORD=toy -e POSTGRES_DB=toy \
  -p 127.0.0.1:25432:5432 postgres:16-alpine >/dev/null
docker start toy-pg >/dev/null 2>&1
for i in $(seq 1 300); do PGPASSWORD=toy psql -h localhost -p 25432 -U toy -d toy -qAtc 'select 1' >/dev/null 2>&1 && { echo "toy services up"; exit 0; }; sleep 0.2; done
echo "toy-pg did not start"; exit 1
