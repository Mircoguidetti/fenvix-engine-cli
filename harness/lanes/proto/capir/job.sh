#!/bin/bash
# capir/job.sh OUTDIR [COMMIT] : the GitHub job "Backend quality" (job `backend`) of capir's .github/workflows/ci.yml at
# COMMIT (41150c3), from a fresh checkout with cold caches, every step before the database steps of ci.yml:456-564
# (their databases, migrations and seed are app_prep's, their test files are the one test run of testenv.sh). Appends
# `step <name> <ms>` per step to OUTDIR/steps.txt, names as in the workflow. Stops at the first failing step, as the
# job does. The service (lab-postgres, postgres:18-alpine) must be up (the order's step 3: services.sh before the run):
# "Verify AI entry and isolated default fixture" reads lab_regression_ci.
# Untimed, before the steps: the service image pulled (mirror.gcr.io when Docker Hub answers 429), Node 22 (setup-node's
# `22` = the latest 22.x on nodejs.org), a local bare mirror of the app, the job user's caches emptied.
set -u
H=$(cd $(dirname $0)/.. && pwd); O=$1; C=${2:-41150c3}; mkdir -p $O; S=$O/steps.txt
B=/home/runner/capir; M=/srv/mirrors/capir.git; NODEV=22.23.5; IMG=postgres:18-alpine
# --- untimed
docker image inspect $IMG >/dev/null 2>&1 || docker pull -q $IMG >/dev/null 2>&1 || { docker pull -q mirror.gcr.io/library/$IMG >/dev/null && docker tag mirror.gcr.io/library/$IMG $IMG; } || { echo "image $IMG not pulled"; exit 3; }
NODE=$(bash $H/node.sh $NODEV) || { echo "node $NODEV not installed"; exit 3; }
[ -n "${NODE_EXTRA_CA_CERTS:-}" ] && install -m 644 "$NODE_EXTRA_CA_CERTS" /usr/local/share/proxy-ca.crt
[ -d $M ] || git clone -q --mirror https://github.com/getyak/capir $M || { echo "mirror not made"; exit 3; }
git -c safe.directory=$M -C $M cat-file -e $C^{commit} 2>/dev/null || git -c safe.directory=$M -C $M fetch -q origin '+refs/*:refs/*' || { echo "mirror fetch failed"; exit 3; }
chown -R runner:runner $M
rm -rf $B /home/runner/.cp /home/runner/.npm /home/runner/.cache /home/runner/.local/share/pnpm /home/runner/.gitconfig
FULL=$(git -c safe.directory=$M -C $M rev-parse $C^{commit})
NETENV=$(env | grep -iE '^(https?|no)_proxy=' | tr '\n' ' ')
RUN(){ runuser -u runner -- env -i HOME=/home/runner PATH=$NODE:/home/runner/.cp/bin:/usr/local/bin:/usr/bin:/bin \
  CI=true GITHUB_ACTIONS=true GITHUB_WORKSPACE=$B NPM_CONFIG_PREFIX=/home/runner/.cp NODE_EXTRA_CA_CERTS=/usr/local/share/proxy-ca.crt \
  $NETENV $1 bash -e -c "$2"; }
step(){ local n=$1 t=$(date +%s%N); RUN "${3:-}" "$2"; local rc=$?; echo "step $n $(( ($(date +%s%N)-t)/1000000 ))" >> $S
  [ $rc = 0 ] || { echo "job.sh: step '$n' failed (exit $rc)" >&2; exit $rc; }; }
DB=postgresql://postgres:lab-ci-only@127.0.0.1:5432/lab_regression_ci
# --- the job's steps (ci.yml:421-455)
step "Check out repository" "git init -q $B && cd $B && git remote add origin file://$M && git fetch -q --depth 1 origin $FULL && git -c advice.detachedHead=false checkout -q FETCH_HEAD"   # actions/checkout: fetch-depth 1, persist-credentials false
step "Set up pnpm" "npm install -g pnpm@11.18.0 >/dev/null && pnpm --version"
step "Set up Node.js" "node --version"   # node-version 22; cache: pnpm, cold: no restore
step "Install dependencies" "cd $B && pnpm install --frozen-lockfile"
step "Typecheck, test, and build" "cd $B && pnpm backend:ci"
step "Verify local research configuration and recovery" "cd $B && pnpm --filter @talent-signal/agent-host typecheck && pnpm --filter @talent-signal/agent-host build && pnpm --filter @talent-signal/agent-host test"
step "Verify AI entry and isolated default fixture" "cd $B && node --test scripts/ai-workspace-entry.test.mjs && node apps/backend/scripts/verify-default-fixture.mjs" "DATABASE_URL=$DB"
echo "job.sh: $(grep -c '^step ' $S) steps done"
