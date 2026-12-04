# plur/testenv.sh: sourced. plur's `test` job step `pnpm test` (= `vitest run`) narrowed to the order's subject: the
# core-pglite project's Postgres-server files (packages/core/test/postgres-*.test.ts), with PLUR_TEST_POSTGRES_URL set
# as the job sets it for the service, and a json reporter added. The project sets fileParallelism false: the configured
# arm is the per-file arm. Node fetch goes through the agent proxy (the BGE embedder's huggingface.co download).
SHARD=${SHARD:-1/1}
TESTENV="HOME=/home/runner PATH=/opt/node24/bin:/home/runner/.pl/bin:/usr/local/bin:/usr/bin:/bin CI=true \
PLUR_TEST_POSTGRES_URL=postgresql://plur_test:plur_test_only@localhost:5432/plur_test \
NODE_USE_ENV_PROXY=1 NODE_EXTRA_CA_CERTS=/usr/local/share/proxy-ca.crt $(env | grep -iE '^(https?|no)_proxy=' | tr '\n' ' ')"
ARMARGS=""
PLURFILES=${PLURFILES:-packages/core/test/postgres-}   # a narrower filter for a one-file check
testcmd(){ echo "pnpm exec vitest run --project core-pglite $PLURFILES $ARMARGS --reporter=default --reporter=json --outputFile.json=$1"; }
