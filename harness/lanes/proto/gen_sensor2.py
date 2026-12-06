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
  'fsopen','fsmount','move_mount','open_tree','mount_setattr','fspick','name_to_handle_at',
  'seccomp']   # CR-M0-P2: a user-notification supervisor can install fds (SECCOMP_IOCTL_NOTIF_ADDFD) unseen
F = 'curtask->nsproxy->mnt_ns->ns.inum'
# Engine findings E1 (review patches 1, 3, 5): a string field that fills its 199-byte piece is followed by piece records
# "K <enter t> <ns> <tid> <field P|Q|E> <i>\x1f<piece>", i = 2 .. SENSOR_PIECES (argument 1, default 6). Piece i is
# printed only when the kernel finds piece i-1 full: a loop over its 199 bytes finds no NUL. Each piece is its own probe
# on the same tracepoint, placed before the probe that prints the record and deletes the saved pointer (bpftrace
# attaches, and the kernel runs, the probes of one tracepoint in script order); a per-field map carries "piece i-1 full".
PIECES = int(sys.argv[1]) if len(sys.argv) > 1 else 6
# NF-1 (main-eng-review-newline-framing-20261205.md): every printed string field carries its exact byte count in the
# record head (and every K piece its own), the same bytes str() prints: the bytes before the first NUL, at most 199.
# tracefile.py takes exactly that many bytes, so a line inside a string can never start a record.
def cnt(v, ptr, deref):
    return '$%s = 0; while ($%s < 199) { if (*(uint8 *)%s((uint64)%s + $%s) == 0) { break; } $%s++; } ' % (v, v, deref, ptr, v, v)
def pieces(tp, ptr, field, state, tkey, deref):
    r = []
    for i in range(2, PIECES + 1):
        start = 199 * (i - 2)
        r.append('%s /@%s[tid] == %d/ { $p = (uint64)%s + %d; $j = 0; $full = 1; while ($j < 199) { if (*(uint8 *)%s($p + $j) == 0) { $full = 0; break; } $j++; } '
                 'if ($full) { @%s[tid] = %d; %sprintf("K %%llu %%u %%d %s %d %%d\\x1f%%s\\n", %s, %s, tid, $ck, str(%s($p + 199))); } else { @%s[tid] = 0; } }'
                 % (tp, state, i - 1, ptr, start, deref, state, i, cnt('ck', '$p + 199', deref), field, i, tkey, F, deref, state))
    return r
NS = '(%s == $1 || %s == $2 || %s == $3)' % (F, F, F)
# RH-E5 (new-brain main-eng-review-reset-hold-20261205.md "RH-E5"): every enter that saves a syscall's fields under tid
# also saves its task (tgid) and mount namespace. An exit whose task or namespace differs is not that syscall's exit: the
# saved entry is stale (MEASURED: a thread's execve ends as the leader's pid, de_thread, so the exit probe never finds the
# entry; a task that later reuses the tid inherits it). Such an exit prints only
#   "X <enter t> <enter ns> <enter pid> <tid> <entered syscall> <exit ns> <exit pid> <exiting syscall>"
# and deletes the entry, so nothing of the exit's task is charged to the lane (tracefile.py, analyze_m.py: that window's
# lookup is unknown).
def stale(tp, tmap, gmap, mmap, scname, maps, smap):
    return ('%s /@%s[tid] && (@%s[tid] != pid || @%s[tid] != %s)/ { printf("X %%llu %%u %%d %%d %%s %%u %%d %s\\n", @%s[tid], @%s[tid], @%s[tid], tid, @%s[tid], %s, pid); %s }'
            % (tp, tmap, gmap, mmap, F, scname, tmap, mmap, gmap, smap, F, ' '.join('delete(@%s[tid]);' % x for x in maps + [smap])))
