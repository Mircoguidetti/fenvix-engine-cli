# pgattr.py RUN_REC : the Postgres attribution probe (coordinator 2026-12-04, "Postgres attribution probe"). Read-only;
# no engine code uses it. Over RUN_REC/trace.out(.gz) it rebuilds analyze_m.py's job set (the exec after setpriv, then
# every fork from it, keyed by pid number, as analyze_m.py:234-245 does) and reports:
#   - every fork whose child pid number was already in the job set when the fork happened (pid reuse: the sensor
#     records no exit, so a reused number stays "the job"), with the parent's last exec name and, for a Postgres
#     parent, the ports it bound (15432: the lane's server; 15433: copyfp's copy server);
#   - every job-set pid that exec'd postgres, and the first exec name of each such pid before that;
#   - per lane: pid_max wraps (a fork child number lower than the one before by more than half of pid_max).
import gzip, os, sys, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import tracefile  # noqa: E402

rec = sys.argv[1]
src = rec + '/trace.out'
if not os.path.exists(src):
    import shutil, tempfile
    t = tempfile.mkdtemp(dir=os.environ.get('TRACE_SPILL', '/tmp'))
    with gzip.open(rec + '/trace.out.gz') as f, open(t + '/trace.out', 'wb') as o: shutil.copyfileobj(f, o)
    for x in ('pieces.txt',):
        if os.path.exists(rec + '/' + x): shutil.copy(rec + '/' + x, t)
    src = t + '/trace.out'
NS = {}
for d in os.listdir(rec):
    p = os.path.join(rec, d, 'ns')
    if d.isdigit() and os.path.exists(p): NS[open(p).read().split()[0]] = int(d)
recs, bad, cut = tracefile.read(src, set(NS), compact=True)
PIDMAX = int(open('/proc/sys/kernel/pid_max').read())
job, after_setpriv = set(), set()
lastexec = {}                 # pid -> last exec name
binds = collections.defaultdict(set)   # pid -> ports bound (N bind records)
reuse = []                    # (t, lane, parent, child, parent exec, child's first exec after)
pg_in_job = collections.Counter()
pending = {}                  # child pid reused -> index in reuse, to fill its exec
prevchild = {}
wraps = collections.Counter()
for t, h, p in recs.sort_t():
    if h[0] == 'Q' or len(h) < 4 or h[2] not in NS: continue
    lane = NS[h[2]]; pid = int(h[3])
    if h[0] == 'E':
        name = ' '.join(h[4:])
        if pid in after_setpriv: job.add(pid); after_setpriv.discard(pid)
        elif name.endswith('/setpriv'): after_setpriv.add(pid)
        if pid in pending: reuse[pending.pop(pid)][5] = name
        if pid in job and name.endswith('/postgres'): pg_in_job[(lane, lastexec.get(pid, '?'))] += 1
        lastexec[pid] = name
    elif h[0] == 'F':
        child = int(h[4])
        if child in job and pid not in job:
            pending[child] = len(reuse)
            reuse.append([t, lane, pid, child, lastexec.get(pid, '?'), None])
        if child < prevchild.get(lane, 0) - PIDMAX // 2: wraps[lane] += 1
        prevchild[lane] = child
        if pid in job: job.add(child)
        lastexec[child] = lastexec.get(pid, '?')
    elif h[0] == 'N' and len(h) > 4 and h[4] == 'bind':
        try: binds[pid].add(int(h[-1]))
        except ValueError: pass
print('pid_max %d; job-set pids %d; trace not whole: %s' % (PIDMAX, len(job), bad[:1]))
print('pid number wraps per lane (a fork child number far below the one before): %s' % dict(wraps))
print('forks by a process outside the job set whose child number was already in the job set (pid reuse): %d' % len(reuse))
by = collections.Counter((r[1], r[4], r[5]) for r in reuse)
for (lane, pe, ce), n in by.most_common(12):
    print('  lane %s: parent exec %s -> child exec %s: %d' % (lane, pe, ce, n))
for r in reuse[:8]:
    print('  e.g. t=%d lane %d parent %d (%s, bound %s) forked %d (already in the job set), which exec\'d %s' %
          (r[0], r[1], r[2], r[4], sorted(binds.get(r[2], ())) or '-', r[3], r[5]))
print('job-set pids that exec postgres: %s' % dict(pg_in_job))
