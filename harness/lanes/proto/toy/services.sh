#!/bin/bash
# toy/services.sh: the toy suite's Postgres (postgres:16-alpine) on 127.0.0.1:$TOYPORT, started if absent, one
# container per shape: TOYAUTH=trust gives POSTGRES_HOST_AUTH_METHOD=trust (fixture 9, all-trust); TOYNET=host runs it on
# the host network (fixture 10: no docker gateway, the client is seen at 127.0.0.1, so the job's address is not decided).
H=$(cd $(dirname $0)/.. && pwd); . $H/toy/testenv.sh; . $H/toy/app.sh
A=(-e POSTGRES_USER=toy -e POSTGRES_PASSWORD=toy -e POSTGRES_DB=toy); [ -n "${TOYAUTH:-}" ] && A+=(-e POSTGRES_HOST_AUTH_METHOD=$TOYAUTH)
if [ "${TOYNET:-}" = host ]; then N=(--network host -e PGPORT=$TOYPORT); C=(); else N=(-p 127.0.0.1:$TOYPORT:5432); C=(); fi
docker inspect $TOYPG >/dev/null 2>&1 || docker run -d --name $TOYPG "${A[@]}" "${N[@]}" postgres:16-alpine "${C[@]}" >/dev/null
docker start $TOYPG >/dev/null 2>&1
for i in $(seq 1 300); do PGPASSWORD=toy psql -h localhost -p $TOYPORT -U toy -d toy -qAtc 'select 1' >/dev/null 2>&1 && { echo "toy services up ($TOYPG)"; exit 0; }; sleep 0.2; done
echo "$TOYPG did not start"; exit 1