out = []
# CR-M0-P4: the trace's first line names its format; tracefile.py reads the trace by it (no side file), and fails closed
# when it is missing or unknown. BEGIN prints before any probe fires.
out.append('BEGIN { printf("FENVIX-TRACE nf1\\n"); }')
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
    dfd = 'args.dfd' if has('dfd') else ('args.olddfd' if has('olddfd') else ('args.fd' if sc == 'execveat' and has('fd') else '-100'))   # CR-M0-3: execveat's dirfd is its fd field
    # CR-M0-P1: a failed user read gives zeros. openat2's flags are known only when they read non-zero, or when mode or
    # resolve read non-zero from the same page (the 24-byte how on one page); else all bits set: unknown (analyze_m.py)
    flg = '((*(uint64 *)uptr((uint64)args.how) != 0 || ((*(uint64 *)uptr((uint64)args.how + 8) != 0 || *(uint64 *)uptr((uint64)args.how + 16) != 0) && ((uint64)args.how & 0xfff) <= 4072)) ? *(uint64 *)uptr((uint64)args.how) : 0xffffffffffffffff)' if sc == 'openat2' else 'args.flags' if has('flags') else ('args.flag' if has('flag') else ('args.mode' if sc in ('mknod','mknodat') else '0'))
    save = ' '.join('@a%d[tid] = (uint64)args.%s;' % (i, x) for i, x in enumerate(paths[:2])) + ' @pf[tid] = 1;' + (' @qf[tid] = 1;' if len(paths) > 1 else '')
    nd = '(int64)args.newdfd' if has('newdfd') else '-100'   # CR-M0-3 (D3): the second path's dirfd, printed in its Q record
    if len(paths) > 1: save += ' @nd[tid] = %s;' % nd
    out.append('tracepoint:syscalls:sys_enter_%s /%s/ { %s @d[tid] = (int64)%s; @f[tid] = (uint64)%s; @t[tid] = nsecs; @g[tid] = pid; @m[tid] = %s; @sn[tid] = "%s"; }' % (sc, NS, save, dfd, flg, F, sc))
    out.append(stale('tracepoint:syscalls:sys_exit_%s' % sc, 't', 'g', 'm', sc, ['a0', 'a1', 'd', 'f', 't', 'pf', 'qf', 'nd', 'g', 'm'], 'sn'))   # RH-E5: before every other exit probe
    second = (cnt('c1', '@a1[tid]', 'uptr') + 'printf("Q %llu %d %lld %d\\x1f%s\\n", @t[tid], tid, @nd[tid], $c1, str(@a1[tid])); delete(@nd[tid]); ' if len(paths) > 1 else '')
    out += pieces('tracepoint:syscalls:sys_exit_%s' % sc, '@a0[tid]', 'P', 'pf', '@t[tid]', 'uptr')
    if len(paths) > 1: out += pieces('tracepoint:syscalls:sys_exit_%s' % sc, '@a1[tid]', 'Q', 'qf', '@t[tid]', 'uptr')
    out.append(('tracepoint:syscalls:sys_exit_%s /@t[tid]/ { ' + cnt('c0', '@a0[tid]', 'uptr').replace('%', '%%') + 'printf("P %%llu %%u %%d %%d %s %%d %%d %%lld %%llx %%llu %%d\\x1f%%s\\n", @t[tid], %s, pid, tid, @d[tid], @f[tid], args.ret, @a0[tid], nsecs, $c0, str(@a0[tid])); %sdelete(@a0[tid]); delete(@a1[tid]); delete(@d[tid]); delete(@f[tid]); delete(@t[tid]); delete(@pf[tid]); delete(@qf[tid]); delete(@g[tid]); delete(@m[tid]); delete(@sn[tid]); }') % (sc, sc, F, second))
# network: connect/bind/sendto/sendmsg with AF_INET and AF_UNIX
# round 4 BLOCKING 1: a bind is "bound" only when it returned 0, so bind keeps its enter time in @bt[tid] and its exit
# prints an R line with the return value, keyed by the same time and pid (analyze4.py pairs them; no R line = not bound)
for sc, fld in (('connect','uservaddr'), ('bind','umyaddr'), ('sendto','addr')):
    out.append(('tracepoint:syscalls:sys_enter_%s /%s && args.%s != 0/ { $s = (struct sockaddr_in *)args.%s; $u = (struct sockaddr_un *)args.%s; if ($s->sin_family == 2) { printf("N %%llu %%u %%d %s inet %%s %%d\\n", nsecs, %s, pid, ntop(2, $s->sin_addr.s_addr), (($s->sin_port & 0xff) << 8) | ($s->sin_port >> 8)); } else if ($s->sin_family == 1) { ' + cnt('cu', '(uint8 *)args.%s + 2', 'uptr') + 'printf("N %%llu %%u %%d %s unix %%d %%s 0\\n", nsecs, %s, pid, $cu, str((uint8 *)args.%s + 2)); } else if ($s->sin_family == 10) { printf("N %%llu %%u %%d %s inet6 x 0\\n", nsecs, %s, pid); } else { printf("N %%llu %%u %%d %s fam%%d x 0\\n", nsecs, %s, pid, $s->sin_family); } }') % (sc, NS, fld, fld, fld, sc, F, fld, sc, F, fld, sc, F, sc, F))
