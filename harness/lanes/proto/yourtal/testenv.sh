# yourtal/testenv.sh: sourced. yourtal's "apps/api (live PDP boot check)" step (integration.yml:331-335):
# `pnpm --filter @yourtal/api test` = `node ../../packages/db/scripts/with-test-db.mjs -- vitest run` in apps/api. The
# order fixes the database name: with-test-db.mjs's create step (test-db.mjs create) runs in app_prep with the name
# yourtal_test_scan instead of its random one, and the test command is its child, `vitest run`, with the job's env
# block (:88-117) and the variables with-test-db.mjs sets for its child (with-test-db.mjs, childEnv), pointed at
# yourtal_test_scan, plus a json reporter (as rekey's). The config sets fileParallelism false (Vitest 5.0.5): the
# configured arm is the per-file arm.
SHARD=${SHARD:-1/1}
YTDB=yourtal_test_scan; YTH=127.0.0.1:26432
TESTENV="HOME=/home/runner PATH=/opt/node24/bin:/home/runner/.yt/bin:/usr/local/bin:/usr/bin:/bin CI=true \
PDP_BASE_URL=http://127.0.0.1:26592 S3_ENDPOINT=http://127.0.0.1:26900 \
CHECKPOINT_TOKEN_SECRET=ci-only-checkpoint-signing-key-not-a-real-secret \
WEBHOOK_SECRET_ENCRYPTION_KEY=ci-only-webhook-secret-encryption-key-not-a-real-secret \
SNAP_APP_PARTNER_SECRET=ci-only-snap-app-partner-secret-not-a-real-secret \
S3_ACCESS_KEY=yourtal S3_SECRET_KEY=yourtal_local_only S3_BUCKET=yourtal-media \
DATABASE_URL=postgres://yourtal_app:app_local_only@$YTH/$YTDB DATABASE_OWNER_URL=postgres://yourtal:yourtal_local_only@$YTH/$YTDB \
TEST_DATABASE_URL=postgres://yourtal_app:app_local_only@$YTH/$YTDB TEST_DATABASE_NAME=$YTDB RATE_LIMIT_NAMESPACE=$YTDB \
LEDGER_DATABASE_URL=postgres://yourtal_ledger:ledger_local_only@$YTH/$YTDB VOUCHER_DATABASE_URL=postgres://yourtal_voucher:voucher_local_only@$YTH/$YTDB"
ARMARGS=""
# FILES: one file for a rerun (a Vitest filter; default empty, the config's whole include, as the CI step)
testcmd(){ echo "pnpm exec vitest run ${FILES:-} $ARMARGS --reporter=default --reporter=json --outputFile.json=$1"; }
