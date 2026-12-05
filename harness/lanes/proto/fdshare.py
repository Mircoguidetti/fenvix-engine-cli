# fdshare.py RUN_REC : read-only probe for the cross-lane rule (coordinator 2026-12-05, point b). For every lookup with
# an empty path and a dirfd (statx/newfstatat/... (fd, "", AT_EMPTY_PATH): fstat on an open descriptor) by any process
# of the lanes, find the last recorded open of the same pid whose return value is that fd, before the lookup:
#   same window   : that open was in the same file window (its path is already a lookup of the file);
#   earlier window: it was in an earlier window (fd tracking would place the lookup on that path);
#   none          : no recorded open returned that fd (a socket, pipe, eventfd, epoll, dup, an inherited fd...: the
#                   sensor records none of socket/pipe/dup/dup2/dup3/fcntl/close, so fd tracking cannot place it today)
# The sensor records no close, so "last open returning fd N" can be stale after a close and a socket()/pipe() that
# reuses N; that share is unknown from the trace, so "same/earlier window" are upper bounds of what tracking places.
import collections, gzip, os, shutil, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import tracefile  # noqa: E402

rec = sys.argv[1]; src = rec + '/trace.out'
if not os.path.exists(src):
    t = tempfile.mkdtemp(dir=os.environ.get('TRACE_SPILL', '/tmp'))
    with gzip.open(rec + '/trace.out.gz') as f, open(t + '/trace.out', 'wb') as o: shutil.copyfileobj(f, o)
    if os.path.exists(rec + '/pieces.txt'): shutil.copy(rec + '/pieces.txt', t)
    src = t + '/trace.out'
NS = {}
for d in os.listdir(rec):
    p = os.path.join(rec, d, 'ns')
    if d.isdigit() and os.path.exists(p): NS[open(p).read().split()[0]] = int(d)
recs, bad, cut = tracefile.read(src, set(NS), compact=True)
OPENS = {'open', 'openat', 'openat2', 'creat'}
cur, lastopen, out = {}, {}, collections.Counter()
by_sc = collections.Counter()
for t, h, p in recs.sort_t():
    if h[0] != 'P' or h[2] not in NS: continue
    lane = NS[h[2]]; pid = int(h[3]); sc, dfd, flags, ret = h[5], int(h[6]), int(h[7]), int(h[8])
    path = p[0] if p else ''
    if path.startswith('/run/fenvix/m/'):
        k, nm = path.rsplit('/', 1)[1].split('-', 1); cur[lane] = nm if k == 'start' else None
        continue
    w = (lane, cur.get(lane))
    if sc in OPENS and ret >= 0: lastopen[(pid, ret)] = w; continue
    if path == '' and dfd != -100:
        by_sc[sc] += 1
        o = lastopen.get((pid, dfd))
        out['none' if o is None else ('same window' if o == w else 'earlier window')] += 1
tot = sum(out.values())
print('empty-path dirfd lookups: %d (%s)' % (tot, dict(by_sc)))
for k in ('same window', 'earlier window', 'none'):
    print('  %-15s %8d  %5.1f%%' % (k, out[k], 100.0 * out[k] / tot if tot else 0))
