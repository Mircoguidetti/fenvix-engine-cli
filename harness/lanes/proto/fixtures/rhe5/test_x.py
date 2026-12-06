# test_x.py PROTO : RH-E5's analyzer test, on mklanes' synthetic 2-lane run (harness/lanes/corpus/m0-review).
#   x_window: lane 2's F1 window holds an X record (a stale entry: execve entered by pid 301's thread, its exit seen in
#             another task); F1 reads nothing of lane 1 otherwise. Must: F1 UNPROVEN (the entered call's lookup is unknown).
#   x_prelude: the X record in lane 2 before its pre hold (no file window). Must: JOB -> WJ.
#   control: no X record. Must: F1 PROVEN.
# protects=a lookup whose exit was lost is never dropped; fails_when=an X record is ignored or charged to the exit's task;
# no_claim=the sensor's side is live.sh's
import os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'corpus', 'm0-review'))
from mklanes import Trace, build, NS
PROTO = os.path.abspath(sys.argv[1]); OUT = os.path.join(sys.argv[2] if len(sys.argv) > 2 else __import__('tempfile').mkdtemp(), os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(PROTO)))))
WR = 0o1 | 0o100 | 0o1000


def X(tr, lane, pid, tid):
    tr.lines.append(b'X %d %s %d %d execve 4026531832 %d newfstatat\n' % (tr.tick(), NS[lane].encode(), pid, tid, tid))


def shape(where):
    tr = Trace()
    tr.job_start(1); tr.hold(1); tr.start(1, 'F0'); tr.F(1, 100, 101)
    tr.P(1, 101, 'openat', '/tmp/x', flags=WR, ret=3); tr.O(1, 101, 'close', 3); tr.end(1, 'F0'); tr.hold(1)
    tr.job_start(2)
    if where == 'prelude': X(tr, 2, 300, 302)
    tr.hold(2); tr.start(2, 'F1'); tr.F(2, 300, 301)
    if where == 'window': X(tr, 2, 301, 303)
    tr.P(2, 301, 'openat', '/usr/bin/env', ret=3); tr.O(2, 301, 'close', 3); tr.end(2, 'F1'); tr.hold(2)
    return tr


fails = 0
for n, where, want in (('x_window', 'window', 'UNPROVEN'), ('x_prelude', 'prelude', 'WJ'), ('control', None, 'PROVEN')):
    D = os.path.join(OUT, n); shutil.rmtree(D, ignore_errors=True); build(D, shape(where), {}, {})
    r = subprocess.run([sys.executable, os.path.join(PROTO, 'analyze_m.py'), D], capture_output=True, text=True)
    open(D + '/analyze_m.txt', 'w').write(r.stdout + r.stderr)
    line = next((x for x in r.stdout.splitlines() if x.startswith('F1 lane 2')), '')
    job = next((x for x in r.stdout.splitlines() if x.startswith('JOB ->')), '')
    got = 'WJ' if job.startswith('JOB -> WJ') else ('PROVEN' if re.match(r'^F1 lane 2 lookups \d+ writes \d+ leftover \d+ -> PROVEN$', line) else 'UNPROVEN' if line else 'CRASH')
    ok = got == want or (want == 'UNPROVEN' and got == 'WJ'); fails += not ok
    print('%-10s want %-8s got %-8s %s' % (n, want, got, 'pass' if ok else 'FAIL')); print('    ' + line[:250]); print('    ' + job[:250])
sys.exit(1 if fails else 0)
