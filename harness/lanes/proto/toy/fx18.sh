#!/bin/bash
# toy/fx18.sh OUT [PROTO_DIR] : runs toy fixture fx18 on 2 lanes (proto_m.sh) with a watcher that forces pid numbers
# (/proc/sys/kernel/ns_last_pid, the root pid namespace: the sensor's pids):
#  1. it finds the global pid X of f0's job child ("fx18-job-child") and waits for it to exit;
#  2. when f1 waits (lane 1's root has /tmp/fx18-f1-waiting), a helper inside lane 1's mount namespace (root pid
#     namespace, not the job's) forks until its child gets X; that child writes /tmp/fx18-nonjob-written;
#  3. it sets ns_last_pid to X-1 and creates lane 1's /tmp/fx18-go: f1's busy loop then forks its grandchild, which
#     should take X and write /tmp/fx18-real.
# The watcher's log is OUT.watch; whether each X fork happened is read from the trace afterwards.
P=${2:-$(cd $(dirname $0)/.. && pwd)}; O=$1; W=$O.watch; rm -rf $O; : > $W
( cd $P && APP=toy TOYV=4.1.12 TOYFIX=fx18 NOWJ=1 C1=1 ARM=perfile bash proto_m.sh $O 2 > $O.out 2>&1 ) & RUN=$!
X=""; until [ -n "$X" ] || ! kill -0 $RUN 2>/dev/null; do X=$(pgrep -n -f 'fx18-job-child'); sleep 0.05; done
echo "X=$X (f0's job child)" >> $W
while kill -0 $X 2>/dev/null; do sleep 0.05; done; echo "X exited" >> $W
L1=""; until [ -n "$L1" ]; do L1=$(pgrep -f 'run_lane_m.sh 1 lane' | head -1); sleep 0.1; done; echo "lane 1 script $L1" >> $W
until nsenter -t $L1 -m test -e /lanes/1/root/tmp/fx18-f1-waiting 2>/dev/null; do sleep 0.05; done; echo "f1 waits" >> $W
nsenter -t $L1 -m -- sh -c "for i in \$(seq 1 300); do echo $((X-1)) > /proc/sys/kernel/ns_last_pid; sh -c '[ \$\$ -eq $X ] && { echo nonjob > /tmp/fx18-nonjob-written; : > /tmp/fx18-hit; }; :'; [ -e /tmp/fx18-hit ] && { echo \"helper: hit after \$i tries\"; break; }; done; rm -f /tmp/fx18-hit /tmp/fx18-nonjob-written" >> $W 2>&1
nsenter -t $L1 -m -- sh -c "echo $((X-1)) > /proc/sys/kernel/ns_last_pid; : > /lanes/1/root/tmp/fx18-go" >> $W 2>&1; echo "go given" >> $W
wait $RUN; echo "run rc=$?" >> $W
