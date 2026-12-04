#!/bin/bash
# run_zend.sh OUT ZEND_FX : code review round 1, P1 (new-brain fixtures/m0-e2-zend): each case is the E3 chunk fixture
# (mkfx_e3.py) with its trace.out replaced; analyze_m.py's JOB line and the a/b paths it reads.
H=$(cd "$(dirname "$0")/../.." && pwd); O=$1; rm -rf $O; mkdir -p $O
for c in noz zmid zpath; do
  python3 $H/toy/ef/mkfx_e3.py $O/$c; cp $2/$c/trace.out $O/$c/trace.out
  LANG=C.UTF-8 python3 -I $H/analyze_m.py $O/$c > $O/$c.txt 2>&1
  echo "== $c: $(grep '^JOB' $O/$c.txt | cut -c1-140)"
  python3 -c "
import sys; sys.path.insert(0, '$H'); import tracefile
r, bad, cut = tracefile.read('$O/$c/trace.out', {'1001', '1002'})
print('   P paths holding a newline:', [x[2][0] for x in r if x[1][0] == 'P' and x[2] and '\n' in x[2][0]], '| bad:', bad[:2])"
done
