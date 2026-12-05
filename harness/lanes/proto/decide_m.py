# decide_m.py LANES_DIR OUT : the decision under the method change (block A step-1 trip, section 5), on one run's records.
# Changes from decide.py (the Step 0 decision, kept below where unchanged):
#   - the analysis is analyze_m.py (M3a, M3c, M4);
#   - FP-1 b is widened (M4): any network call by a lane-persistent process after its pre hold sends the job to WJ;
#   - M2 overlap: lane i > 1 first runs the last file of slice i-1 under the key O<key> (result dropped). Its doors,
#     fail-closed events and leaks count as a file of slice i-1 (unproven, so WJ); a lookup by a file of slice i of a
#     path it wrote makes that file unproven. Its cross-lane lookups are not its own verdict (it ran out of context);
#   - M2 boundary check: OUT/boundary.json (boundary.py) must say every boundary held, else WJ;
#   - M6: anything unproven, a failed boundary or a door: WJ (no PSR).
# Original header:
# decide.py LANES_DIR OUT : the Step 0 prototype's decision, on the records of one run.
# 1. analyze7.py (rule11-iso-probes r2, plan revision 10) runs in this process on the records; its verdicts, reasons and
#    JOB triggers are kept, with one change: its "runner main exit != 0" trigger is replaced, because the real Vitest
#    main exits 1 whenever a test file is red, which the probe's mini runner never did. A prelude or teardown red is
#    taken from the lane's own report instead: no results.json, a file of the lane's list missing from it, or an error
#    Vitest reports outside the test files (an "Unhandled Errors" block on the console).
# 2. The fixed patch of the work order (round 8's two BLOCKING), whole job, no exemption:
#    FP-1 a: a lookup by a lane-persistent process after its lane's pre hold that matches a write of any file of any lane;
#    FP-1 b: a network call by a lane-persistent process after its lane's pre hold, while any file is a table writer or
#            opened a door;
#    FP-1 c: what the runner main hands a file (N/_handed-<key>) differs from what it handed at the pre hold;
#    FP-2:   a reporter in the Vitest config that is not built in (plan.json config.custom_reporter).
#    A process is per-file when its fork is recorded inside a file window (or its parent is per-file); every other
#    process of the job's tree is lane-persistent (the runner main, the pool worker, anything born in the prelude, a
#    gap or the teardown).
# 3. L5: WJ when any trigger holds, or when an unproven file has a network or AF_UNIX door (B4: its PSR chain would
#    hold a door, so the engine goes to WJ without PSR). Else the unproven files, in serial order, are the PSR chain
#    (the prototype's chain is the unproven files only: no closure with wide members, see the Step 0 report).
# Writes OUT/next.txt: first line wj, psr or none; for psr the chain's keys follow.
import glob, io, json, os, re, runpy, sys, contextlib, posixpath as pp
from collections import Counter
import builtins as _bi
def _enc(s): return s.replace('\\', '\\\\').replace('\n', '\\n').replace('\x1f', '\\x1f')
def print(*a, sep=' ', end='\n', file=None, flush=False):   # newline-path fix: every printed line carries its paths
    _bi.print(_enc(sep.join(str(x) for x in a)), end=end, file=file, flush=flush)   # encoded (\\, \\n, \\x1f), never raw
def _dec(s):   # analyze_m.py's encoded reason text back to its exact characters (emit encodes it once again)
    return re.sub(r'\\(\\|n|x1f)', lambda m: {'\\': '\\', 'n': '\n', 'x1f': '\x1f'}[m.group(1)], s)
D, O = sys.argv[1], sys.argv[2]
H = os.path.dirname(os.path.abspath(__file__))
def emit(*a): print(*a, flush=True)
if os.path.exists(D + '/no-lane-db'):   # E3: the job's address could not be decided: no lane database started
    emit('JOB -> WJ: no lane database: %s' % open(D + '/no-lane-db').read().strip())
    open(O + '/next.txt', 'w').write('wj\n'); sys.exit(0)
def _names_pg_hba():   # E3: a job any of whose test files names pg_hba in its source runs WJ (its tests read the auth config)
    try: files = [x for x in json.load(open(D + '/1/order')) if x]   # newline-path fix: a JSON array
    except OSError: return []
    out = []
    for f in files:
        try:
            if 'pg_hba' in open(f, errors='replace').read(): out.append(f)
        except OSError: out.append(f + ' (unreadable: doubt)')
    return out
_pghba = _names_pg_hba()
if _pghba:
    emit('JOB -> WJ: a test file names pg_hba: %s' % ', '.join(_pghba[:5]))
    open(O + '/next.txt', 'w').write('wj\n'); sys.exit(0)
if os.path.exists(D + '/orders-differ'):
    emit('JOB -> WJ: the lanes computed different serial orders (R7-2 cannot hold: row 8)')
    open(O + '/next.txt', 'w').write('wj\n'); sys.exit(0)
