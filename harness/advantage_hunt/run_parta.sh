#!/usr/bin/env bash
# Part A at 4 cores, the 9 P2 repositories, smallest first; waits for the volume sampler to finish (no timing noise);
# commits and pushes harness/advantage_hunt/parta after every repository.
set -u
export PM_WORK=/root/pm
REPO=/home/user/fenvix-engine-cli; AH=$REPO/harness/advantage_hunt
while pgrep -f "advantage_hunt/sample.py" >/dev/null; do sleep 60; done
ckpt() {
  cd $REPO
  for i in 1 2 3 4 5; do
    git add harness/advantage_hunt/parta 2>/dev/null && git commit -q -m "advantage hunt: Part A 4 cores, $1" -- harness/advantage_hunt/parta && break
    sleep $((i*5))
  done
  for i in 1 2 3 4; do git push -q origin claude/advantage-hunt && break; sleep $((2**i)); done
}
for r in nestjs-pino agentsys alakajam agentlang yalc ironcurtain codex-multi-auth drydock lerna-lite; do
  echo "== $(date -u +%FT%TZ) $r"
  python3 $AH/parta.py --engine /home/user/fx-eng --name $r --cores 4 --out $AH/parta
  echo "exit $?"
  ckpt "$r"
done
echo "== $(date -u +%FT%TZ) all done"
