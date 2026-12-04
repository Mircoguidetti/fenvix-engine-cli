# analyze2.py [DIR] : the proof rule of revision 4 on the kernel records of DIR (default /lanes): plan.json, trace.out,
# hl.txt, jobstart-ports.txt, N/ns, N/snap-*.json, N/ps-*.txt, N/main-exit.
# Windows per lane: 'pre' (prelude, before the first start marker), one per test file, 'gap' (runner main between an
# end marker and the next start; its writes go to the file before it), 'post' (teardown, after the last end marker).
# A door or a fail-closed event in pre, gap or post sends the job to WJ, and so does a non-zero runner main exit.
import json, os, sys, posixpath as pp
D = sys.argv[1] if len(sys.argv) > 1 else '/lanes'
plan = json.load(open(D + '/plan.json'))
ORDER = plan['order'].split(); LANES = {int(l): fs.split() for l, fs in plan['lanes'].items()}
LANE_OF = {f: l for l, fs in LANES.items() for f in fs}
NS = {open('%s/%d/ns' % (D, l)).read().strip(): l for l in LANES}
JOBPORTS = {int(x) for x in open(D + '/jobstart-ports.txt').read().split()}
ENGINE = '/run/fenvix'; MAXLEN = 199
LIVE = ('/var/lib/docker', '/run/docker', '/var/log')
ALLOWED_DEV = {'/dev/null', '/dev/zero', '/dev/full', '/dev/random', '/dev/urandom', '/dev/tty', '/dev/ptmx'}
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
for line in open(D + '/hl.txt', errors='replace'):
    dev, ino, name = line.rstrip('\n').split(' ', 2); groups.setdefault((dev, ino), set()).add(name)
for g in groups.values():
    for n in g: alias[n] = g
ev = []
for line in open(D + '/trace.out', errors='replace'):
    parts = line.rstrip('\n').split('\x1f'); head = parts[0].split(' ')
    if head[0] in 'PDNFECQ' and len(head) > 2: ev.append((int(head[1]), head, parts[1:]))
ev.sort(key=lambda e: e[0])
second = {}
for t, h, p in ev:
    if h[0] == 'Q': second[(int(h[1]), h[2])] = p[0] if p else ''
# The record is the job's process tree, from the exec of the runner command after the credential switch (the pid that
# exec'd setpriv, at its next exec) and every process forked from it. The engine's own tools in the lane (credential
# switch, snapshot, process listing) are not the job.
job = set(); after_setpriv = set(); jev = []
for t, h, p in ev:
    if h[0] == 'Q': jev.append((t, h, p)); continue
    if len(h) < 4 or h[2] not in NS: continue
    pid = int(h[3])
    if h[0] == 'E':
        if pid in after_setpriv: job.add(pid); after_setpriv.discard(pid)
        elif ' '.join(h[4:]).endswith('/setpriv'): after_setpriv.add(pid)
    if h[0] == 'F' and pid in job: job.add(int(h[4]))
    if pid in job: jev.append((t, h, p))
ev = jev
main = {}
for t, h, p in ev:
    if h[0] == 'P' and p and p[0].startswith(ENGINE + '/m/') and h[2] in NS: main[NS[h[2]]] = int(h[3])
MAINS = set(main.values())
WIN = ORDER + ['pre', 'gap', 'post']
look = {f: set() for f in WIN}; wr = {f: set() for f in WIN}; door = {f: [] for f in WIN}; fail = {f: [] for f in WIN}
served = set(); seen = set()
cur = {l: None for l in LANES}; last = {l: None for l in LANES}; cwd = {}
def window(lane):
    if cur[lane]: return cur[lane]
    if last[lane] is None: return 'pre'
    return 'post' if last[lane] == LANES[lane][-1] else 'gap'
def resolve(path, pid, dfd):
    if path.startswith('/'):
        n = pp.normpath(path); out = {('p', n)}
        if '/../' in path + '/': out.add(('s', path.rsplit('../', 1)[1]))
        return out
    c = cwd.get(pid)
    if dfd == -100 and c: return resolve(pp.join(c, path), pid, -100)
    s = path
    while s.startswith('../') or s.startswith('./'): s = s.split('/', 1)[1]
    return {('any', '')} if s in ('', '.', '..') else {('s', s)}
