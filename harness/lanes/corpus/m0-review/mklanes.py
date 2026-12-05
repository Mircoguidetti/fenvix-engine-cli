# mklanes.py : builds a minimal synthetic LANES dir (2 lanes, one file each) for analyze_m.py, with a framed (NF-1)
# trace. Used by the code-review round-1 tests: each test gives the per-lane records and snapshots; this writes the
# engine's own records (setpriv exec, holds, acks, start/end markers) around them in the shape of a real trace
# (harness/lanes/scan/newline/nf1/fx29/rec/trace.out).
# TRACE_NOFMT=1: no format line (CR-M0-P4), for a tree before it (it reads framing.txt instead)
import json, os

NS = {1: '4026531001', 2: '4026531002'}
MAIN = {1: 100, 2: 300}


class Trace:
    def __init__(self):
        self.t = 1000000; self.lines = []

    def tick(self, d=1000):
        self.t += d; return self.t

    def P(self, lane, pid, sc, path, dfd=-100, flags=0, ret=0, tid=None, t=None, te=None):
        t = t if t is not None else self.tick(); te = te if te is not None else t + 10
        b = path.encode()
        self.lines.append(b'P %d %s %d %d %s %d %d %d 7f00 %d %d\x1f' % (t, NS[lane].encode(), pid, tid or pid, sc.encode(), dfd, flags, ret, te, len(b)) + b + b'\n')
        return t

    def Q(self, t, tid, path):
        b = path.encode(); self.lines.append(b'Q %d %d %d\x1f' % (t, tid, len(b)) + b + b'\n')

    def E(self, lane, pid, name):
        b = name.encode(); self.lines.append(b'E %d %s %d %d ' % (self.tick(), NS[lane].encode(), pid, len(b)) + b + b'\n')

    def F(self, lane, par, child, flags=0x8000000001200011):
        self.lines.append(b'F %d %s %d %d %x\n' % (self.tick(), NS[lane].encode(), par, child, flags))

    def O(self, lane, pid, op, a0, a1=0, a2=0, ret=0, tid=None, t=None, te=None):
        t = t if t is not None else self.tick(); te = te if te is not None else t + 10
        self.lines.append(b'O %d %s %d %d %s %d %d %d %d %d\n' % (t, NS[lane].encode(), pid, tid or pid, op.encode(), a0, a1, a2, ret, te))

    # engine-shaped records of the lane main
    def job_start(self, lane):
        m = MAIN[lane]
        self.E(lane, m, '/usr/bin/setpriv'); self.E(lane, m, '/usr/local/bin/node')

    def hold(self, lane):
        m = MAIN[lane]
        self.P(lane, m, 'openat', '/run/fenvix/hold', flags=524865, ret=18)
        self.P(lane, m, 'openat', '/run/fenvix/ack', flags=524288, ret=18)

    def start(self, lane, k): self.P(lane, MAIN[lane], 'statx', '/run/fenvix/m/start-' + k, ret=-2)

    def end(self, lane, k): self.P(lane, MAIN[lane], 'statx', '/run/fenvix/m/end-' + k, ret=-2)

    def unframed(self):
        """the base sensor's format (84942cf): no exit time, no counts, no fd records, no clone flags"""
        out = []
        for x in self.lines:
            k = x[:1]
            if k == b'O': continue
            if k == b'P':
                h, _, s = x.partition(b'\x1f'); f = h.split(b' '); x = b' '.join(f[:10]) + b'\x1f' + s
            elif k == b'Q':
                h, _, s = x.partition(b'\x1f'); f = h.split(b' '); x = b' '.join(f[:3]) + b'\x1f' + s
            elif k == b'E':
                f = x.split(b' ', 5); x = b' '.join(f[:4] + f[5:])
            elif k == b'F':
                x = b' '.join(x.split(b' ')[:5]) + b'\n'
            out.append(x)
        self.lines = out

    def write(self, path):
        open(path, 'wb').write((b'' if getattr(self, 'nofmt', False) or os.environ.get('TRACE_NOFMT') == '1' else b'FENVIX-TRACE nf1\n') + b''.join(sorted(self.lines, key=lambda x: int(x.split(b' ', 2)[1]))) + b'Z end\n')


def ent(path, typ='f', ino=1, ctime=1, size=0, mode=0o100644, uid=1001, gid=1001):
    return [path, typ, ino, ctime, size, mode, uid, gid, []]


def build(D, trace, snaps=None, fdlists=None, order=('F0', 'F1'), framed=True, ps=None):
    """snaps: {(lane, hold id): [entries]} (missing: []); fdlists: {(lane, hold id): {pid: {fd: link}}}."""
    os.makedirs(D, exist_ok=True)
    lanes = {1: [order[0]], 2: [order[1]]}
    json.dump({'order': ' '.join(order), 'lanes': {str(l): ' '.join(f) for l, f in lanes.items()}, 'db_ports': []}, open(D + '/plan.json', 'w'))
    for n, c in (('jobstart-ports.txt', ''), ('hl.txt', ''), ('sl.txt', ''), ('pieces.txt', '6\n'), ('io_uring.txt', '2\n')) + ((('framing.txt', 'NF-1\n'),) if framed else ()):
        open(os.path.join(D, n), 'w').write(c)
    if not framed: trace.unframed(); trace.nofmt = True   # the base format has no format line (CR-M0-P4: refused)
    trace.write(D + '/trace.out')
    snaps = snaps or {}; fdlists = fdlists or {}
    for l, fs in lanes.items():
        S = '%s/%d' % (D, l); os.makedirs(S, exist_ok=True)
        open(S + '/ns', 'w').write(NS[l] + '\n'); open(S + '/main-exit', 'w').write('0\n')
        open(S + '/ps-pre.txt', 'w').write('')
        for h in ['0', 'pre'] + fs:
            json.dump(snaps.get((l, h), []), open('%s/snap-%s.json' % (S, h), 'w'))
            if h != '0': open('%s/ps-%s.txt' % (S, h), 'w').write((ps or {}).get((l, h), ''))
        for h in ['pre'] + fs:
            procs = fdlists.get((l, h), {MAIN[l]: {'0': '/dev/null', '1': '/lanes/%d/console.txt' % l, '2': '/lanes/%d/console.txt' % l}})
            json.dump({'root': '/lanes/%d/root' % l, 'lanedir': '/lanes/%d' % l, 'procs': {str(p): v for p, v in procs.items()}, 'unread': []},
                      open('%s/fd-%s.json' % (S, h), 'w'))
