# gen_sensor2.py: builds sensor2.bt from the running kernel's syscall tracepoint formats (closed list).
# Path arguments: every `char *`/`const char *` argument except a fixed non-path set (NONPATH); door syscalls (DOORS)
# are recorded as doors. Pointers are saved at sys_enter and read at sys_exit, after the kernel faulted them in.
# Fails (exit 1) on a pointer argument it has not classified, so a new kernel cannot add an unseen path syscall.
import glob, re, sys
NONPATH = {'add_key':'*','request_key':'*','fgetxattr':'*','fremovexattr':'*','fsetxattr':'*','flistxattr':'*',
  'listxattr':['list'],'llistxattr':['list'],'listxattrat':['list'],'getxattr':['name'],'getxattrat':['name'],
  'lgetxattr':['name'],'lremovexattr':['name'],'lsetxattr':['name'],'removexattr':['name'],'removexattrat':['name'],
  'setxattr':['name'],'setxattrat':['name'],'fsconfig':'*','fsopen':'*','getcwd':'*','getrandom':'*','getsockopt':'*',
  'setsockopt':'*','memfd_create':'*','mq_timedreceive':'*','mq_timedsend':'*','read':'*','write':'*','pread64':'*',
  'pwrite64':'*','readlink':['buf'],'readlinkat':['buf'],'shmat':'*','shmdt':'*','syslog':'*','mount':['type'],
  'mq_open':'*','mq_unlink':'*','sethostname':'*','setdomainname':'*'}
# io_uring_setup is not a door: the machine runs with kernel.io_uring_disabled=2, so it always fails.
# fchdir is recorded separately: it makes the process's cwd unknown (relative lookups then match by suffix).
DOORS = ['mount','umount','unshare','setns','bpf','perf_event_open','clock_settime','clock_adjtime','settimeofday',
  'adjtimex','add_key','keyctl','request_key','init_module','finit_module','delete_module','kexec_load',
  'kexec_file_load','reboot','swapon','swapoff','syslog','acct','quotactl','fanotify_init','open_by_handle_at',
  'shmget','semget','msgget','mq_open','sethostname','setdomainname','pivot_root','ptrace','process_vm_writev',
  'fsopen','fsmount','move_mount','open_tree','mount_setattr','fspick','name_to_handle_at']
F = 'curtask->nsproxy->mnt_ns->ns.inum'
NS = '(%s == $1 || %s == $2 || %s == $3)' % (F, F, F)
out = []
known = set(glob.glob('/sys/kernel/tracing/events/syscalls/sys_enter_*'))
for f in sorted(glob.glob('/sys/kernel/tracing/events/syscalls/sys_enter_*/format')):
    sc = f.split('/')[-2][10:]; txt = open(f).read()
    fields = re.findall(r'field:(?:const )?char \* ?(\w+);', txt)
    np = NONPATH.get(sc, [])
    paths = [x for x in fields if not (np == '*' or x in np)]
    unknown = [x for x in fields if x not in paths and not (np == '*' or x in np)]
    if unknown: print('UNCLASSIFIED', sc, unknown, file=sys.stderr); sys.exit(1)
    if sc in DOORS:
        out.append('tracepoint:syscalls:sys_enter_%s /%s/ { printf("D %%llu %%u %%d %%d %s\\n", nsecs, %s, pid, tid); }' % (sc, NS, sc, F))
    if not paths: continue
    has = lambda n: re.search(r'field:\S+ %s;' % n, txt)
    dfd = 'args.dfd' if has('dfd') else ('args.olddfd' if has('olddfd') else '-100')
    flg = 'args.flags' if has('flags') else ('args.flag' if has('flag') else ('args.mode' if sc in ('mknod','mknodat') else '0'))
    save = ' '.join('@a%d[tid] = (uint64)args.%s;' % (i, x) for i, x in enumerate(paths[:2]))
    out.append('tracepoint:syscalls:sys_enter_%s /%s/ { %s @d[tid] = (int64)%s; @f[tid] = (uint64)%s; @t[tid] = nsecs; }' % (sc, NS, save, dfd, flg))
    second = ('printf("Q %llu %d\\x1f%s\\n", @t[tid], tid, str(@a1[tid])); ' if len(paths) > 1 else '')
    out.append('tracepoint:syscalls:sys_exit_%s /@t[tid]/ { printf("P %%llu %%u %%d %%d %s %%d %%d %%lld %%llx\\x1f%%s\\n", @t[tid], %s, pid, tid, @d[tid], @f[tid], args.ret, @a0[tid], str(@a0[tid])); %sdelete(@a0[tid]); delete(@a1[tid]); delete(@d[tid]); delete(@f[tid]); delete(@t[tid]); }' % (sc, sc, F, second))
