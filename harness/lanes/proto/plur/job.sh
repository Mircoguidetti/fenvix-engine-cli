#!/bin/bash
# plur/job.sh OUTDIR [COMMIT] : the GitHub job "test (22)" of plur's .github/workflows/ci.yml at COMMIT (8a64cfd), from
# a fresh checkout with cold caches, every step before the test step (`pnpm test`; serial.sh or proto_m.sh runs it).
# The service (postgres, pgvector/pgvector:pg16) is app_prep's (services.sh). Appends `step <name> <ms>` per step to
# OUTDIR/steps.txt, names as GitHub shows them (a `run:` step without a name: "Run <its first line>"; a `uses:` step
# without a name: "Run <action>@<ref>"). Stops at the first failing step, as the job does.
# Untimed, before the steps: the service image pulled (mirror.gcr.io when Docker Hub answers 429), Node 22 (the matrix
# entry; setup-node's `22` = the latest 22.x on nodejs.org), a local bare mirror of the app (all refs and tags:
# fetch-depth 0), the job user's caches emptied, and a venv standing for the runner's own python3 (GitHub's runner
# lets `python3 -m pip install` write to it; this machine's python3 is externally managed).
set -u
H=$(cd $(dirname $0)/.. && pwd); O=$1; C=${2:-8a64cfd}; mkdir -p $O; S=$O/steps.txt
B=/home/runner/plur; M=/srv/mirrors/plur.git; NODEV=22.23.5; IMG=pgvector/pgvector:pg16
# --- untimed
docker image inspect $IMG >/dev/null 2>&1 || docker pull -q $IMG >/dev/null 2>&1 || { docker pull -q mirror.gcr.io/$IMG >/dev/null && docker tag mirror.gcr.io/$IMG $IMG; } || { echo "image $IMG not pulled"; exit 3; }
NODE=$(bash $H/node.sh $NODEV) || { echo "node $NODEV not installed"; exit 3; }
[ -n "${NODE_EXTRA_CA_CERTS:-}" ] && install -m 644 "$NODE_EXTRA_CA_CERTS" /usr/local/share/proxy-ca.crt
[ -d $M ] || git clone -q --mirror https://github.com/plur-ai/plur $M || { echo "mirror not made"; exit 3; }
git -c safe.directory=$M -C $M cat-file -e $C^{commit} 2>/dev/null || git -c safe.directory=$M -C $M fetch -q --tags origin '+refs/*:refs/*' || { echo "mirror fetch failed"; exit 3; }
chown -R runner:runner $M
rm -rf $B /home/runner/.pl /home/runner/.npm /home/runner/.cache /home/runner/.local/share/pnpm /home/runner/.gitconfig /home/runner/.jobvenv
runuser -u runner -- python3 -m venv /home/runner/.jobvenv || { echo "venv not made"; exit 3; }
NETENV=$(env | grep -iE '^(https?|no)_proxy=' | tr '\n' ' ')
RUN(){ runuser -u runner -- env -i HOME=/home/runner PATH=/home/runner/.jobvenv/bin:$NODE:/home/runner/.pl/bin:/usr/local/bin:/usr/bin:/bin \
  CI=true GITHUB_ACTIONS=true NPM_CONFIG_PREFIX=/home/runner/.pl NODE_EXTRA_CA_CERTS=/usr/local/share/proxy-ca.crt \
  SSL_CERT_FILE=/usr/local/share/proxy-ca.crt PIP_CERT=/usr/local/share/proxy-ca.crt $NETENV bash -e -c "$2"; }
step(){ local n=$1 t=$(date +%s%N); RUN "$n" "$2"; local rc=$?; echo "step $n $(( ($(date +%s%N)-t)/1000000 ))" >> $S
  [ $rc = 0 ] || { echo "job.sh: step '$n' failed (exit $rc)" >&2; exit $rc; }; }
