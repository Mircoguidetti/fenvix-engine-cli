# rl4comb.py RUN PROTO OUT DBJSON... : capir's RL4 across its databases. Each DBJSON is rl4c.py's output for one database
# (cuts -> reads, writers, replay_unknown). Per cut: the union of the reads, of the writer files (replay = the sum of their
# durations) and of the unknown replays; then (i) e1 alone, (ii) + b-seq (cuts whose reads are sequences only), (iii) + b-rows
# (replay + slice <= 2 x slice, the slice up to the next accepted cut; an unknown replay is not admitted), as rl4.py computes them.
import json, sys, collections, re
RUN, PROTO, OUT = sys.argv[1:4]
sys.path.insert(0, PROTO); import scan
d = json.load(open(RUN + '/scan.json')); cuts = d['cuts']; times = d['times_s']
res, dur = {}, {}
for f in sys.argv[4:]:
    j = json.load(open(f)); db = re.sub(r'-off-\w+$', '', f.split('.rl4c-')[-1].split('.json')[0]).replace('nonest-', '')
    dur.update({int(k): v for k, v in j['dur'].items()})
    for k, v in j['cuts'].items():
        r = res.setdefault(int(k), {'differing': [], 'reads': [], 'why': {}, 'writers': set(), 'replay_unknown': []})
        r['differing'] += ['%s:%s' % (db, x) for x in v['differing']]; r['reads'] += ['%s:%s' % (db, x) for x in v['reads']]
        r['why'].update({'%s:%s' % (db, x): w for x, w in v['why'].items()}); r['writers'] |= set(v['writers'])
        r['replay_unknown'] += ['%s:%s' % (db, x) for x in v.get('replay_unknown', [])]
for r in res.values(): r['replay_s'] = round(sum(dur.get(x, 0) for x in r['writers']), 1); r['writers'] = sorted(r['writers'])
base = {int(k): bool(v.get('provable')) for k, v in cuts.items()}
def S(prov):
    r = scan.largest(times, {k: {'provable': v} for k, v in prov.items()}, {}, []); return sum(prov.values()), r['S'], round(r['longest'], 1)
i_ = {k: base[k] or (k in res and not res[k]['reads']) for k in base}
seqonly = [k for k in res if res[k]['reads'] and all(x.endswith('_seq') for x in res[k]['reads'])]
ii = dict(i_)
for k in seqonly: ii[k] = True
iii = dict(ii); acc = sorted(k for k, v in ii.items() if v)
for k in sorted(res):
    if ii[k] or res[k]['replay_unknown']: continue
    nxt = min([x for x in acc if x > k] + [max(base) + 1])
    sl = sum(dur.get(x, 0) for x in range(k, nxt))
    if res[k]['replay_s'] + sl <= 2 * sl: iii[k] = True
print('cuts judged: %d; e1-clear: %s; sequences-only: %s; replay unknown: %d' % (len(res), sorted(k for k in res if not res[k]['reads']), sorted(seqonly), sum(1 for r in res.values() if r['replay_unknown'])))
for lab, pr in (('(i) e1 alone', i_), ('(ii) + b-seq (%d sequences-only cuts)' % len(seqonly), ii), ('(iii) + b-rows', iii)):
    n_, s_, lg = S(pr); print('%s: provable cuts %d, S %d, longest %s s' % (lab, n_, s_, lg))
json.dump({'cuts': {str(k): v for k, v in res.items()}}, open(OUT, 'w'))
