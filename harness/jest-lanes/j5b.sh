#!/bin/bash
# j5b.sh : J-5's records again, after J-9: the recorder marks the proxy at the main holds (M0's intervals), and the job
# runs inside the engine (ENGINE=1: detjs --det, FENVIX_JOB_SERVICES=2). Then scan.py and rl3.py (RL3b).
set -u
J=/srv/jl; H=/home/user/fenvix-engine-cli/harness/jest-lanes
until [ -f $J/j9.done ]; do sleep 30; done
cp $H/{lane.sh,m0rec.py,j5.sh,proxy.py,ctl.py,holdenv.js,runner.js} $J/ && cp -r $H/m0 $J/ && chmod -R a+rX $J/m0 $J/*.py $J/*.js $J/*.sh
ENGINE=1 bash $J/j5.sh $J/j5b > $J/j5b.log 2>&1
for d in $J/j5b/scan/rec/*/pgdata; do rm -rf -- "$d"; done
(cd $J/m0 && READSET_DB=backenly_test python3 scan.py $J/j5b/scan 1814620 > $J/j5b/scan.json 2> $J/j5b/scan.err)
(cd $J/m0 && RL3_REFUSED=r211 RL3_USER=postgres RL3_DB=backenly_test PGPASSWORD=postgres python3 rl3.py $J/j5b $J/m0 25500 > $J/j5b/rl3-r211.out 2> $J/j5b/rl3-r211.err; cp rl3-r211.json $J/j5b/)
echo J5BDONE > $J/j5b.done
