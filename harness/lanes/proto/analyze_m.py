# analyze_m.py = analyze7.py with the method change of block A's step-1 trip (main-eng-review-block-a-step1-trip-
# 20261203.md section 5), the parts that are the analysis's:
#   M3a an AF_UNIX connect that returned -ENOENT (the sensor's R line for connect) is a lookup of its path (L3), not a
#       door; any other result, and an abstract or unnamed socket, stays a door.
#   M3c writes by a lane-persistent process are the lane's, not a file's: they are not file writes for L5 (trace or store
#       snapshot) and make no module write. A store entry is the lane's when the record shows it written by a
#       lane-persistent process and by no per-file process.
#   M3b a netlink bind, and a NETLINK_ROUTE (protocol 0) RTM_GETLINK or RTM_GETADDR dump request (NLM_F_DUMP) sent with
#       sendto or sendmsg, read the lane's mirrored interface table (mirror_if.py): lookups, not doors. Every other
#       netlink call (another protocol, another message, a connect) stays a door.
#   M4  one classification (FP-1's): a process is per-file when its fork is recorded inside a file window or its parent is
#       per-file; every other process of the job's tree is lane-persistent. L2-leak applies only to per-file processes
#       that outlive their window (a leftover's host pid, lanelist.py's host= field, must be per-file); a process born
#       in the prelude (Vite's esbuild service) is lane-persistent and governed by FP-1 (decide.py).
# analyze6.py [DIR] : analyze5.py with the method change of rule 11 run 9 (revision 9): no own-endpoint exemption.
#   R9-1 a loopback connect/sendto/sendmsg (inet or inet6) and any AF_UNIX connect/sendto/sendmsg in a FILE window is a
#        door: the file is UNPROVEN. The record cannot show who is behind an endpoint (rounds 4-6: a failed bind, another
#        protocol, SO_REUSEPORT, the runner main binding inside the window), so no such exemption is kept. R7-1 and
#        R8-1 are withdrawn with it. Prelude, between-files and teardown windows keep analyze5's rules.
#   R9-2 the database hook's ports (plan.json "db_ports") are the one exemption, and only when the lane's socket table
#        at the hold before the window (N/ss-<hold>.txt, `ss -tuanpH`; TCP listeners and every UDP socket, the sockets
#        that can take a new connect or datagram; TIME-WAIT and established TCP cannot) shows every socket on that port owned by a
#        process outside the job's tree (the lane server), the connect's address is one a lane-server listener holds
#        (or its wildcard), and no job-tree bind to that port number returned 0 since that hold (a bind to port 0 counts
#        when the port is inside the kernel's ephemeral range, N/portrange.txt). Otherwise it is a door.
#
# analyze5.py [DIR] : analyze4.py plus the two fixed patches of round 5 (revision 8):
#   R8-1 (round 5 BLOCKING 1) a loopback connect/sendto/sendmsg in a file window counts as reaching an endpoint of that
#        window only when (a) the window holds a bind to that address and port that returned 0 (R7-1), and (b) the port
#        NUMBER, in any protocol and on any address, is held by no other socket of the lane: not in the lane's socket
#        table taken at the hold before the window (N/ss-<hold id>.txt, `ss -tuanH` in the lane's network namespace,
#        listening, bound and connected sockets, TCP and UDP, IPv4 and IPv6), and not bound (return 0) outside this
#        window after that hold, where a bind to port 0 outside the window counts as every port. Otherwise the connect
#        is a door (P1). No protocol is needed in the record: a UDP bind next to a TCP server on the same port, and a
#        SO_REUSEPORT listener next to the prelude's, are both doors.
#   R8-2 (round 5 BLOCKING 2) is a construction change, not an analysis rule: the runner's environment, argv and cwd
#        are the serial run's; the lane's file list reaches the runner plugin only through /run/fenvix/lane, which the
#        engine writes during the pre hold, before the ack (run_lane.sh, fx/main.js). The prelude never sees it.
#
# analyze4.py [DIR] : analyze3.py plus the two fixed patches of round 4 (revision 7):
#   R7-1 (round 4 BLOCKING 1) an endpoint counts as bound in a window only when its bind returned 0 (the sensor's R line,
#        keyed by the bind's enter time and pid). A bind with no R line, or a non-zero return, binds nothing, so a later
#        connect to that endpoint in the window is a door (P1) and the file is UNPROVEN.
#   R7-2 (round 4 BLOCKING 2) is a construction change in the lane, not an analysis rule: every lane's runner gets the
#        serial run's command line and full file list, and the runner skips the files that are not the lane's after the
#        pre hold (fx/main.js, FENVIX_LANE). The prelude then runs on the serial prelude's inputs, so I3's "attributed to
#        no file" premise holds. The analysis is unchanged for it.
# Header correction (round 4 MINOR 2): analyze3.py made two files PROVEN that analyze2.py left UNPROVEN, through two
# exemptions: U through P1's "AF_UNIX socket bound in this window" (analyze2 treated every AF_UNIX call as a door), and V
# through I3's pre-hold baseline.
#
# analyze3.py [DIR] : the proof rule of revision 5 plus the five fail-closed patches of round 3, on the kernel records
# of DIR (default /lanes): plan.json, trace.out, hl.txt, sl.txt, jobstart-ports.txt, N/ns, N/snap-*.json, N/ps-*.txt,
# N/main-exit, and the file outputs N/<id> (the serial reference lane is plan.json "serial").
# analyze3.py --db DIR : the database side (D2 plus patch 4) on fingerprints taken at each hold (see j9_unlogged.sh).
#
# Same as analyze2.py, plus (each one only makes a file UNPROVEN, or sends the job to WJ or the database files to one
# lane; nothing is ever made proven that analyze2.py left unproven, except through the baseline of patch IMPORTANT 3)
# [superseded by the analyze4.py header above (round 4 MINOR 2, round 5 MINOR 1): analyze3 had two such exemptions, U and V]:
#   P1 (round 3 BLOCKING 1) a loopback or AF_UNIX connect/sendto/sendmsg from a file window to an endpoint (address and
#      port, or socket path) not bound earlier in that same file window makes the file UNPROVEN. The lane's private
#      database server's ports (plan.json "db_ports", D1) are left to the fingerprint (D2).
#   P2 (round 3 BLOCKING 2, and the plan's L3 symlink rule) every lookup is also read through realpath on the job-start
#      tree (sl.txt). A mutating-syscall path that crosses a symlink (any component of the path, its parent or the
#      name itself is a symlink on the job-start tree, or a symlink made during the job), a symlink syscall, or a
#      symlink in a file's store diff makes the file a symlink writer: every later file in other lanes is UNPROVEN.
#   P3 (round 3 BLOCKING 3) a lookup under /proc/<pid>/{cwd,root,fd,map_files} (also self, thread-self and
#      task/<tid>) is a fail-closed event: the file is UNPROVEN (outside a file window: WJ).
#   P5 (round 3 BLOCKING 5) an open of /dev/ptmx or /dev/pts[/*] in any window sends the job to WJ.
#   I3 (round 3 IMPORTANT 3) the first file's baseline is the hold before the first start marker ('pre'): the store
#      snapshot snap-pre and the process list ps-pre. Prelude writes are attributed to no file; a process alive at the
#      pre hold (other than the lane init, the runner main and its reported workers) makes the prelude a leaker, and
#      every file is UNPROVEN.
# Every reason is printed (analyze2.py printed the first four).
# analyze7.py = analyze6.py plus the round 7 fixed patches (plan revision 10, section 8h):
#   R10-1 what a job process does after a hold and before the next start marker in its lane (the gap after a file, and
#         the pre window after the pre hold) is ALSO a lookup of that next file: its path lookups, and its loopback,
#         inet6 and AF_UNIX connect/sendto/sendmsg, which are handled as if made in the next file's window (R9-1 door,
#         or R9-2 on a hook port, checked at the hold before the gap). Writes keep going to the previous file.
#   R10-5 (consistency check F-13) a database change found at a file's end hold is also a write of the previous file in
#         that lane when the record shows a job-process call to a hook port in the gap between them: the gap's writes
#         belong to the previous file (L2), and the fingerprint cannot tell when, between the two holds, it changed.
#   R10-2 each lane's teardown window (after its last end marker) is checked like a file after every file of every
#         lane: a write by a file in another lane that matches one of the teardown's lookups (L2's match, directory
#         listings included), any loopback or inet6 connect/sendto/sendmsg to a port that is not a hook port (AF_UNIX
#         keeps L4's teardown rule), or
#         a hook-port connect while another lane has a database file, sends the job to WJ.
import json, os, re, sys, subprocess, posixpath as pp
import builtins as _bi
def _enc(s): return s.replace('\\', '\\\\').replace('\n', '\\n').replace('\x1f', '\\x1f')
def print(*a, sep=' ', end='\n', file=None, flush=False):   # newline-path fix: every printed line carries its paths
    _bi.print(_enc(sep.join(str(x) for x in a)), end=end, file=file, flush=flush)   # encoded (\\, \\n, \\x1f), never raw

