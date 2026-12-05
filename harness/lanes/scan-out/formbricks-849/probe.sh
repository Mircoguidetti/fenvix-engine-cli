#!/bin/bash
# probes on 84942cf (scratch /srv/p849), coordinator's order: after the yourtal probe on 5fc18d821, then formbricks, then
# unitae, one at a time on the machine; each OUT new
set -u; P=/srv/p849/harness/lanes/proto
while [ ! -e /srv/tri/yourtal-probe-5fc-3/probe.done ] && pgrep -f probe-yt3.sh >/dev/null; do sleep 30; done
for APPN in formbricks unitae; do
  D=/srv/tri/$APPN-probe-849
  [ ! -e $D ] || { echo "$D exists: refused"; exit 3; }; mkdir -p $D; chmod 777 $D
  python3 -c 'import sys,json;sys.path.insert(0,"/srv/exam-wt/harness/exam");import job;json.dump(job.machine(),open(sys.argv[1],"w"))' $D/machine.json
  c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null; bash $P/$APPN/services.sh > $D/services.txt 2>&1 || { echo "$APPN services failed" > $D/probe.fail; continue; }
  bash $P/$APPN/job.sh $D > $D/job-sh.txt 2>&1 || { echo "$APPN job.sh failed" > $D/probe.fail; continue; }
  df -k /srv > $D/df-before.txt
  bash /srv/p5fc/rsspeak.sh $D/rss-peak.txt & RS=$!
  [ ! -e $D/out ] || exit 3
  APP=$APPN bash $P/proto_m.sh $D/out 2 > $D/proto.txt 2>&1
  touch $D/rss-peak.txt.stop; wait $RS
  df -k /srv > $D/df-after.txt; echo done > $D/probe.done
done
echo done > /srv/p849/chain.done
