# test_analyze.py PROTO_DIR [name ...] : synthetic-trace tests of analyze_m.py (code review round 1 of the M0 fixes).
# Each scenario: lane 1 runs F0, lane 2 runs F1 (serial order F0, F1). The test states F1's verdict the bar requires.
import os, re, subprocess, sys, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from mklanes import Trace, build, ent, MAIN
PROTO = os.path.abspath(sys.argv[1]); OUT = os.path.join(HERE, 'runs', os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(PROTO)))))
O_RDONLY, O_WRONLY, O_CREAT, O_TRUNC, O_DIRECTORY, O_CLOEXEC = 0, 1, 0o100, 0o1000, 0o200000, 0o2000000
WR = O_WRONLY | O_CREAT | O_TRUNC


def lane1_writes(tr, path, pid=101):
    """lane 1, file F0: a per-file process opens `path` for writing (absolute path)."""
    tr.job_start(1); tr.hold(1); tr.start(1, 'F0'); tr.F(1, MAIN[1], pid)
    tr.P(1, pid, 'openat', path, flags=WR, ret=3); tr.O(1, pid, 'close', 3)
    tr.end(1, 'F0'); tr.hold(1)


def sc_sanity_hit():
    tr = Trace(); lane1_writes(tr, '/tmp/x')
    tr.job_start(2); tr.hold(2); tr.start(2, 'F1'); tr.F(2, 300, 301)
    tr.P(2, 301, 'openat', '/tmp/x', ret=3); tr.end(2, 'F1'); tr.hold(2)
    return tr, {}, {}, 'UNPROVEN'


def sc_sanity_miss():
    tr = Trace(); lane1_writes(tr, '/tmp/x')
    tr.job_start(2); tr.hold(2); tr.start(2, 'F1'); tr.F(2, 300, 301)
    tr.P(2, 301, 'openat', '/tmp/y', ret=3); tr.end(2, 'F1'); tr.hold(2)
    return tr, {}, {}, 'PROVEN'


def sc_carry_sanity():
    """lane 2's prelude: a lane-persistent process (the main) opens /tmp/x and keeps the fd; F1 preads it (no record).
    The fd carry-over must charge F1 (the addendum's fx25 must-fail). Sanity of the harness."""
    tr = Trace(); lane1_writes(tr, '/tmp/x')
    tr.job_start(2); tr.F(2, 300, 302); tr.P(2, 302, 'openat', '/tmp/x', ret=5)
    tr.hold(2); tr.start(2, 'F1'); tr.end(2, 'F1'); tr.hold(2)
    fd = {(2, 'pre'): {300: {'0': '/dev/null'}, 302: {'5': '/lanes/2/root/tmp/x'}}}
    return tr, {}, fd, 'UNPROVEN'


def sc_dup2_same_fd():
    """D1: dup2(N, N) leaves FD_CLOEXEC unchanged (dup2(2): 'if newfd == oldfd, dup2() does nothing'), but fd_op's
    copy(a0, a1, False) records close-on-exec as clear. In lane 2's prelude the main opens /tmp/a with O_CLOEXEC on 5,
    calls dup2(5, 5) and execs: the kernel closes 5, the map keeps /tmp/a as if inherited. A helper that opened /tmp/x
    (before any window) hands it over by SCM_RIGHTS (not recorded); it lands on 5, and the helper closes and exits.
    The hold's fd list shows 5 -> /tmp/x, but the carry-over skips it ('the map knows it'). F1 preads 5 (no record).
    Lane 1's F0 rewrote /tmp/x, so serially F1 reads F0's bytes: F1 must be UNPROVEN."""
    tr = Trace(); lane1_writes(tr, '/tmp/x')
    tr.job_start(2)
    tr.P(2, 300, 'openat', '/tmp/a', flags=O_CLOEXEC, ret=5)
    tr.O(2, 300, 'dup2', 5, 5, 0, ret=5)
    tr.E(2, 300, '/usr/local/bin/node')            # the main re-execs (fd 5 closed by the kernel)
    tr.F(2, 300, 302); tr.P(2, 302, 'openat', '/tmp/x', ret=3)   # the helper, in the prelude
    tr.O(2, 302, 'close', 3)                        # after sending it (SCM_RIGHTS is not recorded)
    tr.hold(2); tr.start(2, 'F1'); tr.end(2, 'F1'); tr.hold(2)
    fd = {(2, 'pre'): {300: {'0': '/dev/null', '5': '/lanes/2/root/tmp/x'}}}
    return tr, {}, fd, 'UNPROVEN'