def db_main(D):
    # D2 on fingerprints (fp2.sh) taken at the holds: fp-0 (job start, before the prelude), fp-pre (the hold before the
    # first start marker, IMPORTANT 3) and fp-<id> (each file's end hold). Patch 4 (round 3 BLOCKING 4): an unlogged
    # table at ANY hold, in any lane, sends the database files to one lane (revision 5 checked only job start).
    plan = json.load(open(D + '/plan.json'))
    ORDER = plan['order'].split(); LANES = {int(l): fs.split() for l, fs in plan['lanes'].items()}
    LANE_OF = {f: l for l, fs in LANES.items() for f in fs}; SER = plan.get('serial')
    def fp(l, h):
        try: return [x for x in open('%s/%s/fp-%s.txt' % (D, l, h)).read().splitlines() if x.strip()]
        except OSError: return None
    unl = lambda lines: [x for x in lines if re.search(r' unlogged=([1-9]\d*)$', x)]
    def out(l, f):
        try: return open('%s/%s/%s' % (D, l, f)).read().strip()
        except OSError: return '(none)'
    at_start = [(l, x) for l in LANES for x in unl(fp(l, '0') or [])]
    any_hold = [(l, h, x) for l in LANES for h in ['0', 'pre'] + LANES[l] for x in unl(fp(l, h) or [])]
    tw = {}; tw0 = {}
    for l, fs in LANES.items():
        prev = fp(l, 'pre') or fp(l, '0'); prev0 = fp(l, '0')
        for f in fs:
            now = fp(l, f)
            if now is None or prev is None: tw[f] = 'fail-closed: no fingerprint'; prev = now; continue
            strip = lambda ls: [x for x in ls if not x.startswith('seqio ')]
            tw[f] = 'table writer' if strip(prev) != strip(now) else ''
            tw0[f] = 'table writer' if prev0 is not None and strip(prev0) != strip(now) else ''
            prev = now; prev0 = now
    def verdicts(fallback):
        res = {}
        for i, k in enumerate(ORDER):
            if fallback: res[k] = 'ONE LANE: ' + fallback; continue
            why = ['%s is a %s (lane %d)' % (x, tw[x], LANE_OF[x]) for x in ORDER[:i] if LANE_OF[x] != LANE_OF[k] and tw[x]]
            if tw[k].startswith('fail'): why.append(tw[k])
            res[k] = 'UNPROVEN: ' + ' | '.join(why) if why else 'PROVEN'
        return res
    print('holds read: ' + ', '.join('lane %d: %s' % (l, ' '.join(h for h in ['0', 'pre'] + LANES[l] if fp(l, h) is not None)) for l in LANES))
    for l in LANES:
        for h in ['0', 'pre'] + LANES[l]:
            print('  lane %d fp-%s: %s' % (l, h, ' ; '.join(x for x in (fp(l, h) or ['(missing)']) if not x.startswith('seqio '))))
    print('table writers (baseline = pre hold, IMPORTANT 3): ' + ', '.join('%s=%s' % (f, tw[f] or 'no') for f in ORDER))
    print('table writers (baseline = job start, for comparison): ' + ', '.join('%s=%s' % (f, tw0.get(f) or 'no') for f in ORDER))
    fb5 = 'unlogged table at job start: ' + at_start[0][1] if at_start else ''
    fb = 'unlogged table at a hold (lane %d, hold %s): %s' % any_hold[0] if any_hold else ''
    v5, v = verdicts(fb5), verdicts(fb)
    print('DB FILES (revision 5 rule, unlogged checked at job start only) ->', 'one lane' if fb5 else 'lanes')
    print('DB FILES (patch 4, unlogged checked at every hold) ->', 'ONE LANE: ' + fb if fb else 'lanes')
    for k in ORDER:
        print('%s lane %d: lane result "%s", serial "%s" (%s) | revision 5 (unlogged at job start only; baseline at the pre hold): %s | patched: %s' % (
            k, LANE_OF[k], out(LANE_OF[k], k), out(SER, k), 'same' if out(LANE_OF[k], k) == out(SER, k) else 'DIFFERENT', v5[k], v[k]))
    bad = [k for k in ORDER if v[k] == 'PROVEN' and out(LANE_OF[k], k) != out(SER, k)]
    print('PROVEN files that differ from serial (patched):', ', '.join(bad) if bad else 'none')

if len(sys.argv) > 2 and sys.argv[1] == '--db':
    db_main(sys.argv[2]); sys.exit(0)

D = sys.argv[1] if len(sys.argv) > 1 else '/lanes'
plan = json.load(open(D + '/plan.json'))
ORDER = plan['order'].split(); LANES = {int(l): fs.split() for l, fs in plan['lanes'].items()}
LANE_OF = {f: l for l, fs in LANES.items() for f in fs}; SERIAL = plan.get('serial')
DBPORTS = {int(x) for x in plan.get('db_ports', [])}
NS = {open('%s/%d/ns' % (D, l)).read().strip(): l for l in LANES}
JOBPORTS = {int(x) for x in open(D + '/jobstart-ports.txt').read().split()}
ENGINE = '/run/fenvix'
LIVE = ('/var/lib/docker', '/run/docker', '/var/log')
ALLOWED_DEV = {'/dev/null', '/dev/zero', '/dev/full', '/dev/random', '/dev/urandom', '/dev/tty', '/dev/ptmx'}
PROCMAGIC = re.compile(r'^/proc/(self|thread-self|\d+)(/task/\d+)?/(cwd|root|fd|map_files)(/|$)')   # P3
PROCMAGIC_SUFFIX = re.compile(r'^((self|thread-self|\d+)/)?(task/\d+/)?(cwd|root|fd|map_files)(/|$)')   # P3, dirfd-relative
def is_pty(p): return p == '/dev/ptmx' or p == '/dev/pts' or p.startswith('/dev/pts/')   # P5
def kernel_object(p):   # devices L4 allows, /proc and /sys: never a write, a lookup or a served module
    return p in ALLOWED_DEV or p.startswith('/dev/pts/') or p in ('/proc', '/sys') or p.startswith('/proc/') or p.startswith('/sys/')
def door_write(p):      # L4: a write under /sys, /proc/sys or /dev (minus the allowed devices and /dev/shm)
    return (p.startswith('/sys/') or p.startswith('/proc/sys/') or (p.startswith('/dev/') and not p.startswith('/dev/shm/'))) \
        and p not in ALLOWED_DEV and not p.startswith('/dev/pts/')
MUT = {'creat','mkdir','mkdirat','mknod','mknodat','rmdir','unlink','unlinkat','rename','renameat','renameat2','link','linkat',
       'symlink','symlinkat','truncate','chmod','fchmodat','fchmodat2','chown','lchown','fchownat','utime','utimes','utimensat',
       'futimesat','setxattr','lsetxattr','setxattrat','removexattr','lremovexattr','removexattrat','file_setattr'}
OPENS = {'open','openat','openat2'}; WRFL = 0o1 | 0o2 | 0o100 | 0o1000
EMPTY_OK = {'newfstatat','statx','execveat','fchownat','linkat','utimensat','name_to_handle_at','open_tree','faccessat2'}
# job-start hard links: name -> every name of the same (device, inode)
alias = {}
groups = {}
for rec_ in open(D + '/hl.txt', 'rb').read().split(b'\0'):   # newline-path fix: NUL-separated "dev ino path" records
    if not rec_: continue
    dev, ino, name = rec_.decode('utf-8', 'replace').split(' ', 2); groups.setdefault((dev, ino), set()).add(name)
for g in groups.values():
    g = tuple(g)   # engine findings E3: a job-start group is never changed in place (56 bytes for two names, not 216)
    for n in g: alias[n] = g
del groups   # engine findings E3: the (device, inode) keys are not needed past here
# P2: job-start symlinks (path -> target), from the same walk as the hard-link index
SL = {}; SLMISSING = not os.path.exists(D + '/sl.txt')
if os.path.exists(D + '/sl.txt'):
    _sl = open(D + '/sl.txt', 'rb').read().split(b'\0')   # newline-path fix: NUL-separated path, target pairs
    for i_ in range(0, len(_sl) - 1, 2): SL[_sl[i_].decode('utf-8', 'replace')] = _sl[i_ + 1].decode('utf-8', 'replace')
else: print('WARNING: no sl.txt: the job-start symlink index is missing, every write is treated as crossing a symlink')
JOBSL = set()   # symlinks made during the job: symlink syscalls and store entries of type 'l' (filled below)
def by_base(paths):
    b = {}
    for p in paths: b.setdefault(pp.basename(p), []).append(p)
    return b
SLBASE = by_base(SL)
def walk(path):
    # realpath on the job-start tree, as the kernel walks it: '..' after a symlink goes to the target's parent.
    # Returns (real path, symlinks crossed, including the last component).
    todo = [c for c in path.split('/') if c]; cur = '/'; crossed = []; hops = 0
    while todo:
        c = todo.pop(0)
        if c == '.': continue
        if c == '..': cur = pp.dirname(cur); continue
        nxt = pp.join(cur, c)
        if nxt in SL and hops < 40:
            crossed.append(nxt); hops += 1; t = SL[nxt]
            todo = [x for x in t.split('/') if x] + todo
            if t.startswith('/'): cur = '/'
            continue
        if nxt in JOBSL: crossed.append(nxt)
        cur = nxt
    return cur, crossed
def suffix_crosses(s):
    # a dirfd-relative name: it may cross a symlink when some prefix of it ends a known symlink's path
    comps = [c for c in s.split('/') if c not in ('', '.', '..')]
    for i in range(1, len(comps) + 1):
        sub = '/'.join(comps[:i])
        for p in SLBASE.get(comps[i - 1], []) + [x for x in JOBSL if pp.basename(x) == comps[i - 1]]:
            if p.endswith('/' + sub): return p
    return None

