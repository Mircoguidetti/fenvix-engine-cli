#!/bin/bash
# p6.sh PROTO LANE_MC COPY_MC [WORK] : CR-M0-P6 (overlay metacopy), the reset hold's RH-A2 copy at unit level. A small data
# directory is the job-start copy (lower); the lane's data overlay is mounted as run_lane_m.sh:125 with metacopy=LANE_MC;
# a relation file (base/1/16384, 256 KiB) is chmodded through the merged view; PROTO's rhold_copy.sh copies the upper
# layer; the copy server's view is mounted as run_lane_m.sh:93 with metacopy=COPY_MC. F1 identity: every entry of the
# merged view and of the copy view has the same type, mode and bytes. Prints "P6 identity: held" or the first difference.
P=$1; LM=$2; CM=$3; W=${4:-$(mktemp -d)}; set -u   # CR-M0-13: no /srv
umount $W/c $W/m 2>/dev/null; rm -rf $W; mkdir -p $W/{lower,du,dw,m,ru,cu,cw,c}
L=$W/lower; mkdir -p $L/base/1 $L/global $L/pg_wal $L/pg_tblspc; echo 16 > $L/PG_VERSION
head -c 262144 /dev/urandom > $L/base/1/16384; head -c 8192 /dev/urandom > $L/global/1262; chmod 600 $L/base/1/16384
mount -t overlay p6l -o lowerdir=$L,upperdir=$W/du,workdir=$W/dw,metacopy=$LM $W/m || { echo "lane mount failed"; exit 2; }
chmod 640 $W/m/base/1/16384
echo "upper after chmod: $(du -k $W/du/base/1/16384 | cut -f1) KiB on disk, xattrs $(python3 -c "import os,sys; print(sorted(os.listxattr(sys.argv[1])))" $W/du/base/1/16384)"
bash $P/rhold_copy.sh copy $W/du $W/ru $W/rh $W/m; echo "rhold_copy: $(cat $W/rh.copy)"
mount -t overlay p6c -o lowerdir=$W/ru:$L,upperdir=$W/cu,workdir=$W/cw,metacopy=$CM $W/c 2>&1 || { echo "P6 identity: NOT held (copy mount failed)"; umount $W/m; exit 1; }
d=$(python3 - $W/m $W/c <<'PY'
import os, sys, hashlib
a, b = sys.argv[1:]
def walk(r):
    out = {}
    for dp, dn, fn in os.walk(r):
        for n in dn + fn:
            p = os.path.join(dp, n); k = os.path.relpath(p, r)
            try: s = os.lstat(p); m_, z_ = oct(s.st_mode), s.st_size
            except OSError as e: m_, z_ = 'lstat error %s' % e.errno, None
            try: h = hashlib.sha256(open(p, 'rb').read()).hexdigest()[:12] if os.path.isfile(p) else ''
            except OSError as e: h = 'read error %s' % e.errno
            out[k] = (m_, z_, h)
    return out
A, B = walk(a), walk(b)
for k in sorted(set(A) | set(B)):
    if k.startswith(('pg_wal', 'pg_tblspc')): continue
    if A.get(k) != B.get(k): print('%s merged %s copy %s' % (k, A.get(k), B.get(k))); break
else: print('SAME')
PY
)
[ "$d" = SAME ] && echo "P6 identity: held" || echo "P6 identity: NOT held: $d"
umount $W/c $W/m; rm -rf $W
