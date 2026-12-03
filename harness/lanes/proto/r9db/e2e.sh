# e2e.sh : J4. The project is fx/ copied to /home/runner/r2e2e/proj, with a job-start hard link (a/hlA = b/hlB), a
# job-start symlink proj/link -> ../real (round 3 BLOCKING 2), and the two empty directories git does not keep
# (side/st, side/other; round 3 IMPORTANT 1). The prelude writes setup-out/state.json, which file V reads (IMPORTANT 3). Job-start server on 127.0.0.1:18555 (a setup-step server). Job-start
# index of the overlaid trees: hard links (hl.txt) and symlinks with their targets (sl.txt), in one walk.
# Lanes 1 and 2 traced; then a serial lane (the WJ shape: host network, host devpts), all files in serial order,
# untraced. Results under /lanes; analysis with analyze5.py (and analyze4.py on the same records, for comparison).
# Run inside `unshare -m --propagation private` with /lanes mounted (see j4.sh).
H=$(cd $(dirname $0) && pwd)
# Round 4 fixtures (revision 7): S3/S4 (a failed bind, R7-1), E2E/V2/V3 (the prelude's file list, R7-2).
# Round 5 fixtures (revision 8): S5/S6 (a UDP bind next to the prelude's TCP server, R8-1), V4/V5 (the prelude's
# environment and its other process inputs, R8-2). S7/S8 (SO_REUSEPORT, R8-1) run isolated with REUSE=1.
ORDER="A B C D E V U F G H P S1 Q1 S2 Q2 W Y Z T X1 K1 X2 K2 R N S3 S4 E2E V2 V3 S5 S6 V4 V5"
L1="A D F H S1 Q1 Y T X1 X2 R S3 E2E S5"; L2="B C E V U G P S2 Q2 W Z K1 K2 N S4 V2 V3 S6 V4 V5"
# Isolated runs (the reviewer's round 4 harness shape): J4_ORDER, J4_L1 and J4_L2 replace the three lists, and NODOOR=1
# (fx/main.js) drops the prelude's ask to 18555, so no other file or WJ trigger hides a verdict.
[ -n "$J4_ORDER" ] && { ORDER=$J4_ORDER; L1=$J4_L1; L2=$J4_L2; }
for d in /lanes/1 /lanes/2 /lanes/3; do umount -R $d/root 2>/dev/null; rm -rf $d; done
rm -f /lanes/trace.out /lanes/trace.err /lanes/hl.txt /lanes/sl.txt
B=/home/runner/r2e2e; P=$B/proj; rm -rf $P $B/real $B/setup-out; mkdir -p $P $B/real $B/setup-out; cp -a $H/fx/. $P/
mkdir -p $P/side/st $P/side/other $P/b; ln -f $P/a/hlA $P/b/hlB; ln -s ../real $P/link; chown -R 1001:1001 $B
# R11-2: the job config the engine reads (stand-in): a custom run-level reporter (TDM) and a globalSetup teardown in the main
TD=false; [ -n "$TDN$TDL$TDNDB" ] && TD=true; RP=false; [ -n "$TDM" ] && RP=true
printf '{"order": "%s", "lanes": {"1": "%s", "2": "%s"}, "serial": "3", "db_ports": [%s], "config": {"custom_reporter": %s, "teardown": %s}}\n' "$ORDER" "$L1" "$L2" "$DBSIM" $RP $TD > /lanes/plan.json
python3 -m http.server 18555 --bind 127.0.0.1 >/dev/null 2>&1 & HS=$!; sleep 1
# step 1 item 7 (database session): the job's Postgres service on 127.0.0.1:$DBSIM (postgres:16-alpine, setup step: the
# table rows), then the real services hook (hookd.py) on the host, which copies it (job_start) before any lane exists
if [ -n "$DBSIM" ]; then
  docker rm -f fxr9pg >/dev/null 2>&1
  docker run -d --name fxr9pg -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=appdb -p 127.0.0.1:$DBSIM:5432 postgres:16-alpine >/dev/null
  for i in $(seq 1 150); do psql postgresql://postgres:postgres@127.0.0.1:$DBSIM/appdb -qAtXc 'select 1' >/dev/null 2>&1 && break; sleep 0.2; done
  psql postgresql://postgres:postgres@127.0.0.1:$DBSIM/appdb -qc 'create table rows (v text)'
  rm -f /lanes/hookd.sock; python3 $H/hookd.py /lanes/hookd.sock fxr9pg $DBSIM > /lanes/hookd.log 2>&1 & HD=$!
  for i in $(seq 1 300); do [ -S /lanes/hookd.sock ] && break; sleep 0.1; done; head -1 /lanes/hookd.log
