# test_rhe2.py PROTO_DIR : RH-E2 (capir's re-probe on e261299: every file UNPROVEN "after a leaker (F1 left 1995 1705
# pg_isready host=?)"). The engine's background reset-hold after-part (a subshell of the lane init, bash 1705 in capir's
# ps-F1-lane1.txt) and its pg_isready were listed as leftovers. The fix: each after-part writes its own $BASHPID into
# $S/hookpids as its first action, so lanelist.py leaves it and its descendants out.
# Each case builds a synthetic /proc (pid, ppid, comm) and runs PROTO's lanelist.py on it in a fresh pid namespace
# (unshare -pf --mount-proc: no host pid matches, so every host= is "?"), with the hookpids file the engine would write.
# A listed line is a leak by CR-M0-6's rule (host=? or no host= field: a leak).
#   RH-E2a: capir's shape, hookpids "PG PROXY\n1705" (the fix): no leak.
#   RH-E2a-old: the same shape, hookpids without 1705 (e261299): a leak (the false red, MEASURED on capir).
#   RH-E2b: capir's shape plus a per-file node left behind (reparented to the lane init): a leak.
#   RH-E2c: a per-file child of the lane init with host=?, beside the after-part: a leak.
import os, re, shutil, subprocess, sys, tempfile
P = os.path.abspath(sys.argv[1])
CAPIR = [(1705, 1, 'bash'), (1724, 1705, 'postgres'), (1734, 1724, 'postgres'), (1735, 1724, 'postgres'),
         (1736, 1724, 'postgres'), (1737, 1724, 'postgres'), (1738, 1724, 'postgres'), (1739, 1724, 'postgres'),
         (1995, 1705, 'pg_isready'), (1999, 1724, 'postgres')]
BASE = [(1, 0, 'bash'), (40, 1, 'postgres'), (41, 1, 'python3'), (50, 1, 'node')]   # lane init, lane db, proxy, runner main


def run(procs, hooks):
    R = tempfile.mkdtemp(prefix='rhe2-')
    for pid, ppid, comm in procs:
        os.makedirs('%s/proc/%d' % (R, pid)); open('%s/proc/%d/stat' % (R, pid), 'w').write('%d (%s) S %d 0 0 0\n' % (pid, comm, ppid))
    open(R + '/workers', 'w').write(''); open(R + '/hookpids', 'w').write(hooks)
    r = subprocess.run(['unshare', '-pf', '--mount-proc', sys.executable, P + '/lanelist.py', R, '50', R + '/workers', R + '/hookpids'], capture_output=True, text=True)
    shutil.rmtree(R)
    if r.returncode: return None, r.stderr.strip()
    return [x for x in r.stdout.split('\n') if x], ''


def leak(line):   # CR-M0-6: analyze_m._perfile_left with no per-file host pid known
    m = re.search(r' host=(\d+|\?)$', line); return not m or m.group(1) == '?'


CASES = [('RH-E2a', BASE + CAPIR, '40 41\n1705\n', False),
         ('RH-E2a-old', BASE + CAPIR, '40 41\n', True),
         ('RH-E2b', BASE + CAPIR + [(2100, 1, 'node')], '40 41\n1705\n', True),
         ('RH-E2c', BASE + CAPIR + [(2200, 1, 'sh')], '40 41\n1705\n', True)]
fails = 0
for name, procs, hooks, want in CASES:
    lines, err = run(procs, hooks)
    got = None if lines is None else any(leak(x) for x in lines)
    ok = got == want; fails += not ok
    print('%-11s want leak %-5s got %-5s %s' % (name, want, got, 'pass' if ok else 'FAIL'))
    print('    listed: %s' % ('; '.join(lines) if lines else (err or 'nothing')))
sys.exit(1 if fails else 0)
