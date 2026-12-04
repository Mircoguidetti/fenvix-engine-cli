#!/bin/bash
# e3prep.sh RUN_OUT W : a /lanes copy from RUN_OUT/rec (traces gunzipped) at W/lanes, and the run's other outputs at W/out
set -e
R=$1; W=$2; rm -rf $W; mkdir -p $W/lanes $W/out
cp -a $R/rec/. $W/lanes/; for g in $W/lanes/trace*.out.gz; do gunzip $g; done
(cd $R && cp -a $(ls | grep -vE '^(rec|analyze_m.txt|decision.txt|decision.json|next.txt)$') $W/out/ 2>/dev/null) || true
