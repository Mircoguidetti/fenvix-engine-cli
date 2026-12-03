#!/bin/bash
# p1.sh OUT : probe P1 of the trip (section 7): the per-file arm, serially, 3 times, against singleFork serially, 3 times
# (SF_DIRS: existing singleFork serial runs of the same commit and command on this machine, or empty to run them).
H=$(cd $(dirname $0) && pwd); O=$1; mkdir -p $O
for i in 1 2 3; do ARM=perfile bash $H/rekey/serial.sh $O/perfile-$i; done
if [ -z "${SF_DIRS:-}" ]; then for i in 1 2 3; do bash $H/rekey/serial.sh $O/singlefork-$i; done; SF_DIRS="$O/singlefork-1 $O/singlefork-2 $O/singlefork-3"; fi
python3 $H/compare.py --serial $SF_DIRS --proto $O/perfile-{1,2,3} > $O/compare.txt 2>&1
echo "p1 done"; cat $O/compare.txt | head -20