out[-2] = out[-2].replace('{ $s = (struct sockaddr_in *)args.umyaddr;', '{ $n = nsecs; @bt[tid] = $n; @bg[tid] = pid; @bm[tid] = %s; @bs[tid] = "bind"; $s = (struct sockaddr_in *)args.umyaddr;' % F).replace('printf("N %llu %u %d bind inet %s %d\\n", nsecs,', 'printf("N %llu %u %d bind inet %s %d\\n", $n,').replace('printf("N %llu %u %d bind unix %d %s 0\\n", nsecs,', 'printf("N %llu %u %d bind unix %d %s 0\\n", $n,').replace('printf("N %llu %u %d bind inet6 x 0\\n", nsecs,', 'printf("N %llu %u %d bind inet6 x 0\\n", $n,').replace('printf("N %llu %u %d bind fam%d x 0\\n", nsecs,', 'printf("N %llu %u %d bind fam%d x 0\\n", $n,')
# Method change M3a (block A trip): connect keeps its enter time too, and its exit prints an R line with the return
# value ("R <enter time> <ns> <pid> connect <ret>"), so an AF_UNIX connect that returned -ENOENT can be read as a lookup.
ci = [i for i, x in enumerate(out) if x.startswith('tracepoint:syscalls:sys_enter_connect ')][0]
out[ci] = out[ci].replace('{ $s = (struct sockaddr_in *)args.uservaddr;', '{ $n = nsecs; @ct[tid] = $n; @cg[tid] = pid; @cm[tid] = %s; @cs[tid] = "connect"; $s = (struct sockaddr_in *)args.uservaddr;' % F).replace('", nsecs, ' + F + ', pid, ntop', '", $n, ' + F + ', pid, ntop').replace('connect unix %d %s 0\\n", nsecs,', 'connect unix %d %s 0\\n", $n,').replace('connect inet6 x 0\\n", nsecs,', 'connect inet6 x 0\\n", $n,').replace('connect fam%d x 0\\n", nsecs,', 'connect fam%d x 0\\n", $n,')
out.append(stale('tracepoint:syscalls:sys_exit_connect', 'ct', 'cg', 'cm', 'connect', ['ct', 'cg', 'cm'], 'cs'))
out.append(stale('tracepoint:syscalls:sys_exit_bind', 'bt', 'bg', 'bm', 'bind', ['bt', 'bg', 'bm'], 'bs'))
out.append('tracepoint:syscalls:sys_exit_connect /@ct[tid]/ { printf("R %%llu %%u %%d connect %%lld\\n", @ct[tid], %s, pid, args.ret); delete(@ct[tid]); delete(@cg[tid]); delete(@cm[tid]); delete(@cs[tid]); }' % F)
out.append('tracepoint:syscalls:sys_exit_bind /@bt[tid]/ { printf("R %%llu %%u %%d bind %%lld\\n", @bt[tid], %s, pid, args.ret); delete(@bt[tid]); delete(@bg[tid]); delete(@bm[tid]); delete(@bs[tid]); }' % F)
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
out.append('tracepoint:sched:sched_process_fork /%s/ { printf("F %%llu %%u %%d %%d %%llx\\n", nsecs, %s, pid, args.child_pid, @cf[tid]); }' % (NS, F))   # cross-lane fix: clone flags (I1)
out.append('tracepoint:sched:sched_process_exec /%s/ { @et[tid] = nsecs; @ef[tid] = 1; }' % NS)
out += pieces('tracepoint:sched:sched_process_exec', 'args.filename', 'E', 'ef', '@et[tid]', 'kptr')   # the name is in kernel memory
out.append(('tracepoint:sched:sched_process_exec /@et[tid]/ { ' + cnt('ce', 'args.filename', 'kptr').replace('%', '%%') + 'printf("E %%llu %%u %%d %%d %%s\\n", @et[tid], %s, pid, $ce, str(args.filename)); delete(@et[tid]); delete(@ef[tid]); }') % F)
# Cross-lane fix stage 2 (finding 2, P-B2, P-B3, I1, I3): the fd operations, as
#   "O <enter t> <ns> <pid> <tid> <op> <a0> <a1> <a2> <ret> <exit t>"
# close (fd), close_range (fd, max_fd, flags), dup (fd), dup2 (old, new), dup3 (old, new, flags), fcntl (fd, cmd, arg:
# every cmd), ioctl (fd, cmd) for FIOCLEX 0x5451 and FIONCLEX 0x5450 only. The fork record gets the clone flags saved
# at enter of clone (clone_flags), clone3 (cl_args->flags, read through the pointer), fork (SIGCHLD) and vfork
# (CLONE_VM|CLONE_VFORK|SIGCHLD), with bit 63 set when known: "F <t> <ns> <pid> <child> <flags hex>" (0: not known).
OPS = (('close', ('fd', '0', '0')), ('close_range', ('fd', 'max_fd', 'flags')), ('dup', ('fildes', '0', '0')),
       ('dup2', ('oldfd', 'newfd', '0')), ('dup3', ('oldfd', 'newfd', 'flags')), ('fcntl', ('fd', 'cmd', 'arg')),
       ('ioctl', ('fd', 'cmd', '0')))