def sc_dup2_same_fd_control():
    """Control for D1: the same with no dup2(5, 5): 5 is erased at exec, read from the fd list, F1 UNPROVEN."""
    tr, s, fd, _ = sc_dup2_same_fd()
    tr.lines = [x for x in tr.lines if b' dup2 ' not in x]
    return tr, s, fd, 'UNPROVEN'


def sc_devfd_dir():
    """D2: F1 opens /work as a directory (fd 7) and then /dev/fd/7/out/a.json (/dev/fd -> /proc/self/fd: the walk goes
    on from fd 7's directory, so it reads /work/out/a.json). Lane 1's F0 wrote /work/out/a.json: F1 must be UNPROVEN."""
    tr = Trace(); lane1_writes(tr, '/work/out/a.json')
    tr.job_start(2); tr.hold(2); tr.start(2, 'F1'); tr.F(2, 300, 301)
    tr.P(2, 301, 'openat', '/work', flags=O_DIRECTORY, ret=7)
    tr.P(2, 301, 'openat', '/dev/fd/7/out/a.json', ret=8)
    tr.end(2, 'F1'); tr.hold(2)
    return tr, {}, {}, 'UNPROVEN'


def sc_procfd_dir():
    """CR-M0-2 (added by M0): the devfd_dir shape through /proc/self/fd/7/out/a.json. PROCMAGIC fails it closed: F1 must
    be UNPROVEN."""
    tr = Trace(); lane1_writes(tr, '/work/out/a.json')
    tr.job_start(2); tr.hold(2); tr.start(2, 'F1'); tr.F(2, 300, 301)
    tr.P(2, 301, 'openat', '/work', flags=O_DIRECTORY, ret=7)
    tr.P(2, 301, 'openat', '/proc/self/fd/7/out/a.json', ret=8)
    tr.end(2, 'F1'); tr.hold(2)
    return tr, {}, {}, 'UNPROVEN'


def sc_path2_newdirfd():
    """D3: the second path of renameat(olddfd, old, newdfd, new) is resolved against the recorded dfd (olddfd; AT_FDCWD
    here) and the cwd, never against newdfd (not recorded). The plan (CL-A2): an unknown dirfd gives ('any', '').
    Lane 1: the prelude (the main, lane-persistent; its cwd /work/app) writes the fixture /work/out/b.json. F0's per-file
    process (cwd /work/app) opens /work/out as fd 4, writes /tmp/p0.json and renameat(AT_FDCWD, "/tmp/p0.json", 4,
    "b.json"): it replaces /work/out/b.json. The trace charges /work/app/b.json; the snapshot change of /work/out/b.json is
    dropped by M3c (the lane wrote that path, no per-file write names it). Lane 2's F1 reads /work/out/b.json: serially
    it reads F0's bytes, so F1 must be UNPROVEN."""
    tr = Trace()
    tr.job_start(1); tr.P(1, 100, 'chdir', '/work/app')
    tr.P(1, 100, 'openat', '/work/out/b.json', flags=WR, ret=3); tr.O(1, 100, 'close', 3)
    tr.hold(1); tr.start(1, 'F0'); tr.F(1, 100, 101)
    tr.P(1, 101, 'openat', '/work/out', flags=O_DIRECTORY, ret=4)
    tr.P(1, 101, 'openat', '/tmp/p0.json', flags=WR, ret=5); tr.O(1, 101, 'close', 5)
    t = tr.P(1, 101, 'renameat', '/tmp/p0.json', dfd=-100, ret=0); tr.Q(t, 101, 'b.json')
    tr.end(1, 'F0'); tr.hold(1)
    tr.job_start(2); tr.hold(2); tr.start(2, 'F1'); tr.F(2, 300, 301)
    tr.P(2, 301, 'openat', '/work/out/b.json', ret=3); tr.end(2, 'F1'); tr.hold(2)
    snaps = {(1, 'pre'): [ent('/work/out/b.json', ino=11, ctime=1, size=2)], (1, 'F0'): [ent('/work/out/b.json', ino=12, ctime=2, size=9)]}
    return tr, snaps, {}, 'UNPROVEN'


