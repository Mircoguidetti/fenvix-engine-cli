# test_p123.py PROTO_DIR SENSOR : CR-M0-P1, P2, P3 at the analyzer level. The live fixture (fx35) cannot show them: its
# lane-persistent helpers hold /tmp/x, so the fd carry-over charges /tmp/x to every lane-2 window (MEASURED,
# scan/crm0/fx35-before). These synthetic runs (mklanes, as test_analyze.py) hold the records each sensor prints for
# the real programs (toy/fdtool: fdtool P1a, P1b, P2; rd32), MEASURED with both sensors on this container's mount
# namespace (REPORT-M0.md). SENSOR "old" (109d287-era sensor2.bt) or "new" (the fix) picks the records:
#   P1a  F record of the cold-page clone3 (CLONE_FILES): old 8000000000000000 (known, no CLONE_FILES), new 0 (unknown)
#   P1b  openat2 of /tmp/own9m with O_CLOEXEC, how on a cold page: old flags 0, new -1 (unknown)
#   P2   seccomp(NEW_LISTENER): old no record, new "D ... seccomp"
#   P3   exec of the i386 image rd32 (its open of /tmp/x is not recorded): old no record, new "D ... exec-elf32"
# In each, lane 1's F0 writes /tmp/x and lane 2's F1 gets /tmp/x without a recorded lookup (an fd received unseen, or
# an ia32 open): serially F1 reads F0's bytes, so F1 must be UNPROVEN (or the job WJ).
import os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from mklanes import Trace, build, NS
PROTO, SENSOR = os.path.abspath(sys.argv[1]), sys.argv[2]
OUT = os.path.join(HERE, 'runs-p123', SENSOR + '-' + os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(PROTO)))))
WR, CLOEXEC, EMPTY = 0o1 | 0o100 | 0o1000, 0o2000000, 0x1000
NEW = SENSOR == 'new'


def base(tr):
    tr.job_start(1); tr.hold(1); tr.start(1, 'F0'); tr.F(1, 100, 101)
    tr.P(1, 101, 'openat', '/tmp/x', flags=WR, ret=3); tr.O(1, 101, 'close', 3); tr.end(1, 'F0'); tr.hold(1)
    tr.job_start(2); tr.hold(2); tr.start(2, 'F1'); tr.F(2, 300, 301)


def D(tr, pid, name): tr.lines.append(b'D %d %s %d %d %s\n' % (tr.tick(), NS[2].encode(), pid, pid, name.encode()))


def p1a(tr):
    base(tr); tr.E(2, 301, '/home/runner/toy/v4.1.12/fx35/fdtool')
    tr.P(2, 301, 'openat', '/tmp/a8m', flags=0o100, ret=3)
    tr.F(2, 301, 302, flags=0 if NEW else 0x8000000000000000)        # clone3, cl_args on a cold page
    tr.O(2, 302, 'dup2', 4, 3, ret=3)                                  # the child puts the fd it received (4, unseen) on 3
    tr.P(2, 301, 'statx', '', dfd=3, flags=EMPTY, ret=0)               # the parent's fstat of 3: /tmp/x
    tr.end(2, 'F1'); tr.hold(2)


def p1b(tr):
    base(tr); tr.E(2, 301, '/home/runner/toy/v4.1.12/fx35/fdtool')
    tr.P(2, 301, 'openat2', '/tmp/own9m', flags=-1 if NEW else 0, ret=3)   # O_CREAT|O_CLOEXEC, how on a cold page
    tr.E(2, 301, '/proc/self/exe')                                         # exec: 3 closes; a received fd lands on 3
    tr.P(2, 301, 'statx', '', dfd=3, flags=EMPTY, ret=0)
    tr.end(2, 'F1'); tr.hold(2)


def p2(tr):
    base(tr); tr.E(2, 301, '/home/runner/toy/v4.1.12/fx35/fdtool')
    tr.P(2, 301, 'openat', '/tmp/a-p2', flags=0o100, ret=3)
    if NEW: D(tr, 301, 'seccomp')                                          # the supervisor's ADDFD puts /tmp/x on 3
    tr.P(2, 301, 'statx', '', dfd=3, flags=EMPTY, ret=0)
    tr.end(2, 'F1'); tr.hold(2)


def p3(tr):
    base(tr); tr.E(2, 301, '/home/runner/toy/v4.1.12/fx36/rd32')
    if NEW: D(tr, 301, 'exec-elf32')                                       # its int 0x80 open of /tmp/x is not recorded
    tr.end(2, 'F1'); tr.hold(2)


fails = 0
for n, f in (('P1a', p1a), ('P1b', p1b), ('P2', p2), ('P3', p3)):
    tr = Trace(); f(tr); D_ = os.path.join(OUT, n); shutil.rmtree(D_, ignore_errors=True); build(D_, tr, {}, {})
    r = subprocess.run([sys.executable, os.path.join(PROTO, 'analyze_m.py'), D_], capture_output=True, text=True)
    open(D_ + '/analyze_m.txt', 'w').write(r.stdout + r.stderr)
    line = next((x for x in r.stdout.splitlines() if x.startswith('F1 lane 2')), None)
    job = next((x for x in r.stdout.splitlines() if x.startswith('JOB ->')), None)
    got = 'CRASH' if line is None else ('PROVEN' if re.match(r'^F1 lane 2 lookups \d+ writes \d+ leftover \d+ -> PROVEN$', line) else 'UNPROVEN')
    wj = bool(job and job.startswith('JOB -> WJ'))
    ok = got == 'UNPROVEN' or wj; fails += not ok
    print('%-4s sensor %-3s F1 %-8s job %-3s %s' % (n, SENSOR, got, 'WJ' if wj else 'ok', 'pass' if ok else 'FAIL'))
    print('    ' + (line or (r.stderr.strip().splitlines() or ['?'])[-1])[:250]); print('    ' + (job or '')[:200])
sys.exit(1 if fails else 0)
