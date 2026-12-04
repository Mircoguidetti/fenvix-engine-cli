# toy/app.sh: the toy suite's app settings (see rekey/app.sh)
B=/home/runner/toy/v$TOYV
APIDIR=${APIDIR:-$B}
VCHUNK=""; RCHUNK=""; VPKG=$(readlink -f $B/node_modules/vitest)
TOYPG=toy-pg${TOYNET:+-$TOYNET}${TOYAUTH:+-$TOYAUTH}-$TOYPORT   # one container per service shape (fixtures 9, 10) and host port
PGSRC=/srv/toy/pg-$TOYPG; PGC=$TOYPG; PGIMG=postgres:16-alpine; HOSTPGPORT=$TOYPORT
DBUSER=toy; DBPASS=toy; DBMAINT=toy; DBNAME=toy_test
app_prep(){ bash $H/toy/services.sh >&2 || return 3
  PGPASSWORD=toy psql -h localhost -p $TOYPORT -U toy -d toy -qc "DROP DATABASE IF EXISTS toy_test WITH (FORCE)" -c "CREATE DATABASE toy_test"; }
