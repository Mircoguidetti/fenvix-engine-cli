# scan.py : the provability scan (new-brain specs/20261203-provability-scan.md, points 4-5).
# Library: cut() judges one cut k with readset.judge_boundary unchanged (items_lane = fresh-at-k, items_verif = the
# serial state at k's reset hold, before = the counters at k-1's hold, after = the counters at the job's last hold:
# I1 makes an item that differed at a held cut stay untouched in every later slice, so the binding slice end is the
# job's end); largest() the largest balanced S over the provable cuts, the door status.
# CLI: scan.py RUN CONF_SERIAL_MS > scan.json   (RUN: run_m.sh's OUT with SCAN=1; CONF_SERIAL_MS: the configured
# serial wall of the same shard, serial.sh, for the ceiling)
import json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import boundary, readset  # noqa: E402


def cut(k, n, serial, fresh, stats, cat, db, unflushed=frozenset(), over=None):
    """serial[k], fresh[k]: {'fp': svcfp text, 'bytes': proxy mark list, 'items': fingerprint item lines};
    stats: {'pre': counters, 0..n-1: counters at the hold after file k}; unflushed: hold ids whose sample was taken
    with client backends left. Returns {provable, why, differing, first_reader}."""
    out = {'k': k, 'provable': False, 'differing': [], 'first_reader': None}
    if over and k in over: out['why'] = over[k]; return out   # the reset-hold fix, P-B3: either side's hold for k listed
    if k not in fresh or fresh[k] is None: out['why'] = 'fresh-at-%d did not reach the reset hold' % k; return out
    if k not in serial or serial[k] is None: out['why'] = 'the serial scan did not reach the reset hold of file %d' % k; return out
    held, why = boundary.judge(fresh[k]['fp'], serial[k]['fp'], fresh[k]['bytes'], serial[k]['bytes'], [])
    if held: out.update(provable=True, why=None); return out
    dbs = readset._dbs(db); pre_db = (lambda d, nm: '%s:%s' % (d, nm)) if len(dbs) > 1 else (lambda d, nm: nm)
    out['differing'] = [pre_db(d, nm) for d, nm in readset.differing(fresh[k]['items'], serial[k]['items'])]
    prev = 'pre' if k == 0 else k - 1
    window = [prev] + list(range(k, n))
    bad = [h for h in window if h in unflushed]
    if bad: out['why'] = '%s; a counter sample in the window is unflushed (hold %s)' % (why, bad[0]); return out
    if any(stats.get(h) is None for h in window): out['why'] = '%s; a counter sample is missing' % why; return out
    before, after = stats[prev], stats[n - 1]
    h2, w2 = readset.judge_boundary(held, why, fresh[k]['items'], serial[k]['items'], before, after, cat, db)
    if not h2:   # name the first file after k-1 whose interval moved a differing item
        rels = cat.get('rels') or {}
        names = [rels[d][0] if d in rels else d for d in out['differing']]
        samples = [(h, stats[h]) for h in window]
        for nm in names:
            fs = readset.attribute(nm, samples)
            if fs and (out['first_reader'] is None or fs[0] < out['first_reader'][1]): out['first_reader'] = (nm, fs[0])
    out.update(provable=h2, why=w2)
    out['differing'] = [(cat.get('rels') or {}).get(d, [d])[0] for d in out['differing']]
    return out