buf = io.StringIO(); sys.argv = [H + '/analyze_m.py', D]
with contextlib.redirect_stdout(buf):
    g = runpy.run_path(H + '/analyze_m.py', run_name='analyze_m')
ORDER, LANES, LANE_OF = g['ORDER'], g['LANES'], g['LANE_OF']
look, wr, door, fail, conflict = g['look'], g['wr'], g['door'], g['fail'], g['conflict']
ev, NS, ENGINE, holdt = g['ev'], g['NS'], g['ENGINE'], g['holdt']
kernel_object = g['kernel_object']
out7 = buf.getvalue().splitlines()
# CR-M0-8 (D8): each file's verdict is analyze_m's own global (g['verdict']), never the printed text; the reason is
# parsed from the printed line with an anchored pattern. A file whose line is missing, does not match, or disagrees
# with g['verdict'] is UNPROVEN, "decide: verdict line mismatch".
printed = {}
for x in out7:
    m = re.match(r'^(O?F\d+) lane (\d+) lookups \d+ writes \d+ leftover \d+ -> (PROVEN|UNPROVEN)(: (.*))?$', x)
    if m: printed.setdefault(m.group(1), []).append((m.group(3), _dec(m.group(5) or '')))
verdict = {}
for k_, v_ in g['verdict'].items():
    pl = printed.get(k_, [])
    if len(pl) != 1 or pl[0][0] != v_: verdict[k_] = ('UNPROVEN', 'decide: verdict line mismatch')
    else: verdict[k_] = (v_, pl[0][1])
wj7 = [t for t in g['wj'] if not re.match(r'lane \d+ runner main exit', t)]
emit('analyze7: %d files, PROVEN %d, UNPROVEN %d; analyze7 JOB triggers kept: %d' % (
    len(ORDER), sum(v[0] == 'PROVEN' for v in verdict.values()), sum(v[0] == 'UNPROVEN' for v in verdict.values()), len(wj7)))
for t in wj7: emit('  analyze7 trigger: ' + t)
# --- prelude/teardown red, from the lane's own report
keys = json.load(open(D + '/keys.json')); inv = {v: k for k, v in keys.items()}
inv.update({'O' + v: k for k, v in keys.items()})   # M2 overlap runs: O<key> is the same file
red = []
for l, fs in LANES.items():
    try: res = json.load(open('%s/%d/results.json' % (D, l)))
    except (OSError, ValueError): red.append('lane %d wrote no results.json' % l); continue
    got = {r['name'] for r in res.get('testResults', [])}
    miss = [k for k in fs if inv[k] not in got]
    if miss: red.append('lane %d: %d files of its list have no result (%s)' % (l, len(miss), ' '.join(miss[:3])))
    con = open('%s/%d/console.txt' % (D, l), errors='replace').read()
    if 'Unhandled Error' in con or 'Error during global setup' in con or 'globalSetup' in con and 'Error' in con.split('globalSetup', 1)[1][:200]:
        red.append('lane %d: an error outside the test files on the console' % l)
for t in red: emit('  prelude/teardown red: ' + t)
# --- FP-1: lane-persistent processes
win = {}; cur = {l: None for l in LANES}; last = {l: None for l in LANES}
perfile = set(); persistent = set(); born = {}
pre_t = {l: (holdt.get(l) or [None])[0] for l in LANES}
lp_look = set(); lp_net = []; lp_look_ex = {}
cwd = {}
def window(l):
    if cur[l]: return cur[l]
    if last[l] is None: return 'pre'
    return 'post' if last[l] == LANES[l][-1] else 'gap'
def res_path(path, pid, dfd):
    # Triangle review, Amendment 3: a raw path (absolute, or cwd-joined before normpath) that holds '/../' once '/' is
    # appended may name any file (a symlink before '..' resolves elsewhere): ('any','').
    if path.startswith('/'):
        return ('any', '') if '/../' in path + '/' else ('p', pp.normpath(path))
    c = cwd.get(pid)
    if dfd == -100 and c:
        raw = pp.join(c, path)
        return ('any', '') if '/../' in raw + '/' else ('p', pp.normpath(raw))
    s = path
    while s.startswith('../') or s.startswith('./'): s = s.split('/', 1)[1]
    return ('any', '') if s in ('', '.', '..') else ('s', s)
