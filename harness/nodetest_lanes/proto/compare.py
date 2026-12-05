# compare.py --serial S1 S2 S3 --proto P1 P2 P3 [--lanes] : BUILD step 4's comparison, test by test.
# Serial dirs hold results.json (Vitest JSON); prototype dirs hold merged.json (the job's result, merge.py).
# A difference: a test with the same result in every serial run and a different result in at least one prototype run
# (a test missing from a run counts as the result "missing"). Tests whose serial results disagree are unstable on their
# own and are listed, not compared. --lanes compares the raw lane results instead (rec/N/results.json, every file as
# the lane ran it, PROVEN or not): a diagnostic of what the lanes alone would have reported, never the job's result.
import json, sys, glob, os
a = sys.argv[1:]; S = a[a.index('--serial') + 1:a.index('--proto')]; P = [x for x in a[a.index('--proto') + 1:] if not x.startswith('--')]
lanes_mode = '--lanes' in a
def vt(path):
    d = json.load(open(path)); out = {}
    for r in d.get('testResults', []):
        f = r['name'].split('/apps/api/', 1)[-1]; t = {a['fullName']: a['status'] for a in r.get('assertionResults', [])}
        if r.get('status') == 'failed' and not any(v == 'failed' for v in t.values()): t['(file)'] = 'failed'
        out[f] = t
    return out
def flat(m): return {(f, t): s for f, ts in m.items() for t, s in ts.items()}
ser = [flat(vt(d + '/results.json')) for d in S]
if lanes_mode:
    pro = []
    for d in P:
        m = {}
        for r in glob.glob(d + '/rec/[0-9]*/results.json'): m.update(vt(r))
        pro.append(flat(m))
else:
    # a dir with merged.json is a prototype run (the job's result); without it, a serial run of another arm (results.json)
    pro = [flat(json.load(open(d + '/merged.json'))) if os.path.exists(d + '/merged.json') else flat(vt(d + '/results.json')) for d in P]
allk = set().union(*ser)
stable = {k for k in allk if len({s.get(k, 'missing') for s in ser}) == 1}
unstable = sorted(allk - stable)
diff = []
for k in sorted(stable):
    ref = ser[0].get(k, 'missing'); got = [p.get(k, 'missing') for p in pro]
    if any(g != ref for g in got): diff.append((k, ref, got))
extra = sorted(set().union(*pro) - allk)
print('serial runs %d, prototype runs %d%s' % (len(S), len(P), ' (raw lane results)' if lanes_mode else ''))
print('tests compared (same result in every serial run): %d; unstable in serial: %d; in a prototype run only: %d' % (len(stable), len(unstable), len(extra)))
print('differences: %d' % len(diff))
for (f, t), ref, got in diff: print('  DIFF %s > %s: serial %s, prototype %s' % (f, t, ref, ' '.join(got)))
for f, t in unstable: print('  UNSTABLE-IN-SERIAL %s > %s: %s' % (f, t, ' '.join(s.get((f, t), 'missing') for s in ser)))
print('files with a difference: ' + ' '.join(sorted({f for (f, t), _, _ in diff})))
