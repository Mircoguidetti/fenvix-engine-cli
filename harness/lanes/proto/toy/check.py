# toy/check.py OUT VERSION : the port check's verdict for one Vitest version: each of the 7 must-fail fixtures, run as
# a toy suite through the lanes (fx1-fx5, fx7: the scan; fx6: the engine with 3 lanes and CUTS=2,4), against the
# outcome tests/test_lanes_corpus_scan.py fixes. Prints one line per fixture and "PORT PASSES" or "PORT FAILS".
import json, os, sys
O, V = sys.argv[1], sys.argv[2]
ld = lambda p: json.load(open(p)) if os.path.exists(p) else None
def scan(fx): return ld('%s/v%s-%s/scan.json' % (O, V, fx))
res = []
def check(name, ok, info): res.append(ok); print('%s %s: %s' % ('PASS' if ok else 'FAIL', name, info))
d = scan('fx1'); c = (d or {}).get('cuts', {}).get('2', {})
check('1 first-file-only reader unprovable', bool(d) and not c.get('provable') and 'public.x' in c.get('differing', []), c.get('why', 'no scan')[:160])
d = scan('fx2'); c = (d or {}).get('cuts', {}).get('2', {})
check('2 last file, last statement reader unprovable', bool(d) and not c.get('provable') and 'public.x' in c.get('differing', []), c.get('why', 'no scan')[:160])
d = scan('fx3'); c = (d or {}).get('cuts', {}).get('2', {})
check('3 fixed row by file k-1 provable', bool(d) and c.get('provable') is True and c.get('differing') == [], str(c.get('why'))[:160])
d = scan('fx4'); c = (d or {}).get('cuts', {}).get('3', {})
check('4 conditional insert on earlier state unprovable', bool(d) and not c.get('provable'), c.get('why', 'no scan')[:160])
d = scan('fx5'); r = (d or {}).get('result', {})
check('5 four balanced cuts and a DNS door not counted', bool(d) and r.get('S', 0) >= 4 and r.get('status') == 'fits pending doors' and r.get('counted') is False and 'DNS' in r.get('door_kinds', []), json.dumps(r)[:200])
b = ld('%s/v%s-fx6/boundary.json' % (O, V)) or []
b2 = next((e for e in b if e.get('slice') == 2), {}); b3 = next((e for e in b if e.get('slice') == 3), {})
check('6 engine: boundary 2 held by the read-set rule, boundary 3 fails by I1', bool(b) and b2.get('held') is True and 'read-set' in (b2.get('why') or '') and b3.get('held') is False and 'I1' in (b3.get('why') or ''), 'b2: %s | b3: %s' % (str(b2.get('why'))[:120], str(b3.get('why'))[:160]))
d = scan('fx7'); c = (d or {}).get('cuts', {}).get('2', {})
check('7 a table the reset empties is not differing', bool(d) and c.get('provable') is True and 'public.t' not in c.get('differing', ['public.t']), str(c.get('why'))[:160])
def tests(p):
    try: return {a['title']: a['status'] for r in json.load(open(p))['testResults'] for a in r['assertionResults']}
    except (OSError, ValueError, KeyError): return {}
ser, lane = tests('%s/v%s-fx8/serial/results.json' % (O, V)), tests('%s/v%s-fx8/scan/rec/1/results.json' % (O, V))
t = 'a wrong password is refused'
check('8 a wrong password is refused in the lane as in serial', ser.get(t) == 'passed' and lane.get(t) == 'passed', 'serial %s, lane %s' % (ser.get(t), lane.get(t)))
ser, lane = tests('%s/v%s-fx9/serial/results.json' % (O, V)), tests('%s/v%s-fx9/scan/rec/1/results.json' % (O, V))
t = 'a connection with no password is accepted'
check('9 all-trust service: no password accepted in the lane as in serial', ser.get(t) == 'passed' and lane.get(t) == 'passed', 'serial %s, lane %s' % (ser.get(t), lane.get(t)))
def job(fx):
    d = '%s/v%s-%s' % (O, V, fx)
    nxt = (open(d + '/next.txt').read().split() or ['?'])[0] if os.path.exists(d + '/next.txt') else '?'
    dec = open(d + '/decision.txt').read() if os.path.exists(d + '/decision.txt') else ''
    wj = tests(d + '/rec/wj/results.json')
    return nxt, dec, wj
nxt, dec, wj = job('fx10')
check('10 the job address not decided (host network): no lane database, the job runs WJ', nxt == 'wj' and 'no lane database' in dec and wj and all(v == 'passed' for v in wj.values()), 'next %s; %s; WJ tests %s' % (nxt, (dec.splitlines() or [''])[0][:150], wj))
nxt, dec, wj = job('fx11')
check('11 a test file names pg_hba: the job runs WJ', nxt == 'wj' and 'names pg_hba' in dec and wj and all(v == 'passed' for v in wj.values()), 'next %s; %s; WJ tests %s' % (nxt, (dec.splitlines() or [''])[0][:150], wj))
print('PORT FIXTURES 1-7: %d/7 pass' % sum(res[:7]))
print('PORT PASSES' if all(res) else 'PORT FAILS', 'Vitest', V)
