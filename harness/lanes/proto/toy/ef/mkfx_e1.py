# mkfx_e1.py DIR CASE : E1 trace fixtures beside the reviewer's (same layout as mkef.py: lane 1 runs a, lane 2 runs b,
# serial order a then b; serial lane 9 gives b a different output, so a PROVEN b prints FALSE GREEN).
#   whole300a / whole1000a / whole1000u : a writes a 300- or 1000-byte path (ASCII or 2-byte UTF-8), b reads it: both read
#       whole, so b is UNPROVEN on the read of a's write (a path read whole is a path compared);
#   long1200 : a 1200-byte path (5 full pieces): fails closed, a "truncated path";
#   split199 : the toy mk.py:55 path, '/tmp/x' + 147 x 'é' (300 bytes); a writes it relative from /tmp (its piece 1 cut
#       on a byte boundary), b reads it absolute (the cut at 199 falls inside 'é'): b UNPROVEN;
#   miss : b's path with piece 3 missing (pieces 2 and 4): the record is not whole, WJ.
import os, subprocess, sys
D, case = sys.argv[1], sys.argv[2]
NP = int(sys.argv[3]) if len(sys.argv) > 3 else 6   # SENSOR_PIECES of the run (pieces.txt)
H = os.path.dirname(os.path.abspath(__file__))
subprocess.run([sys.executable, H + '/mkef.py', D, 'qcut', '200'], check=True)   # the layout; trace.out rewritten below
P = lambda t, ns, pid, sc, flags, path, tid=None: b'P %d %d %d %d %s -100 %d 0 1\x1f' % (t, ns, pid, tid or pid, sc.encode(), flags) + path + b'\n'
E = lambda t, ns, pid, name: b'E %d %d %d %s\n' % (t, ns, pid, name)
W, R = 0o1101, 0
def rec(t, ns, pid, sc, flags, path, drop=()):
    """The sensor's output for one path: piece 1 in the P record, then K pieces while the one before is full (<= NP)."""
    ps = [path[i:i + 199] for i in range(0, len(path), 199)]
    if len(path) % 199 == 0: ps.append(b'')
    ps = ps[:NP]
    pr = lambda x: x + (b'..' if len(x) == 199 else b'')   # bpftrace marks a cut str() with '..'
    out = P(t, ns, pid, sc, flags, pr(ps[0]))
    for i, x in enumerate(ps[1:], 2):
        if i not in drop: out += b'K %d %d %d P %d\x1f' % (t, ns, pid, i) + pr(x) + b'\n'
    return out
A300 = b'/tmp/' + b'a' * 295
A1000 = b'/tmp/' + b'a' * 995
U1000 = ('/tmp/x' + 'é' * 497).encode()
A1200 = b'/tmp/' + b'a' * 1195
X = ('/tmp/x' + 'é' * 147).encode()
assert (len(A300), len(A1000), len(U1000), len(A1200), len(X)) == (300, 1000, 1000, 1200, 300)
if case in ('whole300a', 'whole1000a', 'whole1000u'):
    p = {'whole300a': A300, 'whole1000a': A1000, 'whole1000u': U1000}[case]
    a, b = [rec(4, 1001, 101, 'openat', W, p)], [rec(22, 1002, 201, 'openat', R, p)]
elif case == 'long1200':
    a, b = [rec(4, 1001, 101, 'openat', W, b'/tmp/own-a')], [rec(22, 1002, 201, 'openat', R, A1200)]
elif case == 'split199':
    a = [P(4, 1001, 101, 'chdir', 0, b'/tmp'), rec(5, 1001, 101, 'openat', W, X[5:])]
    b = [rec(22, 1002, 201, 'openat', R, X)]
elif case == 'miss':
    a, b = [rec(4, 1001, 101, 'openat', W, b'/tmp/own-a')], [rec(22, 1002, 201, 'openat', R, A1000, drop=(3,))]
tr = [E(1, 1001, 100, b'/usr/bin/setpriv'), E(2, 1001, 100, b'/usr/bin/node'), E(1, 1002, 200, b'/usr/bin/setpriv'), E(2, 1002, 200, b'/usr/bin/node')]
tr += [P(3, 1001, 100, 'openat', 0, b'/run/fenvix/m/start-a'), b'F 3 1001 100 101\n'] + a
tr += [P(20, 1001, 100, 'openat', 0, b'/run/fenvix/m/end-a'), P(21, 1002, 200, 'openat', 0, b'/run/fenvix/m/start-b'), b'F 21 1002 200 201\n'] + b
tr += [P(40, 1002, 200, 'openat', 0, b'/run/fenvix/m/end-b')]
open(D + '/trace.out', 'wb').write(b''.join(tr))
open(D + '/pieces.txt', 'w').write('%d\n' % NP)
