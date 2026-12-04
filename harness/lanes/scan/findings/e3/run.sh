#!/bin/bash
# run.sh W V SRC : analyze_m.py then decide_m.py of SRC on W (W/lanes, W/out), outputs W/V-analyze_m.txt, W/V-decision.txt, peak RSS
W=$1; V=$2; S=$3/harness/lanes/proto
python3 /srv/e3/rss.py $W/$V-analyze.time $W/$V-analyze_m.txt python3 $S/analyze_m.py $W/lanes
cp $W/$V-analyze_m.txt $W/out/analyze_m.txt; rm -f $W/out/decision.json $W/out/next.txt
python3 /srv/e3/rss.py $W/$V-decide.time $W/$V-decision.txt python3 $S/decide_m.py $W/lanes $W/out
echo "$W $V: analyze $(cat $W/$V-analyze.time) | decide $(cat $W/$V-decide.time)"