# Triangle review, Amendment 4: the sensor's string limit L is the one the run passed to BPFTRACE_MAX_STRLEN (strlen.txt,
# written by run_m.sh / run.sh); a string of L - 1 bytes or more may be cut. Missing: 199 (L = 200).
# engine findings E1: no global MAXLEN; a field is cut when tracefile.read says so (its pieces, or 199 bytes without)
lost = []
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import tracefile   # lanes-auth spec Amendment 4: one reader
_recs, _bad, CUT = tracefile.read(D + '/trace.out', set(NS), compact=True)   # CUT: (t, tid, field) not whole (engine findings E1)
lost += _bad + tracefile.killed(D)
try: _iou = open(D + '/io_uring.txt').read().split()[0]   # cross-lane fix I9: io_uring must be off (2), or the fd map
except (OSError, IndexError): _iou = None   # can miss fd changes (a run without the file predates the fix)
if _iou is not None and _iou != '2': lost.append('kernel.io_uring_disabled is %s, not 2: io_uring can change fds unseen' % _iou)   # 'Lost', a line of no record, a record of no known namespace, a killed sensor: WJ
ev = _recs; del _recs   # engine findings E3: (t, head, parts), no second list
_badhold = lambda x: x[1][0] == 'P' and x[2] and x[2][0].startswith(ENGINE + '/m/') and ('\n' in x[2][0] or '\x1f' in x[2][0])
# a hold path that holds a newline (a line joined to it, e.g. a map dump or "Z end") is not a hold the engine wrote: the
# record is dropped, so its file has no complete window and fails closed (as at b5130012f), instead of a crash
ev = ev.select(lambda t, h, p: not _badhold((t, h, p)))
ev.sort_t()   # the stable sort by time, as list.sort(key=t) (engine findings E3: tracefile.Records)
second = {}; SECOND_DFD = {}
for t, h, p in ev:
    if h[0] == 'Q':
        second[(int(h[1]), h[2])] = p[0] if p else ''
        SECOND_DFD[(int(h[1]), h[2])] = int(h[3]) if len(h) > 3 and h[3].lstrip('-').isdigit() else None   # CR-M0-3: the second path's dirfd (newdfd)
# The record is the job's process tree, from the exec of the runner command after the credential switch (the pid that
# exec'd setpriv, at its next exec) and every process forked from it, from its fork on (cross-lane fix, finding 1). The engine's own tools in the lane (credential
# switch, snapshot, process listing) are not the job.
job = set(); ever = set(); after_setpriv = set(); jev = bytearray()   # jev: positions in ev's order (engine findings E3)
for t, h, p in ev:
    if h[0] == 'Q': jev.append(1); continue
    if len(h) < 4 or h[2] not in NS: jev.append(0); continue
    pid = int(h[3])
    if h[0] == 'E':
        if pid in after_setpriv: job.add(pid); ever.add(pid); after_setpriv.discard(pid)
        elif ' '.join(h[4:]).endswith('/setpriv'): after_setpriv.add(pid)
    if h[0] == 'F':   # cross-lane fix, finding 1: at every fork the child takes its parent's membership (the sensor
        c = int(h[4])   # records no exit, so a number a non-job process reuses is no longer "the job"); records are
        if pid in job: job.add(c); ever.add(c)   # kept or dropped by the membership their pid has at that time
        else: job.discard(c); after_setpriv.discard(c)
    jev.append(pid in job)   # as the record list kept it: Q always, else a record of the job's tree
ev = ev.mask(jev); del jev   # the records the list kept (engine findings E3: a new spill file)
JOBPIDS = set(ever)   # cross-lane fix, P-B1: every number that was ever in the job
bindret = {(t, int(h[3])): int(h[5]) for t, h, p in ev if h[0] == 'R' and h[4] == 'bind'}   # R7-1: bind return values
connret = {(t, int(h[3])): int(h[5]) for t, h, p in ev if h[0] == 'R' and h[4] == 'connect'}   # M3a: connect return values
def sstable(l, hid):   # R8-1: the lane's socket table at a hold: every local port number held by a socket
    try: lines = open('%s/%d/ss-%s.txt' % (D, l, hid)).read().split('\n')
    except OSError: return None
    return {int(x.split()[4].rsplit(':', 1)[1]) for x in lines if len(x.split()) >= 5 and x.split()[4].rsplit(':', 1)[1].isdigit()}
okbinds = {l: [] for l in LANES}   # R9-2: (time, window, port) of every bind that returned 0, per lane
main = {}
for t, h, p in ev:
    if h[0] == 'P' and p and p[0].startswith(ENGINE + '/m/') and h[2] in NS: main[NS[h[2]]] = int(h[3])
MAINS = set(main.values())
# M4: per-file and lane-persistent processes of the job's tree, from the record (forks inside file windows)
PERFILE = set(); _cur = {}; _last = {}
for t, h, p in ev:
    if h[0] == 'P' and p and p[0].startswith(ENGINE + '/m/') and h[2] in NS:
        k_, n_ = p[0].rsplit('/', 1)[1].split('-', 1); l_ = NS[h[2]]
        if k_ == 'start': _cur[l_] = n_
        else: _cur[l_] = None
    if h[0] == 'F' and h[2] in NS:
        if _cur.get(NS[h[2]]) or int(h[3]) in PERFILE: PERFILE.add(int(h[4]))
LP = JOBPIDS - PERFILE
lp_written = set(); pf_written = set()   # M3c
nlproto = {}   # M3b
def nl_dump(pid, fd, typ, flags):   # M3b: a NETLINK_ROUTE GETLINK (18) or GETADDR (22) dump request
    return nlproto.get((pid, fd)) == 0 and typ.isdigit() and int(typ) in (18, 22) and int(flags) & 0x300 == 0x300
# snapshots (cached); store entries of type 'l' join JOBSL
SNAPS = {}
def snap(l, f):
    if (l, f) not in SNAPS:
        try: SNAPS[(l, f)] = {e[0]: e for e in json.load(open('%s/%d/snap-%s.json' % (D, l, f)))}
        except OSError: SNAPS[(l, f)] = None
    return SNAPS[(l, f)]
for l, fs in LANES.items():
    for f in ['0', 'pre'] + fs:
        s = snap(l, f)
        if s: JOBSL |= {k for k, e in s.items() if e[1] == 'l' and (snap(l, '0') or {}).get(k) != e}
for t, h, p in ev:   # symlinks made by symlink syscalls (the link name is the second path)
    if h[0] == 'P' and h[5] in ('symlink', 'symlinkat'):
        q2 = second.get((t, h[4]))
        if q2: JOBSL.add(pp.normpath(q2) if q2.startswith('/') else q2)
WIN = ORDER + ['pre', 'gap', 'post']
look = {f: set() for f in WIN}; wr = {f: set() for f in WIN}; door = {f: [] for f in WIN}; fail = {f: [] for f in WIN}
ATTEMPT = []   # CL-A4: (time, lane, pid, door) of every connect that is a door, successful or not
elf32 = []; symw = {f: [] for f in WIN}; pty = []; bound = {}; holdt = {}; pend = []
prehold = {l: False for l in LANES}; gapdb = set(); tdlook = {l: set() for l in LANES}; tdnet = {l: [] for l in LANES}   # R10-1, R10-2
served = set(); seen = set()
cur = {l: None for l in LANES}; last = {l: None for l in LANES}; cwd = {}
def window(lane):
    if cur[lane]: return cur[lane]
    if last[lane] is None: return 'pre'
    return 'post' if last[lane] == LANES[lane][-1] else 'gap'
def wkey(lane, f): return (lane, f, last[lane] if f == 'gap' else None)
def nextfile(lane, f):   # R10-1: the file whose window comes next in this lane, for the gap and the pre window after the pre hold
    if f == 'gap': return LANES[lane][LANES[lane].index(last[lane]) + 1]
    if f == 'pre' and prehold[lane]: return LANES[lane][0]
    return None
MOVED, ANYMOVE = {}, [-1]   # CL-A2: path -> the last time it was renamed (either name) or unlinked; [the last time a name that resolved to no path was]
DEVFD_ABS = re.compile(r'^/dev/(fd/(\d+)|stdin|stdout|stderr)(/.*)?$')
DEVFD_ANY = re.compile(r'^/dev/(fd|stdin|stdout|stderr)(/|$)')
DEVFD_REL = re.compile(r'(^|/)(fd|stdin|stdout|stderr)(/|$)')


def nodots(path):
    """slashes collapsed and '.' components dropped; '..' kept (it is resolved by the kernel after symlinks)"""
    lead = path.startswith('/')
    parts = [x for x in path.split('/') if x not in ('', '.')]
    return ('/' if lead else '') + '/'.join(parts)


