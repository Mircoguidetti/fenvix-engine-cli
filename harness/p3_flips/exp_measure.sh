#!/usr/bin/env bash
# P3 option measurements (founder D1 = A, 2026-11-28): each experiment build against the final P3 engine.
#
#   PM_WORK=/tmp/pm-p3 bash harness/p3_flips/exp_measure.sh <step> <option>
#
# option: base | tick | wall | pins. base = BASE_ENGINE (the claude/p3-flips worktree); tick / wall / pins =
#   EXP_ENGINE, which must be on claude/p3-exp-<option> (the script refuses otherwise: one worktree serves the three).
# step (each fits one harness task, under 2 h):
#   find   codex-multi-auth and ironcurtain: the two --det runs of `pins.py find` (the plain runs are the engine-free
#          ones of $PM_WORK/find-f, copied, then --resume); out $PM_WORK/find-x/<option>/<repo>/flips.json
#   wall1  nestjs-pino agentsys claudekit sqlectron ironcurtain, 1 rep: the same measure.py call as
#          harness/det_host_values/proof_run.sh; out $PM_WORK/p1/wall/x1-<option>/<repo>
#   wall3  codex-multi-auth, 3 reps; out $PM_WORK/p1/wall/x3-<option>/<repo>
#   wall3b sqlectron and ironcurtain, 3 reps (when their 1-rep wall ratio misses 1.10); out $PM_WORK/p1/wall/x3b-<option>/<repo>
#   npm    `npm test` in the engine's node/; log $PM_WORK/p1/npm-test-x-<option>.log
set -u
step=$1; opt=$2
work=${PM_WORK:?set PM_WORK}
BASE_ENGINE=${BASE_ENGINE:-/home/user/fenvix-merge1}
EXP_ENGINE=${EXP_ENGINE:-/home/user/fenvix-exp}
here=$(cd "$(dirname "$0")/../.." && pwd)
if [ "$opt" = base ]; then engine=$BASE_ENGINE; else
  engine=$EXP_ENGINE
  br=$(git -C "$engine" rev-parse --abbrev-ref HEAD)
  [ "$br" = "claude/p3-exp-$opt" ] || { echo "refused: $engine is on $br, not claude/p3-exp-$opt"; exit 2; }
fi
echo "== $step $opt engine $engine @ $(git -C "$engine" log --oneline -1) $(date -u +%T)"
cd "$here"
case $step in
  find)
    for r in codex-multi-auth ironcurtain; do
      out=$work/find-x/$opt/$r; mkdir -p "$out"
      for i in 1 2; do for k in ids runner; do
        [ -f "$out/plain$i.$k.json" ] || cp "$work/find-f/$r/plain$i.$k.json" "$out/"
      done; done
      FENVIX_ENGINE=$engine python3 harness/det_pins/pins.py find --repo "$r" --out "$work/find-x/$opt" --resume \
        > "$work/logs/findX-$opt-$r.log" 2>&1
      echo "   $r exit $? $(date -u +%T)"
      python3 -c "import json;d=json.load(open('$out/flips.json'));print('  ',d['engine_commit'],{k:d[k] for k in d if k.startswith('n_')},d['det_counts'])"
    done ;;
  wall1|wall3|wall3b)
    case $step in
      wall1) reps=1; repos="nestjs-pino agentsys claudekit sqlectron ironcurtain"; tag=x1 ;;
      wall3) reps=3; repos=codex-multi-auth; tag=x3 ;;
      wall3b) reps=3; repos="sqlectron ironcurtain"; tag=x3b ;;
    esac
    for repo in $repos; do
      out=$work/p1/wall/$tag-$opt/$repo; mkdir -p "$out"
      [ -f "$out/done" ] && { echo "   skip $repo"; continue; }
      FENVIX_ENGINE=$engine python3 harness/parallel_measure/measure.py --spec harness/parallel_measure/specs.json \
        --name "$repo" --reps $reps --workers "$(nproc)" --skip bare,plain_par --out "$out/run" >> "$out/run.log" 2>&1 < /dev/null
      rc=$?; echo "   $repo exit $rc $(date -u +%T)"; [ $rc -eq 0 ] && touch "$out/done"
    done ;;
  npm)
    (cd "$engine/node" && npm test > "$work/p1/npm-test-x-$opt.log" 2>&1); echo "   exit $?"
    grep -E "^# (tests|pass|fail|cancelled|skipped)" "$work/p1/npm-test-x-$opt.log"; grep -E "^not ok" "$work/p1/npm-test-x-$opt.log" ;;
  *) echo "unknown step $step"; exit 2 ;;
esac
echo "== done $(date -u +%T)"
