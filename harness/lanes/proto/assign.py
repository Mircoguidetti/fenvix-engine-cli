# assign.py LANES_DIR API_DIR L [P NEXT] : the engine's step at the pre hold (Step 0 prototype).
# Pass 1 (no P): every lane's runner wrote the serial order it computed (Vitest's own shard and sort) to N/order; they
# must be equal (R7-2: the same command line gives the same list), else no lane gets an assignment (assign files are
# written empty, so every lane runs every file, and decide.py sends the job to WJ). The keys are F<position in serial
# order>. Files go to lanes by longest-processing-time first on the durations in Vitest's own results cache at job
# start (API_DIR/node_modules/.vite/vitest/results.json), round robin without it; each lane keeps serial order.
# Writes LANES_DIR/keys.json, LANES_DIR/N/assign, LANES_DIR/plan.json (the analysis input).
# PSR/WJ (P given): lane P's order must equal pass 1's; PSR's list is the chain (NEXT lines after the first, keys);
# WJ gets an empty assign (no lane file: every file runs).
import json, os, sys
D, api, L = sys.argv[1], sys.argv[2], int(sys.argv[3])
if len(sys.argv) > 4:
    P = sys.argv[4]; order = open('%s/%s/order' % (D, P)).read().split('\n')[:-1]
    keys = json.load(open(D + '/keys.json')); same = list(keys) == order
    print('lane %s order equal to pass 1: %s' % (P, same))
    chain = []
    if len(sys.argv) > 5:
        inv = {v: k for k, v in keys.items()}
        chain = [inv[k] for k in open(sys.argv[5]).read().split()[1:]]
        print('PSR chain: %d files' % len(chain))
    open('%s/%s/assign' % (D, P), 'w').write(''.join(f + '\n' for f in chain))
    sys.exit(0 if same else 1)
orders = {n: open('%s/%d/order' % (D, n)).read().split('\n')[:-1] if os.path.exists('%s/%d/order' % (D, n)) else None for n in range(1, L + 1)}
order = orders[1]
ok = order is not None and all(o == order for o in orders.values())
print('orders equal across lanes: %s (%s files)' % (ok, len(order) if order else 'none'))
if not ok:
    json.dump({}, open(D + '/keys.json', 'w'))
    for n in orders: open('%s/%d/assign' % (D, n), 'w').write('')
    open(D + '/orders-differ', 'w').write('1'); sys.exit(1)
keys = {f: 'F%d' % i for i, f in enumerate(order)}
json.dump(keys, open(D + '/keys.json', 'w'))
dur = {}
try:
    for k, v in json.load(open(api + '/node_modules/.vite/vitest/results.json'))['results']:
        dur[os.path.join(api, k.split(':', 1)[1])] = v.get('duration') or 0
except (OSError, ValueError, KeyError): pass
lanes = {n: [] for n in range(1, L + 1)}; load = {n: 0.0 for n in lanes}
if dur:
    for f in sorted(order, key=lambda f: -dur.get(f, 0)):
        n = min(lanes, key=lambda n: (load[n], n)); lanes[n].append(f); load[n] += dur.get(f, 0)
    print('assignment: LPT on the job-start Vitest results cache (%d of %d files have a duration)' % (sum(f in dur for f in order), len(order)))
else:
    for i, f in enumerate(order): lanes[i % L + 1].append(f)
    print('assignment: round robin (no Vitest results cache at job start)')
for n in lanes:
    lanes[n].sort(key=order.index)
    print('lane %d: %d files, %.1f s by the cache' % (n, len(lanes[n]), load[n] / 1000))
plan = {'order': ' '.join(keys[f] for f in order), 'lanes': {str(n): ' '.join(keys[f] for f in fs) for n, fs in lanes.items()},
        'serial': None, 'db_ports': [5432], 'config': {'custom_reporter': False, 'teardown': True}}
json.dump(plan, open(D + '/plan.json', 'w'))
for n, fs in lanes.items(): open('%s/%d/assign' % (D, n), 'w').write(''.join(f + '\n' for f in fs))
