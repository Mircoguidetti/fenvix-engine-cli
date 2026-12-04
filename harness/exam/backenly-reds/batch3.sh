#!/bin/bash
# step 2: the 30 files with engine-only reds, every control on, under the patched engine (H1 + H3 native service)
set -u
H=/home/user/fenvix-engine-cli/harness/exam; OUT=/root/exam/reds/p3; mkdir -p $OUT
while read -r f; do
  d=$OUT/$(echo "$f" | tr / _)/on; [ -f $d/probe.json ] && continue
  python3 $H/reds_probe.py --suite backenly --exam /root/exam/q2/backenly-engine --out $d --engine --det= --fenvix-home=/root/exam/fenvix-home-dev "$f" < /dev/null >> $OUT/batch.log 2>&1
  tail -1 $OUT/batch.log
done < /root/exam/reds/p1/files.txt
echo "batch3 done $(date -u +%FT%TZ)" >> $OUT/batch.log
