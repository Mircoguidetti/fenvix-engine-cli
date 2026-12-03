# mklane.sh N : build lane N's root at /lanes/N/root. One overlay per host mount (redirect_dir=on, index=on),
# uppers on the disk-backed /lanes filesystem. Run inside `unshare -m --propagation private`.
set -e; n=$1; S=/lanes/$n; R=$S/root; mkdir -p $S/u $S/w $R
i=0
# data filesystems only; special ones (nsfs, cgroup, ...) and live machine state (LIVE) are not overlaid
LIVE='/var/lib/docker /run/docker'
findmnt -rn -o TARGET,FSTYPE | awk '$2 ~ /^(ext[234]|xfs|btrfs|tmpfs|squashfs|vfat|overlay)$/ {print length($1) " " $1}' | sort -n | cut -d' ' -f2- | while read -r M; do
  case "$M" in /proc|/proc/*|/sys|/sys/*|/dev|/dev/*|/lanes|/lanes/*) continue;; esac
  skip=0; for l in $LIVE; do case "$M" in $l|$l/*) skip=1;; esac; done; [ $skip = 1 ] && continue
  i=$((i+1)); mkdir -p $S/u/$i $S/w/$i; chmod --reference=$M $S/u/$i; chown --reference=$M $S/u/$i; echo "$i $M" >> $S/mounts
  T=$R$M; [ "$M" = / ] && T=$R
  mount -t overlay overlay -o lowerdir=$M,upperdir=$S/u/$i,workdir=$S/w/$i,redirect_dir=on,index=on,uuid=on $T 2>/dev/null || \
  mount -t overlay overlay -o lowerdir=$M,upperdir=$S/u/$i,workdir=$S/w/$i,redirect_dir=on,index=on,uuid=null $T
done
mount -t proc proc $R/proc; mount --rbind /sys $R/sys; mount --make-rslave $R/sys
mount -t devtmpfs devtmpfs $R/dev 2>/dev/null || mount --rbind /dev $R/dev
# /dev/shm: overlay of the host /dev/shm, upper in the lane store
mkdir -p $S/u/shm $S/w/shm $R/dev/shm; chmod --reference=/dev/shm $S/u/shm; echo "shm /dev/shm" >> $S/mounts
mount -t overlay overlay -o lowerdir=/dev/shm,upperdir=$S/u/shm,workdir=$S/w/shm,redirect_dir=on,index=on,uuid=null $R/dev/shm
