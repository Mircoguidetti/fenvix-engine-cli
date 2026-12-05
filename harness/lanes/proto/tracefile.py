# tracefile.py : the sensor record reader shared by analyze_m.py, analyze7.py and boundary.py.
#
# Lanes-auth spec Amendment 4 (triangle review Amendment 5): a path or a name that holds a newline splits its record
# over several lines (CPython opens "<python>\n._pth"). So:
# - the file is read in file order, as bytes, before any sort; a '\r' stays inside its line;
# - only blank lines at the very end of the file are dropped;
# - a line that starts with "Lost" (the perf buffer dropped events) makes the record not whole;
# - a line with a record head whose namespace field h[2] is not one of the trace's namespaces (any type but Q) makes
#   the record not whole;
# - any other line that is not a record head (a blank line included) is joined with '\n' to the string field of the
#   record just before it, which must be P, Q, E, K or a unix N; otherwise the record is not whole.
#
# Engine findings E1 (review patches 1, 2, 3, 5): long strings in pieces. The sensor prints a string field (the P path,
# the Q second path, the E name) as one str() of at most 199 bytes; bpftrace marks a cut string with "..". When the
# kernel finds a piece full (199 bytes, no NUL), the sensor prints the next one:
#     K <enter t> <ns> <tid> <field P|Q|E> <i>\x1f<piece>      (i = 2 .. SENSOR_PIECES; the record's own field is piece 1)
# - pieces are joined only by the key (t, tid, field), never by their position in the file, as raw bytes; the field
#   is decoded after the join (a 2-byte character split at byte 199 comes back whole);
# - the pieces of a key must be numbered 2..k with no gap and no duplicate, and need their record; otherwise the record
#   is not whole;
# - a field is whole only if its last piece is shorter than 199 raw bytes and k <= SENSOR_PIECES; a field that is not
#   whole is in `cut` (the analyzers fail it closed: "truncated path", "exec truncated name"). A field without pieces
#   keeps the old limit: 199 bytes or more is cut. There is no global MAXLEN.
#
# Engine findings E2 (patch 6): the sensor's END prints "Z end" as its last line; a trace whose last non-blank line is
# not exactly "Z end" (bpftrace died, was killed, or printed after END) is not whole. The END line is not a record.
#
# read() returns (records, bad, cut): records [(t, head, parts)] in file order ([(t, head, parts, raw)] with raw=True), with every field whole-joined and
# decoded (parts: the string after the first 0x1f); bad: the reasons the record is not whole (any: WJ); cut: the keys
# (t, tid, field) of the fields that are not whole.
import atexit, heapq, os, struct, sys, tempfile

HEADS = ('P', 'D', 'N', 'F', 'E', 'C', 'Q', 'R', 'S', 'K', 'O')   # O: fd operations (cross-lane fix stage 2)
PIECE = 199
PIECES = int(os.environ.get('SENSOR_PIECES', '6'))


def _head(s):
    h = s.split(b'\x1f', 1)[0].split(b' ')
    return h if h[0].decode('ascii', 'replace') in HEADS and len(h) > 2 and h[1].isdigit() else None


def _joinable(rec):
    return rec[:1] in (b'P', b'Q', b'E', b'K') or (rec.startswith(b'N ') and rec.split(b' ')[5:6] == [b'unix'])


def _full(b):
    return len(b) >= PIECE


def _content(b):
    """A printed piece's bytes: a full piece is its first 199 bytes (bpftrace adds '..' to a cut string)."""
    return b[:PIECE] if _full(b) else b


def _field(rec):
    """(key, field bytes, rebuild) of a P, Q or E record; None for the other record types."""
    t = rec[:1]
    if t in (b'P', b'Q'):
        head, _, s = rec.partition(b'\x1f')
        f = head.split(b' ')
        tid = f[4] if t == b'P' else f[2]
        return (int(f[1]), tid.decode('ascii', 'replace'), t.decode()), s, lambda new: head + b'\x1f' + new
    if t == b'E':
        f = rec.split(b' ', 4)
        if len(f) < 5: return None
        return (int(f[1]), f[3].decode('ascii', 'replace'), 'E'), f[4], lambda new: b' '.join(f[:4]) + b' ' + new
    return None


CHUNK = 64 << 20   # bytes read at a time (engine findings E3); TRACE_CHUNK overrides it (the chunk-boundary fixture)


def _lines(path):
    """The file's lines, as bytes, read TRACE_CHUNK bytes at a time (a line may span chunks); trailing blank lines dropped."""
    size = int(os.environ.get('TRACE_CHUNK', CHUNK))
    blanks, rest = [], b''
    with open(path, 'rb') as f:
        while True:
            c = f.read(size)
            if not c: break
            ls = (rest + c).split(b'\n'); rest = ls.pop()
            for s in ls:
                if not s.strip(): blanks.append(s); continue
                for b in blanks: yield b
                blanks = []; yield s
    if rest.strip():   # a last line with no newline
        for b in blanks: yield b
        yield rest


END = b'Z end'   # engine findings E2: the sensor's END prints it as the trace's last line