for t, h, p in ev:
    k = h[0]
    if k in ('Q', 'R', 'O'): continue
    l = NS.get(h[2])
    if l is None: continue
    pid = int(h[3]); w = window(l)
    if k == 'F':
        c = int(h[4]); cwd[c] = cwd.get(pid)
        (perfile if c in g['PERFILE'] else persistent).add(c); continue
    if k == 'C': cwd[pid] = None; continue
    if k == 'P' and p and p[0].startswith(ENGINE + '/m/'):
        kind, name = p[0].rsplit('/', 1)[1].split('-', 1)
        if kind == 'start': cur[l] = name
        else: cur[l] = None; last[l] = name
        continue
    if pid in perfile: continue
    after = pre_t[l] is not None and t > pre_t[l]
    if not after: continue
    if k == 'S': g['nlproto'][(pid, h[4])] = int(h[5]); continue
    if k == 'N':
        # M3a/M3b lookups are not network calls: an AF_UNIX connect that returned ENOENT, a netlink bind or dump
        if h[5] == 'fam16' and (h[4] == 'bind' or (len(h) > 8 and g['nl_dump'](pid, h[8], h[6], h[7]))): continue
        if h[5] == 'unix' and h[4] == 'connect' and g['connret'].get((t, pid)) == -2: continue
        if h[4] != 'bind': lp_net.append('%s %s %s:%s (pid %d, %s window, lane %d)' % (h[4], h[5], h[6], h[7], pid, w, l))
        continue
    if k == 'E': paths = [' '.join(h[4:])]; dfd = -100
    elif k == 'P':
        path = p[0] if p else ''
        if path.startswith(ENGINE): continue
        sc, dfd, ret = h[5], int(h[6]), int(h[8])
        if sc == 'chdir' and ret == 0:
            r = res_path(path, pid, -100); cwd[pid] = r[1] if r[0] == 'p' else None
        paths = [path]
    else: continue
    for q in paths:
        r = res_path(q, pid, dfd)
        if r[0] == 'p' and kernel_object(r[1]): continue
        if r not in lp_look: lp_look.add(r); lp_look_ex[r] = '%s window, lane %d, pid %d' % (w, l, pid)
emit('FP-1: processes of the job tree born in a file window (per-file): %d; lane-persistent forks: %d' % (len(perfile), len(persistent)))
emit('FP-1: lookups by lane-persistent processes after their pre hold: %d distinct; network calls: %d' % (len(lp_look), len(lp_net)))
fp = []
hit = None
for f in ORDER:
    for w in sorted(wr[f]):
        hs = conflict(w, lp_look)
        if hs: hit = '%s (lane %d) wrote %s; a lane-persistent process looked it up as %s' % (f, LANE_OF[f], hs[0][1], hs[0][0]); break
    if hit: break
if hit: fp.append('FP-1 a: ' + hit)
writers = [f for f in ORDER if any(k == 'p' and (v == 'pg:tables' or v.startswith('pg:seq/')) for k, v in wr[f])]
doors = [f for f in ORDER if door[f]]
emit('table writers: %d files; files with a door: %d' % (len(writers), len(doors)))
if lp_net:   # M4: widened, no table-writer condition
    fp.append('FP-1 b: a lane-persistent network call after the pre hold (%s; %d in all)' % (lp_net[0], len(lp_net)))
for l, fs in LANES.items():
    try: base = open('%s/%d/_handed-pre' % (D, l)).read()
    except OSError: fp.append('FP-1 c: lane %d has no hash at the pre hold' % l); continue
    diff = [k for k in fs if not os.path.exists('%s/%d/_handed-%s' % (D, l, k)) or open('%s/%d/_handed-%s' % (D, l, k)).read() != base]
    if diff: fp.append('FP-1 c: lane %d: what the main hands %d files differs from the pre hold (%s)' % (l, len(diff), diff[0]))
plan = json.load(open(D + '/plan.json'))
if plan.get('config', {}).get('custom_reporter'): fp.append('FP-2: a reporter that is not built in')
for t in fp: emit('  ' + t)
# --- red files (L5: PSR runs the unproven and red files)
redf = []
for l, fs in LANES.items():
    try: res = {r['name']: r for r in json.load(open('%s/%d/results.json' % (D, l))).get('testResults', [])}
    except (OSError, ValueError): continue
    redf += [k for k in fs if inv[k] in res and res[inv[k]].get('status') == 'failed']
emit('files red in their lane: %d' % len(redf))
# --- M2 overlap files (O<key>): their own doors, fail-closed and leaks; their writes against slice i's lookups
OV = [f for f in ORDER if f.startswith('O')]
for o in OV:
    own = [r for r in verdict.get(o, ('', 'no verdict'))[1].split(' | ') if r and (r.startswith('door') or r.startswith('fail-closed') or r.startswith('after a leaker') or ' left ' in r)]
    verdict[o] = ('UNPROVEN', ' | '.join(own)) if own else ('PROVEN', '')
    lane_o = LANE_OF[o]
    for k in LANES[lane_o]:
        if k == o: continue
        for w in sorted(wr[o]):
            hs = conflict(w, k)
            if hs:
                v = verdict.get(k, ('PROVEN', ''))
                verdict[k] = ('UNPROVEN', (v[1] + ' | ' if v[1] else '') + 'overlap %s wrote %s (looked up as %s)' % (o, hs[0][1], hs[0][0])); break
