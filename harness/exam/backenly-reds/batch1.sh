#!/bin/bash
# step 1.3: every file with an engine-only red, alone under the engine on a fresh database: all controls on, then each
# of seeds,time,timers,fs,net off (B1: as a runner argument). Resumable: a probe with probe.json is skipped.
set -u
H=/home/user/fenvix-engine-cli/harness/exam
OUT=/root/exam/reds/p1
mkdir -p $OUT
python3 -c "import json;print('\n'.join(sorted({r['file'] for r in json.load(open('/root/exam/reds/rows.json'))})))" > $OUT/files.txt
while read -r f; do
  for c in on seeds time timers fs net; do
    d=$OUT/$(echo "$f" | tr / _)/$c
    [ -f $d/probe.json ] && continue
    det=""; [ $c != on ] && det="--det-disable=$c"
    python3 $H/reds_probe.py --suite backenly --exam /root/exam/q2/backenly-engine --out $d --engine --det="$det" "$f" < /dev/null >> $OUT/batch.log 2>&1
    tail -1 $OUT/batch.log
  done
done < $OUT/files.txt
echo "batch1 done $(date -u +%FT%TZ)" >> $OUT/batch.log
