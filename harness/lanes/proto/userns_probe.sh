#!/bin/bash
# userns_probe.sh OUT : hook interface amendment section 8, M0's part. The engine runs as the job user (fenvix) with no
# root and no sudo, and creates its lanes inside a user namespace that maps fenvix's subordinate ids (newuidmap /
# newgidmap, unshare --map-auto). Each piece the lanes need is tried there, one line each:
#   PASS <piece> | FAIL <piece>: <exact error>
# Run as root only to start it: the script drops to fenvix itself (runuser) before anything is tried.
OUT=${1:-/tmp/userns-probe}; H=$(cd $(dirname $0) && pwd)
if [ "$(id -u)" = 0 ]; then
  mkdir -p $OUT; chown fenvix: $OUT
  exec runuser -u fenvix -- bash $0 $OUT
fi
echo "as: $(id)"
cat > $OUT/inner.sh <<'EOF'
set -u
OUT=$1
r(){ local name=$1; shift; local e; e=$("$@" 2>&1 >/dev/null); local c=$?; if [ $c = 0 ]; then echo "PASS $name"; else echo "FAIL $name: $(echo "$e" | tr '\n' ' ' | cut -c1-240)"; fi; return $c; }
echo "inside: uid $(id -u), uid_map: $(tr -s ' ' < /proc/self/uid_map | tr '\n' ';')"
echo "pid in its pid namespace: $$"
W=$OUT/w; mkdir -p $W/lower $W/upper $W/work $W/merged $W/root $W/store
echo x > $W/lower/f
r "overlay mount (a data mount's overlay)" mount -t overlay ov -o lowerdir=$W/lower,upperdir=$W/upper,workdir=$W/work $W/merged
r "write through the overlay lands in upper" sh -c "echo y > $W/merged/g && test -e $W/upper/g"
r "tmpfs mount" mount -t tmpfs t $W/root
r "bind mount (/run/fenvix control dir)" sh -c "mkdir -p $W/root/run/fenvix $W/ctl && mount --bind $W/ctl $W/root/run/fenvix"
r "proc mount for the lane's pid namespace" sh -c "mkdir -p $W/root/proc && mount -t proc proc $W/root/proc"
r "recursive bind of / for the lane root (rbind)" sh -c "mkdir -p $W/r2 && mount --rbind / $W/r2"
r "chown to the image's uid 70 (Postgres data)" sh -c "touch $W/pgfile && chown 70:70 $W/pgfile"
r "chroot into the lane root" chroot $W/r2 /bin/true
r "setpriv to the runner uid 1001" setpriv --reuid=1001 --regid=1001 --clear-groups /bin/true
r "mkfifo hold/ack FIFOs" mkfifo $W/ctl/hold
r "loopback up in the lane netns" ip link set lo up
r "M3b: ifb link with a host name, index and MAC" ip link add name eth9 index 9 address 02:00:00:00:00:09 type ifb
r "M3b: address noprefixroute on it" ip addr add 10.9.9.9/24 dev eth9 noprefixroute
r "M3b: link up" ip link set dev eth9 up
r "the store: ext4 loop file mounted at the store" sh -c "truncate -s 64M $W/store.img && mkfs.ext4 -q -F $W/store.img && mount -o loop $W/store.img $W/store"
r "store alternative: tmpfs" mount -t tmpfs -o size=64m st $W/store
r "snapshot of the store (cp -a keeps owners)" sh -c "mkdir -p $W/store/a && chown 70:70 $W/store/a && cp -a $W/store/a $W/store/b && test \$(stat -c %u $W/store/b) = 70"
r "kill -9 -1 inside the lane's pid namespace (verification lane end)" sh -c "unshare --pid --fork --mount-proc sh -c 'sleep 30 & sleep 30 & kill -9 -1; true'"
r "sensor: tracefs readable" ls /sys/kernel/tracing/events/syscalls
r "sensor: bpftrace loads the probes" timeout 20 bpftrace -e 'tracepoint:syscalls:sys_enter_openat { exit(); }' -c /bin/true
r "sensor: a raw bpf(2) program load (BPF_PROG_LOAD, kprobe)" python3 -c "
import ctypes, os
libc = ctypes.CDLL(None, use_errno=True)
insn = (ctypes.c_uint8 * 16)(0xb7,0,0,0,0,0,0,0, 0x95,0,0,0,0,0,0,0)   # r0 = 0; exit
lic = ctypes.c_char_p(b'GPL')
attr = (ctypes.c_uint8 * 128)()
import struct
struct.pack_into('IIQQ', attr, 0, 2, 2, ctypes.addressof(insn), ctypes.cast(lic, ctypes.c_void_p).value)   # prog_type 2 = KPROBE
fd = libc.syscall(321, 5, attr, 128)
if fd < 0: raise SystemExit('bpf(BPF_PROG_LOAD): %s' % os.strerror(ctypes.get_errno()))
"
r "sensor: perf_event_open on a tracepoint (attach point)" python3 -c "
import ctypes, os, struct
libc = ctypes.CDLL(None, use_errno=True)
tid = int(open('/sys/kernel/tracing/events/syscalls/sys_enter_openat/id').read())
attr = (ctypes.c_uint8 * 128)(); struct.pack_into('IIQ', attr, 0, 2, 128, tid)   # PERF_TYPE_TRACEPOINT
fd = libc.syscall(298, attr, -1, 0, -1, 0)
if fd < 0: raise SystemExit('perf_event_open: %s' % os.strerror(ctypes.get_errno()))
"
r "io_uring_disabled=2 still in force (host sysctl, read only)" sh -c "test \$(cat /proc/sys/kernel/io_uring_disabled) = 2"
r "ss -tuanp in the lane netns" ss -tuanpH
EOF
unshare --user --map-auto --map-root-user --mount --pid --net --fork --mount-proc bash $OUT/inner.sh $OUT 2>&1 | tee $OUT/result.txt
echo "unshare exit: ${PIPESTATUS[0]}"
