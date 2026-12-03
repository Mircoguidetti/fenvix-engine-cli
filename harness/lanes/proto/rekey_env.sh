# The test step's environment (ci.yml api-test job, "Run API tests"), with GitHub's CI variables; sourced.
W=${W:-/home/runner/work/rekey/rekey}
JOBENV="HOME=/home/runner PATH=/opt/node24/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin CI=true GITHUB_ACTIONS=true \
TEST_DATABASE_URL=postgresql://rekey:rekey@localhost:5432/rekey_test?schema=public REDIS_URL=redis://localhost:6379 \
SUPER_ADMIN_KEY=test-admin-key-test-admin-key-test-admin-key JWT_SECRET=test-jwt-secret-test-jwt-secret-test-jwt-secret \
NODE_OPTIONS=--max-old-space-size=6144 COREPACK_ENABLE_DOWNLOAD_PROMPT=0"
SHARD=${SHARD:-1/4}
# the step's command; the json reporter is added (the same in every arm) to compare test by test
TESTCMD="pnpm run test:prepare >/dev/null && pnpm exec vitest run --shard=$SHARD --reporter=default --reporter=blob --reporter=json --outputFile.json=\$OUTJSON"
