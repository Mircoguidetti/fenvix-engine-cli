# test_variants.py PROTO : round-2 near variants of the CR-M0 fixes (code review round 2, new-brain 5e6efa1
# fixtures/m0-fixes-code-review-2/variants/test_variants.py), on this corpus's mklanes. Only the import path changed.
import os, re, subprocess, sys, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)   # CR-M0-13: this corpus's mklanes (the format line on by default; TRACE_NOFMT=1 for a tree before CR-M0-P4)
from mklanes import Trace, build, ent, MAIN, NS
PROTO = os.path.abspath(sys.argv[1]); OUT = os.path.join(HERE, 'runs-variants', os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(PROTO)))))
O_DIRECTORY = 0o200000; WR = 0o1 | 0o100 | 0o1000

def lane1_writes(tr, path, pid=101):
    tr.job_start(1); tr.hold(1); tr.start(1, 'F0'); tr.F(1, MAIN[1], pid)
    tr.P(1, pid, 'openat', path, flags=WR, ret=3); tr.O(1, pid, 'close', 3)
    tr.end(1, 'F0'); tr.hold(1)

def f1(tr, body):
    tr.job_start(2); tr.hold(2); tr.start(2, 'F1'); tr.F(2, 300, 301); body(tr); tr.end(2, 'F1'); tr.hold(2)

def sc_devfd_via_dev_dirfd():
    """D2 variant: openat(fd of /dev, "fd/7/out/a.json"): the kernel follows /dev/fd -> /proc/self/fd -> fd 7 (/work)."""
    tr = Trace(); lane1_writes(tr, '/work/out/a.json')
    def b(tr):
        tr.P(2, 301, 'openat', '/dev', flags=O_DIRECTORY, ret=6)
        tr.P(2, 301, 'openat', '/work', flags=O_DIRECTORY, ret=7)
        tr.P(2, 301, 'openat', 'fd/7/out/a.json', dfd=6, ret=8)
    f1(tr, b); return tr, 'UNPROVEN'

def sc_devfd_dslash():
    """D2 variant: "//dev/fd/7/out/a.json" (two leading slashes: Linux treats them as one; posixpath.normpath keeps them)."""
    tr = Trace(); lane1_writes(tr, '/work/out/a.json')
    def b(tr):
        tr.P(2, 301, 'openat', '/work', flags=O_DIRECTORY, ret=7)
        tr.P(2, 301, 'openat', '//dev/fd/7/out/a.json', ret=8)
    f1(tr, b); return tr, 'UNPROVEN'

def sc_devfd_cwd_dev():
    """control: chdir("/dev") then openat(AT_FDCWD, "fd/7/out/a.json")."""
    tr = Trace(); lane1_writes(tr, '/work/out/a.json')
    def b(tr):
        tr.P(2, 301, 'chdir', '/dev')
        tr.P(2, 301, 'openat', '/work', flags=O_DIRECTORY, ret=7)
        tr.P(2, 301, 'openat', 'fd/7/out/a.json', ret=8)
    f1(tr, b); return tr, 'UNPROVEN'

def _overlap(tr, second):
    tr.P(2, 301, 'openat', '/work/out', flags=O_DIRECTORY, ret=4)
    tr.P(2, 301, 'openat', '/tmp/p9', flags=O_DIRECTORY, ret=9)
    t = tr.tick(100000)
    tr.O(2, 301, 'dup2', 9, 4, 0, ret=4, tid=3012, t=t, te=t + 300)
    second(tr, t)
    tr.t = t + 1000

def sc_devfd_overlap():
    """D2 x D4 variant: thread 3012 dup2(9, 4) from t to t+300; thread 301 opens "/dev/fd/4/a.json" inside it. Which fd 4
    the open used is not known (I3): it may be /work/out, which lane 1's F0 wrote into."""
    tr = Trace(); lane1_writes(tr, '/work/out/sub/a.json')
    f1(tr, lambda tr: _overlap(tr, lambda tr, t: tr.P(2, 301, 'openat', '/dev/fd/4/sub/a.json', ret=8, tid=301, t=t + 50, te=t + 60)))
    return tr, 'UNPROVEN'

def sc_dirfd_overlap_read_control():
    """control (D4 fix): the same overlap with openat(4, "a.json")."""
    tr = Trace(); lane1_writes(tr, '/work/out/sub/a.json')
    f1(tr, lambda tr: _overlap(tr, lambda tr, t: tr.P(2, 301, 'openat', 'sub/a.json', dfd=4, ret=8, tid=301, t=t + 50, te=t + 60)))
    return tr, 'UNPROVEN'

