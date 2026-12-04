# j4.sh [OUT] : one J4 run end to end, in a private mount namespace with a private tmpfs /lanes, then both analyses.
# Usage: unshare -m --propagation private sh j4.sh /path/to/out   (OUT keeps the records; default: none kept)
H=$(cd $(dirname $0) && pwd); OUT=$1
mkdir -p /lanes; mount -t tmpfs tmpfs /lanes
sh $H/e2e.sh
python3 $H/analyze8.py /lanes
if [ -n "$OUT" ]; then rm -rf $OUT; mkdir -p $OUT; cp -a /lanes/merge-exit /lanes/merge-out /lanes/plan.json /lanes/jobstart-ports.txt /lanes/hl.txt /lanes/sl.txt /lanes/trace.out /lanes/trace.err $OUT/
  for n in 1 2 3; do mkdir -p $OUT/$n; cp /lanes/$n/ns /lanes/$n/main-exit /lanes/$n/ps-* /lanes/$n/snap-* $OUT/$n/ 2>/dev/null; for f in $(ls /lanes/$n | grep -vE '^(root|u|w|ctl|go|ns|mounts|main-exit|ps-.*|snap-.*)$'); do cp /lanes/$n/$f $OUT/$n/; done; done; fi
for n in 1 2 3; do umount -R /lanes/$n/root 2>/dev/null; umount /lanes/$n/root 2>/dev/null; done; umount -R /lanes
