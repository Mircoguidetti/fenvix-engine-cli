# compare.py --serial S1 S2 S3 --proto P1 P2 P3 : differences against serial, BUILD step 4's definition.
# Each S is a serial run dir (rekey_serial.sh: results.json). Each P is a proto_run.sh dir: the result the prototype
# reports for a file is WJ's (P/wj/results.json) when the job went to WJ, else PSR's for the files PSR ran, else the
# lane's. A test key is (file path relative to apps/api, the test's full name). A difference is a test with the same
# result in the 3 serial runs and a different result (or no result) in at least one prototype run. Prints the
# table and a JSON summary; the 10-more-serial-runs check of each difference is a separate step (stability.sh).
import json, os, sys

def load(path, root_mark='/apps/api/'):
    out = {}
    try: data = json.load(open(path))
    except (OSError, ValueError): return None
    for f in data.get('testResults', []):
        name = f['name'].split(root_mark, 1)[-1]
        if not f.get('assertionResults'):   # a file that failed to load: one pseudo-test for the file
            out[(name, '(file)')] = f.get('status')
        for t in f.get('assertionResults', []):
            out[(name, ' > '.join(t.get('ancestorTitles', []) + [t['title']]))] = t['status']
    return out

def proto_results(d):
    if os.path.exists(d + '/wj/results.json'): return load(d + '/wj/results.json'), 'WJ'
    res = {}
    for f in sorted(os.listdir(d)):
        if f.startswith('lane') and f.endswith('-results.json'): res.update(load(d + '/' + f) or {})
    src = 'lanes'
    if os.path.exists(d + '/psr-results.json'):
        psr = load(d + '/psr-results.json') or {}
        files = {k[0] for k in psr}
        res = {k: v for k, v in res.items() if k[0] not in files}; res.update(psr); src = 'lanes+PSR'
    return res, src

args = sys.argv[1:]; S = args[args.index('--serial') + 1:args.index('--proto')]; P = args[args.index('--proto') + 1:]
ser = [load(s + '/results.json') for s in S]; pro = [proto_results(p) for p in P]
keys = set().union(*[set(x) for x in ser])
stable = {k for k in keys if len({s.get(k) for s in ser}) == 1}
diffs = []
for k in sorted(stable):
    ref = ser[0][k]
    got = [p[0].get(k, '(missing)') for p in pro]
    if any(g != ref for g in got): diffs.append((k, ref, got))
unstable_serial = sorted(keys - stable)
print('serial runs %d, prototype runs %d (%s)' % (len(S), len(P), ', '.join(p[1] for p in pro)))
print('tests compared (same result in every serial run): %d of %d; serial-unstable: %d' % (len(stable), len(keys), len(unstable_serial)))
for k in unstable_serial: print('  serial-unstable:', k[0], '|', k[1], [s.get(k) for s in ser])
print('differences: %d' % len(diffs))
for k, ref, got in diffs: print('  DIFF %s | %s | serial %s | prototype %s' % (k[0], k[1], ref, got))
extra = sorted(set().union(*[set(p[0]) for p in pro]) - keys)
if extra: print('tests in a prototype run and in no serial run: %d (e.g. %s)' % (len(extra), extra[:3]))
json.dump({'compared': len(stable), 'total': len(keys), 'serial_unstable': [list(k) for k in unstable_serial],
           'differences': [[k[0], k[1], ref, got] for k, ref, got in diffs], 'sources': [p[1] for p in pro]},
          open(os.environ.get('COMPARE_OUT', '/dev/null'), 'w'), indent=1)