def largest(times, prov, file_doors, job_doors):
    """The largest S with cuts among the provable ones and every slice <= 1.5 x total / S; the status."""
    n = len(times); tot = sum(times); P = sorted(k for k, v in prov.items() if v.get('provable'))
    pre = [0.0]
    for x in times: pre.append(pre[-1] + x)
    best = {'S': 1, 'cuts': [], 'longest': tot}
    for S in range(n, 1, -1):
        cap = 1.5 * tot / S
        starts = [0] + P
        # reach[s] = set of slice starts j reachable as the start of slice s+1 (files [0, j) in s slices)
        reach = {0: {0}}
        back = {}
        for s in range(1, S):
            nxt = set()
            for a in reach[s - 1]:
                for b in starts:
                    if b > a and pre[b] - pre[a] <= cap + 1e-9 and b not in nxt: nxt.add(b); back[(s, b)] = a
            reach[s] = nxt
        ends = [a for a in reach[S - 1] if pre[n] - pre[a] <= cap + 1e-9]
        if ends:
            cuts = [max(ends)]; s = S - 1
            while s > 1: cuts.append(back[(s, cuts[-1])]); s -= 1
            cuts = sorted(cuts); b = [0] + cuts + [n]
            best = {'S': S, 'cuts': cuts, 'longest': max(pre[y] - pre[x] for x, y in zip(b, b[1:]))}
            break
    door = bool(job_doors) or any(file_doors.values())
    status = ('does not fit (S < 4)' + ('; doors also present' if door else '')) if best['S'] < 4 else ('fits pending doors' if door else 'candidate (confirming run)')
    return dict(best, total=tot, status=status, counted=False,
                door_kinds=sorted({x for v in file_doors.values() for x in v} | set(job_doors)))


def door_kind(text):
    if re.search(r':53\b', text): return 'DNS'
    if re.search(r'\b6379\b', text): return 'Redis'
    if re.search(r'127\.0\.0\.1:\d+|bind inet', text): return 'loopback'
    if 'unix' in text: return 'unix socket'
    return 'other'


