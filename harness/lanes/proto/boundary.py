# boundary.py LANES_DIR OUT : M2's boundary check (block A trip, section 5), once per slice i > 1.
# Lane i and its verification lane V_i (LANES_DIR/v<i>, started from lane i-1's database copy at its last hold and the
# job-start filesystem) both stopped at the reset hold of slice i's first file F. The boundary holds when, at that hold:
#   - the service fingerprints are equal (the method: canon, relfilenode as jobstart/new; plain is printed beside it),
#   - the bytes each service sent to the job since F's start are equal (per connection, in accept order, minus
#     BackendKeyData; the proxy's diagnostic hash without the SCRAM exchange is printed beside it, never used),
#   - the verification lane's record shows no door before the hold (any connect, sendto or sendmsg by the job other
#     than to 127.0.0.1:5432, an AF_UNIX connect that returned -ENOENT, or a bind; any D line) and F reached the hold.
# F's lookups in lane i are checked by the analysis like every file (L5), so they are not repeated here.
# Writes OUT/boundary.json (a list, one entry per slice i > 1); FP=plain makes the plain fingerprint the method's
# (P5's "without relfilenode canonicalised" arm).
import json, os, sys
FPKIND = os.environ.get('FP', 'canon')
READSET = os.environ.get('READSET') == '1'   # Probe Q
LANESTATS = {}
if __name__ == '__main__':
    D, O = sys.argv[1], sys.argv[2]
    slices = json.load(open(D + '/slices.json'))
def rd(p):
    try: return open(p).read()
    except OSError: return None
def fp(p, kind):
    t = rd(p)
    return None if t is None else sorted(x for x in t.split('\n') if x.startswith(kind + ' '))   # CR-M0-5: lines end at '\n' only
def by(p, i):
    try: return [(c[i], c[2]) for c in json.load(open(p))]
    except (OSError, ValueError): return None
def doors(v):
    import tracefile   # lanes-auth spec Amendment 4: the reader shared with the analyzers (newline='\n', continuation lines joined)
    ns = rd('%s/%s/ns' % (D, v))
    if ns is None or not os.path.exists('%s/trace-%s.out' % (D, v)): return ['no record of the verification lane']
    ns = ns.strip()
    import glob
    known = {open(x).read().strip() for x in glob.glob('%s/*/ns' % D)} | {ns}   # the run's namespaces (every lane's and verification lane's)
    recs, bad, _cut = tracefile.read('%s/trace-%s.out' % (D, v), known, raw=True)
    bad += tracefile.killed(D)
    if bad: return ['boundary not held: %s' % bad[0][:140]]   # a lost event, a line of no record, a killed sensor
    out = []; job = set(); after = set(); conn = {}
    lines = [h for t, h, p, _ in recs]
    raws = {id(h): r for t, h, p, r in recs}
    nlp = {}
    for h in lines:
        if h[0] == 'R' and len(h) > 5 and h[4] == 'connect': conn[(h[1], h[3])] = int(h[5])
        if h[0] == 'S' and len(h) > 5: nlp[(h[3], h[4])] = int(h[5])
    # cross-lane fix, finding 1 (coordinator, rule 10): the job set follows every fork, in time order (a child takes
    # its parent's membership); each record is kept by the membership its pid has at that record's time
    keep = set()
    for t, h, p, _ in sorted(recs, key=lambda e: e[0]):
        if len(h) < 4 or h[2] != ns: continue
        pid = int(h[3])
        if h[0] == 'E':
            if pid in after: job.add(pid); after.discard(pid)
            elif ' '.join(h[4:]).endswith('/setpriv'): after.add(pid)
        if h[0] == 'F':
            c = int(h[4])
            if pid in job: job.add(c)
            else: job.discard(c); after.discard(c)
        if pid in job: keep.add(id(h))
    for h in lines:
        if len(h) < 4 or h[2] != ns: continue
        if id(h) not in keep: continue
        if h[0] == 'D': out.append('door syscall %s' % h[5])
        if h[0] == 'N':
            sc, fam = h[4], h[5]
            if fam == 'unix':
                try: addr, port = tracefile.unix_addr(raws[id(h)]); port = str(port)
                except (ValueError, IndexError): out.append('%s unix record not parsed' % sc); continue
                # newline-path fix (DECISIONS ced57c4): a joined unix path holding '\n' or 0x1f is its exact bytes
            else: addr, port = h[6], h[7]
            if fam == 'fam16' and (sc == 'bind' or (len(h) > 8 and nlp.get((h[3], h[8])) == 0 and addr.isdigit() and int(addr) in (18, 22) and int(port) & 0x300 == 0x300)): continue   # M3b
            if sc == 'bind': out.append('bind %s %s:%s' % (fam, addr, port)); continue
            if fam == 'inet' and addr == '127.0.0.1' and port == os.environ.get('JOBPGPORT', '5432'): continue
            if fam == 'unix' and sc == 'connect' and conn.get((h[1], h[3])) == -2: continue
            out.append('%s %s %s:%s' % (sc, fam, addr, port))
    return out
