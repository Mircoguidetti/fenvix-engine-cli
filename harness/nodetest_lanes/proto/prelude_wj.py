# prelude_wj.py LANES : A1a (cap work list, Amendment A1; order specs/20261204-cap-probe-harness.md work item 4). After
# C1's prelude lane (run_m.sh, lane p), before the lanes start: a job-level WJ cause already known from the prelude's
# record sends the job to the WJ lane at once. WJ is the safe path, so deciding it earlier cannot make a false green.
# The causes, each one that analyze_m.py would turn into a job WJ for the prelude window:
#   - the prelude's record is not whole (tracefile.read: Lost, a line of no record, a record of no known namespace,
#     pieces not 2..k, no "Z end"), or its sensor was killed (sensor-killed names trace-p.out);
#   - a string field of the prelude job's tree is not whole (tracefile's cut set: a truncated path or exec name):
#     analyze_m.py's "prelude fail-closed: <syscall> truncated path".
# The job's tree is found as analyze_m.py finds it: the exec after setpriv, then every fork from it, with each record
# judged by its pid's membership at its time (cross-lane fix, finding 1).
# Prints one line per cause and exits 1 when there is one; exits 0 (no line) otherwise.
import os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import tracefile  # noqa: E402

D = sys.argv[1]
ns = open(D + '/p/ns').read().split()[0]
recs, bad, cut = tracefile.read(D + '/trace-p.out', {ns})
why = ['the prelude record is not whole: ' + b for b in bad]
try:
    if 'trace-p.out' in open(D + '/sensor-killed').read(): why.append('the prelude sensor was killed with kill -9')
except OSError: pass
recs.sort(key=lambda e: e[0])
job, after_setpriv, injob = set(), set(), {}
for t, h, p in recs:
    if h[0] == 'Q' or len(h) < 4 or h[2] != ns: continue
    pid = int(h[3])
    if h[0] == 'E':
        if pid in after_setpriv: job.add(pid); after_setpriv.discard(pid)
        elif ' '.join(h[4:]).endswith('/setpriv'): after_setpriv.add(pid)
    if h[0] == 'F':   # cross-lane fix, finding 1: a child takes its parent's membership at its fork
        c = int(h[4])
        if pid in job: job.add(c)
        else: job.discard(c); after_setpriv.discard(c)
    if h[0] == 'P': injob[(t, h[4])] = (pid, h[5], pid in job)   # the membership at the record's time
    if h[0] == 'E': injob[(t, str(pid), 'E')] = pid in job or pid in after_setpriv
for t, tid, field in sorted(cut):
    if field == 'E':
        if injob.get((t, tid, 'E')): why.append('prelude fail-closed: exec truncated name (pid %s)' % tid)
    else:
        pid, sc, j = injob.get((t, tid), (None, '?', False))
        if j: why.append('prelude fail-closed: %s truncated path (pid %d)' % (sc, pid))
seen = {}
for w in why: seen[w] = seen.get(w, 0) + 1   # each cause once, in first-seen order, with its count
for w, n in seen.items(): print('A1a, at the prelude: ' + w + (' (x%d)' % n if n > 1 else ''))
sys.exit(1 if why else 0)
