# test_p5.py PROTO_DIR : CR-M0-P5 (the M3c snapshot skip), on mklanes' synthetic 2-lane run (as test_analyze.py).
# Lane 1: in the prelude the lane main (lane-persistent) makes and removes /tmp/p5/sub2, /tmp/p5/sub2/d and
# /tmp/p5/sub2/d/a.json (so all three are in lp_written). F0's per-file process, whose cwd is not known, renames "sub" to
# "sub2" (both relative: the trace charges the suffixes sub and sub2). The store snapshots: pre holds /tmp/p5/sub,
# sub/d, sub/d/a.json; F0's end holds them under sub2. Lane 2's F1 reads /tmp/p5/sub2/d/a.json: serially it reads the
# file F0 moved there, so F1 must be UNPROVEN. The suffix sub2 does not match that lookup two levels down, and M3c drops
# the snapshot's new entries (lane-written, no per-file write names them by path): the only evidence is dropped.
# Control (p5_control): the same with F0's rename by absolute paths (charged by path): UNPROVEN at every commit.
import os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from mklanes import Trace, build, ent, MAIN
PROTO = os.path.abspath(sys.argv[1]); OUT = os.path.join(HERE, 'runs-p5', sys.argv[2] if len(sys.argv) > 2 else 'x')
WR = 0o1 | 0o100 | 0o1000


def shape(rel):
    tr = Trace()
    tr.job_start(1)
    for d in ('/tmp/p5/sub2', '/tmp/p5/sub2/d'): tr.P(1, 100, 'mkdir', d, flags=0o755)
    tr.P(1, 100, 'openat', '/tmp/p5/sub2/d/a.json', flags=WR, ret=3); tr.O(1, 100, 'close', 3)
    tr.P(1, 100, 'unlink', '/tmp/p5/sub2/d/a.json')
    for d in ('/tmp/p5/sub2/d', '/tmp/p5/sub2'): tr.P(1, 100, 'rmdir', d)
    tr.hold(1); tr.start(1, 'F0'); tr.F(1, 100, 101)
    a, b = ('sub', 'sub2') if rel else ('/tmp/p5/sub', '/tmp/p5/sub2')
    t = tr.P(1, 101, 'rename', a, ret=0); tr.Q(t, 101, b)
    tr.end(1, 'F0'); tr.hold(1)
    tr.job_start(2); tr.hold(2); tr.start(2, 'F1'); tr.F(2, 300, 301)
    tr.P(2, 301, 'openat', '/tmp/p5/sub2/d/a.json', ret=3); tr.O(2, 301, 'close', 3); tr.end(2, 'F1'); tr.hold(2)
    pre = [ent('/tmp/p5', 'd', ino=5, mode=0o40755), ent('/tmp/p5/sub', 'd', ino=6, mode=0o40755), ent('/tmp/p5/sub/d', 'd', ino=7, mode=0o40755), ent('/tmp/p5/sub/d/a.json', ino=8, size=2)]
    f0 = [ent('/tmp/p5', 'd', ino=5, ctime=2, mode=0o40755), ent('/tmp/p5/sub2', 'd', ino=6, ctime=2, mode=0o40755), ent('/tmp/p5/sub2/d', 'd', ino=7, mode=0o40755), ent('/tmp/p5/sub2/d/a.json', ino=8, size=2)]
    return tr, {(1, 'pre'): pre, (1, 'F0'): f0}


fails = 0
for n, rel in (('p5', True), ('p5_control', False)):
    tr, snaps = shape(rel); D = os.path.join(OUT, n); shutil.rmtree(D, ignore_errors=True); build(D, tr, snaps, {})
    r = subprocess.run([sys.executable, os.path.join(PROTO, 'analyze_m.py'), D], capture_output=True, text=True)
    open(D + '/analyze_m.txt', 'w').write(r.stdout + r.stderr)
    line = next((x for x in r.stdout.splitlines() if x.startswith('F1 lane 2')), None)
    job = next((x for x in r.stdout.splitlines() if x.startswith('JOB ->')), None)
    w0 = next((x for x in r.stdout.splitlines() if x.startswith('F0 lane 1')), '')
    got = 'CRASH' if line is None else ('PROVEN' if re.match(r'^F1 lane 2 lookups \d+ writes \d+ leftover \d+ -> PROVEN$', line) else 'UNPROVEN')
    ok = got == 'UNPROVEN' or bool(job and job.startswith('JOB -> WJ'))
    fails += not ok
    print('%-12s want F1 UNPROVEN got %-8s %s' % (n, got, 'pass' if ok else 'FAIL'))
    print('    ' + (line or (r.stderr.strip().splitlines() or ['?'])[-1])[:300]); print('    ' + w0[:200]); print('    ' + (job or '')[:200])
sys.exit(1 if fails else 0)