if __name__ == '__main__':
    R, conf_ms = sys.argv[1], float(sys.argv[2])
    A = R + '/rec/1'
    ld = lambda p: json.load(open(p)) if os.path.exists(p) else None
    rd = lambda p: open(p).read() if os.path.exists(p) else None
    keys = ld(R + '/rec/keys.json'); inv = {v: p for p, v in keys.items()}
    n = len(keys); order = ['F%d' % i for i in range(n)]
    def side(d, key):
        fp = rd('%s/rfp-%s.txt' % (d, key))
        if fp is None or not fp.strip(): return None
        return {'fp': fp, 'bytes': ld('%s/rbytes-%s.json' % (d, key)), 'items': (rd('%s/rfp-%s.items' % (d, key)) or '').split('\n')}   # CR-M0-5
    serial = {i: side(A, order[i]) for i in range(n)}
    fresh = {i: side('%s/rec/f%d' % (R, i), order[i]) for i in range(1, n)}
    stats = {'pre': ld(A + '/stats-pre.json')}; stats.update({i: ld('%s/stats-%s.json' % (A, order[i])) for i in range(n)})
    unfl = {('pre' if h == 'pre' else order.index(h)) for h in (rd(A + '/unflushed') or '').split() if h == 'pre' or h in order}
    cat = ld(A + '/catalog.json') or {}
    over = {}   # the reset-hold fix (P-B3, P-I2, P-I4): k's hold over the bound or with no low-level backup, on either side
    for i, d in [(i, A) for i in range(n)] + [(i, '%s/rec/f%d' % (R, i)) for i in range(1, n)]:
        for x in (rd(d + '/overbound') or '').splitlines():
            if x.split()[1:2] == [order[i]]: over.setdefault(i, 'reset hold over bound (%s ms)' % x.split()[2])
        for x in (rd(d + '/nolowlevel') or '').splitlines():
            if x.split()[:1] == [order[i]]: over.setdefault(i, 'reset hold: no low-level backup (%s)' % x.split(' ', 1)[1])
    rr = {}
    for x in (rd(A + '/holdtimes') or '').splitlines():
        p = x.split()
        if p[0] in ('rarr', 'rack'): rr.setdefault(p[1], set()).add(p[0])
    for i in range(n):
        if 'rarr' in rr.get(order[i], ()) and 'rack' not in rr[order[i]]: over.setdefault(i, 'reset hold over bound (no release)')
    cuts = {k: cut(k, n, serial, fresh, stats, cat, os.environ.get('READSET_DB', 'rekey_test'), unfl, over) for k in range(1, n)}
    # file times (per-file arm, holds excluded): from hold arrival/ack times
    ht = {}
    for l in (rd(A + '/holdtimes') or '').splitlines():
        p = l.split()
        ht.setdefault(p[0], {})[p[1]] = int(p[2])
    times = []
    for i in range(n):
        a = ht.get('ack', {}).get('pre' if i == 0 else order[i - 1]); b = ht.get('arr', {}).get(order[i])
        r0, r1 = ht.get('rarr', {}).get(order[i]), ht.get('rack', {}).get(order[i])
        times.append(((b - a) - ((r1 - r0) if r0 and r1 else 0)) / 1e9 if a and b else 0.0)
    fdoors = {}
    for line in (rd(R + '/analyze_m.txt') or '').splitlines():
        m = re.match(r'(F\d+) lane .*-> UNPROVEN: (.*)', line)
        if m and m.group(1) in order:
            for part in m.group(2).split(' | '):
                if part.startswith('door'): fdoors.setdefault(order.index(m.group(1)), set()).add(door_kind(part))
    dec = ld(R + '/decision.json') or {}
    jd = ['%s (%s)' % (door_kind(x), x[:120]) for x in dec.get('wj', []) if x.startswith('prelude door') or x.startswith('teardown door')]
    res = largest(times, cuts, {k: sorted(v) for k, v in fdoors.items()}, jd)
    tf = sum(times); c = tf * 1000 / conf_ms if conf_ms else None
    res['ceiling'] = (conf_ms / 1000) / (res['longest'] / tf * conf_ms / 1000 * c) if c and res['longest'] else None
    out = {'run': R, 'files': n, 'configured_serial_s': conf_ms / 1000, 'perfile_file_time_sum_s': tf, 'per_file_cost': c,
           'times_s': times, 'unflushed': sorted(map(str, unfl)), 'cuts': {str(k): v for k, v in cuts.items()},
           'provable_cuts': sum(1 for v in cuts.values() if v['provable']), 'file_doors': {order[k]: sorted(v) for k, v in fdoors.items()},
           'file_names': {order[i]: os.path.basename(inv[order[i]]) for i in range(n)}, 'job_doors': jd, 'result': res}
    e1c = ld(R + '/e1cuts.json')
    if e1c is not None:   # E1 (work order step 3-4): S held by the proof path, e1 alone and with b-rows
        def ok_(k):
            if k in over: return False
            prev = 'pre' if k == 0 else k - 1
            return not any(h in unfl for h in [prev] + list(range(k, n)))
        e1p = {k: cuts[k]['provable'] or (ok_(k) and bool(((e1c.get(str(k)) or {}).get('pass1') or {}).get('held'))) for k in range(1, n)}
        refused = {}; br = dict(e1p); acc = sorted(k for k, v in e1p.items() if v)
        for k in range(1, n):   # b-rows admitted when the replay fits the slice it opens (scan-b RL3/RL4: replay + slice <= 2 x slice)
            r = e1c.get(str(k)) or {}
            if br[k] or not ok_(k) or not (r.get('pass2') or {}).get('held'): continue
            nxt = min([x for x in acc if x > k] + [n]); sl = sum(times[k:nxt])
            if r.get('replay_s', 1e9) <= sl: br[k] = True
            else: refused[str(k)] = 'replay %.1f s > the slice it opens %.1f s' % (r.get('replay_s', 1e9), sl)
        def S_(prov):
            r_ = largest(times, {k: {'provable': v} for k, v in prov.items()}, {}, [])
            return {'provable_cuts': sum(prov.values()), 'S': r_['S'], 'longest': round(r_['longest'], 1), 'cuts': r_['cuts']}
        out['e1'] = {'e1_alone': S_(e1p), 'with_brows': S_(br),
                     'replay_candidates': sorted(int(k) for k, r in e1c.items() if r.get('admitted')),
                     'not_admitted': {k: r.get('why_not') for k, r in e1c.items() if r.get('why_not')},
                     'replay_refused': refused, 'pass2_held': sorted(int(k) for k, r in e1c.items() if (r.get('pass2') or {}).get('held'))}
    print(json.dumps(out, indent=1, default=list))