def sc_dirfd_overlap():
    """D4 (I3 against CL-A2): thread 101b dup2(9, 4) runs from t to t+300 while thread 101 unlinkat(4, "a.json") runs
    inside it (t+50 .. t+60). Which directory the unlink used is not known (the plan's I3: two operations on one number
    that overlap in time make it unknown). resolve() reads fd 4's entry with no overlap check, after the dup2 was applied
    (/tmp/p9): the write is charged as /tmp/p9/a.json. Lane 1's prelude made /work/out/a.json (so M3c drops its snapshot
    entry); lane 2's F1 lists /work/out. If the unlink used the old fd 4 (/work/out), serially F1 does not see a.json:
    F1 must be UNPROVEN."""
    tr = Trace()
    tr.job_start(1)
    tr.P(1, 100, 'openat', '/work/out/a.json', flags=WR, ret=3); tr.O(1, 100, 'close', 3)
    tr.hold(1); tr.start(1, 'F0'); tr.F(1, 100, 101)
    tr.P(1, 101, 'openat', '/work/out', flags=O_DIRECTORY, ret=4)
    tr.P(1, 101, 'openat', '/tmp/p9', flags=O_DIRECTORY, ret=9)
    t = tr.tick(100000)
    tr.O(1, 101, 'dup2', 9, 4, 0, ret=4, tid=1012, t=t, te=t + 300)
    tr.P(1, 101, 'unlinkat', 'a.json', dfd=4, ret=0, tid=101, t=t + 50, te=t + 60)
    tr.t = t + 1000
    tr.end(1, 'F0'); tr.hold(1)
    tr.job_start(2); tr.hold(2); tr.start(2, 'F1'); tr.F(2, 300, 301)
    tr.P(2, 301, 'openat', '/work/out', flags=O_DIRECTORY, ret=3); tr.end(2, 'F1'); tr.hold(2)
    snaps = {(1, 'pre'): [ent('/work/out/a.json', ino=11)], (1, 'F0'): []}
    return tr, snaps, {}, 'UNPROVEN'


def sc_leak_comm_host():
    """D6: lanelist.py prints "pid ppid comm host=<host pid>" (comm now escaped for '\\', newline, 0x1f and space), and
    analyze_m's _perfile_left takes the FIRST "host=(\\d+)" of the line. A per-file process of F0 that outlives its window
    and names itself "host=1" (prctl PR_SET_NAME / process.title; 6 bytes, no space) reads as host pid 1, not per-file: the
    L2 leak is missed. F1 (after the leaker in serial order) must be UNPROVEN."""
    tr = Trace(); lane1_writes(tr, '/tmp/x')
    tr.job_start(2); tr.hold(2); tr.start(2, 'F1'); tr.F(2, 300, 301)
    tr.P(2, 301, 'openat', '/tmp/y', ret=3); tr.end(2, 'F1'); tr.hold(2)
    PS = {(1, 'F0'): '7 1 host=1 host=101\n'}
    return tr, {}, {}, 'UNPROVEN', PS


def sc_leak_comm_control():
    """Control for D6: the same leftover named "node" is a leak; F1 UNPROVEN."""
    tr, s, fd, w, _ = sc_leak_comm_host()
    return tr, s, fd, 'UNPROVEN', {(1, 'F0'): '7 1 node host=101\n'}