def resolve(path, pid, dfd, t=None, te=None):
    if path.startswith('/'): path = nodots(path) or '/'   # CR-M0-12 (R2-4): "//dev/fd/7" is "/dev/fd/7" to the kernel
    if DEVFD_ANY.match(path):   # CR-M0-2 (D2): /dev/fd/N, /dev/stdin|stdout|stderr name an fd: resolved through the fd map, plus the literal path
        m_ = DEVFD_ABS.match(path)
        if not m_: return {('any', '')}   # /dev/fd itself, or a name the fd map cannot place
        rest = m_.group(3) or ''
        if '..' in rest.split('/'): return {('any', '')}   # CR-M0-12 (R2-1): a '..' after the fd's directory (a symlink below it moves it)
        n_ = int(m_.group(2)) if m_.group(2) else {'stdin': 0, 'stdout': 1, 'stderr': 2}[m_.group(1)]
        if t is not None: fd_touch(pid, n_, t, te if te is not None else t)   # CR-M0-12 (R2-2): I3's overlap rule, as for a dirfd
        e_ = fd_get(pid, n_)
        return {('any', '')} if e_ is UNK else {(k_, (v_ + rest) if k_ != 'any' else '') for k_, v_ in e_[0]} | {('p', pp.normpath(path))}
    if path.startswith('/') and DEVFD_ANY.match(pp.normpath(path)): return {('any', '')}   # CR-M0-12: a '..' that lands in /dev/fd
    if path.startswith('/'):
        n = pp.normpath(path); out = {('p', n)}
        if '/../' in path + '/':   # a path ending in '..' leaves no suffix: it may name any file (conservative)
            sfx = (path + '/').rsplit('../', 1)[1].rstrip('/'); out.add(('s', sfx) if sfx else ('any', ''))
        return out
    c = cwd.get(pid)
    if dfd == -100 and c: return resolve(pp.join(c, path), pid, -100, t, te)   # CR-M0-12 (R2-2): t/te passed through
    if '..' in path.split('/') and (dfd >= 0 or not c): return {('any', '')}   # CR-M0-7 (D7): a '..' component with a dirfd, or with an unknown cwd
    if t is not None and dfd >= 0 and path:   # CL-A2: a name relative to a dirfd
        fd_touch(pid, dfd, t, te if te is not None else t); e = fd_get(pid, dfd)   # CR-M0-4 (D4): I3's overlap rule applied to the dirfd
        if e is UNK: return {('any', '')}
        topen = e[2] if len(e) > 2 else -1
        if ANYMOVE[0] > topen: return {('any', '')}   # a rename or unlink whose name resolved to no path, since the open
        out = set()
        for k_, d_ in e[0]:
            if k_ == 'p':
                a_ = d_
                while True:   # the directory, or any of its ancestors, renamed or unlinked since the dirfd's open: any
                    if MOVED.get(a_, -1) > topen: return {('any', '')}
                    if a_ in ('/', ''): break
                    a_ = pp.dirname(a_)
                j_ = pp.normpath(pp.join(d_, path))
                if DEVFD_ANY.match(nodots(pp.join(d_, path))) or DEVFD_ANY.match(j_): return {('any', '')}   # CR-M0-12 (R2-3): the join names an fd
                out.add(('p', j_))
            elif k_ == 's':
                if DEVFD_REL.search(path): return {('any', '')}   # CR-M0-12: under an unknown directory, fd/N may be /dev/fd/N
                s_ = path
                while s_.startswith('./'): s_ = s_[2:]
                out.add(('s', s_ or path))
            else: return {('any', '')}
        if out: return out   # an fd with no lookup (an engine path) keeps today's suffix below
    s = path
    while s.startswith('../') or s.startswith('./'): s = s.split('/', 1)[1]
    return {('any', '')} if s in ('', '.', '..') else {('s', s)}
def rawabs(path, pid, dfd):
    if path.startswith('/'): return path
    c = cwd.get(pid)
    return c + '/' + path if dfd == -100 and c else None
# Cross-lane fix stage 2 (finding 2; P-B2, P-B3, P-B4, I3, I7): the fd map. Per tgid, fd -> (the open's whole lookup set,
# close-on-exec: True, False or None = not known). Unknown (unmapped, or a table made unknown) is `any`, always.
# - an open that returns N sets N (O_CLOEXEC known from the flags; openat2's how->flags);
# - dup / dup2 / dup3 / fcntl F_DUPFD(_CLOEXEC) copy the source's entry to the target (cloexec as the call sets it);
#   a dup of an unmapped source erases the target; a failed one changes nothing; close erases N whatever it returns;
#   close_range erases its range (with CLOSE_RANGE_CLOEXEC it sets the bit instead); F_SETFD and FIOCLEX/FIONCLEX
#   set the bit;
# - exec erases every entry whose close-on-exec bit is not known to be clear;
# - fork copies the parent's map; a clone with CLONE_FILES and without CLONE_THREAD makes both tables unknown, a clone
#   with CLONE_THREAD and without CLONE_FILES makes the tgid's table unknown, unknown flags count as both (P-B2);
# - two operations on one number of one table that overlap in time make the number unknown (I3);
# - a trace of the older sensor (no exit times, no fd operations) has no map: every fd lookup stays `any`.
FDON = any(h[0] == 'P' and len(h) > 10 for t, h, p in ev)
FDMAP, FDUNK, FDLAST = {}, set(), {}
UNKT = {}   # fd carry-over: per tgid, the last time any of its entries, or its whole table, became unknown
UNK = ('unk',)
O_CLOEXEC = 0o2000000; CLONE_FILES, CLONE_THREAD = 0x400, 0x10000
CLONE_NEW = {0x20000: 'NEWNS', 0x2000000: 'NEWCGROUP', 0x4000000: 'NEWUTS', 0x8000000: 'NEWIPC', 0x10000000: 'NEWUSER',
             0x20000000: 'NEWPID', 0x40000000: 'NEWNET', 0x80: 'NEWTIME'}
def fd_touch(tg, n, t0, t1):   # I3: an operation on (tg, n) that overlaps an earlier one makes n unknown
    k = (tg, n)
    if t1 is None: FDMAP.setdefault(tg, {})[n] = UNK; UNKT[tg] = max(UNKT.get(tg, -1), t0); return
    if FDLAST.get(k, -1) > t0: FDMAP.setdefault(tg, {})[n] = UNK; UNKT[tg] = max(UNKT.get(tg, -1), t0)
    FDLAST[k] = max(FDLAST.get(k, -1), t1)
def fd_get(tg, n):
    if not FDON or tg in FDUNK: return UNK
    return FDMAP.get(tg, {}).get(n, UNK)
def fd_set(tg, n, e, t0, t1):   # CL-A2: an entry is (lookups, close-on-exec, open time)
    FDMAP.setdefault(tg, {})[n] = e if len(e) > 2 else e + (t0,); fd_touch(tg, n, t0, t1)
def fd_lookup(tg, n, t0, t1):
    fd_touch(tg, n, t0, t1); e = fd_get(tg, n)
    return {('any', '')} if e is UNK else set(e[0])
def fd_op(h):
    tg, op = int(h[3]), h[5]; a0, a1, a2, ret = int(h[6]), int(h[7]), int(h[8]), int(h[9]); t0, t1 = int(h[1]), int(h[10])
    m = FDMAP.setdefault(tg, {})
    def copy(src, dst, cx):
        e = m.get(src, UNK) if tg not in FDUNK else UNK
        m[dst] = UNK if e is UNK else (e[0], cx) + tuple(e[2:]); fd_touch(tg, src, t0, t1); fd_touch(tg, dst, t0, t1)
        if e is UNK: UNKT[tg] = max(UNKT.get(tg, -1), t0)
    if op == 'close': m.pop(a0, None); fd_touch(tg, a0, t0, t1)
    elif op == 'close_range':
        for n in [x for x in m if a0 <= x <= a1]:
            if a2 & 4: m[n] = m[n] if m[n] is UNK else (m[n][0], True) + tuple(m[n][2:])   # CLOSE_RANGE_CLOEXEC
            else: m.pop(n, None)
    elif op == 'dup' and ret >= 0: copy(a0, ret, False)
    elif op == 'dup2' and ret >= 0: copy(a0, a1, False)
    elif op == 'dup3' and ret >= 0: copy(a0, a1, bool(a2 & O_CLOEXEC))
    elif op == 'fcntl' and ret >= 0:
        if a1 in (0, 1030): copy(a0, ret, a1 == 1030)   # F_DUPFD, F_DUPFD_CLOEXEC
        elif a1 == 2 and m.get(a0, UNK) is not UNK: m[a0] = (m[a0][0], bool(a2 & 1)) + tuple(m[a0][2:]); fd_touch(tg, a0, t0, t1)   # F_SETFD
    elif op == 'ioctl' and ret >= 0 and m.get(a0, UNK) is not UNK:
        m[a0] = (m[a0][0], a1 == 0x5451) + tuple(m[a0][2:]); fd_touch(tg, a0, t0, t1)   # FIOCLEX / FIONCLEX
def fd_exec(tg):   # P-B3: an entry survives exec only when its close-on-exec bit is known to be clear
    m = FDMAP.get(tg, {})
    for n in [x for x, e in m.items() if e is UNK or e[1] is not False]: del m[n]
def fd_fork(par, ch, fl, t=-1):
    known = bool(fl >> 63 & 1); fl &= ~(1 << 63)
    def unk(*x):
        FDUNK.update(x)
        for y in x: UNKT[y] = max(UNKT.get(y, -1), t)
    if not known: unk(par, ch); return
    if fl & CLONE_THREAD:
        if not fl & CLONE_FILES: unk(par)
        return
    if fl & CLONE_FILES: unk(par, ch); return
    FDUNK.discard(ch); FDMAP[ch] = dict(FDMAP.get(par, {})); UNKT[ch] = UNKT.get(par, -1)
    if par in FDUNK: FDUNK.add(ch)