def judge(fp_lane, fp_verif, bytes_lane, bytes_verif, doors_verif, fpkind='canon'):
    """M2's rule on what was recorded at the reset hold: (held, why). fp_*: svcfp.py output text; bytes_*: the proxy's
    mark answer (a JSON list of [conn, sha256, nbytes, diag]); doors_verif: doors before the hold in the verification."""
    why = []
    pick = lambda t: sorted(x for x in (t or '').split('\n') if x.startswith(fpkind + ' '))   # CR-M0-5: lines end at '\n' only
    def whole(t):   # CR-M0-5 (D5): a "dbs <n>" line and exactly one canon line per database, else the fingerprint is cut
        ls = (t or '').split('\n'); d = [x for x in ls if x.startswith('dbs ')]
        if len(d) != 1 or not d[0][4:].isdigit(): return False
        c = [x.split(' ')[1] for x in ls if x.startswith('canon ') and len(x.split(' ')) == 3]
        return len(c) == int(d[0][4:]) == len(set(c)) and len(c) == len([x for x in ls if x.startswith('canon ')])
    for side, t in (('lane', fp_lane), ('verification', fp_verif)):
        if t is not None and not whole(t): why.append('service fingerprint of the %s is not whole (dbs line and one canon line per database)' % side)
    if fp_lane is None or fp_verif is None or pick(fp_lane) != pick(fp_verif) or not pick(fp_lane):
        why.append('service fingerprint (%s) differs' % fpkind)
    hb = lambda b: None if b is None else [(c[1], c[2]) for c in b]
    if bytes_lane is None or bytes_verif is None or hb(bytes_lane) != hb(bytes_verif):
        why.append('service bytes since the file start differ (%s connections in the lane, %s in the verification)' % (
            len(bytes_lane or []), len(bytes_verif or [])))
    if doors_verif: why.append('verification lane door before the hold: %s' % doors_verif[0])
    # reset-hold review O1: an unlogged or temp relation at the hold, in either side, holds content the fingerprint
    # does not hash: not held ("unlogged relation <db>.<rel>", "temp relation <db>.<rel>")
    for t in (fp_lane or '', fp_verif or ''):
        for x in t.split('\n'):   # CR-M0-1 (D1): any line whose first token is unlogged or temp, whatever its fields
            k = x.split(' ')
            r_ = x.encode('unicode_escape').decode('ascii')
            if k[0] in ('unlogged', 'temp') and r_ not in why: why.append(r_)
    return (not why, '; '.join(why))


def i1(carried, before, after, cat):
    """I1 (provability scan, fixture 6): the items that differed at an earlier boundary held by the read-set rule must
    stay untouched in this later slice (lane j's counters from its start to its end). Returns the touched items."""
    import readset
    rels = cat.get('rels') or {}
    full = {rels[c][0] if c in rels else c for c in carried}
    t = readset.touched(before or {}, after or {})
    return sorted(x for x in full if x in t)