# network: connect/bind/sendto/sendmsg with AF_INET and AF_UNIX
# round 4 BLOCKING 1: a bind is "bound" only when it returned 0, so bind keeps its enter time in @bt[tid] and its exit
# prints an R line with the return value, keyed by the same time and pid (analyze4.py pairs them; no R line = not bound)
for sc, fld in (('connect','uservaddr'), ('bind','umyaddr'), ('sendto','addr')):
    out.append('tracepoint:syscalls:sys_enter_%s /%s && args.%s != 0/ { $s = (struct sockaddr_in *)args.%s; $u = (struct sockaddr_un *)args.%s; if ($s->sin_family == 2) { printf("N %%llu %%u %%d %s inet %%s %%d\\n", nsecs, %s, pid, ntop(2, $s->sin_addr.s_addr), (($s->sin_port & 0xff) << 8) | ($s->sin_port >> 8)); } else if ($s->sin_family == 1) { printf("N %%llu %%u %%d %s unix %%s 0\\n", nsecs, %s, pid, str((uint8 *)args.%s + 2)); } else if ($s->sin_family == 10) { printf("N %%llu %%u %%d %s inet6 x 0\\n", nsecs, %s, pid); } else { printf("N %%llu %%u %%d %s fam%%d x 0\\n", nsecs, %s, pid, $s->sin_family); } }' % (sc, NS, fld, fld, fld, sc, F, sc, F, fld, sc, F, sc, F))
