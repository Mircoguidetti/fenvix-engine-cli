#!/bin/bash
# live.sh SENSOR_BT OUT : RH-E5's sensor fixture (new-brain main-eng-review-reset-hold-20261205.md "RH-E5").
# A private mount namespace stands for a lane; the sensor watches it alone. In it, a non-leader thread calls execve
# (threxec: the kernel's de_thread gives it the leader's pid, so its execve exit never finds the entry saved under its
# own tid). On the host, ns_last_pid is set so that the next task takes that tid, and the task runs openat (cat).
# MEASURED before the fix: the stale entry is printed as the host task's P record, in the host's namespace (capir's
# "a record of no known namespace"). Pass after the fix: an X record names the lane-side enter, and no record of the
# host's namespace is printed.
set -u; BT=$1; O=$2; H=$(cd $(dirname $0) && pwd); mkdir -p $O
gcc -O1 -o $O/threxec $H/threxec.c -lpthread || exit 2
unshare -m --propagation private sleep 300 & NP=$!; sleep 0.5
N=$(stat -Lc %i /proc/$NP/ns/mnt); HN=$(stat -Lc %i /proc/self/ns/mnt); echo "lane ns $N host ns $HN" > $O/ns.txt
BPFTRACE_MAX_STRLEN=200 BPFTRACE_MAX_PROBES=1024 bpftrace -q $BT $N 0 0 > $O/trace.out 2> $O/trace.err & B=$!
until head -1 $O/trace.out 2>/dev/null | grep -q FENVIX; do kill -0 $B 2>/dev/null || { echo "sensor failed: $(tail -3 $O/trace.err)"; exit 2; }; sleep 0.5; done
nsenter -t $NP -m $O/threxec > $O/threxec.out 2>&1
T=$(sed -n 's/^thread tid //p' $O/threxec.out)
echo $((T - 1)) > /proc/sys/kernel/ns_last_pid; cat /etc/hostname > $O/cat.out & C=$!; wait $C
echo "stale tid $T, host task pid $C" >> $O/ns.txt
sleep 1; kill -INT $B; wait $B; kill $NP 2>/dev/null
python3 - $O $N $HN $T <<'PY'
import sys
O, N, HN, T = sys.argv[1:]
host = [l for l in open(O + '/trace.out', errors='replace') if l.split(' ')[2:3] == [HN]]
x = [l for l in open(O + '/trace.out', errors='replace') if l.startswith('X ')]
print('records in the host namespace: %d%s' % (len(host), (': ' + host[0][:120].strip()) if host else ''))
print('X records: %d%s' % (len(x), (': ' + x[0].strip()) if x else ''))
ok = not host and any(l.split()[2] == N and l.split()[4] == T for l in x)
print('RH-E5 live:', 'pass' if ok else 'FAIL (red)')
PY
