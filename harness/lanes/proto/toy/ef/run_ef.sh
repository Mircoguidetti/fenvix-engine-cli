#!/bin/bash
# run_ef.sh OUT : builds every E1 trace fixture and runs analyze_m.py and decide_m.py's WJ check on it.
set -u
H=$(cd "$(dirname "$0")/../.." && pwd); E=$H/toy/ef; O=$1; rm -rf $O; mkdir -p $O
for c in qcut ecut utf8 inter; do
  python3 $E/mkef.py $O/$c-200 $c 200 && python3 $E/conv_b3.py $O/$c-200 && echo 6 > $O/$c-200/pieces.txt
  python3 $E/mkef.py $O/$c-996 $c 996 && python3 $E/conv_b3.py $O/$c-996 && echo 6 > $O/$c-996/pieces.txt
done
for c in whole300a whole1000a whole1000u long1200 split199 miss; do python3 $E/mkfx_e1.py $O/$c $c; done
for c in whole1000a whole1000u long1200; do python3 $E/mkfx_e1.py $O/$c-p5 $c 5; done   # the order's SENSOR_PIECES=5
python3 $E/zend.py $O/*/   # every trace above ends as the sensor's does since E2: "Z end"
# E2 (patch 6): the sensor did not stop cleanly. noend: plain whole1000a without "Z end"; afterend: a record after it
python3 $E/mkfx_e1.py $O/e2-noend whole1000a
python3 $E/mkfx_e1.py $O/e2-afterend whole1000a; python3 $E/zend.py $O/e2-afterend; printf 'P 41 1002 200 200 openat -100 0 0 1\x1f/w/late\n' >> $O/e2-afterend/trace.out
for d in $O/*/; do
  c=$(basename $d)
  LANG=C.UTF-8 python3 -I $H/analyze_m.py $d > $d/analyze_m.txt 2>&1; echo "== $c (exit $?)"
  grep -E '^JOB|^(a|b) lane|FALSE GREEN' $d/analyze_m.txt | cut -c1-230
done
