# assign_m.py LANES_DIR API_DIR L : the engine's step at the pre hold under the method change (trip section 5, M1, M2).
# Every lane's runner wrote the serial order it computed to N/order; they must be equal (R7-2), else every assign file is
# empty and decide sends the job to WJ (as assign.py).
# M1: the lanes take contiguous slices of the serial order, balanced by the duration cache (linear partition minimising
# the longest slice; Vitest's own results cache at job start; equal weights without it).
# M2 overlap: lane i > 1 first runs the last file of slice i-1, under the key O<key> in that lane (its own key map,
# N/keys.json). Writes LANES_DIR/keys.json (path -> F<serial position>), N/keys.json, N/assign (the lane file: the
# overlap file, then the slice, in serial order), LANES_DIR/plan.json (the analysis input: overlap keys sit in serial
# order just before the slice they open) and LANES_DIR/slices.json (per slice: keys, first file, overlap key).
# OVERLAP=0 (P5's "without the overlap" arm) gives no overlap runs.
# SERIAL2=1 (the determinism probe, cap probe harness): every lane gets the full serial order (see below).
import json, os, sys
D, api, L = sys.argv[1], sys.argv[2], int(sys.argv[3])
OVERLAP = os.environ.get('OVERLAP', '1') != '0'
orders = {n: json.load(open('%s/%d/order' % (D, n))) if os.path.exists('%s/%d/order' % (D, n)) else None for n in range(1, L + 1)}   # newline-path fix: N/order is a JSON array
order = orders[1]
ok = order is not None and all(o == order for o in orders.values())
print('orders equal across lanes: %s (%s files)' % (ok, len(order) if order else 'none'))
if not ok:
    json.dump({}, open(D + '/keys.json', 'w'))
    for n in orders: open('%s/%d/assign' % (D, n), 'w').write(''); json.dump({}, open('%s/%d/keys.json' % (D, n), 'w'))
    open(D + '/orders-differ', 'w').write('1'); sys.exit(1)
keys = {f: 'F%d' % i for i, f in enumerate(order)}
json.dump(keys, open(D + '/keys.json', 'w'))
if os.environ.get('SERIAL2') == '1':   # the determinism probe (cap probe harness, patch P1): every lane runs the full serial
    # order from the same C1 copy, under the job's keys, with no overlap; one slice, so no verification lane
    for n_ in orders:
        json.dump(keys, open('%s/%d/keys.json' % (D, n_), 'w'))
        open('%s/%d/assign' % (D, n_), 'w').write(''.join(f + '\n' for f in order))
        print('lane %d: the full serial order, %s..%s (%d files) (SERIAL2=1)' % (n_, keys[order[0]], keys[order[-1]], len(order)))
    allk = ' '.join(keys[f] for f in order)
    json.dump({'order': allk, 'lanes': {str(n_): allk for n_ in orders}, 'serial': None, 'serial2': True,
               'db_ports': [int(os.environ.get('JOBPGPORT', '5432'))], 'config': {'custom_reporter': False, 'teardown': True}}, open(D + '/plan.json', 'w'))
    json.dump([{'slice': 1, 'keys': allk.split(), 'first': keys[order[0]], 'first_path': order[0], 'overlap': None, 'prev_last': None}],
              open(D + '/slices.json', 'w'), indent=1)
    sys.exit(0)
dur = {}
try:
    for k, v in json.load(open(api + '/node_modules/.vite/vitest/results.json'))['results']:
        dur[os.path.join(api, k.split(':', 1)[1])] = v.get('duration') or 0
except (OSError, ValueError, KeyError): pass
if not any(f in dur for f in order): dur = {}   # a cache that knows none of these files: equal weights
w = [dur.get(f, 0) if dur else 1 for f in order]
n = len(order); L = min(L, n)
# linear partition: best[j][k] = smallest possible longest slice for the first j files in k slices
pre = [0]
for x in w: pre.append(pre[-1] + x)
INF = float('inf')
best = [[INF] * (L + 1) for _ in range(n + 1)]; cut = [[0] * (L + 1) for _ in range(n + 1)]
best[0][0] = 0
for k in range(1, L + 1):
    for j in range(1, n + 1):
        for i in range(k - 1, j):
            c = max(best[i][k - 1], pre[j] - pre[i])
            if c < best[j][k]: best[j][k] = c; cut[j][k] = i
bounds = []; j = n
for k in range(L, 0, -1):
    i = cut[j][k]; bounds.append((i, j)); j = i
bounds.reverse()
if os.environ.get('CUTS'):   # Probe Q: P7's split, fixed (the duration cache is gone after the clean checkout)
    c = [0] + [int(x) for x in os.environ['CUTS'].split(',')] + [n]; bounds = list(zip(c, c[1:]))
    print('assignment: cuts fixed at %s (CUTS)' % os.environ['CUTS'])
slices = [order[a:b] for a, b in bounds]
print('assignment: contiguous slices, linear partition on %s' % ('the job-start Vitest results cache (%d of %d files have a duration)' % (sum(f in dur for f in order), n) if dur else 'equal weights (no results cache at job start)'))
plan_order = []; lanes = {}; meta = []
for s_i, sl in enumerate(slices, 1):
    lane_keys = dict(keys); lane_files = list(sl); ov = None
    if s_i > 1 and OVERLAP:
        x = slices[s_i - 2][-1]; ov = 'O' + keys[x]; lane_keys[x] = ov; lane_files = [x] + lane_files
        plan_order.append(ov)
    plan_order += [keys[f] for f in sl]
    lanes[s_i] = [lane_keys[f] for f in lane_files]
    json.dump(lane_keys, open('%s/%d/keys.json' % (D, s_i), 'w'))
    open('%s/%d/assign' % (D, s_i), 'w').write(''.join(f + '\n' for f in lane_files))
    tot = sum(w[order.index(f)] for f in sl)
    meta.append({'slice': s_i, 'keys': [keys[f] for f in sl], 'first': keys[sl[0]], 'first_path': sl[0], 'overlap': ov,
                 'prev_last': keys[slices[s_i - 2][-1]] if s_i > 1 else None})
    print('lane %d: slice %d, files %s..%s (%d files, %.1f s by the cache)%s' % (s_i, s_i, keys[sl[0]], keys[sl[-1]], len(sl), tot / 1000 if dur else tot, ', overlap %s first' % ov if ov else ''))
for n_ in range(L + 1, len(orders) + 1):   # more lanes than files: the extra lanes run nothing
    open('%s/%d/assign' % (D, n_), 'w').write(''); json.dump(keys, open('%s/%d/keys.json' % (D, n_), 'w'))
plan = {'order': ' '.join(plan_order), 'lanes': {str(i): ' '.join(ks) for i, ks in lanes.items()}, 'serial': None,
        'db_ports': [int(os.environ.get('JOBPGPORT', '5432'))], 'config': {'custom_reporter': False, 'teardown': True}}
json.dump(plan, open(D + '/plan.json', 'w')); json.dump(meta, open(D + '/slices.json', 'w'), indent=1)