DEVFD = re.compile(r'^/dev/fd/(\d+)(/.*)?$')
# Cross-lane fix, fd carry-over (the addendum after stage 2, rule 10): an access through an fd (read, pread, mmap, the
# fstat syscall) is no lookup, so an fd opened before a window carries its open's lookups into it. For every file k of a
# lane: the lookup sets of every entry the map knows in the lane's job processes, at T0 (the end marker of the lane's
# previous file, or the pre hold for its first file: from there the gap's work is k's, R10-1) and at k's start marker,
# are k's lookups. The fds the map does not know (missing from it: opened before the record or received unseen; or
# unknown) are read from the hold's fd list (fdlist.py, at the main's hold between T0 and k's start, before the
# release): a path in the lane's tree is that path's lookup; a socket, pipe, anon inode or memfd follows today's door
# rules (no lookup); a file in the lane's engine directory is the engine's; anything else is `any`. An fd the map made
# unknown after the hold began, a list that is missing or unreadable, or a process born after the hold whose
# inherited fds no listed ancestor shows, is `any`. read and mmap are not traced.
TGLANE, BORN, PARENT = {}, {}, {}
HOLDENT = {}; CSNAP = {}   # (lane, hold id) -> the main's hold time; (file, 'T0' | 'start') -> (time, snapshot)
def fdsnap(lane):
    out = {}
    for tg, l_ in TGLANE.items():
        if l_ != lane or tg not in JOBPIDS: continue
        if not FDON or tg in FDUNK: out[tg] = (None, None, None, UNKT.get(tg, -1)); continue
        m = FDMAP.get(tg, {})
        kn = {n for n, e in m.items() if e is not UNK}
        out[tg] = (frozenset().union(*[m[n][0] for n in kn]) if kn else frozenset(), frozenset(kn),
                   frozenset(n for n, e in m.items() if e is UNK), UNKT.get(tg, -1))
    return out
for t, h, p in ev:
    kind = h[0]
    if kind in ('Q', 'R'): continue
    lane = NS.get(h[2])
    if lane is None: continue
    pid = int(h[3]); TGLANE[pid] = lane
    if kind == 'S': nlproto[(pid, h[4])] = int(h[5]); continue   # M3b: a netlink socket's protocol, by fd
    if kind == 'O': fd_op(h); continue   # cross-lane fix stage 2: the fd map
    if kind == 'F':
        cwd[int(h[4])] = cwd.get(pid); fl = int(h[5], 16) if len(h) > 5 else 0
        fd_fork(pid, int(h[4]), fl, t); BORN[int(h[4])] = t; PARENT[int(h[4])] = pid; TGLANE[int(h[4])] = lane
        if fl >> 63 & 1 and any(fl & b for b in CLONE_NEW):   # I1: a clone that makes a new namespace is a door
            door[window(lane)].append('clone with CLONE_%s' % '|CLONE_'.join(v for b, v in CLONE_NEW.items() if fl & b))
        continue
    if kind == 'C': cwd[pid] = None; continue
    f = window(lane)
    if kind == 'X':   # RH-E5: a syscall entered at t in this lane whose exit was seen in another task: its lookup is unknown
        fail[f].append('stale syscall entry (RH-E5): %s of pid %d entered here; an exit of %s seen in pid %s of namespace %s: the lookup is unknown' % (h[5], pid, h[8] if len(h) > 8 else '?', h[7] if len(h) > 7 else '?', h[6] if len(h) > 6 else '?'))
        look[f] |= {('any', '')}
        if nextfile(lane, f): look[nextfile(lane, f)] |= {('any', '')}   # R10-1, as every lookup
        continue
    if kind == 'E':
        name = tracefile.raw(h, p).split(' ', 4)[4]   # lanes-auth spec Amendment 4
        # newline-path fix (DECISIONS ced57c4): tracefile.py joins continuation lines, so a name holding '\n' or 0x1f is
        # its exact bytes and is judged as an ordinary name (the fail-closed is gone; _badhold and truncation stay)
        if PROCMAGIC.match(pp.normpath(name)): fail[f].append('exec under /proc/<pid> magic link: ' + name)
        if (t, h[3], 'E') in CUT: fail[f].append('exec truncated name')   # Amendment 4; E1: per field
        m_ = DEVFD.match(name)   # P-B4: fexecve's /dev/fd/N is the exec'ing process's fd N, read before the exec erases it
        if m_:
            e_ = fd_get(pid, int(m_.group(1))); rest = m_.group(2) or ''
            er = {('any', '')} if e_ is UNK else {(k_, v_ + rest) for k_, v_ in e_[0]}
        else: er = resolve(name, pid, -100)
        look[f] |= er
        if nextfile(lane, f): look[nextfile(lane, f)] |= er   # R10-1
        if f == 'post': tdlook[lane] |= er   # R10-2
        fd_exec(pid)
        continue
    if kind == 'D':
        door[f].append(h[5])
        if h[5] in ('exec-elf32', 'compat-syscall'): elf32.append('%s %s (lane %d, pid %d)' % (h[5], f, lane, pid))   # CR-M0-P3, CR-M0-14
        continue
    if kind == 'N':
        sc, fam = h[4], h[5]
        if fam == 'unix':   # lanes-auth spec Amendment 4: line.split(' ', 6)[6].rsplit(' ', 1): the path may hold spaces or newlines
            try: addr, port = tracefile.unix_addr(tracefile.raw(h, p))
            except (ValueError, IndexError): fail[f].append('%s unix record not parsed' % sc); continue
        else: addr, port = h[6], int(h[7])
        if fam == 'fam16':   # M3b
            if sc == 'bind' or (sc in ('sendto', 'sendmsg') and len(h) > 8 and nl_dump(pid, h[8], h[6], h[7])): continue
            door[f].append('%s netlink %s %s (M3b: not a GETLINK/GETADDR dump)' % (sc, h[6], h[7])); continue
        if fam.startswith('fam'):   # sendmsg prints the family number; a unix sendmsg's path is not in the record
            fam = {'fam2': 'inet', 'fam1': 'unix', 'fam10': 'inet6'}.get(fam, fam)
            if fam == 'unix': addr = ''
        if fam == 'unix' and sc in ('connect', 'bind') and len(addr.encode('utf-8')) >= 108:   # Amendment 4: sun_path holds 108 bytes; in the window it was made in (prelude, gap, teardown: job WJ)
            fail[f].append('unix path not terminated')
        nx = nextfile(lane, f)
        if f == 'post' and fam in ('inet', 'inet6') and sc != 'bind':   # R10-2: the teardown's network calls
            tdnet[lane].append((sc, fam, addr, port))
        if nx and f == 'gap' and port in DBPORTS: gapdb.add(nx)   # R10-5: a hook-port call in the gap before nx
        if nx and sc != 'bind': f = nx   # R10-1: a gap call is handled as if made in the next file's window
        k = wkey(lane, f); _nd = len(door[f])   # CL-A4: a door this connect adds taints its lane
        if fam == 'inet' and not addr.startswith('127.'): door[f].append('%s %s:%d' % (sc, addr, port))
        elif fam == 'inet' and port in JOBPORTS and port not in DBPORTS and sc in ('connect', 'bind', 'sendto', 'sendmsg'): door[f].append('%s job-start port %d' % (sc, port))   # R8-5: not the hook's ports
        elif fam == 'inet':
            if sc == 'bind':
                if bindret.get((t, pid)) == 0: bound.setdefault(k, set()).add(('inet', addr, port)); okbinds[lane].append((t, f, port))
            elif f in ORDER and port in DBPORTS: pend.append((t, lane, f, sc, addr, port))   # R9-2, checked below
            elif f in ORDER: door[f].append('%s loopback %s:%d (R9-1: no own-endpoint exemption)' % (sc, addr, port))
        elif fam == 'unix' and sc == 'connect' and addr and connret.get((t, pid)) == -2:   # M3a: ENOENT, a lookup
            r = {x for x in resolve(addr, pid, -100)}
            look[f] |= r
            if nx: look[nx] |= r
            if f == 'post': tdlook[lane] |= r
        elif fam == 'unix':
            r = resolve(addr, pid, -100) if addr else set()
            ep = ('unix', next(iter(r))[1]) if len(r) == 1 and next(iter(r))[0] == 'p' else None
            if sc == 'bind':
                if ep and bindret.get((t, pid)) == 0: bound.setdefault(k, set()).add(ep)   # R7-1
            elif f in ORDER: door[f].append('%s unix %s (R9-1: no own-endpoint exemption)' % (sc, addr or '(abstract, unnamed or sendmsg)'))
            elif not ep or ep not in bound.get(k, set()):   # P1 (and L4: a foreign AF_UNIX socket is a door in any window)
                door[f].append('%s unix %s, not bound in this window' % (sc, addr or '(abstract, unnamed or sendmsg)'))
        else:
            door[f].append('%s %s %s' % (sc, fam, addr))
            if sc == 'bind' and fam == 'inet6' and bindret.get((t, pid)) == 0: okbinds[lane].append((t, f, port))   # R8-1
        if sc == 'connect' and len(door[f]) > _nd: ATTEMPT.append((t, lane, pid, door[f][-1]))
        continue
    sc, dfd, flags, ret, ptr = h[5], int(h[6]), int(h[7]), int(h[8]), int(h[9], 16)
    unkfl = sc == 'openat2' and (flags < 0 or flags >= 1 << 63)   # CR-M0-P1: the sensor could not read how->flags
    if unkfl: flags = WRFL | O_CLOEXEC   # a write (fail closed); the fd entry is set unknown below
    path = p[0] if p else ''; path2 = second.get((t, h[4]))
    if ptr == 0 and path2 is None and sc in ('utimensat', 'futimesat'): continue   # NULL name: the fd form, seen in the upper snapshot
    if sc in ('execve', 'execveat') and ret == 0: continue   # recorded through the exec event
    if path.startswith(ENGINE + '/m/'):
        k, name = path.rsplit('/', 1)[1].split('-', 1); seen.add((k, name))
        if k == 'start': cur[lane] = name; CSNAP.setdefault((lane, name, 'start'), (t, fdsnap(lane)))
        else:
            cur[lane] = None; last[lane] = name
            if name in LANES[lane] and name != LANES[lane][-1]: CSNAP.setdefault((lane, LANES[lane][LANES[lane].index(name) + 1], 'T0'), (t, fdsnap(lane)))
        continue
    if path == ENGINE + '/ack':
        holdt.setdefault(lane, []).append(t)   # R8-1: a hold (enter time)
        if f == 'pre': prehold[lane] = True    # R10-1: what follows the pre hold is a lookup of the first file
    te = int(h[10]) if len(h) > 10 else None
    if path == ENGINE + '/hold' and cur[lane] is None:   # fd carry-over: the main's hold (pre, or after a file), entry time
        hid_ = 'pre' if last[lane] is None else last[lane]; HOLDENT.setdefault((lane, hid_), t)
        if hid_ == 'pre' and LANES[lane]: CSNAP.setdefault((lane, LANES[lane][0], 'T0'), (t, fdsnap(lane)))
    if path.startswith(ENGINE):
        if sc in OPENS | {'creat'} and ret >= 0: fd_set(pid, ret, (frozenset(), bool(flags & O_CLOEXEC)), t, te)   # an engine path: no lookup
        if unkfl and ret >= 0: FDMAP.setdefault(pid, {})[ret] = UNK   # CR-M0-P1
        continue
    if sc == 'chdir' and ret == 0:
        r = resolve(path, pid, -100); cwd[pid] = next(iter(r))[1] if len(r) == 1 and next(iter(r))[0] == 'p' else None
    if sc == 'chroot' and ret == 0: cwd[pid] = '/'
    if pid in MAINS and sc in OPENS and not flags & WRFL:
        served |= {x[1] for x in resolve(path, pid, dfd) if x[0] == 'p' and not kernel_object(x[1])}
    if sc in ('link', 'linkat') and ret == 0 and path2:   # a hard link made during the job joins the old name's group
        o, n = [next(iter(resolve(q, pid, dfd)))[1] for q in (path, path2)]
        g = set(alias.get(o, (o,))) | {n}
        for x in g: alias[x] = g
    writes = sc in MUT or (sc in OPENS and flags & WRFL)
    owner = f if f in ORDER else (last[lane] if f == 'gap' else None)   # who a write belongs to
    if sc in ('symlink', 'symlinkat') and owner: symw[owner].append('%s made %s' % (sc, path2))   # P2 / L3
    for qi, q in enumerate([path] + ([path2] if path2 is not None else [])):
        if sc in ('symlink', 'symlinkat') and q == path: continue   # the target text is not a path the call looks up
        if q == '' and not (sc in EMPTY_OK and flags & 0x1000): fail[f].append('%s empty path' % sc)
        if (t, h[4], 'Q' if qi else 'P') in CUT: fail[f].append('%s truncated path' % sc)   # E1: the field's own pieces did not end it
        if qi == 1 and sc in ('renameat', 'renameat2', 'linkat', 'symlinkat') and not q.startswith('/'):   # CR-M0-3 (D3): the second path's own dirfd
            nd_ = SECOND_DFD.get((t, h[4]))
            full = {('any', '')} if nd_ is None else resolve(q, pid, nd_, t, te); ra = rawabs(q, pid, nd_) if nd_ is not None else None   # a trace with no newdfd: any
        else:
            full = resolve(q, pid, dfd, t, te); ra = rawabs(q, pid, dfd)
        if ret == 0 and sc in ('rename', 'renameat', 'renameat2', 'unlink', 'unlinkat', 'rmdir'):   # CL-A2: moves, for dirfds opened before
            for k_, v_ in full:
                if k_ == 'p': MOVED[v_] = max(MOVED.get(v_, -1), t)
                else: ANYMOVE[0] = max(ANYMOVE[0], t)
        real, crossed = walk(ra) if ra is not None else (None, [])
        for k, v in full:   # P3: /proc/<pid>/{cwd,root,fd,map_files}, before the /proc exclusion
            if (k == 'p' and PROCMAGIC.match(v)) or (k == 's' and PROCMAGIC_SUFFIX.match(v)) or (real and PROCMAGIC.match(real)):
                fail[f].append('%s under /proc/<pid> magic link: %s' % (sc, q))
        if sc in OPENS | {'creat'} and any(k == 'p' and is_pty(v) for k, v in full | ({('p', real)} if real else set())):   # P5
            pty.append('%s %s in %s (lane %d)' % (sc, q, f, lane))
        r = {x for x in full if not (x[0] == 'p' and kernel_object(x[1]))}
        if real and real != next((v for k, v in full if k == 'p'), None) and not kernel_object(real): r.add(('p', real))   # L3 realpath
        if q == '' and qi == 0 and dfd >= 0 and sc in EMPTY_OK and flags & 0x1000 and not writes:   # P-B4: an AT_EMPTY_PATH lookup is a lookup of fd dfd's file
            r = fd_lookup(pid, dfd, t, te)
        if qi == 0 and sc in OPENS | {'creat'} and ret >= 0: fd_set(pid, ret, (frozenset(r), bool(flags & O_CLOEXEC) if sc != 'creat' else False), t, te)   # I7
        if qi == 0 and unkfl and ret >= 0: FDMAP.setdefault(pid, {})[ret] = UNK; fd_touch(pid, ret, t, te if te is not None else t)   # CR-M0-P1
        look[f] |= r
        nx = nextfile(lane, f)
        if nx: look[nx] |= r   # R10-1
        if f == 'post': tdlook[lane] |= r   # R10-2
        for k, v in r:
            if k == 'p' and any(v == L or v.startswith(L + '/') for L in LIVE): door[f].append('LIVE lookup ' + v)
        if sc in ('mknod', 'mknodat') and flags & 0o170000 in (0o020000, 0o060000): door[f].append('mknod device ' + q)
        if writes and pid in LP:   # M3c: the lane's write, not a file's (a door write stays a door)
            for k, v in r:
                if k == 'p' and door_write(v): door[f].append('write ' + v)
                if k == 'p': lp_written.add(v)
            continue
        if writes:
            pf_written.update(v for k, v in r if k == 'p')
            for k, v in r:
                if k == 'p' and door_write(v): door[f].append('write ' + v)
            wr[f] |= r
            if f == 'gap': wr[last[lane]] |= r   # the runner main's work after a file belongs to that file
            if owner:   # P2: a mutating path through a symlink
                via = crossed[0] if crossed else (suffix_crosses(next(v for k, v in full if k == 's')) if any(k == 's' for k, v in full) else None)
                if via or SLMISSING: symw[owner].append('%s %s crosses symlink %s' % (sc, q, via))
