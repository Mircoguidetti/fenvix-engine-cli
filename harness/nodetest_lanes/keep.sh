#!/bin/bash
# keep.sh RUN_OUT DEST : the compact records of one lane job (or serial run) for the repository: times, per-step phases,
# assignment, boundary, analysis and decision outputs, merged results, every lane's hold times, reporter lines and console
# (gzipped). The sensor traces, store snapshots, fd lists and fingerprint item files stay on the machine (too large).
S=$1; D=$2; mkdir -p $D
cp $S/times.txt $D/ 2>/dev/null; for f in $S/*.jsonl; do [ -e $f ] && gzip -c $f > $D/$(basename $f).gz; done
for k in s2 rls s3 s4; do [ -d $S/$k ] || continue; mkdir -p $D/$k
  cp $S/$k/{phases.txt,assign.txt,boundary.txt,boundary.json,decision.txt,decision.json,next.txt,merge.txt,merged.json,merged-sources.json} $D/$k/ 2>/dev/null
  gzip -c $S/$k/analyze_m.txt > $D/$k/analyze_m.txt.gz 2>/dev/null
  cp $S/$k/rec/{plan.json,slices.json,keys.json,sensor-stop.txt} $D/$k/ 2>/dev/null
  for n in $(cd $S/$k/rec && ls -d [0-9] v[0-9] wj 2>/dev/null); do mkdir -p $D/$k/$n
    cp $S/$k/rec/$n/{holdtimes,assign,main-exit,error,rfp-*.txt,rbytes-*.json,ps-pre.txt,_handed-pre} $D/$k/$n/ 2>/dev/null
    for f in results.jsonl console.txt; do [ -e $S/$k/rec/$n/$f ] && gzip -c $S/$k/rec/$n/$f > $D/$k/$n/$f.gz; done; done; done
du -sh $D
