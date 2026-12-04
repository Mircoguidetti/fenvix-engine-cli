# Engine-findings reviewer fixtures (2026-12-04). Lane 1 runs file a, lane 2 runs file b, serial order a then b.
# Serial reference lane 9 holds the serial outputs, so analyze_m prints FALSE GREEN when a PROVEN file differs.
# usage: python3 mkef.py DIR CASE STRLEN
import json, os, sys
D, case, strlen = sys.argv[1], sys.argv[2], sys.argv[3]
for l in ('1', '2', '9'): os.makedirs(D + '/' + l, exist_ok=True)
json.dump({'order': 'a b', 'lanes': {'1': 'a', '2': 'b'}, 'serial': '9'}, open(D + '/plan.json', 'w'))
for l, f in ((1, 'a'), (2, 'b')):
    open('%s/%d/ns' % (D, l), 'w').write('%d\n' % (1000 + l)); open('%s/%d/main-exit' % (D, l), 'w').write('0\n')
    for h in ('0', 'pre', f): open('%s/%d/snap-%s.json' % (D, l, h), 'w').write('[]')
    open('%s/%d/ps-%s.txt' % (D, l, f), 'w').write('')
for x in ('jobstart-ports.txt', 'hl.txt', 'sl.txt'): open(D + '/' + x, 'w').write('')
open(D + '/strlen.txt', 'w').write(strlen + '\n')
# outputs: in serial, b sees a's file (its result differs); in the lane it does not
open(D + '/1/a', 'w').write('ok\n'); open(D + '/9/a', 'w').write('ok\n')
open(D + '/2/b', 'w').write('lock taken\n'); open(D + '/9/b', 'w').write('lock busy\n')
P = lambda t, ns, pid, sc, flags, path, tid=None: b'P %d %d %d %d %s -100 %d 0 1\x1f' % (t, ns, pid, tid or pid, sc.encode(), flags) + path + b'\n'
Q = lambda t, tid, path: b'Q %d %d\x1f' % (t, tid) + path + b'\n'
K = lambda t, ns, tid, i, piece: b'K %d %d %d %d\x1f' % (t, ns, tid, i) + piece + b'\n'   # a continuation piece (format invented here)
E = lambda t, ns, pid, name: b'E %d %d %d %s\n' % (t, ns, pid, name)
W, R = 0o1101, 0
def cut(p): return [p[i:i + 199] for i in range(0, len(p), 199)] + ([b''] if len(p) % 199 == 0 else [])
LONG = b'/w/' + b'L' * 120 + b'/' + b'm' * 176                     # 300 bytes ASCII, no '/' at byte 199
a, b = [], []                                                       # (t, records) of each file's child
if case == 'qcut':      # b: link(/w/tmp, LONG): the new name is the SECOND path (Q record), cut by str() at 199 bytes
    a = [P(4, 1001, 101, 'openat', W, LONG)]   # a's own path, read whole
    b = [P(22, 1002, 201, 'link', 0, b'/w/tmp') + Q(22, 201, LONG[:199])]
elif case == 'ecut':    # b execs a 300-byte program path that a wrote; E is cut at 199 bytes
    a = [P(4, 1001, 101, 'openat', W, LONG)]
    b = [E(22, 1002, 201, LONG[:199])]
elif case == 'utf8':    # toy mk.py:55 path. a writes it relative from /tmp (clean 199 cut); b reads it absolute (cut inside 'é')
    X = '/tmp/x'.encode() + 'é'.encode() * 147; assert len(X) == 300
    rel = X[5:]
    a = [P(4, 1001, 101, 'chdir', 0, b'/tmp'), b''.join([P(5, 1001, 101, 'openat', W, cut(rel)[0])] + [K(5, 1001, 101, i, x) for i, x in enumerate(cut(rel)[1:], 1)])]
    b = [b''.join([P(22, 1002, 201, 'openat', R, cut(X)[0])] + [K(22, 1002, 201, i, x) for i, x in enumerate(cut(X)[1:], 1)])]
elif case == 'inter':   # b's piece 2 reaches the output after another thread's record (per-CPU rings drained in turn)
    a = [b''.join([P(4, 1001, 101, 'openat', W, cut(LONG)[0])] + [K(4, 1001, 101, i, x) for i, x in enumerate(cut(LONG)[1:], 1)])]
    b = [P(22, 1002, 201, 'openat', R, cut(LONG)[0]) + P(23, 1002, 201, 'openat', R, b'/w/y', tid=202) + K(22, 1002, 201, 1, cut(LONG)[1])]
tr = [E(1, 1001, 100, b'/usr/bin/setpriv'), E(2, 1001, 100, b'/usr/bin/node'), E(1, 1002, 200, b'/usr/bin/setpriv'), E(2, 1002, 200, b'/usr/bin/node')]
tr += [P(3, 1001, 100, 'openat', 0, b'/run/fenvix/m/start-a'), b'F 3 1001 100 101\n'] + a
tr += [P(20, 1001, 100, 'openat', 0, b'/run/fenvix/m/end-a'), P(21, 1002, 200, 'openat', 0, b'/run/fenvix/m/start-b'), b'F 21 1002 200 201\n'] + b
tr += [P(40, 1002, 200, 'openat', 0, b'/run/fenvix/m/end-b')]
open(D + '/trace.out', 'wb').write(b''.join(tr))