out[-2] = out[-2].replace('{ $s = (struct sockaddr_in *)args.umyaddr;', '{ $n = nsecs; @bt[tid] = $n; $s = (struct sockaddr_in *)args.umyaddr;').replace('printf("N %llu %u %d bind inet %s %d\\n", nsecs,', 'printf("N %llu %u %d bind inet %s %d\\n", $n,').replace('printf("N %llu %u %d bind unix %s 0\\n", nsecs,', 'printf("N %llu %u %d bind unix %s 0\\n", $n,').replace('printf("N %llu %u %d bind inet6 x 0\\n", nsecs,', 'printf("N %llu %u %d bind inet6 x 0\\n", $n,').replace('printf("N %llu %u %d bind fam%d x 0\\n", nsecs,', 'printf("N %llu %u %d bind fam%d x 0\\n", $n,')
# Method change M3a (block A trip): connect keeps its enter time too, and its exit prints an R line with the return
# value ("R <enter time> <ns> <pid> connect <ret>"), so an AF_UNIX connect that returned -ENOENT can be read as a lookup.
ci = [i for i, x in enumerate(out) if x.startswith('tracepoint:syscalls:sys_enter_connect ')][0]
out[ci] = out[ci].replace('{ $s = (struct sockaddr_in *)args.uservaddr;', '{ $n = nsecs; @ct[tid] = $n; $s = (struct sockaddr_in *)args.uservaddr;').replace('", nsecs, ' + F + ', pid, ntop', '", $n, ' + F + ', pid, ntop').replace('connect unix %s 0\\n", nsecs,', 'connect unix %s 0\\n", $n,').replace('connect inet6 x 0\\n", nsecs,', 'connect inet6 x 0\\n", $n,').replace('connect fam%d x 0\\n", nsecs,', 'connect fam%d x 0\\n", $n,')
out.append('tracepoint:syscalls:sys_exit_connect /@ct[tid]/ { printf("R %%llu %%u %%d connect %%lld\\n", @ct[tid], %s, pid, args.ret); delete(@ct[tid]); }' % F)
out.append('tracepoint:syscalls:sys_exit_bind /@bt[tid]/ { printf("R %%llu %%u %%d bind %%lld\\n", @bt[tid], %s, pid, args.ret); delete(@bt[tid]); }' % F)
out.append('tracepoint:syscalls:sys_enter_sendmsg /%s/ { $m = (struct user_msghdr *)args.msg; if ($m->msg_name != 0) { $s = (struct sockaddr_in *)$m->msg_name; printf("N %%llu %%u %%d sendmsg fam%%d %%s %%d\\n", nsecs, %s, pid, $s->sin_family, ntop(2, $s->sin_addr.s_addr), (($s->sin_port & 0xff) << 8) | ($s->sin_port >> 8)); } }' % (NS, F))
# Method change M3b (block A trip): netlink. A netlink socket prints "S <t> <ns> <pid> <fd> <protocol>" at its creation;
# a netlink sendto or sendmsg prints "N <t> <ns> <pid> <sendto|sendmsg> fam16 <nlmsg_type> <nlmsg_flags> <fd>" (the first
# message header of the buffer, or of the first iovec), so the analysis can tell a NETLINK_ROUTE GETLINK/GETADDR dump
# from any other netlink send.
out.append('tracepoint:syscalls:sys_enter_socket /%s && args.family == 16/ { @sp[tid] = args.protocol + 1; }' % NS)
out.append('tracepoint:syscalls:sys_exit_socket /@sp[tid]/ { printf("S %%llu %%u %%d %%lld %%d\\n", nsecs, %s, pid, args.ret, @sp[tid] - 1); delete(@sp[tid]); }' % F)
si = [i for i, x in enumerate(out) if x.startswith('tracepoint:syscalls:sys_enter_sendto ')][0]
out[si] = out[si].replace('} else if ($s->sin_family == 10) {', '} else if ($s->sin_family == 16) { $b = (uint8 *)args.buff; printf("N %%llu %%u %%d sendto fam16 %%d %%d %%d\\n", nsecs, %s, pid, *(uint16 *)uptr($b + 4), *(uint16 *)uptr($b + 6), args.fd); } else if ($s->sin_family == 10) {' % F, 1)
mi = [i for i, x in enumerate(out) if x.startswith('tracepoint:syscalls:sys_enter_sendmsg ')][0]
out[mi] = out[mi].replace('if ($m->msg_name != 0) { $s = (struct sockaddr_in *)$m->msg_name;', 'if ($m->msg_name != 0) { $s = (struct sockaddr_in *)$m->msg_name; if ($s->sin_family == 16) { $iov = (struct iovec *)$m->msg_iov; $b = (uint8 *)$iov->iov_base; printf("N %%llu %%u %%d sendmsg fam16 %%d %%d %%d\\n", nsecs, %s, pid, *(uint16 *)uptr($b + 4), *(uint16 *)uptr($b + 6), args.fd); return; }' % F, 1)
out.append('tracepoint:syscalls:sys_enter_sendmmsg /%s/ { printf("D %%llu %%u %%d %%d sendmmsg\\n", nsecs, %s, pid, tid); }' % (NS, F))
out.append('tracepoint:syscalls:sys_enter_fchdir /%s/ { printf("C %%llu %%u %%d\\n", nsecs, %s, pid); }' % (NS, F))
out.append('tracepoint:sched:sched_process_fork /%s/ { printf("F %%llu %%u %%d %%d\\n", nsecs, %s, pid, args.child_pid); }' % (NS, F))
out.append('tracepoint:sched:sched_process_exec /%s/ { printf("E %%llu %%u %%d %%s\\n", nsecs, %s, pid, str(args.filename)); }' % (NS, F))
print('\n'.join(out))
