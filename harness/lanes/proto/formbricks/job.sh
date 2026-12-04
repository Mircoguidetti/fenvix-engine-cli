#!/bin/bash
# formbricks/job.sh RUNDIR : the GitHub job "Better Auth integration tests" (.github/workflows/integration-tests.yml at
# 56e4b4a, job `integration`, runs-on ubuntu-latest, no matrix; Node from .nvmrc: 26.13.1) from a fresh checkout with
# cold caches, every step up to the ones app_prep does (triangle order, step 2). One line `step <name> <ms>` per step
# into RUNDIR/steps.txt, names as GitHub shows them. Run as root after `docker rm -f` of every container and
# services.sh (triangle order, step 3); the service images are pulled before the timed steps.
# Not here (app_prep, timed as `step prep` or phases.txt prep): "Start AuthZed CI fixture" (:134-137; in the workflow
# before the build, here after it: neither the build nor the two Verify steps use SpiceDB), "Create the test database",
# "Apply schema + data migrations", "Shape the schema" (:163-190). The test step: serial.sh or proto_m.sh.
# Steps not run here: left_out.txt beside this script.
set -u
O=$1; mkdir -p $O; : > $O/steps.txt; : > $O/job-exit.txt
H=$(cd $(dirname $0)/.. && pwd)
SHA=56e4b4a38494870822b10f5e980e303a822db291; B=/home/runner/formbricks; NV=26.13.1
CA=/usr/local/share/proxy-ca.crt; [ -n "${NODE_EXTRA_CA_CERTS:-}" ] && [ "$NODE_EXTRA_CA_CERTS" != $CA ] && install -m 644 "$NODE_EXTRA_CA_CERTS" $CA   # this container's proxy CA, readable by the job user
NETENV="$(env | grep -iE '^(https?|no)_proxy=' | tr '\n' ' ') NODE_EXTRA_CA_CERTS=$CA SSL_CERT_FILE=$CA GIT_SSL_CAINFO=$CA"
RUN(){ runuser -u runner -- env -i HOME=/home/runner PATH=/opt/node$NV/bin:/home/runner/.fb/bin:/usr/local/bin:/usr/bin:/bin CI=true $NETENV "$@"; }
ms(){ echo $(( ($(date +%s%N)-$1)/1000000 )); }
step(){ local n=$1; shift; local t=$(date +%s%N); echo "== $n" >> $O/job.log; "$@" >> $O/job.log 2>&1; local e=$?
  echo "step $n $(ms $t)" >> $O/steps.txt; echo "$n $e" >> $O/job-exit.txt; return $e; }
fail(){ echo "job.sh: step failed: $1 (see $O/job.log)" >&2; exit 1; }
# --- untimed: cold caches (a fresh runner has none of these) and the service images (pulled before the timed steps)
rm -rf $B /home/runner/.fb /home/runner/.npm /home/runner/.cache /home/runner/.local/share/pnpm /opt/node$NV
for i in spicedb:v1.56.2 zed:v1.1.1; do docker image inspect authzed/$i >/dev/null 2>&1 || docker pull -q authzed/$i >> $O/job.log 2>&1 || fail "pull authzed/$i"; done
# --- the job's steps (integration-tests.yml:61-161)
checkout(){ mkdir -p $B && chown runner:runner $B && cd $B && RUN git init -q && RUN git remote add origin https://github.com/formbricks/formbricks && \
  RUN git -c protocol.version=2 fetch -q --no-tags --depth=1 origin $SHA && RUN git -c advice.detachedHead=false checkout -q --force $SHA; }
restore(){   # .github/actions/restore-test-services: start the services, wait for pg_isready and valkey PONG
  docker start fb-pg fb-valkey && for a in $(seq 1 30); do docker exec fb-pg pg_isready -U postgres && docker exec fb-valkey valkey-cli ping | grep -qx PONG && return 0; sleep 1; done; return 1; }