def _records(lines, nss, bad, z=None):
    """Whole records (bytes) in file order, continuation lines joined; None for a line that is not whole (reason in bad).
    z: a dict told whether the trace ends with END. A line equal to END is END only when it is the last non-blank line
    (code review round 1, P1): it is held when seen; if any line follows, the held line goes through the ordinary path
    (a continuation of the record before it, or a line of no record), so a path holding "\\nZ end" keeps its tail."""
    st = {'prev': None}

    def one(s):
        prev = st['prev']
        if s.startswith(b'Lost'):
            if prev is not None: yield prev
            bad.append('sensor lost events: ' + s[:120].decode('utf-8', 'replace')); st['prev'] = None; yield None; return
        h = _head(s)
        if h:
            if h[0] != b'Q' and h[2] not in nss:
                if prev is not None: yield prev
                bad.append('a record of no known namespace: ' + s[:100].decode('utf-8', 'replace')); st['prev'] = None; yield None; return
            if prev is not None: yield prev
            st['prev'] = s; return
        if prev is not None and _joinable(prev): st['prev'] = prev + b'\n' + s
        else:
            if prev is not None: yield prev
            bad.append('a line of no record: ' + s[:110].decode('utf-8', 'replace')); st['prev'] = None; yield None

    held = False
    for s in lines:
        if held: yield from one(END); held = False
        if s == END: held = True; continue
        yield from one(s)
    if st['prev'] is not None: yield st['prev']
    if z is not None: z['end'] = held


class Records:
    """Engine findings E3 (formbricks: memory must not grow with the trace): the records of read(..., compact=True),
    spilled to a file sorted by time and streamed on every pass. Each record is stored as <t:int64><n:uint32><n bytes>,
    the bytes read() would decode; iterating yields (t, head, parts) exactly as read() builds them, in time order.
    The sort is stable on the file order (sorted runs of consecutive records, merged by heapq.merge, which keeps ties
    in run order), so the order is list.sort(key=t) on the record list. select(pred) and mask(bits) write a new spill
    file with the records kept. Files live in TRACE_SPILL (default: the trace's directory) and go at exit."""
    _H = struct.Struct('<qI')

    def __init__(self, path, n):
        self.path, self.n = path, n
        _spills.append(path)

    def __len__(self): return self.n

    def __del__(self):   # a spill file goes when its Records goes (ev = ev.select(...) frees the one before)
        try: os.unlink(self.path); _spills.remove(self.path)
        except (OSError, ValueError): pass

    def _raw(self):
        H, size = self._H, self._H.size
        with open(self.path, 'rb', buffering=1 << 20) as f:
            while True:
                h = f.read(size)
                if not h: return
                t, n = H.unpack(h)
                yield t, f.read(n)

    def __iter__(self):
        for t, s in self._raw():
            r = s.decode('utf-8', 'replace')
            parts = r.split('\x1f', 1); head = parts[0].split(' ')
            yield t, head, parts[1:]

    def sort_t(self):
        """The records are in time order from read() on; kept so callers name the sort where list.sort(key=t) was."""
        return self

    def _write(self, keep):
        path = _spill_name(self.path); n = 0
        with open(path, 'wb', buffering=1 << 20) as o:
            for (t, s), k in zip(self._raw(), keep):
                if k: o.write(self._H.pack(t, len(s)) + s); n += 1
        return Records(path, n)

    def select(self, pred):
        return self._write(pred(t, h, p) for t, h, p in self)

    def mask(self, bits):
        """bits: one byte per record, in this order; nonzero keeps it."""
        return self._write(iter(bits))


_spills = []


def _spill_name(near):
    d = os.environ.get('TRACE_SPILL') or os.path.dirname(os.path.abspath(near))
    fd, p = tempfile.mkstemp(prefix='.trace-spill-', dir=d); os.close(fd)
    return p


@atexit.register
def _unspill():
    for p in _spills:
        try: os.unlink(p)
        except OSError: pass


FANIN = 64   # runs merged at once
SORTRUN = 64 << 20   # bytes of records sorted in memory at a time (engine findings E3); TRACE_SORTRUN overrides it


def _spill_sorted(recs, near):
    """recs: (t, bytes) in file order -> a Records file in stable time order, through sorted runs of at most SORTRUN
    bytes merged by heapq.merge (equal times keep run order, and a run keeps file order)."""
    H = Records._H; lim = int(os.environ.get('TRACE_SORTRUN', SORTRUN))
    runs, cur, size, n = [], [], 0, 0

    def flush():
        cur.sort(key=lambda x: x[0])   # stable
        p = _spill_name(near); _spills.append(p)
        with open(p, 'wb', buffering=1 << 20) as o:
            for t, s in cur: o.write(H.pack(t, len(s)) + s)
        runs.append(p); cur.clear()

    for t, s in recs:
        cur.append((t, s)); size += len(s) + 64; n += 1
        if size >= lim: flush(); size = 0
    if cur or not runs: flush()

    def stream(p):
        with open(p, 'rb', buffering=1 << 20) as f:
            while True:
                h = f.read(H.size)
                if not h: return
                t, k = H.unpack(h)
                yield t, f.read(k)

    def merge(group):   # consecutive runs into one; heapq.merge keeps ties in run order, so the sort stays stable
        p = _spill_name(near); _spills.append(p)
        with open(p, 'wb', buffering=1 << 20) as o:
            for t, s in heapq.merge(*[stream(r) for r in group], key=lambda x: x[0]):
                o.write(H.pack(t, len(s)) + s)
        for r in group:
            os.unlink(r); _spills.remove(r)
        return p

    while len(runs) > 1:   # at most FANIN runs open at a time
        runs = [merge(runs[i:i + FANIN]) if len(runs[i:i + FANIN]) > 1 else runs[i] for i in range(0, len(runs), FANIN)]
    out = Records(runs[0], n); _spills.remove(runs[0]); return out