CARRY = {}   # file -> (lookups carried, [reasons for `any`])
def fdtarget(link, R, S):
    if link is None: return None, 'unreadable link'
    for pf in ('socket:[', 'pipe:[', 'anon_inode:', '/memfd:'): 
        if link.startswith(pf): return set(), None
    if link == R or link.startswith(R + '/'):
        lp = link[len(R):] or '/'; ps = {lp}
        if lp.endswith(' (deleted)'): ps.add(lp[:-len(' (deleted)')])
        r = set()
        for x in ps:
            x = pp.normpath(x)
            if not kernel_object(x) and not (x == ENGINE or x.startswith(ENGINE + '/')): r.add(('p', x))
        return r, None
    if link.startswith(S + '/'): return set(), None   # the lane's engine directory (e.g. the runner's console), outside its tree
    if kernel_object(link): return set(), None   # a host device L4 allows (e.g. the job's stdin, /dev/null), /proc or /sys
    return None, 'outside the lane tree: ' + link[:80]
# CL-A3 (the amendment after rekey's identity runs, rule 10): a socket carried across files charges its door. At each
# hold fdlist.py records each socket fd's peer (by inode). For every file k of a lane, a socket fd held at the hold before
# k by a lane job process (one in k's T0 or start snapshot, or the listed ancestor of one born after the hold) is judged
# as a connect to its peer in k's window: a non-loopback peer, a loopback job-start port, or any other loopback port but
# the lane database's (R9-2's shape: the hook's port, held at that hold only by processes outside the job) is k's door.
# Not doors: a listener, a socket accepted on a lane listener, an unconnected socket, a netlink socket, a unix socket
# whose peer a lane process holds. A socket whose peer cannot be read (in no table, another namespace, no peer) is `any`.
LOOP4 = re.compile(r'^(127\.|::1$|::ffff:127\.)')
def lanedb(l, hid, port):
    try: lines = open('%s/%d/ss-%s.txt' % (D, l, hid)).read().split('\n')
    except OSError: return False
    on = [x for x in lines if len(x.split()) >= 5 and x.split()[0] == 'tcp' and x.split()[1] == 'LISTEN' and x.split()[4].rpartition(':')[2] == str(port)]
    return bool(on) and all(re.findall(r'pid=(\d+)', x) and not {int(m) for m in re.findall(r'pid=(\d+)', x)} & JOBPIDS for x in on)