dangerous(){ cd $B && RUN git -c protocol.version=2 fetch -q --no-tags --depth=2 origin $SHA && RUN git -c advice.detachedHead=false checkout -q --force $SHA; }
detect(){ cd $B && [ -f apps/web/integration/ba-test-schema-shape.sql ]; }
pnpm_(){ runuser -u runner -- env -i HOME=/home/runner PATH=/opt/node24/bin:/usr/local/bin:/usr/bin:/bin $NETENV \
  sh -c "npm install -g --prefix /home/runner/.fb pnpm@11.7.0 && /home/runner/.fb/bin/pnpm --version"; }   # packageManager pnpm@11.7.0; the runner's own Node installs it, as pnpm/action-setup does
node_(){ bash $H/node.sh $NV && cd $B && RUN pnpm store path; }   # actions/setup-node: .nvmrc; cache: pnpm (cold: the store path is looked up, nothing restored)
step "Run actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1" checkout || fail checkout
step "Restore test services after runner hardening" restore || fail restore
step "Run ./.github/actions/dangerous-git-checkout" dangerous || fail dangerous-git-checkout
step "Detect Better Auth integration harness" detect || fail detect
step "Install pnpm" pnpm_ || fail "Install pnpm"
step "Setup Node.js (version from .nvmrc)" node_ || fail "Setup Node.js"
cd $B
step "Install dependencies" RUN bash -c "cd $B && pnpm install --frozen-lockfile --config.platform=linux --config.architecture=x64" || fail install
step "Create .env" RUN bash -c "cd $B && pnpm dev:setup" || fail "Create .env"
step "Point .env at the CI services + test database" RUN bash -c "cd $B && \
  sed -i 's|REDIS_URL=.*|REDIS_URL=redis://localhost:6379|' .env && \
  sed -i 's|DATABASE_URL=.*|DATABASE_URL=postgresql://postgres:postgres@localhost:5432/formbricks_ba_test?schema=public|' .env && \
  sed -i 's|PASSWORD_RESET_DISABLED=.*|PASSWORD_RESET_DISABLED=0|' .env && \
  sed -i 's|AUTHZED_CONSISTENCY=.*|AUTHZED_CONSISTENCY=fully_consistent|' .env" || fail "Point .env"
step "Build workspace package dependencies" RUN bash -c "cd $B && pnpm build --filter=@formbricks/web^..." || fail build
# The two Verify steps run test files of their own (not in results.json); a failure is recorded in job-exit.txt and the
# job goes on (on GitHub it would stop: reported).
step "Verify online migration recovery against PostgreSQL" RUN ONLINE_UPGRADE_TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres \
  bash -c "cd $B && pnpm --filter @formbricks/database exec vitest run src/scripts/online-upgrade.integration.test.ts src/scripts/migration-runner.integration.test.ts migration/20261104140000_backfill_matrix_condition_ids/migration.integration.test.ts migration/20261201120002_backfill_contact_directories/migration.integration.test.ts"
step "Verify online queue handoff against Redis" RUN ONLINE_UPGRADE_TEST_REDIS_URL=redis://localhost:6379/14 \
  bash -c "cd $B && pnpm --filter @formbricks/jobs exec vitest run src/upgrade.integration.test.ts"
# --- untimed: the code generator of `pnpm test:integration` (its first half, run once as in setup.sh) and files.txt:
# n = files our test command runs, m = files the GitHub step's command runs (`vitest list --filesOnly`, the runner's own)
RUN bash -c "cd $B/apps/web && node integration/gen-boolean-client.mjs" >> $O/job.log 2>&1 || fail gen-boolean-client
. $H/formbricks/testenv.sh
n=$(RUN bash -c "cd $B/apps/web && $(testcmd /dev/null | sed 's/ vitest run / vitest list --filesOnly /; s/ --reporter=.*//')" 2>>$O/job.log | grep -c '\.test\.')
m=$(RUN bash -c "cd $B/apps/web && pnpm exec dotenv -e ../../.env -- vitest list --filesOnly --config vitest.integration.config.mts" 2>>$O/job.log | grep -c '\.test\.')
echo "$n $m" > $O/files.txt
echo "job.sh: done; $(wc -l < $O/steps.txt) steps; files $n $m; exits: $(awk '{print $NF}' $O/job-exit.txt | tr '\n' ' ')"