for sc, (x, y, z) in OPS:
    arg = lambda v: '(int64)args.%s' % v if v != '0' else '0'
    pred = NS + (' && (args.cmd == 0x5451 || args.cmd == 0x5450)' if sc == 'ioctl' else '')
    out.append('tracepoint:syscalls:sys_enter_%s /%s/ { @ot[tid] = nsecs; @o0[tid] = %s; @o1[tid] = %s; @o2[tid] = %s; @og[tid] = pid; @om[tid] = %s; @os[tid] = "%s"; }'
               % (sc, pred, arg(x), arg(y), arg(z), F, sc))
    out.append(stale('tracepoint:syscalls:sys_exit_%s' % sc, 'ot', 'og', 'om', sc, ['ot', 'o0', 'o1', 'o2', 'og', 'om'], 'os'))   # RH-E5
    out.append('tracepoint:syscalls:sys_exit_%s /@ot[tid]/ { printf("O %%llu %%u %%d %%d %s %%lld %%lld %%lld %%lld %%llu\\n", @ot[tid], %s, pid, tid, @o0[tid], @o1[tid], @o2[tid], args.ret, nsecs); delete(@ot[tid]); delete(@o0[tid]); delete(@o1[tid]); delete(@o2[tid]); delete(@og[tid]); delete(@om[tid]); delete(@os[tid]); }'
               % (sc, sc, F))
KNOWN = '0x8000000000000000'
out.append('tracepoint:syscalls:sys_enter_clone /%s/ { @cf[tid] = (uint64)args.clone_flags | %s; }' % (NS, KNOWN))
# CR-M0-P1: clone3's flags are read through a user pointer; a failed read gives zeros. KNOWN is set only when flags read
# non-zero, or exit_signal (offset 32) read non-zero from the same page as flags; else the flags are unknown (0)
out.append('tracepoint:syscalls:sys_enter_clone3 /%s/ { $a = (uint64)args.uargs; $f = *(uint64 *)uptr($a); $s = *(uint64 *)uptr($a + 32); @cf[tid] = ($f != 0 || ($s != 0 && ($a & 0xfff) <= 4056)) ? ($f | %s) : 0; }' % (NS, KNOWN))
out.append('tracepoint:syscalls:sys_enter_fork /%s/ { @cf[tid] = (uint64)0x11 | %s; }' % (NS, KNOWN))
out.append('tracepoint:syscalls:sys_enter_vfork /%s/ { @cf[tid] = (uint64)0x4111 | %s; }' % (NS, KNOWN))
for sc in ('clone', 'clone3', 'fork', 'vfork'):
    out.append('tracepoint:syscalls:sys_exit_%s /%s/ { delete(@cf[tid]); }' % (sc, NS))   # CR-M0-P1: an unknown (0) entry goes too
# CR-M0-P2: ioctl SECCOMP_IOCTL_NOTIF_ADDFD (_IOW('!', 3, struct seccomp_notif_addfd) = 0x40182103) is a door.
out.append('tracepoint:syscalls:sys_enter_ioctl /%s && args.cmd == 0x40182103/ { printf("D %%llu %%u %%d %%d ioctl-seccomp-addfd\\n", nsecs, %s, pid, tid); }' % (NS, F))
# CR-M0-P3: a 32-bit (ia32) image makes int 0x80 system calls, which the syscall tracepoints do not report. At exec the
# new mm's task_size is 0xffffe000 for an ELF32 image (TASK_SIZE of a TIF_ADDR32 task): "D ... exec-elf32" (job WJ).
out.append('tracepoint:sched:sched_process_exec /%s && curtask->mm->task_size <= 0xffffffff/ { printf("D %%llu %%u %%d %%d exec-elf32\\n", nsecs, %s, pid, tid); }' % (NS, F))
# CR-M0-14 (code review round 2): a 64-bit image can make ia32 system calls with int 0x80 (MEASURED: the reviewer's i80 opens
# and reads a file that way, and no syscalls:* record shows it). raw_syscalls:sys_enter does fire for them, with the
# task's TS_COMPAT bit (thread_info.status & 2) set (MEASURED on this kernel): "D ... compat-syscall", once per thread
# (job WJ, as P3's exec-elf32). kprobes and fentry are not available here (no kprobe_events, no kfunc).
out.append('tracepoint:raw_syscalls:sys_enter /(curtask->thread_info.status & 2) && %s && !@c32[tid]/ { @c32[tid] = 1; printf("D %%llu %%u %%d %%d compat-syscall\\n", nsecs, %s, pid, tid); }' % (NS, F))
# Engine findings E2 (patch 6): the sensor's last line is "Z end", printed by END after every map is cleared (bpftrace
# prints the maps left at exit, after END); tracefile.read requires it as the last line, else the record is not whole.
maps = sorted(set(re.findall(r'@([a-z0-9_]+)\[', '\n'.join(out))))
out.append('END { %s printf("Z end\\n"); }' % ' '.join('clear(@%s);' % m for m in maps))
print('\n'.join(out))
