# merge.py OUT : the job's per-test result of one prototype run (OUT/merged.json: {file: {test: status}}), from the
# lane that ran each PROVEN file, from PSR for the chain, from WJ for every file when the job went to WJ.
# A file-level error (the file failed before or outside its tests) is the test "(file)" with status failed.
import json, sys
O = sys.argv[1]
def tests(path):
    try: d = json.load(open(path))
    except (OSError, ValueError): return None
    out = {}
    for r in d.get('testResults', []):
        f = r['name'].split('/apps/api/', 1)[-1]; t = {a['fullName']: a['status'] for a in r.get('assertionResults', [])}
        if r.get('status') == 'failed' and not any(v == 'failed' for v in t.values()): t['(file)'] = 'failed'
        out[f] = t
    return out
# Triangle review round 2, patch 2: a missing next.txt (decide_m crashed) means wj; on wj only rec/wj/results.json is
# read (the orders-differ and dead-lane paths write no decision.json, plan.json or keys.json); those load in the lane
# branch only.
try: nxt = open(O + '/next.txt').read().split() or ['wj']
except OSError: nxt = ['wj']
merged, src = {}, {}
if nxt[0] == 'wj':
    merged = tests(O + '/rec/wj/results.json') or {}; src = {f: 'wj' for f in merged}
else:
    dec = json.load(open(O + '/decision.json'))
    keys = json.load(open(O + '/rec/keys.json')); inv = {v: k.split('/apps/api/', 1)[-1] for k, v in keys.items()}
    plan = json.load(open(O + '/rec/plan.json'))
    unp = set(nxt[1:]) if nxt[0] == 'psr' else set()
    psr = tests(O + '/rec/psr/results.json') or {} if unp else {}
    for l, ks in plan['lanes'].items():
        lane = tests('%s/rec/%s/results.json' % (O, l)) or {}
        for k in ks.split():
            if k.startswith('O'): continue   # M2 overlap run: its result is dropped
            f = inv[k]
            if k in unp: merged[f] = psr.get(f, {'(file)': 'missing'}); src[f] = 'psr'
            else: merged[f] = lane.get(f, {'(file)': 'missing'}); src[f] = 'lane %s' % l
json.dump(merged, open(O + '/merged.json', 'w'), indent=0, sort_keys=True)
json.dump(src, open(O + '/merged-sources.json', 'w'), indent=0, sort_keys=True)
print('merged: %d files, %d tests, from %s' % (len(merged), sum(len(t) for t in merged.values()), dict(__import__('collections').Counter(v.split()[0] for v in src.values()))))