fi
echo '[]' > /lanes/reporters.json
ss -ltnH | awk '{print $4}' | sed 's/.*://' | sort -un > /lanes/jobstart-ports.txt
T0=$(date +%s%N); i=0; mkdir -p /lanes/idx
for M in $(findmnt -rn -o TARGET,FSTYPE | awk '$2 ~ /^(ext[234]|xfs|btrfs|tmpfs|squashfs|vfat|overlay)$/ {print $1}') /dev/shm; do
  case "$M" in /proc|/proc/*|/sys|/sys/*|/dev|/lanes|/lanes/*|/var/lib/docker|/var/lib/docker/*|/run/docker|/run/docker/*) continue;; esac
  i=$((i+1)); find $M -xdev \( -type f -links +1 -fprintf /lanes/idx/hl.$i '%D %i %p\n' \) -o \( -type l -fprintf /lanes/idx/sl.$i '%p\t%l\n' \) 2>/dev/null
done
cat /lanes/idx/hl.* > /lanes/hl.txt; cat /lanes/idx/sl.* > /lanes/sl.txt; rm -rf /lanes/idx
echo "job-start index: $(wc -l < /lanes/hl.txt) hard-link names, $(wc -l < /lanes/sl.txt) symlinks, $(( ($(date +%s%N) - T0) / 1000000 )) ms"
unshare -m -p -f -n --propagation private sh $H/run_lane.sh 1 $L1 > /lanes/l1.log 2>&1 &
unshare -m -p -f -n --propagation private sh $H/run_lane.sh 2 $L2 > /lanes/l2.log 2>&1 &
while [ ! -s /lanes/1/ns ] || [ ! -s /lanes/2/ns ]; do sleep 0.2; done
BPFTRACE_MAX_STRLEN=200 bpftrace -B line -q $H/sensor2.bt $(cat /lanes/1/ns) $(cat /lanes/2/ns) 0 > /lanes/trace.out 2>/lanes/trace.err &
BP=$!; while ! grep -q . /lanes/trace.out 2>/dev/null; do sleep 0.5; for n in 1 2; do nsenter -t $(pgrep -f "run_lane.sh $n" | head -1) -m true 2>/dev/null; done; done
touch /lanes/1/go /lanes/2/go; while pgrep -f "run_lane.sh [12] " >/dev/null; do sleep 0.5; done; sleep 1; kill -INT $BP; for i in $(seq 1 20); do kill -0 $BP 2>/dev/null || break; sleep 0.5; done; kill -9 $BP 2>/dev/null
unshare -m -p -f --propagation private sh -c "mkdir -p /lanes/3; touch /lanes/3/go; WJ=1 sh $H/run_lane.sh 3 $ORDER" > /lanes/l3.log 2>&1
kill $HS; wait $HS 2>/dev/null
[ -n "$DBSIM" ] && { python3 $H/hookc.py /lanes/hookd.sock quit >/dev/null; wait $HD 2>/dev/null; docker rm -f fxr9pg >/dev/null; }
# R11-2: the run-level phase once, over every file's result from both lanes (the merge-reports stand-in), with the job's config
rm -rf /lanes/merge; mkdir -p /lanes/merge; for f in $ORDER; do for n in 1 2; do [ -f /lanes/$n/$f ] && cp /lanes/$n/$f /lanes/merge/$f; done; done
FENVIX_MERGE=/lanes/merge node $H/fx/main.js > /lanes/merge-out 2>&1; echo $? > /lanes/merge-exit
echo "merge: $(cat /lanes/merge-out) exit $(cat /lanes/merge-exit)"
for n in 1 2 3; do printf 'lane %s: ' $n; for f in $ORDER _teardown; do [ -f /lanes/$n/$f ] && printf '%s ; ' "$(tr '\n' ' ' < /lanes/$n/$f | sed 's/ *$//')"; done; echo; echo "main exit $(cat /lanes/$n/main-exit)"; done
