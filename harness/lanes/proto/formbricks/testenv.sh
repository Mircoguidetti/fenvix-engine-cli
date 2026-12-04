# formbricks/testenv.sh: sourced. formbricks' "Run Better Auth integration tests" step (integration-tests.yml:191-196):
# `cd apps/web && pnpm test:integration` with TEST_DB_PROVISIONED=1. test:integration is
# `node integration/gen-boolean-client.mjs && dotenv -e ../../.env -- vitest run --config vitest.integration.config.mts`;
# its first half (a code generator) ran once in setup.sh; the vitest half is the test command, with a json reporter
# added (as rekey's). The config sets fileParallelism false (one fresh fork per file, Vitest 4.1.12): the configured
# arm is already the per-file arm, so both arms run the same command.
SHARD=${SHARD:-1/1}
TESTENV="HOME=/home/runner PATH=/opt/node26.13.1/bin:/home/runner/.fb/bin:/usr/local/bin:/usr/bin:/bin CI=true TEST_DB_PROVISIONED=1"
ARMARGS=""
# FILES: one file for a rerun (a Vitest filter; default empty, the config's whole include, as the CI step)
testcmd(){ echo "pnpm exec dotenv -e ../../.env -- vitest run --config vitest.integration.config.mts ${FILES:-} $ARMARGS --reporter=default --reporter=json --outputFile.json=$1"; }
