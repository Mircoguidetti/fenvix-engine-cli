#!/bin/bash
# c0_fixture.sh OUT : J-6's must-fail fixture for c0.py (run as root). A toy Jest 30 project (node/node_modules), files
# run in alphabetical order in one worker, in a lane (own network and mount namespaces) under strace, with the holds:
#   a_leaves.test.js  listens on 127.0.0.1:45999 and never closes it (the worker keeps it)
#   b_uses.test.js    connects to 127.0.0.1:45999                 -> must be a DOOR (a leftover of a)
#   c_own.test.js     listens on port 0 and connects to it itself  -> must NOT be a door (its own endpoint)
set -eu
OUT=$1; H=$(cd "$(dirname "$0")/.." && pwd); N=$(cd "$H/../../node" && pwd)
if [ -z "${C0_INSIDE:-}" ]; then
  rm -rf $OUT; mkdir -p $OUT/proj/tests
  C0_INSIDE=1 exec unshare -n -m --propagation private bash $0 "$@"
fi
ip link set lo up
P=$OUT/proj
cat > $P/package.json <<'J'
{"name":"c0fx","private":true}
J
cat > $P/seq.js <<J
const Sequencer = require('$N/node_modules/@jest/test-sequencer').default;
module.exports = class extends Sequencer { sort(t) { return [...t].sort((a, b) => (a.path < b.path ? -1 : 1)); } };
J
cat > $P/jest.config.js <<J
module.exports = { testMatch: ['**/tests/**/*.test.js'], testSequencer: '$P/seq.js', rootDir: '$P' };
J
cat > $P/tests/a_leaves.test.js <<'J'
const net = require('node:net');
test('leaves a server', async () => { await new Promise((r) => net.createServer(() => {}).listen(45999, '127.0.0.1', r)); });
J
cat > $P/tests/b_uses.test.js <<'J'
const net = require('node:net');
test('uses the leftover', async () => { await new Promise((r, j) => { const s = net.connect(45999, '127.0.0.1', () => { s.end(); r(); }); s.on('error', j); }); });
J
cat > $P/tests/c_own.test.js <<'J'
const net = require('node:net');
test('own server', async () => {
  const srv = net.createServer((c) => c.end()); await new Promise((r) => srv.listen(0, '127.0.0.1', r));
  await new Promise((r, j) => { const s = net.connect(srv.address().port, '127.0.0.1', () => { s.end(); r(); }); s.on('error', j); });
  await new Promise((r) => srv.close(r));
});
J
CTL_ONLY_PROXY=1 python3 $H/ctl.py $OUT 127.0.0.1 1 x x > $OUT/ctl.log 2>&1 & CTL=$!
for i in $(seq 1 100); do [ -p $OUT/hold ] && break; sleep 0.05; done
cd $P
strace -f -qq --seccomp-bpf -ttt -e trace=connect,bind -o $OUT/net.trace \
  env JLANES_DIR=$OUT JLANES_BASE_ENV=$N/node_modules/jest-environment-node/build/index.js JLANES_ROOT=$P \
  node $N/node_modules/jest/bin/jest.js --ci --maxWorkers=1 --forceExit --testEnvironment=$H/holdenv.js > $OUT/console.txt 2>&1 || true
echo "QUIT x" > $OUT/hold; wait $CTL
python3 $H/c0.py $OUT/net.trace $OUT/holds.jsonl
