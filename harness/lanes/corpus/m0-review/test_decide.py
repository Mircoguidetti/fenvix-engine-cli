# test_decide.py PROTO_DIR RUN_DIR : D8. Completes the synthetic run of test_analyze.py's arrow_in_reason scenario with
# the files decide_m.py reads (each lane's results.json with every file passed, console.txt, the _handed hashes equal to
# the pre hold's, a held boundary.json) and runs decide_m.py. The bar: F1 is UNPROVEN in analyze_m (it read F0's /tmp/x),
# so the decision must be WJ and decision.json must not say F1 PROVEN.
import json, os, subprocess, sys
P, D = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
O = D + '/out'; os.makedirs(O, exist_ok=True); os.makedirs(D + '/files', exist_ok=True)
fs = [D + '/files/f0.test.mjs', D + '/files/f1.test.mjs']
for f in fs: open(f, 'w').write("it('x', () => {})\n")
json.dump({fs[0]: 'F0', fs[1]: 'F1'}, open(D + '/keys.json', 'w'))
for l, k in ((1, 'F0'), (2, 'F1')):
    S = '%s/%d' % (D, l)
    (open(S + '/order', 'w').write(''.join(f + '\n' for f in fs)) if os.environ.get('BASEORDER') else json.dump(fs, open(S + '/order', 'w')))   # 84942cf: N/order is text
    json.dump({'testResults': [{'name': fs[l - 1], 'status': 'passed'}]}, open(S + '/results.json', 'w'))
    open(S + '/console.txt', 'w').write('ok\n')
    for h in ('pre', k): open('%s/_handed-%s' % (S, h), 'w').write('h\n')
json.dump([{'slice': 2, 'first': 'F1', 'held': True, 'why': ''}], open(O + '/boundary.json', 'w'))
r = subprocess.run([sys.executable, P + '/decide_m.py', D, O], capture_output=True, text=True)
print(r.stdout[-1500:], r.stderr[-800:])
an = open(D + '/analyze_m.txt').read()
print('analyze_m says:', [x for x in an.splitlines() if x.startswith('F1 lane')][0][:160])
v = json.load(open(O + '/decision.json'))['verdict']['F1']; nxt = open(O + '/next.txt').read().split()[0]
print('decide_m verdict F1 =', v, '| next =', nxt)
assert v[0] == 'UNPROVEN' and nxt == 'wj', 'FAIL: decide_m reads F1 as PROVEN and decides "%s" (false green)' % nxt
