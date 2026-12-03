# run_lane.sh N FILES... : one lane (mount, pid, net namespaces; per-mount overlays), the mini runner as user runner,
# a hold before the first start marker ('pre', round 3 IMPORTANT 3: the first file's baseline, taken after the prelude)
# and a hold at each file end, where the controller lists every leftover process (lanelist.py, no name matching) and
# snapshots the uppers. snap-0 is the job-start snapshot, taken before the runner execs. The runner main's exit status
# is kept (a prelude or teardown red sends the job to WJ).
# WJ=1 builds the serial reference (the WJ shape): the host's devpts on /dev/pts, as the serial run has it.
n=$1; shift; S=/lanes/$n; R=$S/root; H=$(cd $(dirname $0) && pwd)
sh $H/mklane.sh $n; ip link set lo up
[ -n "$WJ" ] && mount --bind /dev/pts $R/dev/pts
C=$S/ctl; mkdir -p $C/m $C/out; mkfifo $C/hold $C/ack; chmod -R 777 $C; mkdir -p $R/run/fenvix; mount --bind $C $R/run/fenvix
readlink /proc/self/ns/mnt | tr -dc 0-9 > $S/ns; while [ ! -e $S/go ]; do sleep 0.2; done
python3 $H/snap.py $S > $S/snap-0.json
cat /proc/sys/net/ipv4/ip_local_port_range > $S/portrange.txt
# DBSIM=PORT (R9-2 counter-fixtures): a lane-local server outside the job's tree on PORT, as the database hook's lane_up
# starts its server (in the serial reference it stands for the job's service). It serves the file 'db'.
# step 1 item 7 (database session): the real services hook in place of DBSIM's stand-in. hookd.py (on the host, outside
# every lane) runs lane_up for this lane's network namespace, named by this script's own pid as the host sees it (the
# lane's /proc is the host's here; `read < /proc/self/stat` is done by this shell itself). WJ (the serial reference)
# uses the job's real service, as plan L5 says: no hook.
if [ -n "$DBSIM" ] && [ -z "$WJ" ]; then read -r HP _ < /proc/self/stat; python3 $H/hookc.py /lanes/hookd.sock up $n $HP $S > $S/hook-up.json; fi
# R7-2 (round 4 BLOCKING 2): the runner gets the serial command line (plan.json "order", every file); it skips the
# files that are not the lane's after the pre hold. R8-2 (round 5 BLOCKING 2): the runner's environment is the serial
# run's (no lane variable; this script's own WJ variable is removed); the lane's file list reaches the runner only as
# /run/fenvix/lane, written during the pre hold, before the ack. The serial reference lane (WJ=1) gets no lane file.
# R8-1: at every hold the lane's socket table (`ss -tuanH`, this script runs in the lane's network namespace).
ALL=$(python3 -c "import json; print(json.load(open('/lanes/plan.json'))['order'])")
chroot $R setpriv --reuid=1001 --regid=1001 --init-groups env -u WJ sh -c "cd /home/runner/r2e2e/proj && exec node main.js $ALL" &
MAIN=$!
for f in pre "$@"; do
  read id < $C/hold
  python3 $H/lanelist.py $R $MAIN $C/workers $S/hookpids > $S/ps-$id.txt
  python3 $H/snap.py $S > $S/snap-$id.json
  ss -tuanpH > $S/ss-$id.txt   # R9-2: with owner pids
  # the hook's verdicts stand-in (D2 table writer): the lane server's rows read by the engine at each hold, outside the job's tree
  # the hook's hold and its fingerprint (N/fp-<hold>.txt, read by analyze7's table-writer check)
  [ -n "$DBSIM" ] && [ -z "$WJ" ] && python3 $H/hookc.py /lanes/hookd.sock hold $n $id $S/fp-$id.txt > $S/hook-$id.json
  [ "$id" = pre ] && [ -z "$WJ" ] && echo "$*" > $C/lane
  echo ok > $C/ack
done
wait $MAIN; echo $? > $S/main-exit; cp $C/out/* $S/ 2>/dev/null
[ -n "$DBSIM" ] && [ -z "$WJ" ] && python3 $H/hookc.py /lanes/hookd.sock down $n > $S/hook-down.json
echo "lane $n done"
