# boundary.py LANES_DIR OUT : M2's boundary check (block A trip, section 5), once per slice i > 1.
# Lane i and its verification lane V_i (LANES_DIR/v<i>, started from lane i-1's database copy at its last hold and the
# job-start filesystem) both stopped at the reset hold of slice i's first file F. The boundary holds when, at that hold:
#   - the service fingerprints are equal (the method: canon, relfilenode as jobstart/new; plain is printed beside it),
#   - the bytes each service sent to the job since F's start are equal (per connection, in accept order, minus
#     BackendKeyData; the proxy's diagnostic hash without the SCRAM exchange is printed beside it, never used),
#   - the verification lane's record shows no door before the hold (any connect, sendto or sendmsg by the job other
#     than to 127.0.0.1:5432, an AF_UNIX connect that returned -ENOENT, or a bind; any D line) and F reached the hold.
# F's lookups in lane i are checked by the analysis like every file (L5), so they are not repeated here.
# Writes OUT/boundary.json (a list, one entry per slice i > 1); FP=plain makes the plain fingerprint the method's
# (P5's "without relfilenode canonicalised" arm).
import json, os, sys
D, O = sys.argv[1], sys.argv[2]
FPKIND = os.environ.get('FP', 'canon')
slices = json.load(open(D + '/slices.json'))
def rd(p):
    try: return open(p).read()
    except OSError: return None
def fp(p, kind):
    t = rd(p)
    return None if t is None else sorted(x for x in t.splitlines() if x.startswith(kind + ' '))
def by(p, i):
    try: return [(c[i], c[2]) for c in json.load(open(p))]
    except (OSError, ValueError): return None
def doors(v):
    ns = rd('%s/%s/ns' % (D, v)); tr = rd('%s/trace-%s.out' % (D, v))
    if ns is None or tr is None: return ['no record of the verification lane']
    ns = ns.strip(); out = []; job = set(); after = set(); conn = {}
    lines = [l.split('\x1f')[0].split(' ') for l in tr.splitlines()]
    for h in lines:
        if h[0] == 'R' and len(h) > 5 and h[4] == 'connect': conn[(h[1], h[3])] = int(h[5])
    for h in lines:
        if len(h) < 4 or h[2] != ns: continue
        pid = int(h[3])
        if h[0] == 'E':
            if pid in after: job.add(pid); after.discard(pid)
            elif ' '.join(h[4:]).endswith('/setpriv'): after.add(pid)
        if h[0] == 'F' and pid in job: job.add(int(h[4]))
        if pid not in job: continue
        if h[0] == 'D': out.append('door syscall %s' % h[5])
        if h[0] == 'N':
            sc, fam, addr, port = h[4], h[5], h[6], h[7]
            if sc == 'bind': out.append('bind %s %s:%s' % (fam, addr, port)); continue
            if fam == 'inet' and addr == '127.0.0.1' and port == '5432': continue
            if fam == 'unix' and sc == 'connect' and conn.get((h[1], h[3])) == -2: continue
            out.append('%s %s %s:%s' % (sc, fam, addr, port))
    return out
res = []
for s in slices[1:]:
    i, F = s['slice'], s['first']; v = 'v%d' % i
    a, b = '%s/%d' % (D, i), '%s/%s' % (D, v)
    e = {'slice': i, 'first': F, 'verification': v}
    if rd('%s/rfp-%s.txt' % (b, F)) is None: e.update(held=False, why='the verification lane did not reach the reset hold of %s' % F); res.append(e); continue
    if rd('%s/rfp-%s.txt' % (a, F)) is None: e.update(held=False, why='lane %d did not reach the reset hold of %s' % (i, F)); res.append(e); continue
    for k in ('plain', 'canon'): e['fp_%s_equal' % k] = fp('%s/rfp-%s.txt' % (a, F), k) == fp('%s/rfp-%s.txt' % (b, F), k)
    ba, bb = by('%s/rbytes-%s.json' % (a, F), 1), by('%s/rbytes-%s.json' % (b, F), 1)
    e['bytes_equal'] = ba is not None and ba == bb
    e['bytes_diag_equal'] = by('%s/rbytes-%s.json' % (a, F), 3) == by('%s/rbytes-%s.json' % (b, F), 3)
    e['connections'] = [len(ba or []), len(bb or [])]
    dr = doors(v); e['verification_doors'] = dr[:5]
    why = []
    if not e['fp_%s_equal' % FPKIND]: why.append('service fingerprint (%s) differs' % FPKIND)
    if not e['bytes_equal']: why.append('service bytes since the file start differ (%s connections in the lane, %s in the verification)' % tuple(e['connections']))
    if dr: why.append('verification lane door before the hold: %s' % dr[0])
    e['held'] = not why; e['why'] = '; '.join(why)
    res.append(e)
json.dump(res, open(O + '/boundary.json', 'w'), indent=1)
for e in res: print(json.dumps(e))
