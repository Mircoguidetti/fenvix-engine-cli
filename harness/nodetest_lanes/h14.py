# h14.py : H-14, the zero-overhead bound per lane count L (ESTIMATED, from MEASURED per-file durations; no new run).
# Per node:test step: each file's duration = the median over serial-1..3 of its file-level test (isolation=process: the
# file's whole process) or of the sum of its top-level tests (isolation=none, s3: the 24-29 s import phase, where Node
# loads every file before the first test, is NOT in a file's duration: see the s3 variants). The step's wall at L lanes =
# the longest contiguous slice of the linear partition into L slices (assign_m.py's partition), never less than its
# longest file. test:rls is one unit (its median). The other commands: their serial medians, as they run today.
import json, os, statistics, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
S = ['/root/h/out/serial-%d' % i for i in (1, 2, 3)]
def med(xs): return statistics.median(xs)
def times():
    t = collections.defaultdict(list)
    for d in S:
        for l in open(d + '/times.txt'):
            c = l.split(); t[c[0]].append(int(c[1]) / 1000)
    return {k: med(v) for k, v in t.items()}
T = times()
def filedur(step):
    per = collections.defaultdict(list)
    for d in S:
        acc = collections.Counter(); cwd = None
        for l in open('%s/%s.jsonl' % (d, step)):
            try: e = json.loads(l)
            except ValueError: continue
            if e.get('ev') == 'reporter:start': cwd = e.get('cwd')
            if e.get('ev') != 'test:complete' or e.get('nesting', 0) != 0 or not e.get('file'): continue
            filelevel = os.path.normpath(os.path.join(cwd, e.get('name', ''))) == os.path.normpath(e['file'])
            if step == 's3' or filelevel: acc[os.path.realpath(e['file'])] += (e.get('duration_ms') or 0) / 1000   # process: the file's own entry only (its suites are inside it)
        for f, v in acc.items(): per[f].append(v)
    return [med(per[f]) for f in sorted(per)]   # node's order: sorted paths
def partition(w, L):
    n = len(w); L = min(L, n); pre = [0]
    for x in w: pre.append(pre[-1] + x)
    INF = float('inf'); best = [[INF] * (L + 1) for _ in range(n + 1)]; best[0][0] = 0
    for k in range(1, L + 1):
        for j in range(1, n + 1):
            for i in range(k - 1, j): best[j][k] = min(best[j][k], max(best[i][k - 1], pre[j] - pre[i]))
    return max(best[n][L], max(w))
F = {s: filedur(s) for s in ('s1', 's2', 's3', 's4', 's5')}
NONLANED = ['prepare', 'gh-typecheck', 'infra-typecheck', 'api-lint', 'build']
nl = sum(T[k] for k in NONLANED)
S3_IMPORT = T['s3'] - sum(F['s3'])   # serial s3 wall minus its tests: the import phase (each lane pays its own part of it)
print('serial medians (MEASURED, this machine): ' + ', '.join('%s %.1f' % (k, T[k]) for k in ['prepare', 'gh-typecheck', 's1', 's2', 'rls', 'infra-typecheck', 's3', 's4', 'api-lint', 'build', 's5']) + '; total %.1f' % sum(T.values()))
print('files: ' + ', '.join('%s %d (longest %.1f s, sum %.1f s)' % (s, len(w), max(w), sum(w)) for s, w in F.items()) + '; s3 import phase %.1f s' % S3_IMPORT)
print('non-laned commands (prepare = the database step, typechecks, api:lint, build): %.1f s' % nl)
print('L | s1 | s2 | rls | s3 (lower: no import) | s3 (upper: whole import per lane) | s4 | s5 | job lower | job upper | core-s lower (L x job)')
for L in (3, 4, 8, 16, 32):
    w = {s: partition(F[s], L) for s in F}
    lo = nl + w['s1'] + w['s2'] + T['rls'] + w['s3'] + w['s4'] + w['s5']
    up = lo + S3_IMPORT
    print('%d | %.1f | %.1f | %.1f | %.1f | %.1f | %.1f | %.1f | %.1f | %.1f | %.0f' % (L, w['s1'], w['s2'], T['rls'], w['s3'], w['s3'] + S3_IMPORT, w['s4'], w['s5'], lo, up, L * lo))
print('floor (L = number of files: every laned step at its longest file): %.1f s' % (nl + sum(max(F[s]) for s in F) + T['rls']))
# The job against GitHub's whole job (255 s DECLARED: checkout, setup-node, install, the lint/check steps, the database
# step, the tests): install and the prepare steps before the database step are not in our span; light-measure's medians
# (claude/light-measure REPORT.md, fenvix-app: install 21.99 s cold, prepare steps 23.06 s of which the database step 11.00)
EXTRA = 21.99 + (23.06 - 11.00)
print('whole job (+ install and the lint/check prepare steps, light-measure MEASURED on its machine: %.1f s):' % EXTRA)
for L in (3, 4, 8, 16, 32):
    w = {s: partition(F[s], L) for s in F}
    lo = nl + w['s1'] + w['s2'] + T['rls'] + w['s3'] + w['s4'] + w['s5'] + EXTRA
    print('  L %d: lower %.1f s, upper %.1f s, core-s lower %.0f' % (L, lo, lo + S3_IMPORT, L * lo))
print('  floor: %.1f s' % (nl + sum(max(F[s]) for s in F) + T['rls'] + EXTRA))