# --- the job's steps (ci.yml, job `test`, matrix node-version 22)
step "Run actions/checkout@11d5960a326750d5838078e36cf38b85af677262" "git clone -q $M $B && cd $B && git -c advice.detachedHead=false checkout -q $C"
step "Run pnpm/action-setup@b906affcce14559ad1aafd4ab0e942779e9f58b1" "npm install -g pnpm@9 >/dev/null && pnpm --version"
step "Run actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020" "node --version"   # cache: pnpm, cold: no restore
step "Run pnpm install --frozen-lockfile" "cd $B && pnpm install --frozen-lockfile"
step "Install Codex for real registration tests" "cd $B && npm install -g --no-audit --no-fund @openai/codex@0.160.1"
step "Run git config --global user.email \"ci@plur.ai\"" "cd $B && git config --global user.email \"ci@plur.ai\""
step "Run git config --global user.name \"PLUR CI\"" "cd $B && git config --global user.name \"PLUR CI\""
step "Run pnpm build" "cd $B && pnpm build"
step "Type-check core (module-cycle gate)" "cd $B && pnpm --filter @plur-ai/core exec tsc --noEmit"
step "Conformance vectors — no pack vector or index entry was edited by hand" "cd $B && python3 spec/vectors/build.py --check"
step "Conformance vectors — no capsule fixture or capsules.json entry was edited by hand" "cd $B && python3 spec/vectors/build_capsules.py --check"
step "Conformance vectors — verify from outside the reference, declarations included" "cd $B && python3 spec/vectors/verify.py --index spec/vectors/index.json --capsules spec/vectors/capsules.json"
step "Type-check test suites" "cd $B && pnpm typecheck:tests"
step "Guarantee inventory — checker self-test" "cd $B && python3 scripts/test_check_guarantees.py"
step "Guarantee inventory — every stated rule is accounted for" "cd $B && node scripts/check-guarantees.mjs"
step "KNOWN_ISSUES Stage 3b v2 tracking sentinel" "cd $B && node -e \"const s=require('fs').readFileSync('docs/KNOWN_ISSUES.md','utf8'); if(!/STAGE3B_V2_TRACKING:https:\\/\\/github\\.com\\//.test(s)){console.error('KNOWN_ISSUES sentinel missing'); process.exit(1)}\""
step "Check spec schemas are in sync with Zod" "cd $B && pnpm --filter @plur-ai/core gen:schemas && git diff --exit-code spec/"
step "Assert better-sqlite3 built — the gated suites must run, not skip" "cd $B/packages/core && node -e \"require('better-sqlite3'); console.log('better-sqlite3 present — the sqlite-gated suites will run')\""
step "Install the outside provenance implementations" "cd $B && python3 -m pip install --quiet -r spec/examples/requirements.txt"
step "Assert the outside implementations are importable — the conformance suite must run, not skip" "cd $B && python3 -c \"import rdflib, prov.model; print('rdflib and prov present — the conformance suite will run')\""
# --- untimed, after the steps (coordinator 23:09, plur serial arm): the BGE model the tests load (core's default embedder,
# Xenova/bge-small-en-v1.5 at its pinned revision, model-pins.ts) put in the checkout's own model cache, the folder
# transformers.js and PLUR read (<@huggingface/transformers>/.cache/<model>/<revision>/<file>), so the tests do not reach
# for it through this container's egress proxy (a door that is this container's, not the job's). The outcome goes to
# OUTDIR/model.txt; a failed fetch does not stop the job (the tests then do what they do without the file).
MC=$(ls -d $B/node_modules/.pnpm/@huggingface+transformers@*/node_modules/@huggingface/transformers 2>/dev/null | head -1)/.cache/Xenova/bge-small-en-v1.5/ea104dacec62c0de699686887e3f920caeb4f3e3
for f in config.json tokenizer.json tokenizer_config.json onnx/model.onnx; do
  RUN model "mkdir -p $MC/$(dirname $f) && { [ -s $MC/$f ] || { curl -sSfL --max-time 900 -o $MC/$f.part https://huggingface.co/Xenova/bge-small-en-v1.5/resolve/ea104dacec62c0de699686887e3f920caeb4f3e3/$f && mv $MC/$f.part $MC/$f; }; }" >> $O/model.txt 2>&1 \
    && echo "model file $f: $(sha256sum $MC/$f | cut -c1-64)" >> $O/model.txt || { echo "model file $f: NOT FETCHED" >> $O/model.txt; rm -f $MC/$f.part; }
done
echo "job.sh: $(grep -c '^step ' $S) steps done; model: $(grep -c 'NOT FETCHED' $O/model.txt) of 4 files not fetched"
