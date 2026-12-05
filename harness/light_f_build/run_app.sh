#!/bin/bash
# harness/light_f_build/run_app.sh APP NODE_BIN_DIR : speed step 1 on one app, MEASURED on this build (harness, a
# measurement; nothing here ships). APP is a light-measure app dir name (backenly__backenly, rekey-dev__rekey).
#
#   job 1, FENVIX_LIGHT=step1: install (a miss: full install), dbsetup (a miss: full load), stop, build
#   job 2, FENVIX_LIGHT=step1: install, dbsetup, stop                 (a restore, or a full install with the reason)
#   serial, FENVIX_LIGHT unset: install, dbsetup, stop                 (today's job, through the same binary)
#
# Every job starts from the state a runner starts from: a clean checkout at the sha, an empty HOME (so empty npm
# and pnpm caches and no Prisma state), no npm prefix. The app's test commands are not run (the exam's).
# The service is this machine's PostgreSQL 16 binaries started as the image's entrypoint starts it (no docker daemon
# here); redis and the other prepare steps are not part of step 1 and are not run.
set -uo pipefail
APP=$1
NODEBIN=$2
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
BIN=${FENVIX_LIGHT_BIN:-$REPO/target/release/fenvix-light}
W=${LFB:-/srv/lfb}/$APP
SRC=$W/src
HOMEDIR=$W/home
OUT=${OUT:-$REPO/harness/light_f_build/runs/$APP}
mkdir -p "$W" "$OUT"
git -C "$REPO" show "origin/claude/light-measure:harness/light_measure/apps/$APP/job.json" > "$W/lm-job.json" || exit 1
SHA=$(node -e "console.log(require('$W/lm-job.json').sha)")
GH=$(node -e "console.log(require('$W/lm-job.json').repo)")
if [ ! -d "$SRC/.git" ]; then
  git init -q "$SRC" && git -C "$SRC" remote add origin "https://github.com/$GH" && git -C "$SRC" fetch -q --depth 1 origin "$SHA" || exit 1
fi
git -C "$SRC" checkout -q --force "$SHA" || exit 1

# JOB.json for one record dir
mkjob() {
  node -e '
const lm = require(process.argv[1]); const [W, SRC, HOMEDIR, rec, sha] = process.argv.slice(2);
const pg = (lm.services || []).find(s => s.kind === "postgres");
const pnpm = (lm.install || []).some(c => /pnpm@/.test(c));
const job = {
  repository: lm.repo, root: SRC, sha, install: lm.install,
  npm_prefix: pnpm ? W + "/npm" : undefined,
  home_state: [".cache/prisma", ".cache/checkpoint-nodejs", ".config/prisma-nodejs", ".cache/prisma-nodejs"].map(p => HOMEDIR + "/" + p),
  caches: [".npm", ".cache/pnpm", ".local/share/pnpm"].map(p => HOMEDIR + "/" + p),
  service: pg && { kind: "postgres", bin: "/usr/lib/postgresql/16/bin", port: 5432, data: W + "/pgdata", os_user: "postgres",
    user: pg.env.POSTGRES_USER || "postgres", maint_db: pg.env.POSTGRES_DB || "postgres",
    image: pg.image + " (stand-in: local PostgreSQL 16 binaries; the image is not run here)", env: pg.env },
  setup: (lm.prepare || []).filter(s => typeof s === "object" && s.service_step).map(s => ({ run: s.run, cwd: s.cwd || "" })),
  record: rec,
};
require("fs").writeFileSync(rec + "/JOB.json", JSON.stringify(job, null, 1));
' "$W/lm-job.json" "$W" "$SRC" "$HOMEDIR" "$1" "$SHA"
}

