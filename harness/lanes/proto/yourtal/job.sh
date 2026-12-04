#!/bin/bash
# yourtal/job.sh RUNDIR : the GitHub job "Postgres-backed suites" (.github/workflows/integration.yml at 667432c, job
# `integration`, runs-on ubuntu-24.04, no matrix; Node from .nvmrc "24": this image's /opt/node24, 24.22.3) from a fresh
# checkout with cold caches, every step up to the ones app_prep does (triangle order, step 2). One line
# `step <name> <ms>` per step into RUNDIR/steps.txt, names as GitHub shows them. Run as root after `docker rm -f` of
# every container and services.sh (triangle order, step 3).
# In app_prep (timed as `step prep` or phases.txt prep), not here: the service steps "Start RustFS", "Grant public
# read ...", "Start Valkey ...", "Start Cerbos ...", "Wait for Cerbos ..." (:171-276; services.sh starts them all fresh,
# and Cerbos mounts this checkout's policies, so they run after the checkout as in the workflow), "Bootstrap schemas and
# roles", "Apply migrations", "Seed" (:303-311), then with-test-db.mjs's create step for the test step's database. The
# test step is "apps/api (live PDP boot check)" (:331-335): serial.sh or proto_m.sh. Steps not run: left_out.txt.
set -u
O=$1; mkdir -p $O; : > $O/steps.txt; : > $O/job-exit.txt
H=$(cd $(dirname $0)/.. && pwd)
SHA=667432ceedea11e2495819f00423c9cbed4cf0dc; B=/home/runner/yourtal; NODE=/opt/node24/bin; PNPMV=12.6.0
CA=/usr/local/share/proxy-ca.crt; [ -n "${NODE_EXTRA_CA_CERTS:-}" ] && [ "$NODE_EXTRA_CA_CERTS" != $CA ] && install -m 644 "$NODE_EXTRA_CA_CERTS" $CA
NETENV="$(env | grep -iE '^(https?|no)_proxy=' | tr '\n' ' ') NODE_EXTRA_CA_CERTS=$CA SSL_CERT_FILE=$CA GIT_SSL_CAINFO=$CA"
RUN(){ runuser -u runner -- env -i HOME=/home/runner PATH=$NODE:/home/runner/.yt/bin:/usr/local/bin:/usr/bin:/bin CI=true $NETENV "$@"; }
ms(){ echo $(( ($(date +%s%N)-$1)/1000000 )); }
step(){ local n=$1; shift; local t=$(date +%s%N); echo "== $n" >> $O/job.log; "$@" >> $O/job.log 2>&1; local e=$?
  echo "step $n $(ms $t)" >> $O/steps.txt; echo "$n $e" >> $O/job-exit.txt; return $e; }
fail(){ echo "job.sh: step failed: $1 (see $O/job.log)" >&2; exit 1; }
# --- untimed: cold caches (a fresh runner has none of these; ubuntu-24.04 has no ffmpeg, the job installs it)
rm -rf $B /home/runner/.yt /home/runner/.npm /home/runner/.cache /home/runner/.local/share/pnpm
DEBIAN_FRONTEND=noninteractive apt-get purge -y -q ffmpeg >> $O/job.log 2>&1; DEBIAN_FRONTEND=noninteractive apt-get autoremove -y -q >> $O/job.log 2>&1; apt-get clean   # no .deb left in apt's cache: the install downloads, as on a fresh runner
id -nG runner | grep -qw docker || usermod -aG docker runner   # the runner user runs docker (atlas.mjs), as on GitHub
# --- the job's steps (:120-297)
checkout(){ mkdir -p $B && chown runner:runner $B && cd $B && RUN git init -q && RUN git remote add origin https://github.com/gaiadabali/yourtal && \
  RUN git -c protocol.version=2 fetch -q --no-tags --depth=1 origin $SHA && RUN git -c advice.detachedHead=false checkout -q --force $SHA; }
ffmpeg_(){ DEBIAN_FRONTEND=noninteractive timeout 150 apt-get -o Acquire::Retries=3 update -y && DEBIAN_FRONTEND=noninteractive timeout 150 apt-get -o Acquire::Retries=3 install -y ffmpeg; }
pnpm_(){ runuser -u runner -- env -i HOME=/home/runner PATH=$NODE:/usr/local/bin:/usr/bin:/bin $NETENV \
  sh -c "npm install -g --prefix /home/runner/.yt pnpm@$PNPMV && /home/runner/.yt/bin/pnpm --version"; }   # packageManager pnpm@12.6.0, as pnpm/action-setup does
node_(){ cd $B && RUN node --version && RUN pnpm store path; }   # actions/setup-node: .nvmrc "24", the runner's toolcache Node 24 (this image's /opt/node24); cache: pnpm (cold: nothing restored)
step "Checkout" checkout || fail checkout
step "Install ffmpeg (F50/F62)" ffmpeg_ || fail ffmpeg
step "Set up pnpm" pnpm_ || fail "Set up pnpm"
step "Set up Node.js" node_ || fail "Set up Node.js"
cd $B
step "Install dependencies" RUN bash -c "cd $B && pnpm install --frozen-lockfile" || fail install
# --- untimed: files.txt, n = files our test command runs, m = files the GitHub step's vitest runs (apps/api `vitest run`;
# with-test-db.mjs only wraps it), both from `vitest list --filesOnly` in apps/api; *.test.* and *.spec.* (2 contract specs)
. $H/yourtal/testenv.sh
n=$(RUN bash -c "cd $B/apps/api && $(testcmd /dev/null | sed 's/ vitest run / vitest list --filesOnly /; s/ --reporter=.*//')" 2>>$O/job.log | grep -cE '\.(test|spec)\.')
m=$(RUN bash -c "cd $B/apps/api && pnpm exec vitest list --filesOnly" 2>>$O/job.log | grep -cE '\.(test|spec)\.')
echo "$n $m" > $O/files.txt
echo "job.sh: done; $(wc -l < $O/steps.txt) steps; files $n $m; exits: $(awk '{print $NF}' $O/job-exit.txt | tr '\n' ' ')"
