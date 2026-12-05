#!/bin/bash
# j5.sh : J-5's records in M0's layout. RUN/scan/rec/1 = serial A (one lane, every file, holds, statement log, the
# fingerprint copy at every reset hold); RUN/scan/rec/f<k> = fresh-at-k (a lane from the job-start state running only
# file F<k>), for every k >= 1, three at a time. Then keys.json at RUN/scan/rec.
set -u
RUN=${1:-/srv/jl/j5}; J=/srv/jl
mkdir -p $RUN/scan/rec
[ -f $RUN/scan/rec/1/wall.txt ] || M0REC=serial ENGINE=${ENGINE:-} bash $J/lane.sh $RUN/scan/rec/1 > $RUN/serial.out 2>&1
cp $RUN/scan/rec/1/keys.json $RUN/scan/rec/keys.json
python3 -c "
import json; k=json.load(open('$RUN/scan/rec/keys.json'))
for f, v in sorted(k.items(), key=lambda x: int(x[1][1:])):
    if v != 'F0': print(v[1:], f)" > $RUN/fresh.todo
fresh() {  # fresh <k> <file>
  [ -f $RUN/scan/rec/f$1/wall.txt ] && return
  echo "$2" > $RUN/list-f$1
  M0REC=fresh ENGINE=${ENGINE:-} M0KEYS=$RUN/scan/rec/keys.json bash $J/lane.sh $RUN/scan/rec/f$1 $RUN/list-f$1 > /dev/null 2>&1
}
export -f fresh; export RUN J ENGINE
xargs -P 3 -L 1 bash -c 'fresh "$0" "$1"' < $RUN/fresh.todo
echo J5DONE > $RUN/done