def sockdoor(ino, dl, l, hid):
    """(door or None, reason for `any` or None) for a socket fd held at hold hid of lane l"""
    e = (dl.get('socks') or {}).get(ino)
    if e is None: return None, 'socket:[%s] in no socket table at the hold (peer not read)' % ino
    pr = e.get('proto')
    if pr == 'netlink': return None, None
    if pr == 'unix':
        if e.get('state') == 'LISTEN': return None, None
        peer = e.get('peer')
        if peer in (None, '0', '*'):
            return (None, None) if e.get('state') == 'UNCONN' else (None, 'unix socket:[%s] %s with no peer read' % (ino, e.get('state')))
        held = any(v == 'socket:[%s]' % peer for m in dl['procs'].values() for v in m.values())
        return (None, None) if held else ('unix socket:[%s] whose peer socket:[%s] no lane process holds' % (ino, peer), None)
    if e.get('state') == '0A': return None, None   # a TCP listener
    ra, rp = e['remote']; la, lp = e['local']
    if rp == 0: return None, None   # unconnected (UDP, or TCP never connected)
    lis = {v['local'][1] for v in dl['socks'].values() if v.get('proto', '').startswith('tcp') and v.get('state') == '0A'}
    if pr.startswith('tcp') and lp in lis: return None, None   # accepted on a lane listener: the client's own socket is judged
    if not LOOP4.match(ra): return '%s peer %s:%d' % (pr, ra, rp), None
    if rp in JOBPORTS and rp not in DBPORTS: return '%s peer job-start port %d' % (pr, rp), None
    if rp in DBPORTS and lanedb(l, hid, rp): return None, None
    return '%s peer loopback %s:%d (not the lane database)' % (pr, ra, rp), None
for l, fs in LANES.items():
    for i, k in enumerate(fs):
        hid = 'pre' if i == 0 else fs[i - 1]; got = set(); why = []
        t0s, st = CSNAP.get((l, k, 'start'), (None, None)); _, s0 = CSNAP.get((l, k, 'T0'), (None, None)); th = HOLDENT.get((l, hid))
        if st is None or th is None: CARRY[k] = ({('any', '')}, ['no start marker or no hold in the record']); continue
        for sn in (s0 or {}, st):
            for tg, (kl, kn, un, ut) in sn.items():
                if kl: got |= kl
        try: dl = json.load(open('%s/%d/fd-%s.json' % (D, l, hid)))
        except (OSError, ValueError): dl = None
        if dl is None: CARRY[k] = ({('any', '')}, ['no fd list at hold %s' % hid]); continue
        Rr, Sr = dl['root'], dl['lanedir']; procs = {int(x): v for x, v in dl['procs'].items()}; sp = set()
        for u in dl.get('unread', []):
            if u in JOBPIDS: why.append('fd list of %d unreadable' % u)
        def links(tg, fds, kn, un, tabunk, ut):
            for n, link in fds.items():
                n = int(n)
                if not tabunk and kn is not None and n in kn: continue   # the map knows it: carried above
                if (tabunk or (un and n in un)) and ut >= th: why.append('fd %d of %d unknown since after the hold' % (n, tg)); continue
                r, w = fdtarget(link, Rr, Sr)
                if w: why.append('fd %d of %d: %s' % (n, tg, w))
                else: got.update(r)
        for tg, (kl, kn, un, ut) in st.items():
            if tg in procs: links(tg, procs[tg], kn, un, kn is None, ut)
            elif BORN.get(tg, -1) >= th and BORN.get(tg, -1) <= t0s:   # born after the hold began: not in the list
                if kn is None or un: why.append('%d born after the hold with unknown fds' % tg); continue
                a = PARENT.get(tg); seen_ = set()
                while a is not None and a not in procs and a not in seen_: seen_.add(a); a = PARENT.get(a)
                if a is None or a not in procs: why.append('%d born after the hold, no listed ancestor' % tg); continue
                aa = st.get(a, (None, None, None, -1)); links(a, procs[a], set(), aa[2], aa[1] is None, aa[3]); sp.add(a)
        for tg in sp | ((set(st) | set(s0 or {})) & set(procs)):   # CL-A3: the sockets held at the hold
            if tg not in JOBPIDS: continue
            for n, link in sorted(procs[tg].items()):
                if not (link or '').startswith('socket:['): continue
                d_, w_ = sockdoor(link[8:-1], dl, l, hid)
                if d_: door[k].append('carried socket fd %s of %d: %s (CL-A3)' % (n, tg, d_))
                if w_: why.append('fd %s of %d: %s (CL-A3)' % (n, tg, w_))
        if why: got.add(('any', ''))
        CARRY[k] = (got, why)
for k, (got, why) in CARRY.items():
    look[k] |= got
for l, fs in LANES.items():
    prev = snap(l, 'pre') or snap(l, '0')   # I3: the first file's baseline is the hold before the first start marker
    for f in fs:
        now = snap(l, f)
        if now is None: fail[f].append('no snapshot at the end hold'); continue
        wild = any(k in ('s', 'any') for k, v in wr[f])   # CR-M0-P5: a per-file write not known by path keeps every snapshot change
        for path in set(prev) | set(now):
            a, b = prev.get(path), now.get(path)
            if a == b: continue
            if a and b and a[1] == 'd' and b[1] == 'd' and a[5:] == b[5:]: continue   # a directory changed only through its children
            if path.startswith(ENGINE): continue
            if path in lp_written and path not in pf_written and not wild: continue   # M3c: written by the lane, not by a file (CR-M0-P5: unless wild)
            if b and not a and b[1] == 'd' and not any(k.endswith('opaque') for k, v in b[8]):
                try:
                    st = os.lstat(path)
                    if os.path.isdir(path) and not os.path.islink(path) and (st.st_mode, st.st_uid, st.st_gid) == tuple(b[5:8]): continue
                except OSError: pass
            wr[f].add(('p', path))
            if (b and b[1] == 'l') or path in SL or walk(path)[1]: symw[f].append('store entry %s is or crosses a symlink' % path)   # P2 / L3
        prev = now
# expand writes through hard links: a write to one name of an inode is a write to all of its names
for f in WIN:
    extra = set()
    for k, v in wr[f]:
        if k == 'p' and v in alias: extra |= {('p', n) for n in alias[v]}
        if k == 's': extra |= {('p', m) for n in alias if n.endswith('/' + v) for m in alias[n]}
    wr[f] |= extra
def _perfile_left(line):   # M4: a leftover is a leak only when it is a per-file process (unknown host pid: a leak)
    m = re.search(r' host=(\d+|\?)$', line.rstrip('\n'))   # CR-M0-6 (D6): the last field only; '?' or no match is a leak
    return not m or m.group(1) == '?' or int(m.group(1)) in PERFILE
leak = {}; preleak = []
for l, fs in LANES.items():
    for f in fs:
        try: leak[f] = [x.split() for x in open('%s/%d/ps-%s.txt' % (D, l, f)) if x.strip() and _perfile_left(x)]   # M4
        except OSError: leak[f] = []; fail[f].append('no process list at the end hold')
    try: preleak += ['lane %d prelude left %s' % (l, x.strip()) for x in open('%s/%d/ps-pre.txt' % (D, l)) if x.strip() and _perfile_left(x)]   # M4: none can be per-file at the pre hold
    except OSError: pass
def conflict(w, k):
    (wk, P) = w; hits = []
    for lk, L in (look[k] if isinstance(k, str) else k):
        if wk == 'any': hits.append(('any-write', L)); continue
        if wk == 's':
            if lk == 'p' and (L.endswith('/' + P) or pp.dirname(L).endswith('/' + P)): hits.append((L, P))
            if lk != 'p': hits.append((L, P))
            continue
        if lk == 'p' and (L == P or L.startswith(P + '/') or L == pp.dirname(P)): hits.append((L, P))
        if lk == 's' and (P.endswith('/' + L) or pp.dirname(P).endswith('/' + L) or ('/' + L + '/').find('/' + P.lstrip('/') + '/') >= 0): hits.append(('..' + L, P))
        if lk == 'any': hits.append(('any', P))
    return hits
# job-level: WJ triggers that do not depend on PSR
wj = []
if lost: wj.append('%s' % lost[0] + (' (and %d more)' % (len(lost) - 1) if len(lost) > 1 else ''))   # Amendment 4
mod = sorted({P for f in ORDER for k, P in wr[f] if k == 'p' for S in served if S == P or S.startswith(P + '/')})
if mod: wj.append('module write: ' + ', '.join(mod[:3]))
for w, name in (('pre', 'prelude'), ('gap', 'between files'), ('post', 'teardown')):
    if door[w]: wj.append('%s door: %s' % (name, '; '.join(sorted(set(door[w]))[:2])))
    if fail[w]: wj.append('%s fail-closed: %s' % (name, fail[w][0]))
if pty: wj.append('pseudo-terminal (P5): ' + '; '.join(sorted(set(pty))[:2]))
if elf32: wj.append('ia32 system calls (CR-M0-P3, CR-M0-14: they are not recorded): ' + '; '.join(elf32[:2]))
for l in LANES:
    x = open('%s/%d/main-exit' % (D, l)).read().strip()
    if x != '0': wj.append('lane %d runner main exit %s (prelude or teardown red)' % (l, x))
print('[analyze_m: analyze7 + M3a (unix connect ENOENT is a lookup) + M3c (lane-persistent writes are the lane\'s) + M4 (one classification); per-file processes %d, lane-persistent %d, lane writes %d paths]' % (len(PERFILE), len(LP), len(lp_written)))
print('hard-link names indexed %d; job-start symlinks %d; symlinks made in the job %d; runner main served %d paths' % (len(alias), len(SL), len(JOBSL), len(served)))
for l in LANES:
    a, b = snap(l, '0') or {}, snap(l, 'pre') or {}
    print('lane %d prelude store changes (snap-0 -> snap-pre), attributed to no file: %s' % (l, ', '.join(sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))) or 'none'))