for t, h, p in ev:
    kind = h[0]
    if kind == 'Q': continue
    lane = NS.get(h[2])
    if lane is None: continue
    pid = int(h[3])
    if kind == 'F': cwd[int(h[4])] = cwd.get(pid); continue
    if kind == 'C': cwd[pid] = None; continue
    f = window(lane)
    if kind == 'E':
        look[f] |= resolve(' '.join(h[4:]), pid, -100); continue
    if kind == 'D': door[f].append(h[5]); continue
    if kind == 'N':
        sc, fam, addr, port = h[4], h[5], h[6], int(h[7])
        if fam == 'inet' and not addr.startswith('127.'): door[f].append('%s %s:%d' % (sc, addr, port))
        elif fam == 'inet' and port in JOBPORTS and sc in ('connect', 'bind', 'sendto'): door[f].append('%s job-start port %d' % (sc, port))
        elif fam not in ('inet',): door[f].append('%s %s %s' % (sc, fam, addr))
        continue
    sc, dfd, flags, ret, ptr = h[5], int(h[6]), int(h[7]), int(h[8]), int(h[9], 16)
    path = p[0] if p else ''; path2 = second.get((t, h[4]))
    if ptr == 0 and path2 is None and sc in ('utimensat', 'futimesat'): continue   # NULL name: the fd form, seen in the upper snapshot
    if sc in ('execve', 'execveat') and ret == 0: continue   # recorded through the exec event
    if path.startswith(ENGINE + '/m/'):
        k, name = path.rsplit('/', 1)[1].split('-', 1); seen.add((k, name))
        if k == 'start': cur[lane] = name
        else: cur[lane] = None; last[lane] = name
        continue
    if path.startswith(ENGINE): continue
    if sc == 'chdir' and ret == 0:
        r = resolve(path, pid, -100); cwd[pid] = next(iter(r))[1] if len(r) == 1 and next(iter(r))[0] == 'p' else None
    if sc == 'chroot' and ret == 0: cwd[pid] = '/'
    if pid in MAINS and sc in OPENS and not flags & WRFL:
        served |= {x[1] for x in resolve(path, pid, dfd) if x[0] == 'p' and not kernel_object(x[1])}
    if sc in ('link', 'linkat') and ret == 0 and path2:   # a hard link made during the job joins the old name's group
        o, n = [next(iter(resolve(q, pid, dfd)))[1] for q in (path, path2)]
        g = alias.get(o, {o}) | {n}
        for x in g: alias[x] = g
    for q in [path] + ([path2] if path2 is not None else []):
        if q == '' and not (sc in EMPTY_OK and flags & 0x1000): fail[f].append('%s empty path' % sc)
        if len(q) >= MAXLEN: fail[f].append('%s truncated path' % sc)
        r = {x for x in resolve(q, pid, dfd) if not (x[0] == 'p' and kernel_object(x[1]))}
        look[f] |= r
        for k, v in r:
            if k == 'p' and any(v == L or v.startswith(L + '/') for L in LIVE): door[f].append('LIVE lookup ' + v)
        writes = sc in MUT or (sc in OPENS and flags & WRFL)
        if sc in ('mknod', 'mknodat') and flags & 0o170000 in (0o020000, 0o060000): door[f].append('mknod device ' + q)
        if writes:
            for k, v in r:
                if k == 'p' and door_write(v): door[f].append('write ' + v)
            if not (sc in ('symlink', 'symlinkat') and q == path):
                wr[f] |= r
                if f == 'gap': wr[last[lane]] |= r   # the runner main's work after a file belongs to that file
def snap(l, f): return {e[0]: e for e in json.load(open('%s/%d/snap-%s.json' % (D, l, f)))}
for l, fs in LANES.items():
    prev = snap(l, '0')
    for f in fs:
        now = snap(l, f)
        for path in set(prev) | set(now):
            a, b = prev.get(path), now.get(path)
            if a == b: continue
            if a and b and a[1] == 'd' and b[1] == 'd' and a[5:] == b[5:]: continue   # a directory changed only through its children
            if path.startswith(ENGINE): continue
            if b and not a and b[1] == 'd' and not any(k.endswith('opaque') for k, v in b[8]):
                try:
                    st = os.lstat(path)
                    if os.path.isdir(path) and not os.path.islink(path) and (st.st_mode, st.st_uid, st.st_gid) == tuple(b[5:8]): continue
                except OSError: pass
            wr[f].add(('p', path))
        prev = now
# expand writes through hard links: a write to one name of an inode is a write to all of its names
for f in WIN:
    extra = set()
    for k, v in wr[f]:
        if k == 'p' and v in alias: extra |= {('p', n) for n in alias[v]}
        if k == 's': extra |= {('p', m) for n in alias if n.endswith('/' + v) for m in alias[n]}
    wr[f] |= extra
leak = {}
for l, fs in LANES.items():
    for f in fs:
        leak[f] = [x.split() for x in open('%s/%d/ps-%s.txt' % (D, l, f)) if x.strip()]
def conflict(w, k):
    (wk, P) = w; hits = []
    for lk, L in look[k]:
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
mod = sorted({P for f in ORDER for k, P in wr[f] if k == 'p' for S in served if S == P or S.startswith(P + '/')})
if mod: wj.append('module write: ' + ', '.join(mod[:3]))
for w, name in (('pre', 'prelude'), ('gap', 'between files'), ('post', 'teardown')):
    if door[w]: wj.append('%s door: %s' % (name, '; '.join(sorted(set(door[w]))[:2])))
    if fail[w]: wj.append('%s fail-closed: %s' % (name, fail[w][0]))
for l in LANES:
    x = open('%s/%d/main-exit' % (D, l)).read().strip()
    if x != '0': wj.append('lane %d runner main exit %s (prelude or teardown red)' % (l, x))
print('hard-link names indexed %d; runner main served %d paths' % (len(alias), len(served)))
print('JOB ->', 'WJ: ' + ' | '.join(wj) if wj else 'lanes (no WJ trigger)')
leaked = []
for i, k in enumerate(ORDER):
    why = []
    if ('start', k) not in seen or ('end', k) not in seen: why.append('fail-closed: no complete window in the record')
    if leaked: why.append('after a leaker (%s)' % leaked[0])
    if door[k]: why.append('door: ' + '; '.join(sorted(set(door[k]))[:2]))
    if fail[k]: why.append('fail-closed: ' + fail[k][0])
    for x in ORDER[:i]:
        if LANE_OF[x] == LANE_OF[k]: continue
        for w in wr[x]:
            h = conflict(w, k)
            if h: why.append('%s wrote %s (looked up as %s)' % (x, h[0][1], h[0][0]))
    if leak[k]: leaked.append('%s left %s' % (k, ' '.join(leak[k][0])))
    print(k, 'lane', LANE_OF[k], 'lookups', len(look[k]), 'writes', len(wr[k]), 'leftover', len(leak[k]), '->',
          'UNPROVEN: ' + ' | '.join(sorted(set(why))[:4]) if why else 'PROVEN')
