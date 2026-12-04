#!/bin/bash
# run_e3_chunk.sh OUT [A5_FX_DIR] : analyze_m.py on the E3 chunk fixture (and on each A5 reviewer fixture, if given) with
# the default chunk and with TRACE_CHUNK = 1 .. size of the trace + 1; every output must be byte-identical (cmp).
H=$(cd "$(dirname "$0")/../.." && pwd); O=$1; rm -rf $O; mkdir -p $O
python3 $H/toy/ef/mkfx_e3.py $O/e3chunk
python3 $H/toy/ef/zend.py $O/e3chunk
DIRS="$O/e3chunk"; [ -n "${2:-}" ] && for d in $2/*/; do cp -a $d $O/a5-$(basename $d); python3 $H/toy/ef/zend.py $O/a5-$(basename $d); DIRS="$DIRS $O/a5-$(basename $d)"; done
for d in $DIRS; do
  LANG=C.UTF-8 python3 -I $H/analyze_m.py $d > $d.ref 2>&1
  n=$(stat -c %s $d/trace.out); diff=0
  for c in $(seq 1 $((n + 1))); do TRACE_CHUNK=$c LANG=C.UTF-8 python3 -I $H/analyze_m.py $d > $d.c 2>&1; cmp -s $d.ref $d.c || { diff=$((diff+1)); echo "  differs at TRACE_CHUNK=$c"; }; done
  echo "$(basename $d): trace $n bytes, chunk sizes 1..$((n+1)): $diff differ; $(grep -E '^JOB' $d.ref | cut -c1-120) | $(grep -E '^b lane' $d.ref | cut -c1-100)"
done