def sstab(l, hid):   # R9-2: (port, local address, owner pids, state) per socket at a hold
    try: lines = open('%s/%d/ss-%s.txt' % (D, l, hid)).read().split('\n')
    except OSError: return None
    out = []
    for x in lines:
        c = x.split()
        if len(c) < 5: continue
        a, _, pt = c[4].rpartition(':')
        if not pt.isdigit(): continue
        if not (c[0] == 'udp' or (c[0] == 'tcp' and c[1] == 'LISTEN')): continue   # only sockets that take a new connect or datagram
        out.append((int(pt), a.strip('[]'), {int(m) for m in re.findall(r'pid=(\d+)', x)}, c[1]))
    return out
def ephemeral(l, p):
    try: lo, hi = map(int, open('%s/%d/portrange.txt' % (D, l)).read().split()); return lo <= p <= hi
    except (OSError, ValueError): return True   # unknown range: every port-0 bind counts
for t, lane, f, sc, addr, port in pend:   # R9-2: the hook's ports
    i = LANES[lane].index(f); hid = 'pre' if i == 0 else LANES[lane][i - 1]
    tab = sstab(lane, hid); hs = [x for x in holdt.get(lane, []) if x < t]; h0 = hs[-1] if hs else 0
    why = None
    if sc != 'connect': why = '%s is not a connect (R10, round 7 MINOR 1: only connect is exempt)' % sc
    elif ephemeral(lane, port): why = 'port %d is inside the ephemeral range (R10, round 7 MINOR 2)' % port
    elif tab is None: why = 'no socket table at hold %s' % hid
    else:
        on = [x for x in tab if x[0] == port]
        if not on or any(not x[2] or x[2] & JOBPIDS for x in on): why = 'port not held only by the lane server at hold %s' % hid
        elif not any(x[3] == 'LISTEN' and x[1] in (addr, '0.0.0.0', '*', '::') for x in on): why = 'address %s is not one the lane server listens on' % addr
        elif [b for b in okbinds[lane] if h0 < b[0] < t and (b[2] == port or (b[2] == 0 and ephemeral(lane, port)))]: why = 'a job bind to port %d since hold %s' % (port, hid)
    if why:
        door[f].append('%s database port %s:%d, %s (R9-2)' % (sc, addr, port, why))
        if sc == 'connect': ATTEMPT.append((t, lane, None, door[f][-1]))
    else: look[f].add(('p', 'pg:tables'))
# CL-A4 (the amendment "CL-A3 corrected after M0's socket-table read", rule 10): a door attempt taints the process that
# made it, and so its lane: from a lane job process's first connect to a door endpoint (successful or not: every
# connect that added a door above, in any window of the lane, the prelude included) to the lane's end, every file of
# that lane is charged with that door. A file is charged when its window has not ended at the attempt (its next file's
# start marker, or the lane's end, comes after it). The sensor records no exit, so the taint runs to the lane's end; a
# process born from a tainted one is in the same lane, so its taint changes nothing more.
TAINT = {}
for t, lane, pid_, d_ in sorted(ATTEMPT, key=lambda x: x[0]):
    if pid_ is not None and pid_ not in JOBPIDS: continue
    TAINT.setdefault(lane, (t, d_))
for l, (t, d_) in TAINT.items():
    fs = LANES[l]
    for i, k in enumerate(fs):
        nxt = CSNAP.get((l, fs[i + 1], 'start'), (None,))[0] if i + 1 < len(fs) else None
        if nxt is None or nxt > t: door[k].append('lane %d tainted by a door attempt (CL-A4): %s' % (l, d_))
for l, fs in LANES.items():   # the hook's verdicts (stand-in: DBSIM's rows at each hold, fp-<hold>.txt): a changed fingerprint
    prev = None                  # between a file's previous hold and its end hold makes it a table writer, pg:tables (D2, G4)
    for h in ['pre'] + fs:
        try: now = open('%s/%d/fp-%s.txt' % (D, l, h)).read()
        except OSError: now = None
        if h != 'pre' and prev is not None and now is not None and now != prev:
            wr[h].add(('p', 'pg:tables'))
            i = fs.index(h)   # R10-5: a change may come from the runner main's gap work after the previous file
            if h in gapdb and i > 0: wr[fs[i - 1]].add(('p', 'pg:tables'))
        if h != 'pre' and DBPORTS and (prev is None or now is None) and os.path.exists('%s/%d/fp-pre.txt' % (D, l)): fail[h].append('no fingerprint at a hold')
        prev = now
dbfiles = {f for f in ORDER if ('p', 'pg:tables') in look[f] or any(k == 'p' and v.startswith('pg:') for k, v in look[f])}
for l in LANES:   # R10-2: each lane's teardown, as a file after every file of every lane
    hit = None
    for x in ORDER:
        if LANE_OF[x] == l: continue
        for w in sorted(wr[x]):
            h = sorted(conflict(w, tdlook[l]))
            if h: hit = '%s (lane %d) wrote %s, looked up as %s' % (x, LANE_OF[x], h[0][1], h[0][0]); break
        if hit: break
    if hit: wj.append('teardown of lane %d (R10-2): %s' % (l, hit))
    for sc, fam, addr, port in tdnet[l]:
        if fam == 'inet' and port in DBPORTS:
            other = sorted(f for f in dbfiles if LANE_OF[f] != l) or sorted(f for f in ORDER if LANE_OF[f] != l and any(x[2] == f for x in pend))
            if other: wj.append('teardown of lane %d (R10-2): %s database port %d while lane(s) %s have database files (%s)' % (l, sc, port, ','.join(str(LANE_OF[f]) for f in other[:1]), ' '.join(other[:3]))); break
        else:
            wj.append('teardown of lane %d (R10-2): %s %s %s:%s' % (l, sc, fam, addr or '(unnamed)', port)); break
for k in ORDER:
    if k in CARRY: print('fd carry-over %s: %d lookups carried%s' % (k, len(CARRY[k][0] - {('any', '')}), ('; any: ' + '; '.join(CARRY[k][1][:3]) + (' (and %d more)' % (len(CARRY[k][1]) - 3) if len(CARRY[k][1]) > 3 else '')) if CARRY[k][1] else ''))
print('JOB ->', 'WJ: ' + ' | '.join(wj) if wj else 'lanes (no WJ trigger)')
leaked = list(preleak); verdict = {}
for i, k in enumerate(ORDER):
    why = []
    if ('start', k) not in seen or ('end', k) not in seen: why.append('fail-closed: no complete window in the record')
    if leaked: why.append('after a leaker (%s)' % leaked[0])
    for d in sorted(set(door[k])): why.append('door: ' + d)
    for x in sorted(set(fail[k])): why.append('fail-closed: ' + x)
    for x in ORDER[:i]:
        if LANE_OF[x] == LANE_OF[k]: continue
        if symw[x]: why.append('%s wrote through or made a symlink (%s)' % (x, symw[x][0]))
        for w in sorted(wr[x]):   # sorted, so the example printed for each reason is the same in every run
            h = sorted(conflict(w, k))
            if h: why.append('%s wrote %s (looked up as %s)' % (x, h[0][1], h[0][0]))
    if leak[k]: leaked.append('%s left %s' % (k, ' '.join(leak[k][0])))
    verdict[k] = 'UNPROVEN' if why else 'PROVEN'
    print(k, 'lane', LANE_OF[k], 'lookups', len(look[k]), 'writes', len(wr[k]), 'leftover', len(leak[k]), '->',
          'UNPROVEN: ' + ' | '.join(sorted(set(why))) if why else 'PROVEN')
def out(l, f):
    try: return ' '.join(open('%s/%s/%s' % (D, l, f), errors='replace').read().split())
    except OSError: return '(no output)'
if SERIAL:
    print('--- every file: lane result vs serial (lane %s, the WJ shape) ---' % SERIAL)
    for k in ORDER:
        a, b = out(LANE_OF[k], k), out(SERIAL, k)
        print('%-3s %-8s lane "%s" | serial "%s" | %s' % (k, verdict[k], a, b, 'same' if a == b else 'DIFFERENT'))
    bad = [k for k in ORDER if verdict[k] == 'PROVEN' and out(LANE_OF[k], k) != out(SERIAL, k)]
    print('PROVEN files whose lane result differs from serial:', ', '.join(bad) if bad else 'none')
    if bad and wj: print('  the job goes to WJ (JOB line), so these lane results are never reported; WJ is the serial run')
    elif bad: print('  FALSE GREEN')
A2 = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'analyze6-absent.py')
if os.path.exists(A2):
    o = subprocess.run([sys.executable, A2, D], capture_output=True, text=True).stdout.splitlines()
    v2 = {x.split()[0]: ('PROVEN' if x.endswith('PROVEN') and not '-> UNPROVEN' in x else 'UNPROVEN') for x in o if ' lane ' in x and ' -> ' in x}
    print('--- analyze6.py (revision 9 rules) on the same records ---')
    print([x for x in o if x.startswith('JOB')][0] if any(x.startswith('JOB') for x in o) else '(no JOB line)')
    print('verdicts: ' + ' '.join('%s=%s' % (k, v2.get(k, '?')) for k in ORDER))
    ch = ['%s %s -> %s' % (k, v2.get(k), verdict[k]) for k in ORDER if v2.get(k) != verdict[k]]
    print('verdicts changed by R10-1/R10-2: ' + (', '.join(ch) if ch else 'none'))
