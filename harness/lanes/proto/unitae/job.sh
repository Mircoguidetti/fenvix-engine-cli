#!/bin/bash
# unitae/job.sh RUNDIR : the GitHub job "Integration Tests" (.github/workflows/continuous-integration.yml at e2df57d,
# job `integration`, :140-204, runs-on ubuntu-latest, no matrix; node-version 22, here 22.22.0 as setup.sh) from a fresh
# checkout with cold caches, every step up to the ones app_prep does (triangle order, step 2). One line
# `step <name> <ms>` per step into RUNDIR/steps.txt, names as GitHub shows them. Run as root after `docker rm -f` of
# every container and services.sh (triangle order, step 3); the service images are pulled by services.sh, before.
# Not here (app_prep, timed as `step prep` or phases.txt prep): "Create non-superuser app role for RLS", "Apply database
# migrations", "Seed database" (:192-201). The test step (:203-204) is `pnpm test:integration` = `react-router typegen &&
# vitest run ...`: its typegen half is timed here as its own step (it writes generated files, so it stays out of the
# lanes' test command), its vitest half is serial.sh or proto_m.sh.
# This machine reaches the internet only through the agent proxy: Node's fetch is pointed at it (NODE_USE_ENV_PROXY=1,
# as setup.sh; the i18n compile loads its plugins from cdn.jsdelivr.net). Steps not run here: left_out.txt.
set -u
O=$1; mkdir -p $O; : > $O/steps.txt; : > $O/job-exit.txt
H=$(cd $(dirname $0)/.. && pwd)
SHA=e2df57d86184b963f88a1a151f358f772a7e372e; B=/home/runner/unitae; NV=22.22.0
CA=/usr/local/share/proxy-ca.crt; [ -n "${NODE_EXTRA_CA_CERTS:-}" ] && [ "$NODE_EXTRA_CA_CERTS" != $CA ] && install -m 644 "$NODE_EXTRA_CA_CERTS" $CA
NETENV="$(env | grep -iE '^(https?|no)_proxy=' | tr '\n' ' ') NODE_EXTRA_CA_CERTS=$CA SSL_CERT_FILE=$CA GIT_SSL_CAINFO=$CA NODE_USE_ENV_PROXY=1"
JOBENV="DB_URL=postgresql://unitae:unitae@localhost:5432/unitae_test DB_RUNTIME_URL=postgresql://unitae_app:unitae_app@localhost:5432/unitae_test \
UNITAE_SESSION_SECRET=ci-test-secret-at-least-32-characters-long RESEND_API_KEY=re_test REDIS_HOST=localhost REDIS_PORT=6379"   # the job's env block (:162-168)
RUN(){ runuser -u runner -- env -i HOME=/home/runner PATH=/opt/node$NV/bin:/home/runner/.un/bin:/usr/local/bin:/usr/bin:/bin CI=true $NETENV $JOBENV "$@"; }
ms(){ echo $(( ($(date +%s%N)-$1)/1000000 )); }
step(){ local n=$1; shift; local t=$(date +%s%N); echo "== $n" >> $O/job.log; "$@" >> $O/job.log 2>&1; local e=$?
  echo "step $n $(ms $t)" >> $O/steps.txt; echo "$n $e" >> $O/job-exit.txt; return $e; }
fail(){ echo "job.sh: step failed: $1 (see $O/job.log)" >&2; exit 1; }
# --- untimed: cold caches (a fresh runner has none of these)
rm -rf $B /home/runner/.un /home/runner/.npm /home/runner/.cache /home/runner/.local/share/pnpm /opt/node$NV
# --- the job's steps (:173-201)
checkout(){ mkdir -p $B && chown runner:runner $B && cd $B && RUN git init -q && RUN git remote add origin https://github.com/Unitae/unitae && \
  RUN git -c protocol.version=2 fetch -q --no-tags --depth=1 origin $SHA && RUN git -c advice.detachedHead=false checkout -q --force $SHA; }
pnpm_(){ runuser -u runner -- env -i HOME=/home/runner PATH=/opt/node24/bin:/usr/local/bin:/usr/bin:/bin $NETENV \
  sh -c "npm install -g --prefix /home/runner/.un pnpm@10.26.1 && /home/runner/.un/bin/pnpm --version"; }   # packageManager pnpm@10.26.1; the runner's own Node installs it, as pnpm/action-setup does
node_(){ bash $H/node.sh $NV && cd $B && RUN pnpm store path; }   # actions/setup-node: node-version 22; cache: pnpm (cold: nothing restored)
step "Checkout repository" checkout || fail checkout
step "Setup pnpm" pnpm_ || fail "Setup pnpm"
step "Setup Node.js" node_ || fail "Setup Node.js"
cd $B
step "Install dependencies" RUN bash -c "cd $B && pnpm install --frozen-lockfile" || fail install
step "Generate Prisma client and i18n messages" RUN bash -c "cd $B && pnpm prisma generate && pnpm react-router typegen" || fail generate
step "Run integration tests: react-router typegen (first half of pnpm test:integration)" RUN bash -c "cd $B && pnpm exec react-router typegen" || fail typegen
# --- untimed: files.txt, n = files our test command runs, m = files the GitHub step's vitest runs (`vitest list --filesOnly`)
. $H/unitae/testenv.sh
n=$(RUN bash -c "cd $B && $(testcmd /dev/null | sed 's/ vitest run / vitest list --filesOnly /; s/ --reporter=.*//')" 2>>$O/job.log | grep -c '\.test\.')
m=$(RUN bash -c "cd $B && pnpm exec vitest list --filesOnly --config app/tests/vitest.config.integration.ts" 2>>$O/job.log | grep -c '\.test\.')
echo "$n $m" > $O/files.txt
echo "job.sh: done; $(wc -l < $O/steps.txt) steps; files $n $m; exits: $(awk '{print $NF}' $O/job-exit.txt | tr '\n' ' ')"
