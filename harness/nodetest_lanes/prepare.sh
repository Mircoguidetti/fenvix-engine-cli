#!/bin/bash
# prepare.sh : clean-up (light-measure's cleanup.sh) and the job's "Databases for the tests" step, as written in the
# workflow (scratch-pg on 54329 with gh_test and rls_scratch, then scripts/local-supabase/up.sh). Run as the job.
H=$(cd $(dirname $0) && pwd); . $H/app.env
STATE=/tmp/fenvix-local-supabase
docker stop scratch-pg fenvix-auth fenvix-db >/dev/null 2>&1; docker rm scratch-pg fenvix-auth fenvix-db >/dev/null 2>&1
[ -f $STATE/proxy.pid ] && kill $(cat $STATE/proxy.pid) >/dev/null 2>&1; rm -rf $STATE
cd $SRC && env -i $JOBENV bash -c '
docker run -d --name scratch-pg -e POSTGRES_HOST_AUTH_METHOD=trust -p 127.0.0.1:54329:5432 postgres:16
for _ in $(seq 1 60); do psql postgresql://postgres@localhost:54329/postgres -Atc "select 1" >/dev/null 2>&1 && break; sleep 1; done
psql postgresql://postgres@localhost:54329/postgres -qc "create database gh_test" -qc "create database rls_scratch"
bash scripts/local-supabase/up.sh'
