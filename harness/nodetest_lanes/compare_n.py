# compare_n.py SERIAL_DIRS... -- RUN_DIRS... : per step, every test's result in each run against the pinned serial runs
# (measurement, from M0's compare.py). A difference: a test with the same result in every serial run and another result
# (or "missing") in a run; tests whose serial results disagree are listed as unstable, not compared.
# A run directory is either a serial.sh output (OUT/<step>.jsonl, OUT/rls.log) or a run_job.sh output: steps 1 and 5
# from OUT/<step>.jsonl (the engine on the machine), steps s2, s3, s4 and rls from OUT/<step>/merged.json (the job's
# result: lanes or WJ, merge.py) and, as a diagnostic, from the raw lane results (every file of a slice as its lane ran
# it, the M2 overlap runs left out): OUT/<step>/rec/<lane>/results.jsonl.
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tests
STEPS = ['s1', 's2', 'rls', 's3', 's4', 's5']
CWD = {'s1': '/root/h/src/github-app', 's2': '/root/h/src/github-app', 's3': '/root/h/src/infra/github-app', 's4': '/root/h/src/deploy',
       's5': '/root/h/src', 'rls': '/root/h/src'}
def flat(m): return {t: s for f, ts in m.items() for t, s in ts.items() if t != '(file error)'} | {f + ' (file error)': 'failed' for f, ts in m.items() if ts.get('(file error)') == 'failed' or ts.get('(file)') == 'failed'}
def serial_step(d, k):
    if k == 'rls': return flat(tests.rls(d + '/rls.log'))
    return flat(tests.nt(d + '/%s.jsonl' % k, CWD[k]))
def run_step(d, k, raw=False):
    if not os.path.isdir('%s/%s' % (d, k)): return serial_step(d, k)
    if not raw:
        try: m = json.load(open('%s/%s/merged.json' % (d, k)))
        except (OSError, ValueError): return {}
        out = {}
        for f, ts in m.items():
            for t, s in ts.items():
                if t in ('(file)',): out[os.path.relpath(f, CWD[k]) + ' (file error)'] = s
                else: out[t] = s
        return out
    if k == 'rls': return flat(tests.rls('%s/%s/rec/1/console.txt' % (d, k)))
    plan = json.load(open('%s/%s/rec/plan.json' % (d, k))); keys = json.load(open('%s/%s/rec/keys.json' % (d, k)))
    inv = {v: os.path.relpath(p, CWD[k]) for p, v in keys.items()}
    out = {}
    for l, ks in plan['lanes'].items():
        mine = {inv[x] for x in ks.split() if not x.startswith('O')}
        r = tests.nt('%s/%s/rec/%s/results.jsonl' % (d, k, l), CWD[k])
        for f in mine: out.update(flat({f: r.get(f, {'(file error)': 'failed'})}))
    return out
if __name__ == '__main__':
    a = sys.argv[1:]; S = a[:a.index('--')]; R = [x for x in a[a.index('--') + 1:] if not x.startswith('--')]; raw = '--raw' in a
    for k in STEPS:
        ser = [serial_step(d, k) for d in S]; runs = [run_step(d, k, raw) for d in R]
        allk = set().union(*ser); stable = {t for t in allk if len({s.get(t, 'missing') for s in ser}) == 1}
        diff = []
        for t in sorted(stable):
            ref = ser[0].get(t, 'missing'); got = [r.get(t, 'missing') for r in runs]
            if any(g != ref for g in got): diff.append((t, ref, got))
        extra = sorted(set().union(*runs) - allk)
        print('%s: tests compared %d (same result in every serial run); unstable in serial %d; only in a run %d; differences %d' % (
            k, len(stable), len(allk - stable), len(extra), len(diff)))
        for t, ref, got in diff: print('  DIFF %s: serial %s, runs %s' % (t, ref, ' '.join(got)))
        for t in sorted(allk - stable): print('  UNSTABLE-IN-SERIAL %s: %s' % (t, ' '.join(s.get(t, 'missing') for s in ser)))
        for t in extra: print('  ONLY-IN-RUN %s' % t)
