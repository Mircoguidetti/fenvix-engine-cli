# pgwhy.py RUN_REC PID... : the Postgres attribution probe, read-only. For each PID, from RUN_REC/trace.out(.gz), with
# analyze_m.py's own job rule (analyze_m.py:234-245: the exec after setpriv, then every fork from a job pid; pid numbers):
#   - how the pid entered the job set: the setpriv exec, or the fork by a job parent (followed up the chain to the root);
#   - every exec name of the pid, every chdir/chroot/fchdir record of it, the fork that made it (parent, time);
#   - whether another process forked the same pid number earlier (a reuse);
#   - the file window of its lane at each of those times (the main holds start-<key> / end-<key>).
import gzip, os, shutil, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import tracefile  # noqa: E402

rec, want = sys.argv[1], [int(x) for x in sys.argv[2:]]
src = rec + '/trace.out'
if not os.path.exists(src):
    t = tempfile.mkdtemp(dir=os.environ.get('TRACE_SPILL', '/tmp'))
    with gzip.open(rec + '/trace.out.gz') as f, open(t + '/trace.out', 'wb') as o: shutil.copyfileobj(f, o)
    if os.path.exists(rec + '/pieces.txt'): shutil.copy(rec + '/pieces.txt', t)
    src = t + '/trace.out'
NS = {}
for d in os.listdir(rec):
    p = os.path.join(rec, d, 'ns')
    if d.isdigit() and os.path.exists(p): NS[open(p).read().split()[0]] = int(d)
recs, bad, cut = tracefile.read(src, set(NS), compact=True)
job, after_setpriv, why = set(), set(), {}
forks = {}            # child -> [(t, parent)]
events = {p: [] for p in want}
cur = {}
for t, h, p in recs.sort_t():
    if h[0] == 'Q' or len(h) < 4 or h[2] not in NS: continue
    lane = NS[h[2]]; pid = int(h[3])
    if h[0] == 'P' and p and p[0].startswith('/run/fenvix/m/'):
        k, nm = p[0].rsplit('/', 1)[1].split('-', 1); cur[lane] = nm if k == 'start' else None
    w = cur.get(lane) or 'between files'
    if h[0] == 'E':
        name = ' '.join(h[4:])
        if pid in after_setpriv: job.add(pid); after_setpriv.discard(pid); why.setdefault(pid, 'the exec after setpriv (t=%d)' % t)
        elif name.endswith('/setpriv'): after_setpriv.add(pid)
        if pid in events: events[pid].append((t, lane, w, 'exec ' + name + (' [in job set]' if pid in job else '')))
    elif h[0] == 'F':
        c = int(h[4]); forks.setdefault(c, []).append((t, pid))
        if pid in job and c not in job: job.add(c); why.setdefault(c, 'forked by job pid %d (t=%d)' % (pid, t))
        if c in events: events[c].append((t, lane, w, 'forked by %d%s' % (pid, ' (job)' if pid in job else ' (not job)')))
    elif h[0] == 'C' and pid in events: events[pid].append((t, lane, w, 'fchdir'))
    elif h[0] == 'P' and pid in events and len(h) > 5 and h[5] in ('chdir', 'chroot'):
        events[pid].append((t, lane, w, '%s %s ret %s' % (h[5], p[0] if p else '', h[8])))
for pid in want:
    print('== pid %d: in the job set: %s' % (pid, pid in job))
    x, chain = pid, []
    while x in why and len(chain) < 40:
        chain.append('%d: %s' % (x, why[x]))
        if why[x].startswith('forked by job pid '): x = int(why[x].split()[4])
        else: break
    for c in chain: print('   ' + c)
    fs = forks.get(pid, [])
    if len(fs) > 1: print('   the number %d was forked %d times: %s' % (pid, len(fs), fs[:6]))
    for e in events[pid][:40]: print('   t=%d lane %d window %s: %s' % e)
