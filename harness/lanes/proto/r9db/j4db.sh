# j4db.sh OUT : one probe-builder run with the real services hook (step 1 item 7), in a private mount namespace with a
# private tmpfs /lanes, then analyze7fp.py (analyze7 + the fixed patch FP-1/FP-2). r2/j4.sh's shape.
# Usage: <vars> unshare -m --propagation private sh j4db.sh OUT
H=$(cd $(dirname $0) && pwd); OUT=$1
mkdir -p /lanes; mount -t tmpfs tmpfs /lanes
sh $H/e2e.sh
python3 $H/analyze7fp.py /lanes
rm -rf $OUT; mkdir -p $OUT; cp -a /lanes/plan.json /lanes/jobstart-ports.txt /lanes/analysis.json /lanes/hookd.log /lanes/l1.log /lanes/l2.log /lanes/l3.log $OUT/ 2>/dev/null
for n in 1 2 3; do mkdir -p $OUT/$n; cp /lanes/$n/main-exit /lanes/$n/ps-* /lanes/$n/ss-* /lanes/$n/fp-* /lanes/$n/hook-* $OUT/$n/ 2>/dev/null
  for f in $(ls /lanes/$n); do [ -f /lanes/$n/$f ] && case $f in snap-*|ns|mounts) ;; *) cp /lanes/$n/$f $OUT/$n/;; esac; done; done
for n in 1 2 3; do umount -R /lanes/$n/root 2>/dev/null; done; umount -R -l /lanes