emit('overlap runs: %s' % (', '.join('%s=%s' % (o, verdict[o][0]) for o in OV) or 'none'))
# --- M2 boundary checks
try: bnd = json.load(open(O + '/boundary.json'))
except (OSError, ValueError): bnd = None
if len(LANES) > 1:
    if bnd is None: red.append('no boundary check result (boundary.json)')
    else:
        for b in bnd:
            emit('boundary %s: %s' % (b.get('slice'), 'HELD' if b.get('held') else 'FAILED: ' + b.get('why', '?')))
            if not b.get('held'): red.append('boundary of slice %s failed: %s' % (b.get('slice'), b.get('why', '?')))
# --- the reset-hold fix (finding 3, P-I2, P-I4): a lane's reset hold over the bound, a reset hold with an arrival and no
# release at the lane's end, or no low-level backup: WJ
for l in LANES:
    def _rd(x):
        try: return open('%s/%d/%s' % (D, l, x)).read().splitlines()
        except OSError: return []
    for x in _rd('overbound'):
        p = x.split()
        red.append('reset hold over bound: lane %d %s %s ms' % (l, p[1], p[2]))
    for x in _rd('nolowlevel'):
        red.append('reset hold: no low-level backup (%s) (lane %d %s)' % (x.split(' ', 1)[1], l, x.split(' ', 1)[0]))
    ra, rk = [], set()
    for x in _rd('holdtimes'):
        p = x.split()
        if p[0] == 'rarr': ra.append(p[1])
        elif p[0] == 'rack': rk.add(p[1])
    for k in ra:
        if k not in rk: red.append('reset hold over bound: lane %d %s (no release at the lane\'s end)' % (l, k))
# NF-2: a fingerprint that svcfp.py refused (a name or line holding a control byte) is a WJ reason, named
for l in LANES:
    for fn in sorted(glob.glob('%s/%d/rfp-*.txt' % (D, l)) + glob.glob('%s/%d/prefp.txt' % (D, l))):
        for x in open(fn, errors='replace'):
            if x.startswith('svcfp fail-closed: '): red.append('lane %d %s: %s' % (l, os.path.basename(fn), x.strip())); break
# --- B4 and the decision (M6: anything unproven goes to WJ; overlap runs count through their own verdict)
unp = [f for f in ORDER if verdict.get(f, ('UNPROVEN',))[0] != 'PROVEN']
netdoor = [f for f in unp if re.search(r'door: (connect|sendto|sendmsg|bind)|job-start port|LIVE lookup', verdict.get(f, ('', ''))[1])]
reasons = Counter()
for f in unp:
    for r in verdict.get(f, ('', 'no verdict'))[1].split(' | '):
        reasons[re.sub(r'F\d+', 'F*', re.sub(r'\(.*', '', r)).strip()] += 1
emit('unproven files: %d of %d; with a network or AF_UNIX door (B4): %d' % (len(unp), len(ORDER), len(netdoor)))
for r, c in reasons.most_common(12): emit('  reason x%d: %s' % (c, r))
wj = wj7 + red + fp + (['M6: %d files unproven (%s: %s)' % (len(unp), unp[0], verdict[unp[0]][1][:200])] if unp else [])
counts = {'overlap_unproven': sum(verdict[o][0] != 'PROVEN' for o in OV), 'boundaries_failed': sum(1 for b in (bnd or []) if not b.get('held')), 'analyze_m': len(wj7), 'prelude_teardown_red': len(red), 'FP-1a': sum(t.startswith('FP-1 a') for t in fp),
          'FP-1b': sum(t.startswith('FP-1 b') for t in fp), 'FP-1c': sum(t.startswith('FP-1 c') for t in fp),
          'FP-2': sum(t.startswith('FP-2') for t in fp), 'B4': 1 if netdoor else 0}
json.dump({'counts': counts, 'wj': wj, 'unproven': unp, 'verdict': verdict, 'netdoor': netdoor, 'red': redf}, open(O + '/decision.json', 'w'), indent=1)
if wj:
    emit('JOB -> WJ: ' + ' | '.join(wj)); open(O + '/next.txt', 'w').write('wj\n')
elif redf:   # a red in a lane is never reported as it stands (unchanged); with no PSR (M6) the job goes to WJ
    emit('JOB -> WJ: %d files red in their lane (%s)' % (len(redf), redf[0])); open(O + '/next.txt', 'w').write('wj\n')
else:
    emit('JOB -> lanes, every file PROVEN'); open(O + '/next.txt', 'w').write('none\n')
emit('trigger counts: ' + json.dumps(counts))