def apply_i1(entries, lane_stats):
    """entries: boundary entries in slice order; an entry held by the read-set rule carries its differing items
    ('carried'). lane_stats: slice -> (before, after, catalog) of that slice's lane. A later boundary whose slice touched
    a carried item fails (I1); a missing sample fails it too (doubt)."""
    carried = []
    for e in entries:
        if carried:
            st = lane_stats.get(e['slice'])
            add = lambda w: ((e.get('why') or '') + '; ' if e.get('why') else '') + w
            if st is None or st[0] is None or st[1] is None:
                e['held'] = False; e['why'] = add('I1: lane counters missing for carried items %s (doubt)' % ', '.join(carried))
            elif E1 and e.get('e1cut') is not None:   # plan "Minor": the carried items judged by e1 on this slice's log
                hit = []
                for k, cut in E1CUTS.items():
                    if k >= e['slice']: continue
                    c2 = dict(cut, slices=e['e1cut']['slices'], only=[x for x in carried])
                    import readset_e1
                    try: v = readset_e1.judge_cut(c2)
                    except Exception as x: v = {'held': False, 'why': 'e1 failed: %s (doubt)' % x}
                    if not v['held']: hit.append('%s (e1: %s)' % (k, v['why'][:300]))
                if hit:
                    e['held'] = False
                    e['why'] = add('I1: slice %s reads items carried from the cut(s) %s' % (e['slice'], '; '.join(hit)))
            else:
                hit = i1(carried, st[0], st[1], st[2] or {})
                if hit:
                    e['held'] = False
                    e['why'] = add('I1: slice %s touched %s, which differed at an earlier boundary held by the read-set rule' % (e['slice'], ', '.join(hit)))
        if e.get('held') and e.get('carried'): carried += [c for c in e['carried'] if c not in carried]
    return entries


E1 = bool(os.environ.get('E1')); E1CUTS = {}


def holdtime(lanedir, hid):
    """the time (ns) the lane's runner reached hold `hid` (holdtimes: "arr <id> <ns>")"""
    try:
        for l in open(lanedir + '/holdtimes'):
            p = l.split()
            if len(p) == 3 and p[0] == 'arr' and p[1] == hid: return int(p[2])
    except OSError: pass
    return None


def e1cut(i, F, base, a, b, before, after):
    """e1's cut for slice i: the verification lane's dump at F (lane i-1's end, the side slice i must not observe) against
    lane i's (fresh at i), judged over lane i's statement log from its base hold on"""
    db = os.environ.get('READSET_DB', 'rekey_test')
    sc = json.loads(os.environ['E1_SCRATCH']) if os.environ.get('E1_SCRATCH') else None
    return {'k': i, 'dbs': [db], 'end_dump': '%s/fdump-%s' % (b, F), 'start_dump': '%s/fdump-%s' % (a, F), 'scratch': sc,
            'slices': [{'slice': i, 'log': a + '/pg.json', 'dbnames': [db], 't0': holdtime(a, base), 'before': before, 'after': after}]}


