# mkfx_e3.py DIR : the E3 chunk fixture (mkef.py's layout: lane 1 runs a, lane 2 runs b). Records that span lines: a
# writes '/w/py\n._pth' (a newline-joined P path, as CPython's "<python>\n._pth"), b reads it, b runs a program whose E
# name holds a newline, and b reads a 300-byte path in two pieces. run_e3_chunk.sh reads it with every TRACE_CHUNK size
# from 1 byte up, so chunk boundaries fall inside each joined record and each piece.
import os, subprocess, sys
D = sys.argv[1]; H = os.path.dirname(os.path.abspath(__file__))
subprocess.run([sys.executable, H + '/mkef.py', D, 'qcut', '200'], check=True)
P = lambda t, ns, pid, sc, flags, path: b'P %d %d %d %d %s -100 %d 0 1\x1f' % (t, ns, pid, pid, sc.encode(), flags) + path + b'\n'
E = lambda t, ns, pid, name: b'E %d %d %d %s\n' % (t, ns, pid, name)
W, R = 0o1101, 0
L = b'/tmp/' + b'q' * 295
tr = [E(1, 1001, 100, b'/usr/bin/setpriv'), E(2, 1001, 100, b'/usr/bin/node'), E(1, 1002, 200, b'/usr/bin/setpriv'), E(2, 1002, 200, b'/usr/bin/node')]
tr += [P(3, 1001, 100, 'openat', 0, b'/run/fenvix/m/start-a'), b'F 3 1001 100 101\n', P(4, 1001, 101, 'openat', W, b'/w/py\n._pth'),
       P(5, 1001, 101, 'openat', W, L[:199] + b'..'), b'K 5 1001 101 P 2\x1f' + L[199:] + b'\n']
tr += [P(20, 1001, 100, 'openat', 0, b'/run/fenvix/m/end-a'), P(21, 1002, 200, 'openat', 0, b'/run/fenvix/m/start-b'), b'F 21 1002 200 201\n',
       P(22, 1002, 201, 'openat', R, b'/w/py\n._pth'), E(23, 1002, 201, b'/w/bin/tool\nx'), P(24, 1002, 201, 'openat', R, L[:199] + b'..'),
       b'K 24 1002 201 P 2\x1f' + L[199:] + b'\n']
tr += [P(40, 1002, 200, 'openat', 0, b'/run/fenvix/m/end-b')]
open(D + '/trace.out', 'wb').write(b''.join(tr)); open(D + '/pieces.txt', 'w').write('6\n')
