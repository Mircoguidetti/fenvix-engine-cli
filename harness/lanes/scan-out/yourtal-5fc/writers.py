import re, sys, collections as C
T = sys.argv[1]; L1 = '4026532695'
cls = [('shm', re.compile(r'^/dev/shm/PostgreSQL\.')), ('pgdir', re.compile(r'^(base|global|pg_wal)/')), ('hold', re.compile(r'^/lanes/1/(ps|stats|bytes|snap|ss)-F\d+'))]
parent = {}; first = {}
for line in open(T, 'rb'):
    if line[:2] == b'F ':
        x = line.split()
        if len(x) >= 5: parent.setdefault(x[4].decode(), []).append((x[3].decode(), x[2].decode() if False else x[1].decode()))
        continue
    if line[:2] != b'P ': continue
    s = line.decode('utf-8', 'replace').rstrip('\n'); x = s.split(' ', 9)
    if len(x) < 10 or x[2] != L1 or x[5] not in ('open', 'openat', 'unlinkat', 'chmod', 'rename', 'renameat2'): continue
    p = x[9].split('\x1f', 1)[-1] if '\x1f' in x[9] else ''
    if x[5] in ('open', 'openat') and not (int(x[7]) & 0o103): continue   # write, rdwr or creat
    for n, rx in cls:
        if rx.match(p):
            k = (n, x[3])
            if k not in first: first[k] = (int(x[1]), x[5], p)
by = C.defaultdict(list)
for (n, pid), v in first.items(): by[n].append((v[0], pid, v[1], v[2]))
for n in by:
    xs = sorted(by[n]); print(n, 'writer pids', len(xs))
    for t, pid, sc, p in xs[:6] + xs[-2:]:
        print('  t=%d pid %s %s %s  forked by %s' % (t, pid, sc, p, [q for q in parent.get(pid, []) if int(q[1]) <= t][-1:] ))
