# scan_e1.py LANES OUT pass1|candidates|pass2 : e1 on every cut of the provability scan (E1; work order step 3 and 4),
# run by run_m.sh while the lanes and the scratch server exist (E1_SCRATCH).
#   pass1       cut k (1..n-1): the serial lane's dump at k's reset hold (the side the slice from k must not observe)
#               against fresh-at-k's (f<k>), judged by e1 over the serial lane's statements from the hold after file k-1
#               to the job's end (I1: an item that differs at a held cut stays unread by every later slice). A cut whose
#               fingerprints are equal holds as before; any other failure (bytes, doors, a hold over its bound) stands.
#   candidates  b-rows (R2-3, R2-15, R2-16): a cut whose residual has rows gets its writers, the files whose dumps first
#               hold a READ row (the serial lane's dump at every hold; scan-b rl4's method); a READ item whose writer is
#               not found (a sequence, a catalog item, a row in no earlier dump) makes the replay cost unknown: not
#               admitted. Writes OUT/brows-assign/<k> (the replay lane's file list: writers, file k-1, file k).
#               A residual of sequences only is not replayed (b-seq is not built, R2-16): the serial path.
#   pass2       cut k again, the fresh side from its replay lane (f<k>b): the cut is fingerprinted again (P2-B1 holds
#               by construction here: every scan cut has its own lane, judged against the serial lane).
# OUT/e1cuts.json: {k: {pass1: verdict, writers, replay_s, admitted, why_not, pass2: verdict}}.
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import boundary, readset, readset_e1  # noqa: E402

D, O, MODE = sys.argv[1:4]
keys = json.load(open(D + '/keys.json')); inv = {v: p for p, v in keys.items()}; n = len(keys)
DB = os.environ.get('READSET_DB', 'rekey_test'); SC = json.loads(os.environ['E1_SCRATCH'])
A = D + '/1'
OUTF = O + '/e1cuts.json'
res = json.load(open(OUTF)) if os.path.exists(OUTF) else {}
rd = lambda p: open(p).read() if os.path.exists(p) else None
ld = lambda p: json.load(open(p)) if os.path.exists(p) else None


def judge(k, F):
    key = 'F%d' % k
    a, b = rd('%s/rfp-%s.txt' % (F, key)), rd('%s/rfp-%s.txt' % (A, key))
    if not a or not b: return {'held': False, 'why': 'a side did not reach the reset hold of %s' % key, 'items': []}
    held, why = boundary.judge(a, b, ld('%s/rbytes-%s.json' % (F, key)), ld('%s/rbytes-%s.json' % (A, key)), [])
    if held: return {'held': True, 'why': 'fingerprints equal', 'items': []}
    t0 = boundary.holdtime(A, 'F%d' % (k - 1))
    cut = {'k': k, 'dbs': [DB], 'end_dump': '%s/fdump-%s' % (A, key), 'start_dump': '%s/fdump-%s' % (F, key), 'scratch': SC,
           'slices': [{'slice': k, 'log': A + '/pg.json', 'dbnames': [DB], 't0': t0, 'before': ld('%s/stats-F%d.json' % (A, k - 1)), 'after': ld(A + '/stats-end.json')}]}
    if t0 is None: return {'held': False, 'why': '%s; the hold after F%d has no time (doubt)' % (why, k - 1), 'items': []}
    h2, w2, items = readset.judge_boundary_e1(held, why, cut)
    reads = [i for i in items if i['verdict'] == 'READS']
    kinds = {i['kind'] for i in reads}
    return {'held': h2, 'why': w2, 'items': items, 'residual': 'empty' if not reads else ('sequences' if kinds == {'S'} else 'rows')}


_dumps, _sets = {}, {}
def dset(j, rel, dj):
    if (j, rel) not in _sets: _sets[(j, rel)] = set(dj.get(rel) or [])
    return _sets[(j, rel)]
def dump(path):
    """read_dump once per dump directory (candidates read every hold's dump for every READ row)"""
    if path not in _dumps: _dumps[path] = readset_e1.read_dump(path, [DB])[0] if os.path.isdir(path) else None
    return _dumps[path]


def durations():
    """per-file seconds of the serial lane (its own report)"""
    out = {}
    try:
        for r in json.load(open(A + '/results.json')).get('testResults', []):
            k = keys.get(r['name'])
            if k: out[k] = (r.get('endTime', 0) - r.get('startTime', 0)) / 1000.0
    except (OSError, ValueError): pass
    return out


if MODE == 'pass1':
    for k in range(1, n):
        res[str(k)] = {'pass1': judge(k, '%s/f%d' % (D, k))}
elif MODE == 'candidates':
    dur = durations(); os.makedirs(O + '/brows-assign', exist_ok=True)
    for k in range(1, n):
        r = res.get(str(k)) or {}; v = r.get('pass1') or {}
        if v.get('held') or v.get('residual') != 'rows' or not str(v.get('why', '')).startswith('service fingerprint'):
            continue
        writers, why_not = set(), None
        for it in v.get('items', []):
            if it['verdict'] != 'READS': continue
            if it['kind'] != 'R': why_not = 'READ item %s is not a dumped relation (R2-15: replay cost unknown)' % it['item']; break
            end = dump('%s/fdump-F%d' % (A, k)) or {}
            start = dump('%s/f%d/fdump-F%d' % (D, k, k)) or {}
            rel = next((x for x in end if x[1] == it['item'] or 'public.' + x[1] == it['item']), None)   # the dump names a public relation unqualified (regclass text)
            sset = set(start.get(rel) or []) if rel else set()
            lines = [l for l in (end.get(rel) or []) if l not in sset] if rel else []
            if not lines and not (start.get(rel) if rel else None): why_not = 'no lane-side row of %s to replay (doubt)' % it['item']; break
            for line in lines:
                w = None
                for j in range(0, k + 1):
                    dj = dump('%s/fdump-F%d' % (A, j))
                    if dj is not None and line in dset(j, rel, dj): w = max(j - 1, 0); break
                if w is None: why_not = 'a READ row of %s is in no earlier dump (R2-15: writer not found)' % it['item']; break
                writers.add(w)
            if why_not: break
            if start.get(rel) and set(start.get(rel)) - set(end.get(rel) or []):
                why_not = '%s has fresh-only rows: a replay adds rows, it removes none (not admitted)' % it['item']; break
        r['writers'] = sorted(writers); r['replay_s'] = round(sum(dur.get('F%d' % w, 0) for w in writers), 1)
        r['admitted'] = why_not is None; r['why_not'] = why_not
        if why_not is None:
            files = sorted(set(writers) | {k - 1, k})
            open('%s/brows-assign/%d' % (O, k), 'w').write(''.join(inv['F%d' % i] + '\n' for i in files))
        res[str(k)] = r
elif MODE == 'pass2':
    for k in range(1, n):
        r = res.get(str(k)) or {}
        if r.get('admitted') and os.path.isdir('%s/f%db' % (D, k)): r['pass2'] = judge(k, '%s/f%db' % (D, k))
for r in res.values():   # the counters and the full item lists are kept, the scratch spec is not
    for p in ('pass1', 'pass2'):
        if isinstance(r.get(p), dict): r[p]['items'] = r[p].get('items', [])
json.dump(res, open(OUTF, 'w'), indent=1)
print('scan_e1 %s: %d cuts; held %d; candidates %d; pass2 held %d' % (MODE, len(res), sum(1 for r in res.values() if (r.get('pass1') or {}).get('held')),
      sum(1 for r in res.values() if r.get('admitted')), sum(1 for r in res.values() if (r.get('pass2') or {}).get('held'))))
