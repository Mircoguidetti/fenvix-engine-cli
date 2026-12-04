# capir/app.sh: capir (41150c3) backend database files (see rekey/app.sh); five databases are fingerprinted and read-set
B=/home/runner/capir
APIDIR=${APIDIR:-$B/apps/backend}
VCHUNK=""; RCHUNK=""; VPKG=$(readlink -f $B/apps/backend/node_modules/vitest)
PGSRC=/srv/cp/pg; PGC=cp-pg; PGIMG=postgres:18-alpine
DBUSER=postgres; DBPASS=lab-ci-only; DBMAINT=postgres
DBNAME=lab_regression_ci,account_proof,capri_persistent_test_ci,capir_test_ci,talent_signal_get298_ci,talent_signal_get451_literal_ci
app_prep(){   # ci.yml: the service (:405-419); migrate + seed (:466-467); the extra databases created and migrated (:482-484, :494-496, :505-507, :516-518) and created (:534)
  bash $H/capir/services.sh >&2 || return 3
  local P="docker exec cp-pg psql -U postgres -d postgres -q -v ON_ERROR_STOP=1 -c"
  for d in lab_regression_ci account_proof capri_persistent_test_ci capir_test_ci talent_signal_get298_ci talent_signal_get451_literal_ci; do $P "DROP DATABASE IF EXISTS $d WITH (FORCE)" >&2 || return 3; done
  for d in lab_regression_ci account_proof capri_persistent_test_ci capir_test_ci talent_signal_get298_ci talent_signal_get451_literal_ci; do $P "CREATE DATABASE $d" >&2 || return 3; done
  local R="setpriv --reuid=1001 --regid=1001 --init-groups env -i $TESTENV sh -c"
  $R "cd $B && pnpm --filter @talent-signal/backend migrate && pnpm --filter @talent-signal/backend seed" >&2 || return 3
  for d in account_proof capri_persistent_test_ci capir_test_ci talent_signal_get298_ci; do
    $R "cd $B && DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/$d pnpm --filter @talent-signal/backend migrate" >&2 || return 3; done; }
