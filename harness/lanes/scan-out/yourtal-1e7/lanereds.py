# (copied from yourtal-5fc; a red file absent from both lanes' results.json is printed, not counted)
# lanereds.py OUT : one line per file red in its lane (decision.json "red"): lane result, the WJ lane's result for the
# same file, the file's door kinds and the first failure message (yourtal probe on 5fc18d821)
import json, re, sys, collections as C
O = sys.argv[1]; d = json.load(open(O + '/decision.json')); v = d['verdict']
def res(p):
    r = {}
    for t in json.load(open(p))['testResults']:
        a = t.get('assertionResults') or []
        c = C.Counter(x['status'] for x in a)
        msg = next((m for x in a for m in (x.get('failureMessages') or [])), t.get('message') or '')
        r[t['name']] = (t['status'], len(a), c['failed'], c['passed'], c['skipped'] + c['pending'] + c['todo'], msg.split('\n')[0][:140])
    return r
L = {1: res(O + '/rec/1/results.json'), 2: res(O + '/rec/2/results.json')}; W = res(O + '/rec/wj/results.json')
keys = json.load(open(O + '/rec/keys.json')) if isinstance(json.load(open(O + '/rec/keys.json')), dict) else None
_o = open(O + '/rec/1/order').read().strip()
order = json.loads(_o) if _o.startswith('[') else [l.strip() for l in _o.splitlines()]   # 1e76c87: rec/1/order is one JSON list
def kinds(s):
    k = []
    for m in re.finditer(r'job-start port (\d+)', s): k.append({'26379': 'Valkey 26379', '26592': 'Cerbos 26592', '26900': 'RustFS 26900'}.get(m.group(1), m.group(1)))
    for m in re.finditer(r'loopback 127\.0\.0\.1:(\d+)', s): k.append('own lane database %s (R9-1)' % m.group(1) if m.group(1).startswith('1543') else 'loopback %s (R9-1)' % m.group(1))
    if 'proxy.sock' in s: k.append('proxy.sock')
    if ' wrote ' in s: k.append('cross-lane writes (lane-private paths)')
    return ', '.join(sorted(set(k))) or '-'
tot = C.Counter(); fr = 0
for key in d['red']:
    i = int(key[1:]) if key[1:].isdigit() else None
    if i is None: continue
    f = order[i]; ln = 1 if f in L[1] and i < 134 else 2
    lr = L[ln].get(f) or L[3 - ln].get(f); wr = W.get(f)
    if lr is None: print("%s | %s | not in either lane's results.json" % (key, f)); continue
    falsered = (lr[2] + lr[4]) if (wr and wr[0] == 'passed') else 0
    tot['files'] += 1; tot['lane_failed_tests'] += lr[2]; tot['lane_skipped_tests'] += lr[4]; tot['wj_passed_files'] += bool(wr and wr[0] == 'passed'); fr += falsered
    print('%s | lane %d | %s | lane %s (%d tests: %d failed, %d skipped) | WJ %s | %s | %s' % (key, ln, f.split('/apps/api/')[-1], lr[0], lr[1], lr[2], lr[4], wr[0] if wr else 'absent', kinds(v[key][1]), lr[5]))
print('TOTAL', dict(tot), 'tests failed or skipped in the lane in files WJ passed:', fr)
print('WJ files', C.Counter(x[0] for x in W.values()), 'WJ tests failed', sum(x[2] for x in W.values()), 'passed', sum(x[3] for x in W.values()), 'skipped', sum(x[4] for x in W.values()))
