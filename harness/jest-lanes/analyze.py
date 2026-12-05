"""Block J, J-4: the cross-lane rule on the hold records of one serial run with holds (ctl.py, holdenv.js).

analyze.py HOLDS_JSONL RESULTS_JSON [LANES...]

Per file f (serial order = the order of its S holds), from the snapshots at S_f and E_f:
  R(f)  the relations whose read counters moved (seq_scan, seq_tup_read, idx_scan, idx_tup_fetch, buffer blocks), the
        sequences whose blocks moved, and -- for every database the file read anything in -- that database's catalog
        and the cluster's database and role lists (a query depends on the schema it runs against); Redis when a
        command was sent. A WRITE is also a read (a touch: a unique key, a default, a row count depends on what is
        there), the doubt goes to the safe side.
  W(f)  the relations whose write counters moved or whose relfilenode changed (TRUNCATE, a rewrite), relations that
        appeared or went, a database's catalog hash, the database list, the role list, the Redis dataset digest.
  Activity between E_f and the next S (outside any window) is charged to f (fail closed).
The rule, for lanes = contiguous slices of the serial order, each lane starting from the job-start state: lane i
misses the writes of every earlier slice. Taint = the union of W over the earlier slices; walking lane i in order,
a file whose R meets the taint is UNPROVEN and its W joins the taint (what it wrote came from a different state);
otherwise it is PROVEN. A file without a complete S/E pair (an environment set by a docblock, a file that failed to
start) is UNPROVEN and taints with everything (W = ALL).
Speed bound for a split: serial_total / (longest slice + sum of the UNPROVEN files' serial times). Rerunning each
unproven file once is a LOWER bound on what the serial fallback costs, so this is an UPPER bound on the speed.
"""
import json
import sys
from collections import OrderedDict

ALL = ('*', '*')


def load(path):
    recs = [json.loads(l) for l in open(path)]
    return recs


def rels(s):
    out = {}
    for db, st in (s.get('stat') or {}).items():
        for rel, v in (st or {}).items():
            out[(db, rel)] = v
    return out


def diff(a, b):
    """(reads, writes) between snapshots a and b."""
    R, W = set(), set()
    ra, rb = rels(a), rels(b)
    for k in set(ra) | set(rb):
        x, y = ra.get(k), rb.get(k)
        if x is None or y is None:
            W.add(k)
            continue
        if k[1].startswith('seq:'):
            if y[0] != x[0]:
                R.add(k)
            continue
        if y[0] != x[0] or y[1] != x[1] or y[2] != x[2] or y[3] != x[3] or y[7] != x[7]:
            R.add(k)
        if y[4] != x[4] or y[5] != x[5] or y[6] != x[6] or y[8] != x[8]:
            W.add(k)
    for db in set(a.get('cat', {})) | set(b.get('cat', {})):
        if a.get('cat', {}).get(db) != b.get('cat', {}).get(db):
            W.add((db, '<catalog>'))
    if a.get('dbs') != b.get('dbs'):
        W.add(('<cluster>', '<dbs>'))
    if a.get('roles') != b.get('roles'):
        W.add(('<cluster>', '<roles>'))
    ra_, rb_ = a.get('redis') or {}, b.get('redis') or {}
    if ra_.get('calls') != rb_.get('calls'):
        R.add(('<redis>', '<data>'))
    if ra_.get('digest') != rb_.get('digest') or str(rb_.get('digest', '')).startswith('keys:') and ra_.get('calls') != rb_.get('calls'):
        W.add(('<redis>', '<data>'))   # without a digest, any command is taken as a write
    if R or W:
        dbs = {k[0] for k in R | W if not k[0].startswith('<')}
        for db in dbs:
            R.add((db, '<catalog>'))
        if dbs:
            R.add(('<cluster>', '<dbs>'))
            R.add(('<cluster>', '<roles>'))
    return R | W, W


def main():
    recs = load(sys.argv[1])
    res = json.load(open(sys.argv[2]))
    lanes = [int(x) for x in sys.argv[3:]] or [2, 3, 4]
    root = None
    dur = {}
    status = {}
    for t in res['testResults']:
        dur[t['name']] = (t['endTime'] - t['startTime']) / 1000.0
        status[t['name']] = t['status']
    names = list(dur)
    # map key (relative) -> results name (absolute)
    def full(key):
        for n in names:
            if n.endswith('/' + key):
                return n
        return None
    order, S, E = [], {}, {}
    last_e = recs[0]   # the job-start record
    gap_w = {}
    prev_key = None
    for r in recs[1:]:
        k = r['key']
        if r['kind'] == 'S':
            if prev_key is not None:
                _, w = diff(last_e, r)
                if w:
                    gap_w[prev_key] = w
            order.append(k)
            S[k] = r
        elif r['kind'] == 'E':
            E[k] = r
            last_e = r
            prev_key = k
    RW = OrderedDict()
    for k in order:
        if k in S and k in E:
            rd, w = diff(S[k], E[k])
            w = w | gap_w.get(k, set())
            RW[k] = (rd | w, w)
        else:
            RW[k] = ({ALL}, {ALL})
    keys_all = [full(k) for k in order]
    total = sum(dur.get(n, 0) for n in keys_all if n)
    missing = [n for n in names if not any(n.endswith('/' + k) for k in order)]
    print(f'files with holds: {len(order)}; files in the results without holds: {len(missing)}')
    print(f'serial time of the files (sum of file durations, holds excluded): {total:.1f} s')
    nw = sum(1 for k in order if RW[k][1])
    print(f'files that write something: {nw} of {len(order)}')
    from collections import Counter
    wc = Counter(x for k in order for x in RW[k][1])
    print('most written:', ', '.join(f'{a}.{b}={c}' for (a, b), c in wc.most_common(12)))
    for n in lanes:
        # contiguous slices balanced by serial time
        target = total / n
        cuts, acc, cur = [], 0.0, []
        for k in order:
            d = dur.get(full(k), 0)
            if acc + d > target * (len(cuts) + 1) and len(cuts) < n - 1 and cur:
                cuts.append(cur)
                cur = []
            cur.append(k)
            acc += d
        cuts.append(cur)
        taint = set()
        proven, unproven = [], []
        for i, sl in enumerate(cuts):
            t = set(taint)
            for k in sl:
                rd, w = RW[k]
                bad = ALL in t or ALL in rd or bool(rd & t)
                if i > 0 and bad:
                    unproven.append(k)
                    t |= w
                else:
                    proven.append(k)
            for k in sl:
                taint |= RW[k][1]
        longest = max(sum(dur.get(full(k), 0) for k in sl) for sl in cuts)
        unp_t = sum(dur.get(full(k), 0) for k in unproven)
        bound = total / (longest + unp_t) if longest + unp_t else 0
        print(f'{n} lanes: slices {[len(s) for s in cuts]}, longest {longest:.1f} s; PROVEN {len(proven)}, UNPROVEN {len(unproven)} '
              f'({unp_t:.1f} s); speed upper bound {bound:.2f}x of serial')
        if unproven:
            k = unproven[0]
            t = set()
            for sl in cuts:
                if k in sl:
                    break
                for x in sl:
                    t |= RW[x][1]
            hit = sorted(RW[k][0] & t)[:4]
            print(f'   first UNPROVEN: {k}, it reads {hit}')


main()
