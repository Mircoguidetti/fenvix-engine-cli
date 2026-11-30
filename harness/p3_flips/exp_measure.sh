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
#   rounds codex-multi-auth (or ROUNDS_REPO), parallel phase only, ROUNDS (default 5) rounds each running the base
#          then the option back to back (agentsys method of merge-gates D2: the median of the per-round ratios);
#          out $PM_WORK/p1/wall/rounds-<option>/<repo>/{base,opt}.r<i>; summary printed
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
mkdir -p "$work/p1/wall" "$work/logs"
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
  rounds)
    repo=${ROUNDS_REPO:-codex-multi-auth}; n=${ROUNDS:-5}; [ "$opt" = base ] && { echo "rounds needs an option"; exit 2; }
    out=$work/p1/wall/rounds-$opt/$repo; mkdir -p "$out"
    for i in $(seq 1 "$n"); do
      for side in base opt; do
        d=$out/$side.r$i; [ -f "$d/done" ] && continue
        if [ $side = base ]; then e=$BASE_ENGINE; else e=$engine; fi
        FENVIX_ENGINE=$e python3 harness/parallel_measure/measure.py --spec harness/parallel_measure/specs.json \
          --name "$repo" --reps 1 --workers "$(nproc)" --skip bare,plain,plain_par,serial --out "$d/run" >> "$d.log" 2>&1 < /dev/null
        rc=$?; mkdir -p "$d"; [ $rc -eq 0 ] && touch "$d/done"; echo "   round $i $side exit $rc $(date -u +%T)"
      done
    done
    python3 - "$out" "$n" <<'PY'
import json, statistics, sys
out, n = sys.argv[1], int(sys.argv[2])
def par(side, i):
    for l in open(f"{out}/{side}.r{i}.log"):
        if '"kind": "par"' in l:
            return json.loads(l)["wall_s"]
rs = []
for i in range(1, n + 1):
    b, o = par("base", i), par("opt", i)
    if b and o:
        rs.append(o / b); print(f"   round {i}: base {b} s, option {o} s, ratio {o / b:.3f}")
print(f"   median of {len(rs)} per-round ratios: {statistics.median(rs):.3f}" if rs else "   no complete round")
PY
    ;;
  npm)
    # the big-trace suites write 600 MiB traces and some suites npm-install runners: a full disk turns them red
    # (2026-11-29: option 1's first npm test ran out of space, ENOSPC; that run is not used)
    free=$(df -Pk / | awk 'NR==2 {print $4}'); [ "$free" -ge 6000000 ] || { echo "refused: only ${free} KiB free"; exit 2; }
    echo "   free before: $(df -h / | awk 'NR==2 {print $4}')"
    (cd "$engine/node" && npm test > "$work/p1/npm-test-x-$opt.log" 2>&1); echo "   exit $?"
    echo "   free after: $(df -h / | awk 'NR==2 {print $4}')"; grep -c ENOSPC "$work/p1/npm-test-x-$opt.log" | sed 's/^/   ENOSPC lines: /'
    grep -E "^# (tests|pass|fail|cancelled|skipped)" "$work/p1/npm-test-x-$opt.log"; grep -E "^not ok" "$work/p1/npm-test-x-$opt.log" ;;
  *) echo "unknown step $step"; exit 2 ;;
esac
echo "== done $(date -u +%T)"