res = []
for s in (slices[1:] if __name__ == '__main__' else []):
    i, F = s['slice'], s['first']; v = 'v%d' % i
    a, b = '%s/%d' % (D, i), '%s/%s' % (D, v)
    e = {'slice': i, 'first': F, 'verification': v}
    if rd('%s/rfp-%s.txt' % (b, F)) is None: e.update(held=False, why='the verification lane did not reach the reset hold of %s' % F); res.append(e); continue
    if rd('%s/rfp-%s.txt' % (a, F)) is None: e.update(held=False, why='lane %d did not reach the reset hold of %s' % (i, F)); res.append(e); continue
    for k in ('plain', 'canon'): e['fp_%s_equal' % k] = fp('%s/rfp-%s.txt' % (a, F), k) == fp('%s/rfp-%s.txt' % (b, F), k)
    ba, bb = by('%s/rbytes-%s.json' % (a, F), 1), by('%s/rbytes-%s.json' % (b, F), 1)
    e['bytes_equal'] = ba is not None and ba == bb
    e['bytes_diag_equal'] = by('%s/rbytes-%s.json' % (a, F), 3) == by('%s/rbytes-%s.json' % (b, F), 3)
    e['connections'] = [len(ba or []), len(bb or [])]
    dr = doors(v); e['verification_doors'] = dr[:5]
    ld = lambda p: json.load(open(p)) if os.path.exists(p) else None
    e['held'], e['why'] = judge(rd('%s/rfp-%s.txt' % (a, F)), rd('%s/rfp-%s.txt' % (b, F)), ld('%s/rbytes-%s.json' % (a, F)), ld('%s/rbytes-%s.json' % (b, F)), dr, FPKIND)
    if READSET:   # Probe Q: the read-set rule over what differs, with lane i's counters and the files that moved them
        import readset, re as _re
        il, iv = (rd('%s/rfp-%s.items' % (a, F)) or '').split('\n'), (rd('%s/rfp-%s.items' % (b, F)) or '').split('\n')   # CR-M0-5
        base = s.get('overlap') or 'pre'
        try:
            before, after, cat = ld('%s/stats-%s.json' % (a, base)), ld('%s/stats-end.json' % a), ld('%s/catalog.json' % a)
            samples = [(base, before)] + [(k, ld('%s/stats-%s.json' % (a, k))) for k in s['keys']] + [('end', after)]
            if any(v is None for _, v in samples) or cat is None: raise ValueError('a counter sample is missing')
        except (OSError, ValueError) as ex:
            e['readset'] = 'unreadable: %s' % ex; e['why'] += '; read-set unreadable (doubt)'; res.append(e); continue
        diff = readset.differing(il, iv)
        log = rd('%s/pg.log' % a) or ''
        e['readset'] = []
        for name, kind, r in readset.per_item(diff, os.environ.get('READSET_DB', 'rekey_test'), before, after, cat):
            files = readset.attribute(name, samples) if kind in ('relation', 'sequence') else []
            short = name.split('.', 1)[-1]
            qs = [l for l in log.splitlines() if 'statement:' in l and _re.search(r'\b%s\b' % _re.escape(short), l)]
            e['readset'].append({'item': name, 'kind': kind, 'proven_unread': r is None, 'why': r, 'files': files,
                                 'statements': len(qs), 'first_statement': qs[0][:400] if qs else None})
        if E1:   # the e1 switch: the row-level read-set (readset_e1.py) instead of the relation-level rule
            cut = e1cut(i, F, base, a, b, before, after)
            e['e1cut'] = cut
            e['held'], e['why'], e['e1'] = readset.judge_boundary_e1(e['held'], e['why'], cut)
            if e['held'] and e['why'] and e['why'].startswith('held by e1'):
                e['carried'] = [x['item'] for x in e['e1']]; E1CUTS[i] = cut
        else:
            e['held'], e['why'] = readset.judge_boundary(e['held'], e['why'], il, iv, before, after, cat, os.environ.get('READSET_DB', 'rekey_test'))
            if e['held'] and e['why'] and e['why'].startswith('held by the read-set rule'):
                e['carried'] = [r['item'] for r in e['readset']]
        LANESTATS[i] = (before, after, cat)
    res.append(e)
if __name__ == '__main__':
    if READSET: apply_i1(res, LANESTATS)   # I1 before any verdict is written
    for e_ in res: e_.pop('e1cut', None)   # the cut holds the counters: not written out
    json.dump(res, open(O + '/boundary.json', 'w'), indent=1)
    if READSET:   # C1's idempotence check: each lane's database at its pre hold against the prelude's at its pre hold
        pp = fp(D + '/p/prefp.txt', 'plain')
        c1 = {'prelude_fp': pp is not None}
        for n in sorted(x for x in os.listdir(D) if x.isdigit()):
            c1['lane %s equal to the prelude' % n] = pp is not None and fp('%s/%s/prefp.txt' % (D, n), 'plain') == pp
        json.dump(c1, open(O + '/c1.json', 'w'), indent=1); print(json.dumps(c1))
    for e in res: print(json.dumps(e))
