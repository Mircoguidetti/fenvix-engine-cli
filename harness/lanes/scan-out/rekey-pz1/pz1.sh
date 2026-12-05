#!/bin/bash
# PZ1 amended (coordinator 03:54): rekey 1/4 determinism probe as rk-det.sh (b3439cb harness, SERIAL2=1, CAPDUMP F36 F2 F3 F4 F8 + security_events at F9-F35),
# the job's test command under detjs d551a00c with --det --det-epoch=2025-01-01T00:00:00Z --det-disable=order,isolation,net,fs; scratch harness /srv/pz1, only rekey/testenv.sh testcmd changed
set -u; P=/srv/pz1/harness/lanes/proto; D=/srv/tri/rekey-pz1-1
[ ! -e $D ] || { echo "$D exists: refused"; exit 3; }; mkdir -p $D
c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null
date +%s%N > $D/t0
bash $P/rekey/setup.sh 7e6f856148c568a9de8cbf56adc3532c179f7afc > $D/setup.log 2> $D/setup-steps.txt || { echo "setup failed" > $D/det.fail; }
if [ ! -e $D/det.fail ]; then
  cd /srv/pz1 && APP=rekey SERIAL2=1 CAPDUMP="F36 F2 F3 F4 F8 F9:security_events F10:security_events F11:security_events F12:security_events F13:security_events F14:security_events F15:security_events F16:security_events F17:security_events F18:security_events F19:security_events F20:security_events F21:security_events F22:security_events F23:security_events F24:security_events F25:security_events F26:security_events F27:security_events F28:security_events F29:security_events F30:security_events F31:security_events F32:security_events F33:security_events F34:security_events F35:security_events " bash $P/scan_app.sh 1/4 $D/run > $D/scan_app.txt 2>&1
  python3 $P/classes.py probe $D/run/scan $D/run/scan.json > $D/classes.txt 2> $D/classes.err
fi
date +%s%N > $D/t1; echo done > $D/det.done
