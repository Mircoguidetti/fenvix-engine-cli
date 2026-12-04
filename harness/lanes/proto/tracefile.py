# tracefile.py : the sensor record reader shared by analyze_m.py, analyze7.py and boundary.py (lanes-auth spec,
# Amendment 4 = triangle review Amendment 5). The sensor prints one record per line, but a path or a name that holds a
# newline splits its record over several lines (CPython opens "<python>\n._pth"). So:
# - the file is read in file order with newline='\n' (a '\r' stays inside its line), before any sort;
# - only blank lines at the very end of the file are dropped;
# - a line that starts with "Lost" (the perf buffer dropped events) makes the record not whole;
# - a line with a record head whose namespace field h[2] is not one of the trace's namespaces (any type but Q) makes
#   the record not whole;
# - any other line that is not a record head (a blank line included) is joined with '\n' to the string field of the
#   record just before it, which must be P, Q, E or a unix N; otherwise the record is not whole.
# read() returns (records, bad): records [(t, head, parts, raw)] in file order (parts: the string after the first 0x1f,
# split once), and bad: the reasons the record is not whole. Any bad reason sends the job to WJ (the callers decide).
import os

HEADS = ('P', 'D', 'N', 'F', 'E', 'C', 'Q', 'R', 'S')


def _head(s):
    h = s.split('\x1f', 1)[0].split(' ')
    return h if h[0] in HEADS and len(h) > 2 and h[1].isdigit() else None


def _joinable(rec):
    return rec[0] in 'PQE' or (rec.startswith('N ') and rec.split(' ')[5:6] == ['unix'])


def read(path, namespaces):
    lines = open(path, encoding='utf-8', errors='replace', newline='\n').read().split('\n')
    while lines and not lines[-1].strip(): lines.pop()
    recs, bad = [], []
    for s in lines:
        if s.startswith('Lost'): bad.append('sensor lost events: ' + s[:120]); recs.append(None); continue
        h = _head(s)
        if h:
            if h[0] != 'Q' and h[2] not in namespaces:
                bad.append('a record of no known namespace: ' + s[:100]); recs.append(None); continue
            recs.append(s); continue
        prev = recs[-1] if recs else None
        if prev is not None and _joinable(prev): recs[-1] = prev + '\n' + s
        else: bad.append('a line of no record: ' + s[:110]); recs.append(None)
    out = []
    for s in recs:
        if s is None: continue
        parts = s.split('\x1f', 1); head = parts[0].split(' ')
        out.append((int(head[1]), head, parts[1:], s))
    return out, bad


def killed(d):
    """rec/sensor-killed (run_m.sh's sensor_stop had to kill -9 the sensor): the record may be cut, so not whole."""
    p = os.path.join(d, 'sensor-killed')
    return ['sensor killed with kill -9 (%s)' % open(p).read().strip()[:80]] if os.path.exists(p) else []


def raw(head, parts):
    """The record's line again, from read()'s head and parts (lossless: split(' ') and split('\x1f', 1) are undone)."""
    return ' '.join(head) + ('\x1f' + parts[0] if parts else '')


def unix_addr(line):
    """A unix N record's path and port: line.split(' ', 6)[6].rsplit(' ', 1) (the path may hold spaces or newlines)."""
    a, p = line.split(' ', 6)[6].rsplit(' ', 1)
    return a, int(p)