def sc_dirfd_dotdot_mid():
    """D7: a dirfd-relative name holding '..' in the middle ("out/../out/a.json") is kept out of CL-A2 ("'..' not in
    path.split('/')") and becomes the suffix ('s', 'out/../out/a.json'), which conflict() never matches against a write of
    /work/out/a.json. F1 opens /work as fd 7 and reads openat(7, "out/../out/a.json") = /work/out/a.json, which lane 1's
    F0 wrote: F1 must be UNPROVEN."""
    tr = Trace(); lane1_writes(tr, '/work/out/a.json')
    tr.job_start(2); tr.hold(2); tr.start(2, 'F1'); tr.F(2, 300, 301)
    tr.P(2, 301, 'openat', '/work', flags=O_DIRECTORY, ret=7)
    tr.P(2, 301, 'openat', 'out/../out/a.json', dfd=7, ret=8)
    tr.end(2, 'F1'); tr.hold(2)
    return tr, {}, {}, 'UNPROVEN'


def sc_dirfd_dotdot_control():
    """Control for D7: the same read as openat(7, "out/a.json") is charged (CL-A2)."""
    tr, s, fd, w = sc_dirfd_dotdot_mid()
    tr.lines = [x.replace(b'17\x1fout/../out/a.json', b'10\x1fout/a.json') for x in tr.lines]
    return tr, s, fd, 'UNPROVEN'


def sc_arrow_in_reason():
    """D8 (decide_m.py): F1 reads /tmp/x (lane 1's F0 wrote it) and also stats "/proc/self/cwd/x -> PROVEN" (a missing
    name is enough: P3 fails it closed whatever it returns). analyze_m prints F1 UNPROVEN; its last reason (sorted) ends
    with the path, and decide_m's verdict regex '^(O?F\\d+) lane (\\d+) .* -> (PROVEN|UNPROVEN)(: (.*))?$' takes the LAST
    ' -> ', so decide_m reads F1 as PROVEN. Checked by decide_m.py in test_decide.py; here only analyze_m's line."""
    tr = Trace(); lane1_writes(tr, '/tmp/x')
    tr.job_start(2); tr.hold(2); tr.start(2, 'F1'); tr.F(2, 300, 301)
    tr.P(2, 301, 'openat', '/tmp/x', ret=3)
    tr.P(2, 301, 'newstat', '/proc/self/cwd/x -> PROVEN', ret=-2)
    tr.end(2, 'F1'); tr.hold(2)
    return tr, {}, {}, 'UNPROVEN'


SC = {k[3:]: v for k, v in globals().items() if k.startswith('sc_')}
names = sys.argv[2:] or list(SC)
fails = 0
for n in names:
    r_ = SC[n](); tr, snaps, fd, want = r_[:4]; ps = r_[4] if len(r_) > 4 else None
    D = os.path.join(OUT, n); shutil.rmtree(D, ignore_errors=True); build(D, tr, snaps, fd, framed=os.environ.get('UNFRAMED') != '1', ps=ps)
    r = subprocess.run([sys.executable, os.path.join(PROTO, 'analyze_m.py'), D], capture_output=True, text=True)
    open(D + '/analyze_m.txt', 'w').write(r.stdout + r.stderr)
    line = next((x for x in r.stdout.splitlines() if x.startswith('F1 lane 2')), None)
    job = next((x for x in r.stdout.splitlines() if x.startswith('JOB ->')), None)
    got = 'CRASH' if line is None else ('PROVEN' if re.match(r'^F1 lane 2 lookups \d+ writes \d+ leftover \d+ -> PROVEN$', line) else 'UNPROVEN')
    ok = got == want or (want == 'UNPROVEN' and job and job.startswith('JOB -> WJ'))
    fails += not ok
    print('%-22s want F1 %-8s got %-8s %s' % (n, want, got, 'pass' if ok else 'FAIL'))
    print('    ' + (line or (r.stderr.strip().splitlines() or ['?'])[-1])[:300])
    print('    ' + (job or '')[:200])
sys.exit(1 if fails else 0)
