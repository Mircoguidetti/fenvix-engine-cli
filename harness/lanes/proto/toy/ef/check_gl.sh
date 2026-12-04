#!/bin/bash
# check_gl.sh OUT A4_FX A5_FX : checks g and l of REPORT-M0 (the A4 and A5 reviewer fixtures) on this head, each trace
# with "Z end" appended (zend.py); prints the same lines as scan/auth/check-g.txt and check-l.txt and diffs them.
H=$(cd "$(dirname "$0")/../.." && pwd); O=$1; R=$(cd $H/../scan/auth && pwd); rm -rf $O; mkdir -p $O
run(){ local src=$1 tag=$2 x=$3   # the fixtures in the recorded order
  for c in $(grep -oE "triangle-$tag/fx/[^ ]+" $R/check-$x.txt | sed 's|.*/||'); do d=$src/$c; cp -a $d $O/$tag-$c; python3 $H/toy/ef/zend.py $O/$tag-$c
  echo "\$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-$tag/fx/$c"
  LANG=C.UTF-8 python3 -I $H/analyze_m.py $O/$tag-$c 2>&1 | grep -E '^JOB|^[ab] lane'; done; }
run $2 a4 g > $O/check-g.txt; run $3 a5 l > $O/check-l.txt
for x in g l; do sed -n '/^\$ LANG/,$p' $R/check-$x.txt | grep -vE '^\$ \(check|^doors|^OK' > $O/rec-$x.txt
  if diff <(grep -v "^\$" $O/rec-$x.txt | cut -c1-200) <(grep -v "^\$" $O/check-$x.txt | cut -c1-200) > $O/diff-$x.txt; then echo "check $x: every fixture gives its recorded verdict ($(grep -c '^\$' $O/check-$x.txt) fixtures)"; else echo "check $x: DIFFERS"; cat $O/diff-$x.txt; fi
done
