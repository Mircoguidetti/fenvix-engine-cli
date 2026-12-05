#!/bin/bash
# RL1 row-level read-set probe (coordinator 05:05): rekey 1/4 SERIAL2 on the b3439cb scratch copy /srv/rl1; the only change:
# every lane-side Postgres runs with log_statement=all, log_line_prefix=%m_[%p]_, log_parameter_max_length=-1
# (run_lane_m.sh). CAPDUMP: security_events at F16, F17, F36, F60, F90, F110.
set -u; P=/srv/rl1/harness/lanes/proto; D=/srv/tri/rekey-rl1-1
[ ! -e $D ] || { echo "$D exists: refused"; exit 3; }; mkdir -p $D
c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null
date +%s%N > $D/t0
bash $P/rekey/setup.sh 7e6f856148c568a9de8cbf56adc3532c179f7afc > $D/setup.log 2> $D/setup-steps.txt || { echo "setup failed" > $D/det.fail; }
if [ ! -e $D/det.fail ]; then
  cd /srv/rl1 && APP=rekey SERIAL2=1 CAPDUMP="F16:security_events F17:security_events F36:security_events F60:security_events F90:security_events F110:security_events" bash $P/scan_app.sh 1/4 $D/run > $D/scan_app.txt 2>&1
  python3 $P/classes.py probe $D/run/scan $D/run/scan.json > $D/classes.txt 2> $D/classes.err
fi
date +%s%N > $D/t1; echo done > $D/det.done
