# j1.sh : J1, run from anywhere. Builds lane 1 on a clean /lanes/1, runs the overlay cases as user runner, prints the
# upper listing, then checks that the host is untouched.
set -e; H=$(cd $(dirname $0) && pwd); umount -R /lanes/1/root 2>/dev/null || true; rm -rf /lanes/1
sh $H/mklane.sh 1 >/dev/null; R=/lanes/1/root
for M in /opt/claude-code /mnt/skills/public /run/sandbox-telemetry; do echo "submount $M host=$(ls -A $M | wc -l) lane=$(ls -A $R$M | wc -l)"; done
chroot $R setpriv --reuid=1001 --regid=1001 --init-groups sh -c '
 cd /home/runner/r2fx; mv dist dist-old && echo "rename job-start dir: ok" || echo "rename: FAILED"
 echo new > h1; echo "hardlink other name reads: $(cat h2)"
 echo s > /dev/shm/r2-flag && echo "shm write: ok"
 touch /usr/local/etc/r2-app.conf 2>/dev/null && echo "root-owned write: SUCCEEDED (wrong)" || echo "root-owned write as runner: EACCES (as serial)"
 id -u'
echo "upper listing:"; for d in /lanes/1/u/*; do (cd $d && find . -mindepth 1 -not -path "./work*" | sed "s|^\.|$(grep "^$(basename $d) " /lanes/1/mounts | cut -d" " -f2 | sed 's|/$||')|"); done | grep -v "^/lanes" | sort
python3 -c "import os;p='/lanes/1/u/1/home/runner/r2fx/dist-old';print('dist-old xattrs:', sorted((k, os.getxattr(p, k, follow_symlinks=False)[-8:]) for k in os.listxattr(p, follow_symlinks=False)))"
H1=$(cat /home/runner/r2fx/h1); [ -d /home/runner/r2fx/dist ] && [ ! -e /home/runner/r2fx/dist-old ] && [ ! -e /dev/shm/r2-flag ] && [ ! -e /usr/local/etc/r2-app.conf ] && [ "$H1" != new ] && echo "host untouched: yes (dist present, no dist-old, no shm flag, no conf, h1=$H1)" || echo "host untouched: NO"
