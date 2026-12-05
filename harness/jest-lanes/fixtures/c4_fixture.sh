#!/bin/bash
# c4_fixture.sh OUT : J-9's must-fail fixture for c4.py (run as root). Two runs of a toy Jest 30 project against a small
# Postgres behind proxy.py (PROXY_C2S=1), in a lane (own network namespace), with the holds:
#   pool.test.js   two queries through a pg Pool(max 2): run 1 one after the other (one pooled connection), run 2 at
#                  once (two pooled connections)                      -> must FAIL C4
#   plain.test.js  one fixed query on one client, the same in both runs -> must PASS C4
set -eu
OUT=$1; H=$(cd "$(dirname "$0")/.." && pwd); N=$(cd "$H/../../node" && pwd); BIN=/usr/lib/postgresql/16/bin
if [ -z "${C4_INSIDE:-}" ]; then
  rm -rf $OUT; mkdir -p $OUT
  C4_INSIDE=1 exec unshare -n -m --propagation private bash $0 "$@"
fi
ip link set lo up
mkdir -p $OUT/pg $OUT/sock; chown postgres $OUT/pg $OUT/sock
su postgres -s /bin/sh -c "$BIN/initdb -D $OUT/pg -A trust -U postgres" > $OUT/initdb.log 2>&1
su postgres -s /bin/sh -c "$BIN/postgres -D $OUT/pg -c port=15432 -c listen_addresses=127.0.0.1 -c unix_socket_directories=$OUT/sock" > $OUT/pg.log 2>&1 &
for i in $(seq 1 200); do $BIN/pg_isready -q -h 127.0.0.1 -p 15432 && break; sleep 0.05; done
PROXY_C2S=1 python3 $H/proxy.py 5432 15432 $OUT/proxy.sock > $OUT/proxy.log 2>&1 &
for i in $(seq 1 100); do [ -S $OUT/proxy.sock ] && break; sleep 0.05; done
P=$OUT/proj; mkdir -p $P/tests
echo '{"name":"c4fx","private":true}' > $P/package.json
cat > $P/jest.config.js <<J
module.exports = { testMatch: ['**/tests/**/*.test.js'], rootDir: '$P' };
J
cat > $P/tests/pool.test.js <<J
const { Pool } = require('$N/node_modules/pg');
test('two queries through a pool', async () => {
  const pool = new Pool({ host: '127.0.0.1', port: 5432, user: 'postgres', database: 'postgres', max: 2 });
  if (process.env.FX_MODE === 'split') await Promise.all([pool.query('select pg_sleep(0.2), 1 as a'), pool.query('select pg_sleep(0.2), 2 as b')]);
  else { await pool.query('select pg_sleep(0.2), 1 as a'); await pool.query('select pg_sleep(0.2), 2 as b'); }
  await pool.end();
});
J
cat > $P/tests/plain.test.js <<J
const { Client } = require('$N/node_modules/pg');
test('one query', async () => {
  const c = new Client({ host: '127.0.0.1', port: 5432, user: 'postgres', database: 'postgres' });
  await c.connect(); await c.query('select 42 as answer'); await c.end();
});
J
for mode in same split; do
  D=$OUT/run-$mode; mkdir -p $D
  CTL_ONLY_PROXY=1 CTL_PROXY=$OUT/proxy.sock python3 $H/ctl.py $D 127.0.0.1 1 x x > $D/ctl.log 2>&1 & CTL=$!
  for i in $(seq 1 100); do [ -p $D/hold ] && break; sleep 0.05; done
  (cd $P && FX_MODE=$mode JLANES_DIR=$D JLANES_BASE_ENV=$N/node_modules/jest-environment-node/build/index.js JLANES_ROOT=$P \
    node $N/node_modules/jest/bin/jest.js --ci --maxWorkers=1 --forceExit --testEnvironment=$H/holdenv.js > $D/console.txt 2>&1) || true
  echo "QUIT x" > $D/hold; wait $CTL
done
python3 $H/c4.py $OUT/run-same $OUT/run-split --json $OUT/c4.json
cat $OUT/c4.json
su postgres -s /bin/sh -c "$BIN/pg_ctl -D $OUT/pg stop -m fast" > /dev/null 2>&1 || true
