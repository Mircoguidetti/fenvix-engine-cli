# testenv.sh: sourced. The test step of rekey's job "API tests (1/4)" as the workflow runs it (working-directory
# apps/api, its env block), with two changes, each stated in the Step 0 report:
# - COVERAGE_ARGS is empty (the workflow's pull-request form; on the default branch it adds --coverage);
# - --reporter=blob is replaced by --reporter=json with an output file: the comparison needs per-test results.
# `pnpm run test:prepare` (the first half of the step) runs once before the lanes, as a setup step (stated).
SHARD=${SHARD:-1/4}
TESTENV="HOME=/home/runner PATH=/opt/node24/bin:/home/runner/.local/bin:/usr/local/bin:/usr/bin:/bin CI=true \
TEST_DATABASE_URL=postgresql://rekey:rekey@localhost:5432/rekey_test?schema=public REDIS_URL=redis://localhost:6379 \
SUPER_ADMIN_KEY=test-admin-key-test-admin-key-test-admin-key JWT_SECRET=test-jwt-secret-test-jwt-secret-test-jwt-secret \
NODE_OPTIONS=--max-old-space-size=6144"
# ARM=perfile: the trip's per-file arm (main-eng-review-block-a-step1-trip-20261203.md section 7), "rekey, per-file
# arm", not the customer's job: one fresh fork per file. ARM empty: rekey as configured (singleFork).
ARMARGS=""; [ "${ARM:-}" = perfile ] && ARMARGS="--pool=forks --poolOptions.forks.singleFork=false --no-file-parallelism"
# TESTCMD JSONOUT: the vitest command line (identical in the serial run and in every lane, R7-2)
# PZ1 amended (scan-b, 2026-12-05, coordinator 03:54): the same vitest arguments, run under detjs d551a00c through
# `fenvix-run node`, with the coordinator's detjs flags `--det --det-epoch=2025-01-01T00:00:00Z
# --det-disable=order,isolation,net,fs` (no --det-seed), placed after `--`, where fenvix-run passes runner arguments on to
# detjs; the same epoch in every run (serial A, serial B, fresh-at-k, lanes). Also: --det-workers=1 (rekey's single-fork
# serial run is set in its config file, which detjs's lane default does not read; several files at once would cross the
# harness's per-file holds), a fresh empty --cache per invocation (no reuse), --out next to the json report.
# FENVIX_JOB_SERVICES is not set (declared services switch detjs to the real clock).
testcmd(){ echo "env FENVIX_HOME=/root/exam/fenvix-home /root/exam/fenvix-home/bin/fenvix-run node --project . --runner vitest --out \$(dirname $1)/fenvix-out --cache \$(mktemp -d /tmp/fxc.XXXXXX) -- run --shard=$SHARD $ARMARGS --reporter=default --reporter=json --outputFile.json=$1 --det --det-epoch=2025-01-01T00:00:00Z --det-disable=order,isolation,net,fs --det-workers=1"; }
