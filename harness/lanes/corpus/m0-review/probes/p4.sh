#!/bin/bash
# p4.sh PROTO OUT [WORK] : CR-M0-P4. The fx29 run (scan/newline/nf1/fx29: a forged record head inside a path) re-judged with
# PROTO's analyze_m.py, (a) as stored but without framing.txt (the side file gone), (b) with framing.txt, (c) with the
# sensor's format line "FENVIX-TRACE nf1" put first in each trace and no framing.txt. Pass: F1 is not PROVEN in (a)
# (fail closed) and F1 is UNPROVEN in (c).
P=$1; O=$2; R=$(cd $(dirname $0)/../../../scan/newline/nf1/fx29 && pwd); W=${3:-$(mktemp -d)}; mkdir -p $O   # CR-M0-13: no /srv
PREP=$(cd $(dirname $0)/../../../scan/findings/e3 && pwd)/e3prep.sh
run(){ python3 $P/analyze_m.py $W/lanes 2>&1 | grep -aE "^O?F[0-9]+ lane|^JOB" | cut -c1-220 > $O/$1.txt; }
bash $PREP $R $W >/dev/null; rm -f $W/lanes/framing.txt; run a-noside
cp $R/rec/framing.txt $W/lanes/; run b-side
rm -f $W/lanes/framing.txt; for t in trace.out trace-p.out trace-v2.out; do f=$W/lanes/$t; [ -f $f ] && { printf 'FENVIX-TRACE nf1\n' > $f.n; cat $f >> $f.n; mv $f.n $f; }; done; run c-fmtline
a=$(grep -c '^F1 .*-> PROVEN' $O/a-noside.txt); c=$(grep -c '^F1 .*-> UNPROVEN' $O/c-fmtline.txt)
echo "P4 (a) F1 PROVEN without the side file: $a; (c) F1 UNPROVEN with the format line: $c -> $([ $a = 0 ] && [ $c = 1 ] && echo pass || echo FAIL)" | tee $O/result.txt
rm -rf $W
