#!/bin/bash
# the formbricks triangle probe on 5fc18d821 (scratch /srv/p5fc), coordinator's order; OUT new
set -u; D=/srv/tri/formbricks-probe-5fc; P=/srv/p5fc/harness/lanes/proto
[ ! -e $D ] || { echo "$D exists: refused"; exit 3; }; mkdir -p $D; chmod 777 $D
python3 -c 'import sys,json;sys.path.insert(0,"/srv/exam-wt/harness/exam");import job;json.dump(job.machine(),open(sys.argv[1],"w"))' $D/machine.json
c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null; bash $P/formbricks/services.sh > $D/services.txt 2>&1 || exit 3
bash $P/formbricks/job.sh $D || exit 3
df -k /srv > $D/df-before.txt
bash /srv/p5fc/rsspeak.sh $D/rss-peak.txt & RS=$!
[ ! -e $D/out ] || exit 3
APP=formbricks bash $P/proto_m.sh $D/out 2 > $D/proto.txt 2>&1
touch $D/rss-peak.txt.stop; wait $RS
df -k /srv > $D/df-after.txt; echo done > $D/probe.done
