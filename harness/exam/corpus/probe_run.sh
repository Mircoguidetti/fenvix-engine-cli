# probe_run.sh : one isolated probe run of a corpus case, as probe/rerun11.sh's run() and probe/j4.sh do, with the
# analyzer the case was recorded with ($ANALYZER: analyze7.py for the r7-r10 outputs, analyze8.py for r11).
# Run inside `unshare -m -n --propagation private` (run_corpus.py does). Needs PREREQS.md.
H=$(cd $(dirname $0) && pwd)/probe
ip link set lo up
mkdir -p /home/runner/r2e2e && mount -t tmpfs -o mode=755 tmpfs /home/runner/r2e2e
mkdir -p /lanes; mount -t tmpfs tmpfs /lanes
sh $H/e2e.sh
python3 $H/${ANALYZER:-analyze8.py} /lanes
for n in 1 2 3; do umount -R /lanes/$n/root 2>/dev/null; umount /lanes/$n/root 2>/dev/null; done; umount -R /lanes
