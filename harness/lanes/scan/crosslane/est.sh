#!/bin/bash
# est.sh RUN_OUT : analyze_m.py of the branch and of the scratch variants a, b, ab on one run's records; lane-2 files
# UNPROVEN, and those whose only reasons are "wrote ... (looked up as ...)" cross-lane lines (ESTIMATED: scratch code)
R=$1; W=/srv/scratch/w-$(basename $(dirname $R))-$(basename $R); /srv/e3prep.sh $R $W >/dev/null 2>&1
for v in base:/home/user/fenvix-engine-cli/harness/lanes/proto a:/srv/scratch/a/proto b:/srv/scratch/b/proto ab:/srv/scratch/ab/proto; do
  n=${v%%:*}; P=${v#*:}; python3 $P/analyze_m.py $W/lanes > $W/$n.txt 2>&1
  python3 - $W/$n.txt $n <<'PY'
import re, sys
L = [l for l in open(sys.argv[1]) if re.match(r'(O?F\d+) lane 2 ', l)]
un = [l for l in L if '-> UNPROVEN' in l]
cross = [l for l in un if all(re.search(r'wrote .*\(looked up as ', x) for x in l.split('-> UNPROVEN: ', 1)[1].strip().split(' | '))]
anyw = sum(1 for l in un if 'looked up as any' in l)
print('%-4s lane-2 files %d, UNPROVEN %d (with an "as any" reason %d; only cross-lane reasons %d)' % (sys.argv[2], len(L), len(un), anyw, len(cross)))
PY
done
