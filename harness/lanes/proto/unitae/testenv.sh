# unitae/testenv.sh: sourced. unitae's "Run integration tests" step (continuous-integration.yml:203-204):
# `pnpm test:integration` = `react-router typegen && vitest run --config app/tests/vitest.config.integration.ts`, with
# the job's env block (:162-168). typegen ran in setup.sh (the job's own "Generate ..." step runs it too); the vitest
# half is the test command, with a json reporter added. The config sets fileParallelism false: the configured arm is
# the per-file arm.
SHARD=${SHARD:-1/1}
TESTENV="HOME=/home/runner PATH=/opt/node22.22.0/bin:/home/runner/.un/bin:/usr/local/bin:/usr/bin:/bin CI=true \
DB_URL=postgresql://unitae:unitae@localhost:5432/unitae_test DB_RUNTIME_URL=postgresql://unitae_app:unitae_app@localhost:5432/unitae_test \
UNITAE_SESSION_SECRET=ci-test-secret-at-least-32-characters-long RESEND_API_KEY=re_test REDIS_HOST=localhost REDIS_PORT=6379 \
NODE_USE_ENV_PROXY=1 NODE_EXTRA_CA_CERTS=/usr/local/share/proxy-ca.crt $(env | grep -iE '^(https?|no)_proxy=' | tr '\n' ' ')"   # Node fetch through the agent proxy (cdn.jsdelivr.net), as setup.sh
ARMARGS=""
# FILES: one file for a rerun (a Vitest filter; default empty, the config's whole include, as the CI step)
testcmd(){ echo "pnpm exec vitest run --config app/tests/vitest.config.integration.ts ${FILES:-} $ARMARGS --reporter=default --reporter=json --outputFile.json=$1"; }
