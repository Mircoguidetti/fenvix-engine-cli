# p23.py RUN_DIR : probes P2 and P3 of the block A step-1 trip (section 7) on one recorded run (run_m.sh's OUT, whose
# rec/ holds the lanes' records and rec/trace.out.gz). Runs analyze_m.py in this process for its classification.
# P2: who writes /tmp/<nanoid>/<ssr|web>/* and who reads it (pid, exec, parent, born where: per-file or lane-persistent,
#     the runner main or not), per lane. Outcome fixed in advance: the writer is the runner main, so M3c applies;
#     anything else: the module rule and FP-1 a stand (WJ), reported.
# P3: every DNS connect (port 53) and every netlink call by the job: pid, exec, window (prelude, a file, between files,
#     teardown), per-file or lane-persistent, and for netlink whether it is a NETLINK_ROUTE GETLINK/GETADDR dump (M3b).
import contextlib, gzip, io, json, os, re, runpy, shutil, sys, tempfile
from collections import Counter, defaultdict
RUN = sys.argv[1]; H = os.path.dirname(os.path.abspath(__file__))
D = tempfile.mkdtemp(prefix='p23-')
for x in os.listdir(RUN + '/rec'):
    src = os.path.join(RUN, 'rec', x)
    if x == 'trace.out.gz':
        with gzip.open(src) as a, open(D + '/trace.out', 'wb') as b: shutil.copyfileobj(a, b)
    elif not x.endswith('.gz'):
        (shutil.copytree(src, os.path.join(D, x), ignore=lambda d, n: [y for y in n if y.endswith('.sock')]) if os.path.isdir(src) else shutil.copy(src, os.path.join(D, x)))
buf = io.StringIO(); sys.argv = [H + '/analyze_m.py', D]
with contextlib.redirect_stdout(buf): g = runpy.run_path(H + '/analyze_m.py', run_name='p23')
ev, NS, ENGINE, PERFILE, MAINS = g['ev'], g['NS'], g['ENGINE'], g['PERFILE'], g['MAINS']
exe, parent = {}, {}
for t, h, p in ev:
    if h[0] == 'E': exe[int(h[3])] = ' '.join(h[4:]).rsplit('/', 1)[-1]
    if h[0] == 'F': parent[int(h[4])] = int(h[3]); exe.setdefault(int(h[4]), exe.get(int(h[3]), '?'))
def who(pid):
    return '%d (%s, parent %s, %s%s)' % (pid, exe.get(pid, '?'), parent.get(pid, '?'), 'per-file' if pid in PERFILE else 'lane-persistent',
                                         ', runner main' if pid in MAINS else '')
cur, last = {}, {}
def window(l):
    if cur.get(l): return cur[l]
    return 'prelude' if last.get(l) is None else 'after ' + last[l]
VITE = re.compile(r'^/tmp/[A-Za-z0-9_-]{21}/(ssr|web)(/|$)')
WRFL = 0o1 | 0o2 | 0o100 | 0o1000
p2w, p2r = defaultdict(Counter), defaultdict(Counter); dns, nl = Counter(), Counter()
for t, h, p in ev:
    if h[0] not in 'PN' or len(h) < 4 or h[2] not in NS: continue
    l = NS[h[2]]; pid = int(h[3])
    if h[0] == 'P' and p and p[0].startswith(ENGINE + '/m/'):
        k, n = p[0].rsplit('/', 1)[1].split('-', 1)
        if k == 'start': cur[l] = n
        else: cur[l] = None; last[l] = n
        continue
    if h[0] == 'P' and p and VITE.match(p[0]):
        sc, fl = h[5], int(h[7])
        mut = sc in ('mkdir', 'mkdirat', 'unlink', 'unlinkat', 'rename', 'renameat', 'renameat2') or (sc in ('open', 'openat', 'openat2', 'creat') and fl & WRFL)
        (p2w if mut else p2r)[l][who(pid)] += 1
    if h[0] == 'N':
        sc, fam = h[4], h[5]
        if fam == 'inet' and len(h) > 7 and h[7] == '53': dns['lane %d, %s, %s %s:%s, %s' % (l, window(l), sc, h[6], h[7], who(pid))] += 1
        if fam == 'fam16':
            d = len(h) > 8 and g['nl_dump'](pid, h[8], h[6], h[7])
            nl['lane %d, %s, %s netlink %s, %s' % (l, window(l), sc, 'GETLINK/GETADDR dump (M3b lookup)' if d or sc == 'bind' else 'type %s flags %s (door)' % (h[6], h[7]), who(pid))] += 1
print('== P2: /tmp/<nanoid>/<ssr|web>')
for l in sorted(set(p2w) | set(p2r)):
    for x, c in p2w[l].most_common(): print('lane %s WRITE x%d by %s' % (l, c, x))
    for x, c in p2r[l].most_common(): print('lane %s read  x%d by %s' % (l, c, x))
writers = {x for l in p2w for x in p2w[l]}
print('P2 outcome: %s' % ('every writer is the runner main: M3c applies' if writers and all('runner main' in x for x in writers) else
                         'no write recorded' if not writers else 'a writer is not the runner main: the module rule and FP-1 a stand (WJ)'))
print('== P3: DNS (port 53) connects by the job')
for x, c in dns.most_common(): print('x%d %s' % (c, x))
print('== P3: netlink calls by the job')
for x, c in nl.most_common(): print('x%d %s' % (c, x))
shutil.rmtree(D, ignore_errors=True)