N=0
# the job's environment: a GitHub job's constants, this machine's network (proxy, CA), the app's own env
jobenv() {
  N=$((N + 1))
  local pathpfx=""
  [ -n "$(node -e "console.log((require('$W/lm-job.json').install||[]).some(c=>/pnpm@/.test(c))?1:'')")" ] && pathpfx="$W/npm/bin:"
  E=(PATH="$pathpfx$NODEBIN:/usr/local/bin:/usr/bin:/bin" HOME="$HOMEDIR" LANG=C.UTF-8 CI=true GITHUB_ACTIONS=true RUNNER_OS=Linux
     RUNNER_ARCH=X64 GITHUB_EVENT_NAME=push GITHUB_REPOSITORY="$GH" GITHUB_SHA="$SHA" GITHUB_RUN_ID=$((7000 + N))
     GITHUB_RUN_NUMBER=$N RUNNER_TRACKING_ID=github_$N
     HTTPS_PROXY="${HTTPS_PROXY:-}" https_proxy="${https_proxy:-}" NO_PROXY="${NO_PROXY:-}" no_proxy="${no_proxy:-}"
     NODE_EXTRA_CA_CERTS=/root/.ccr/ca-bundle.crt)
  [ -n "$pathpfx" ] && E+=(npm_config_prefix="$W/npm")
  while IFS= read -r kv; do E+=("$kv"); done < <(node -e "const e=require('$W/lm-job.json').env||{};for(const k of Object.keys(e)){if(!['GITHUB_SHA','CI','PGRST_HOST_BINARY','GITHUB_ENV'].includes(k))console.log(k+'='+e[k])}")
}

fresh() {
  git -C "$SRC" checkout -q --force "$SHA" && git -C "$SRC" clean -qffdx
  find "$SRC/.git/hooks" -type f ! -name '*.sample' -delete
  rm -rf "$HOMEDIR" "$W/npm"; mkdir -p "$HOMEDIR"
}

t() { date +%s.%N; }
run_job() { # tag light(1|0)
  local tag=$1 light=$2 rec="$W/rec-$1"
  rm -rf "$rec"; mkdir -p "$rec"; mkjob "$rec"; jobenv; fresh
  local L=(); [ "$light" = 1 ] && L=(FENVIX_LIGHT=step1 FENVIX_LIGHT_STORE="$W/store")
  local a b c d
  a=$(t); env -i "${E[@]}" "${L[@]}" "$BIN" install --job "$rec/JOB.json" > "$rec/install.out" 2>&1; local irc=$?
  b=$(t); env -i "${E[@]}" "${L[@]}" "$BIN" dbsetup --job "$rec/JOB.json" > "$rec/dbsetup.out" 2>&1; local drc=$?
  c=$(t); env -i "${E[@]}" "${L[@]}" "$BIN" stop --job "$rec/JOB.json"
  local brc=-
  if [ "$light" = 1 ] && [ "$tag" = job1 ]; then
    d=$(t); env -i "${E[@]}" "${L[@]}" "$BIN" build --job "$rec/JOB.json" > "$rec/build.out" 2>&1; brc=$?
    echo "build_wall_s $(echo "$(t) - $d" | bc)" >> "$OUT/$tag.walls"
  fi
  env -i "${E[@]}" "${L[@]}" "$BIN" status --job "$rec/JOB.json" > "$OUT/$tag.status.json"
  { echo "install_wall_s $(echo "$b - $a" | bc) exit $irc"; echo "dbsetup_wall_s $(echo "$c - $b" | bc) exit $drc"; echo "build_exit $brc"; } >> "$OUT/$tag.walls"
  echo "$tag: install exit $irc ($(echo "$b - $a" | bc) s), dbsetup exit $drc ($(echo "$c - $b" | bc) s), build exit $brc"
}

rm -f "$OUT"/*.walls
echo "app $APP sha $SHA node $("$NODEBIN/node" --version) bin $BIN ($(git -C "$REPO" rev-parse --short HEAD))" | tee "$OUT/run.txt"
for spec in "job1 1" "job2 1" "serial 0"; do run_job $spec | tee -a "$OUT/run.txt"; done
fresh
