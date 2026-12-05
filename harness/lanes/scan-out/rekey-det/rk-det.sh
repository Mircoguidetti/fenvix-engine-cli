#!/bin/bash
# queue (coordinator, 23:12): after the yourtal probe, 1) the rekey 1/4 determinism probe on m0-lanes b3439cb
# (SERIAL2=1, FP_ITEMS at every reset hold, CAPDUMP at F36 + the first 4 fingerprint-only cuts of scan-1.json: 2 3 4 8),
# 2) then the 84942cf re-probes (formbricks, unitae); one at a time on the machine; each OUT new
set -u; P=/srv/pb34/harness/lanes/proto; D=/srv/tri/rekey-det-1
while [ ! -e /srv/tri/yourtal-probe-5fc-3/probe.done ] && pgrep -f probe-yt3.sh >/dev/null; do sleep 30; done
[ ! -e $D ] || { echo "$D exists: refused"; exit 3; }; mkdir -p $D
c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null
date +%s%N > $D/t0
bash $P/rekey/setup.sh 7e6f856148c568a9de8cbf56adc3532c179f7afc > $D/setup.log 2> $D/setup-steps.txt || { echo "setup failed" > $D/det.fail; }
if [ ! -e $D/det.fail ]; then
  cd /srv/pb34 && APP=rekey SERIAL2=1 CAPDUMP="F36 F2 F3 F4 F8" bash $P/scan_app.sh 1/4 $D/run > $D/scan_app.txt 2>&1
  python3 $P/classes.py probe $D/run/scan $D/run/scan.json > $D/classes.txt 2> $D/classes.err
fi
date +%s%N > $D/t1; echo done > $D/det.done
bash /srv/p849/probe849.sh > /srv/p849/chain.out 2>&1
