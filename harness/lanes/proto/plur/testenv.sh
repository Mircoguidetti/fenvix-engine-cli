# plur/testenv.sh: sourced. plur's `test` job step `pnpm test` (= `vitest run`) narrowed to the order's subject: the
# core-pglite project's Postgres-server files (packages/core/test/postgres-*.test.ts), with PLUR_TEST_POSTGRES_URL set
# as the job sets it for the service, and a json reporter added. The project sets fileParallelism false: the configured
# arm is the per-file arm. FILES: the files to run (default the order's subject; PLURFILES, the older name, still read).
# Node 22: the GitHub job "test (22)" (matrix entry 22, setup-node's latest 22.x). Node fetch goes through the agent proxy (the BGE embedder's huggingface.co download).
SHARD=${SHARD:-1/1}
TESTENV="HOME=/home/runner PATH=/opt/node22.23.5/bin:/home/runner/.pl/bin:/usr/local/bin:/usr/bin:/bin CI=true \
PLUR_TEST_POSTGRES_URL=postgresql://plur_test:plur_test_only@localhost:5432/plur_test \
NODE_USE_ENV_PROXY=1 NODE_EXTRA_CA_CERTS=/usr/local/share/proxy-ca.crt $(env | grep -iE '^(https?|no)_proxy=' | tr '\n' ' ')"
ARMARGS=""
# PLURARGS: the projects and filter (default: the order's subject, as before). The serial arm (coordinator, 23:09):
# PLURARGS="--project core-pglite --project cli-spawn", the job's two fileParallelism-false projects, 35 files, no filter.
plurargs(){ echo "${PLURARGS:---project core-pglite ${FILES:-${PLURFILES:-packages/core/test/postgres-}}}"; }
testcmd(){ echo "pnpm exec vitest run $(plurargs) $ARMARGS --reporter=default --reporter=json --outputFile.json=$1"; }
