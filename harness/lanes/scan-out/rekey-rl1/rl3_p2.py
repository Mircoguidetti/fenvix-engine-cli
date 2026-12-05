# rl3_p2.py : RL3b under the reviewer's round-2 patches (coordinator 08:00), RL1's saved data only. P2-B4: a differing
# relation without a dump of serial-at-k and fresh-at-k at that hold READS (RL1 dumped security_events only, at F16, F17,
# F36, F60, F90, F110), so every fingerprint-only cut keeps all its differing relations as residual. (iii)'s b-rows replay
# cost: the serial files before k that wrote a residual relation in the log (logged writes and DDL; triggers and cascades
# are not in it, so this under-counts the writers).
import json, sys, re, collections
sys.argv = ['x', '/srv/tri/rekey-rl1-1/run', '/srv/pb34/harness/lanes/proto', '25500']
exec(open('rl3.py').read().replace('\nmain()\n', '\n'))
d = json.load(open(RUN + '/scan.json')); cuts = d['cuts']
HA = holds(REC + '/1/holdtimes'); sA, _ = statements(REC + '/1/pg.log')
win, prev = {}, HA.get(('ack', 'pre'))
for k in range(0, 200):
    a = HA.get(('arr', 'F%d' % k))
    if a is None: continue
    win[k] = (prev, a); prev = HA.get(('ack', 'F%d' % k), a)
dur = {k: (b - a) / 1e9 for k, (a, b) in win.items() if a}
fileof = lambda ns: next((k for k, (a, b) in win.items() if a and a <= ns <= b), None)
DUMPS = {16, 17, 36, 60, 90, 110}
wr = collections.defaultdict(set)   # relation -> files that wrote it (or ran DDL, for pg_class)
for s in sA:
    k = fileof(s['ns']); w = write_of(s)
    if k is None: continue
    if w: wr[w[0]].add(k)
    if re.match(r'^\s*(CREATE|DROP|ALTER)\b', s['sql'], re.I): wr['pg_class'].add(k)
def fp_only(v):
    w = v.get('why') or ''
    return not v.get('provable') and w.startswith('service fingerprint') and 'did not reach' not in w and 'unflushed' not in w and 'bytes since' not in w
base = {int(k): bool(v.get('provable')) for k, v in cuts.items()}
res = {}
for k, v in cuts.items():
    k = int(k)
    if not fp_only(v): continue
    diff = {x.split('.', 1)[-1] for x in v.get('differing') or []}
    nodump = sorted(r for r in diff if not (r == 'security_events' and k in DUMPS))
    writers = sorted({f for r in diff for f in wr.get(r, ()) if f < k})
    res[k] = {'residual': sorted(diff), 'no_dump': nodump, 'writers': writers, 'replay_s': round(sum(dur.get(f, 0) for f in writers), 1)}
times = d['times_s']
def S(prov):
    r = scan.largest(times, {k: {'provable': v} for k, v in prov.items()}, {}, []); return sum(prov.values()), r['S'], round(r['longest'], 1)
i_ = dict(base)   # e1 clears no cut: every fp-only cut has a differing relation without a dump (P2-B4)
iii = dict(i_); acc = sorted(k for k, v in i_.items() if v)
for k in sorted(res):
    nxt = min([x for x in acc if x > k] + [max(base) + 1])
    sl = sum(dur.get(x, 0) for x in range(k, nxt))
    if res[k]['replay_s'] + sl <= 2 * sl: iii[k] = True
print('fp-only cuts %d; with every differing relation dumped at k: %d' % (len(res), sum(1 for r in res.values() if not r['no_dump'])))
for lab, p in (('(i) e1 alone', i_), ('(ii) + b-seq', i_), ('(iii) + b-rows', iii)):
    print('%s: provable cuts %d, S %d, longest %s s' % ((lab,) + S(p)))
print('residual relations over cuts:', collections.Counter(x for r in res.values() for x in r['residual']).most_common())
print('cuts accepted by b-rows:', sorted(k for k in res if iii[k]))
json.dump(res, open('rl3-p2.json', 'w'))