def read(path, namespaces, raw=False, compact=False):
    """(records, bad, cut). Engine findings E3: the file is streamed twice (pass 1: the pieces; pass 2: the records), the
    head fields but the time are interned, and a record is (t, head, parts) unless raw=True: (t, head, parts, line)."""
    global PIECES   # the run's SENSOR_PIECES, from pieces.txt beside the trace (run_m.sh); else the environment or 6
    try: PIECES = int(open(os.path.join(os.path.dirname(path), 'pieces.txt')).read().split()[0])
    except (OSError, ValueError, IndexError): PIECES = int(os.environ.get('SENSOR_PIECES', '6'))
    nss = {n.encode() if isinstance(n, str) else n for n in namespaces}
    bad, kbad = [], []
    # pass 1: the pieces, by key
    pieces = {}
    z = {}
    for s in _records(_lines(path), nss, bad, z):
        if s is None or s[:1] != b'K': continue
        head, _, piece = s.partition(b'\x1f')
        f = head.split(b' ')
        if len(f) != 6 or f[4] not in (b'P', b'Q', b'E') or not f[5].isdigit():
            kbad.append('a piece record not parsed: ' + s[:100].decode('utf-8', 'replace')); continue
        key = (int(f[1]), f[3].decode('ascii', 'replace'), f[4].decode())
        i = int(f[5])
        if i in pieces.setdefault(key, {}): kbad.append('piece %d of %s twice' % (i, key)); continue
        pieces[key][i] = piece
    # pass 2: the records, whole (pieces joined); joined() yields each record's bytes in file order
    out, cut, used, rbad, intern = [], set(), set(), [], sys.intern

    def joined():
        for s in _records(_lines(path), nss, [], {}):   # the same END rule as pass 1
            if s is None or s[:1] == b'K': continue
            fd = _field(s) if pieces or s[:1] in (b'P', b'Q', b'E') else None
            if fd:
                key, base, rebuild = fd
                ps = pieces.get(key)
                if ps:
                    used.add(key)
                    ks = sorted(ps)
                    why = None
                    if ks != list(range(2, 2 + len(ks))): why = 'pieces of %s are %s, not 2..k' % (key, ks)
                    elif not _full(base): why = 'pieces of %s follow a field that is not full' % (key,)
                    elif any(not _full(ps[i]) for i in ks[:-1]): why = 'a piece of %s before the last is not full' % (key,)
                    joined_ = _content(base) + b''.join(_content(ps[i]) for i in ks)
                    if why: rbad.append(why); cut.add(key)   # the job is WJ and the field is not whole either
                    elif _full(ps[ks[-1]]) or len(ks) + 1 > PIECES: cut.add(key)
                    s = rebuild(joined_)
                elif _full(base):
                    cut.add(key)
            yield s

    if compact:   # engine findings E3: spilled to disk in time order, the time parsed as below
        out = _spill_sorted(((int(s.split(b' ', 2)[1]), s) for s in joined()), path)
    else:
        for s in joined():
            r = s.decode('utf-8', 'replace')
            parts = r.split('\x1f', 1); head = parts[0].split(' ')
            t = int(head[1])
            head = [x if i == 1 else intern(x) for i, x in enumerate(head)]
            out.append((t, head, parts[1:], r) if raw else (t, head, parts[1:]))
    for key in set(pieces) - used: rbad.append('pieces of %s without their record' % (key,))
    if not z.get('end'): rbad.append('the trace does not end with "Z end": the sensor did not stop cleanly (engine findings E2)')
    return out, bad + kbad + rbad, cut


def killed(d):
    """rec/sensor-killed (run_m.sh's sensor_stop had to kill -9 the sensor): the record may be cut, so not whole."""
    p = os.path.join(d, 'sensor-killed')
    return ['sensor killed with kill -9 (%s)' % open(p).read().strip()[:80]] if os.path.exists(p) else []


def raw(head, parts):
    """The record's line again, from read()'s head and parts (lossless: split(' ') and split('\\x1f', 1) are undone)."""
    return ' '.join(head) + ('\x1f' + parts[0] if parts else '')


def unix_addr(line):
    """A unix N record's path and port: line.split(' ', 6)[6].rsplit(' ', 1) (the path may hold spaces or newlines)."""
    a, p = line.split(' ', 6)[6].rsplit(' ', 1)
    return a, int(p)
