#!/bin/bash
# j9.sh : J-9 (Amendment 5). After J-5's records are done: 3 serial runs of CI's command inside the engine (detjs --det,
# FENVIX_JOB_SERVICES=2: real clocks, seeds on), through the proxy recording each pooled connection's statement
# sequence (PROXY_C2S=1), cheap holds; then c4.py on the three.
set -u
J=/srv/jl; H=/home/user/fenvix-engine-cli/harness/jest-lanes
until [ -f $J/j5/done ]; do sleep 30; done
cp $H/{lane.sh,proxy.py,ctl.py,holdenv.js,runner.js,c4.py} $J/ && chmod a+rX $J/*.py $J/*.js $J/*.sh
for i in 1 2 3; do rm -rf /tmp/jest_*; SERIALREF=1 ENGINE=1 PROXY_C2S=1 bash $J/lane.sh $J/eng$i; done
python3 $J/c4.py $J/eng1 $J/eng2 $J/eng3 --json $J/c4-eng.json > $J/c4-eng.txt 2>&1
echo J9DONE > $J/j9.done