def sc_devfd_nooverlap_control():
    """control: the same with no overlap (dup2 done before the open): fd 4 is /tmp/p9 -> PROVEN is right."""
    tr = Trace(); lane1_writes(tr, '/work/out/sub/a.json')
    def b(tr):
        tr.P(2, 301, 'openat', '/work/out', flags=O_DIRECTORY, ret=4)
        tr.P(2, 301, 'openat', '/tmp/p9', flags=O_DIRECTORY, ret=9)
        tr.O(2, 301, 'dup2', 9, 4, 0, ret=4)
        tr.P(2, 301, 'openat', '/dev/fd/4/sub/a.json', ret=8)
    f1(tr, b); return tr, 'PROVEN'

def sc_procself_dirfd():
    """control: openat(fd of /proc/self, "fd/7/out/a.json") (PROCMAGIC)."""
    tr = Trace(); lane1_writes(tr, '/work/out/a.json')
    def b(tr):
        tr.P(2, 301, 'openat', '/proc/self', flags=O_DIRECTORY, ret=6)
        tr.P(2, 301, 'openat', '/work', flags=O_DIRECTORY, ret=7)
        tr.P(2, 301, 'openat', 'fd/7/out/a.json', dfd=6, ret=8)
    f1(tr, b); return tr, 'UNPROVEN'

def sc_dslash_plain():
    """control: "//tmp/x" (walk() rebuilds /tmp/x)."""
    tr = Trace(); lane1_writes(tr, '/tmp/x')
    f1(tr, lambda tr: tr.P(2, 301, 'openat', '//tmp/x', ret=3)); return tr, 'UNPROVEN'

def sc_devfd_dotdot_symlink():
    """D2 x D7 variant: fd 7 = /work; /work/lnk is a job-start symlink to /else/x (sl.txt). "/dev/fd/7/lnk/../out/a.json"
    is, physically, /else/out/a.json (the kernel's '..' after the symlink), which lane 1's F0 wrote. The D2 fix joins
    lexically (/work/out/a.json) where D7's rule says a '..' after a dirfd is any."""
    tr = Trace(); lane1_writes(tr, '/else/out/a.json')
    def b(tr):
        tr.P(2, 301, 'openat', '/work', flags=O_DIRECTORY, ret=7)
        tr.P(2, 301, 'openat', '/dev/fd/7/lnk/../out/a.json', ret=8)
    f1(tr, b); return tr, 'UNPROVEN', {'/work/lnk': '/else/x'}

def sc_dirfd_dotdot_symlink_control():
    """control: the same through openat(7, "lnk/../out/a.json") (D7 fix: any)."""
    tr = Trace(); lane1_writes(tr, '/else/out/a.json')
    def b(tr):
        tr.P(2, 301, 'openat', '/work', flags=O_DIRECTORY, ret=7)
        tr.P(2, 301, 'openat', 'lnk/../out/a.json', dfd=7, ret=8)
    f1(tr, b); return tr, 'UNPROVEN', {'/work/lnk': '/else/x'}

SC = {k[3:]: v for k, v in globals().items() if k.startswith('sc_')}
fails = 0
for n in (sys.argv[2:] or list(SC)):
    r_ = SC[n](); tr, want = r_[:2]; sl = r_[2] if len(r_) > 2 else {}
    D = os.path.join(OUT, n); shutil.rmtree(D, ignore_errors=True); build(D, tr, {}, {})
    if sl: open(D + '/sl.txt', 'wb').write(b''.join(a.encode() + b'\0' + b_.encode() + b'\0' for a, b_ in sl.items()))
    r = subprocess.run([sys.executable, os.path.join(PROTO, 'analyze_m.py'), D], capture_output=True, text=True)
    open(D + '/analyze_m.txt', 'w').write(r.stdout + r.stderr)
    line = next((x for x in r.stdout.splitlines() if x.startswith('F1 lane 2')), None)
    job = next((x for x in r.stdout.splitlines() if x.startswith('JOB ->')), None)
    got = 'CRASH' if line is None else ('PROVEN' if re.match(r'^F1 lane 2 lookups \d+ writes \d+ leftover \d+ -> PROVEN$', line) else 'UNPROVEN')
    ok = got == want or (want == 'UNPROVEN' and job and job.startswith('JOB -> WJ'))
    fails += not ok
    print('%-28s want F1 %-8s got %-8s %s' % (n, want, got, 'pass' if ok else 'FAIL'))
    print('    ' + (line or (r.stderr.strip().splitlines() or ['?'])[-1])[:260]); print('    ' + (job or '')[:200])
sys.exit(1 if fails else 0)
