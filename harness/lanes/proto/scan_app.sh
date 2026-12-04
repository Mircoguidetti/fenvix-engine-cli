#!/bin/bash
# scan_app.sh SHARD OUT : the provability scan for one rekey shard (specs/20261203-provability-scan.md, points 2-5):
# the configured serial once (serial.sh, its wall for the ceiling), then the scan run (C1 prelude, one lane, per-file
# arm, every hold recorded, fresh-at-k for every k), then scan.py -> OUT/scan.json. SERIAL2=1: see below.
H=$(cd $(dirname $0) && pwd); SH=$1; O=$2; mkdir -p $O
rm -f $O/serial/wall_ms   # no stale wall from an earlier run in this OUT (triangle review, Amendment 3)
SHARD=$SH bash $H/${APP:-rekey}/serial.sh $O/serial > $O/serial.log 2>&1
[ -s $O/serial/wall_ms ] || { echo "scan_app $SH: the configured serial did not run (see $O/serial.log): scan refused"; exit 3; }
# SERIAL2=1 (the determinism probe, cap probe harness): two lanes, each the full serial order from the same C1 copy
# (assign_m.py); rec/1 is serial A (scan.py reads it as before), rec/2 serial B; the fresh-at-k phase as today
SHARD=$SH SCAN=1 C1=1 ARM=perfile bash $H/proto_m.sh $O/scan $([ "${SERIAL2:-}" = 1 ] && echo 2 || echo 1) > $O/scan.log 2>&1
READSET_DB=$(. $H/${APP:-rekey}/testenv.sh; . $H/${APP:-rekey}/app.sh; echo $DBNAME) python3 $H/scan.py $O/scan $(cat $O/serial/wall_ms) > $O/scan.json 2> $O/scan.err
echo "scan_app $SH done"
