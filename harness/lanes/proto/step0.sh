#!/bin/bash
# step0.sh OUT : the Step 0 measurement on rekey "API tests (1/4)": serial 3 times (the reference), then the prototype
# 3 times with 2 lanes, one at a time (they share the job's services and this machine's 4 CPUs), then the comparison.
H=$(cd $(dirname $0) && pwd); O=$1; mkdir -p $O
for i in 1 2 3; do bash $H/rekey/serial.sh $O/serial-$i; done
for i in 1 2 3; do bash $H/proto.sh $O/proto-$i 2; done
python3 $H/compare.py --serial $O/serial-{1,2,3} --proto $O/proto-{1,2,3} > $O/compare.txt 2>&1
python3 $H/compare.py --serial $O/serial-{1,2,3} --proto $O/proto-{1,2,3} --lanes > $O/compare-lanes.txt 2>&1
echo "step0 done"; head -3 $O/compare.txt
