#!/bin/bash
# proto.sh OUT [LANES] : one prototype run in its own private mount namespace (the lanes' mounts and /lanes vanish
# with it), wall time in OUT/wall_ms.
H=$(cd $(dirname $0) && pwd); mkdir -p $1
t=$(date +%s%N)
unshare -m --propagation private bash $H/run.sh "$@" > $1/run.log 2>&1
echo $(( ($(date +%s%N)-t)/1000000 )) > $1/wall_ms; echo "proto: wall $(cat $1/wall_ms) ms"; cat $1/phases.txt
