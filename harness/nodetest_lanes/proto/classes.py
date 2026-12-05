# classes.py : the determinism probe's classes (new-brain specs/20261204-cap-probe-harness.md, work item 5; plan
# main-eng-review-cap-work-list-20261204.md, patch P items 4-5). Per fingerprint item (database, name):
#   noise    : serial A != serial B, and no count or sequence difference fresh against serial;
#   leftover : serial A == serial B, and fresh != serial;
#   mixed    : both (serial A != serial B, and a count or sequence difference fresh against serial).
# The count and sequence fields are the ones fp2.sh adds behind FP_ITEMS (" n=<count(*)>" on a relation item,
# " lv=<last_value>" on a sequence item). Item files without them (older runs, the p5 data) fall back to classify3's
# proxy, empty against non-empty (md5 of ''), and an item that differs on both sides with both sides non-empty is
# "needs-count": the hash cannot tell.
#
# Modes:
#   classes.py probe RUN [SCAN_JSON]  RUN: run_m.sh's OUT of a SERIAL2=1 scan run (rec/1 = serial A, rec/2 = serial B,
#       rec/f<k> = fresh-at-k, items at k's reset hold). Prints each item's class at each cut, the class per item over
#       the cuts, and, with the run's scan.json, the per-app outcome: the class whose removal unlocks more S under the
#       ub_fp_only counterfactual (new-brain fixtures/cap-work-list-probe/classify.py), through scan.largest.
#   classes.py runs DIR  DIR: per-run item files <r>-v2.items (serial) and <r>-2.items (lane), as the p5 data
#       (new-brain fixtures/cap-work-list-probe/p5): serial A/B are the serial sides of different runs.
import json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
EMPTY = 'd41d8cd98f00b204e9800998ecf8427e'
EXTRA = re.compile(r' (n|lv)=(\S+)')


def load(path):
    """{(db, name): (value, extras)}: value is the item's hash text without the count fields; extras {'n'|'lv': v}."""
    d = {}
    if not path or not os.path.exists(path): return d
    for l in open(path):
        p = l.rstrip('\n').split(' ')
        if not p or p[0] not in ('item', 'citem') or len(p) < 4: continue
        rest = ' '.join(p[3:])
        ex = dict(EXTRA.findall(rest)); val = EXTRA.sub('', rest)
        key = (p[1], p[2])
        if p[0] == 'citem' or key not in d: d[key] = (val, ex)   # pg_class by its canonical item, as readset.differing
    return d


def counted(a, b):
    """Does the count or sequence measure differ between a and b? None when neither side carries it."""
    if a is None or b is None: return a is not b
    ea, eb = a[1], b[1]
    if not ea and not eb: return None
    return ea != eb


def proxy(a, b):
    """classify3's key-free proxy: one side empty, the other not."""
    ga = a[0] if a else None; gb = b[0] if b else None
    return (ga == EMPTY) != (gb == EMPTY)


def classify(ss, ls_pairs):
    """ss: serial A != serial B; ls_pairs: [(fresh_item, serial_item)] where fresh != serial."""
    if not ss and not ls_pairs: return None
    if not ss: return 'leftover'
    cnts = [counted(f, s) for f, s in ls_pairs]
    if any(c is True for c in cnts): return 'mixed'
    if all(c is False for c in cnts): return 'noise'
    # no count fields on some pair: classify3's proxy
    if any(proxy(f, s) for (f, s), c in zip(ls_pairs, cnts) if c is None): return 'mixed'
    if any(c is None and f and s and f[0] != EMPTY and s[0] != EMPTY for (f, s), c in zip(ls_pairs, cnts)): return 'needs-count'
    return 'noise'


def combine(cs):
    """An item's class over several cuts: mixed if any cut is mixed or both noise and leftover appear."""
    s = set(c for c in cs if c)
    if not s: return None
    if 'mixed' in s or {'noise', 'leftover'} <= s: return 'mixed'
    if 'needs-count' in s: return 'needs-count'
    return s.pop()


def runs_mode(D):
    R = sorted((f[:-len('-v2.items')] for f in os.listdir(D) if f.endswith('-v2.items')), key=lambda r: (not re.fullmatch(r'r\d+', r), r))   # r1.. then named runs, as classify3
    V = {r: load(os.path.join(D, r + '-v2.items')) for r in R}; L = {r: load(os.path.join(D, r + '-2.items')) for r in R}
    out = {}
    for k in sorted(set().union(*[set(x) for x in V.values()])):
        ss = len({(V[r].get(k) or (None,))[0] for r in R}) > 1
        ls = [r for r in R if (L[r].get(k) or (None,))[0] != (V[r].get(k) or (None,))[0]]
        c = classify(ss, [(L[r].get(k), V[r].get(k)) for r in ls])
        if c: out[k] = (c, ss, ls)
    return out


def probe_mode(R):
    keys = json.load(open(R + '/rec/keys.json')); n = len(keys)
    per = {}   # (db, name) -> {k: class}
    for k in range(1, n):
        A = load('%s/rec/1/rfp-F%d.items' % (R, k)); B = load('%s/rec/2/rfp-F%d.items' % (R, k))
        F = load('%s/rec/f%d/rfp-F%d.items' % (R, k, k))
        if not A or not B or not F: continue
        for it in set(A) | set(B) | set(F):
            a, b, f = A.get(it), B.get(it), F.get(it)
            if it[0] == 'server': continue   # not part of the per-database fingerprint the boundary judges (readset.differing)
            ss = (a or (None,))[0] != (b or (None,))[0]
            ls = [(f, a)] if (f or (None,))[0] != (a or (None,))[0] else []
            c = classify(ss, ls)
            if c: per.setdefault(it, {})[k] = c
    return per


def unquote(name):
    """An item name as scan.json writes it: each double-quoted identifier part unquoted ("a""b" -> a"b), so Prisma's
    mixed-case names ("Congregation_id_seq", public."Event") match scan.json's differing names (Congregation_id_seq,
    public.Event). A name with no quote is returned unchanged; an unterminated quote is kept as written."""
    if '"' not in name: return name
    out, i = [], 0
    while i < len(name):
        if name[i] != '"': out.append(name[i]); i += 1; continue
        j = i + 1; part = []
        while j < len(name):
            if name[j] == '"' and j + 1 < len(name) and name[j + 1] == '"': part.append('"'); j += 2; continue
            if name[j] == '"': break
            part.append(name[j]); j += 1
        if j >= len(name): return name   # unterminated: unchanged
        out.append(''.join(part)); i = j + 1
    return ''.join(out)


def outcome(scan_json, item_class):
    """S under ub_fp_only with each class removed: a fingerprint-only cut becomes provable when every differing item it
    names belongs to the removed class(es). Item names are unquoted first (unquote), as scan.json writes them."""
    import scan
    d = json.load(open(scan_json)); c = d['cuts']
    names = {unquote(name.rsplit(':', 1)[-1]): cl for (db, name), cl in item_class.items()}
    def fp_only(v):
        w = v.get('why') or ''
        return not v.get('provable') and w.startswith('service fingerprint') and 'did not reach' not in w and 'unflushed' not in w and 'bytes since' not in w
    res = {}
    for label, removed in (('noise', {'noise'}), ('leftover or mixed', {'leftover', 'mixed'})):
        prov = {}
        for k, v in c.items():
            ok = bool(v.get('provable'))
            if not ok and fp_only(v):
                diff = [x.split('.', 1)[-1] for x in v.get('differing') or []]
                ok = bool(diff) and all(names.get(x) in removed or names.get('public.' + x) in removed for x in diff)
            prov[int(k)] = {'provable': ok}
        r = scan.largest(d['times_s'], prov, {}, [])
        res[label] = (sum(p['provable'] for p in prov.values()), r['S'], round(r['longest'], 1))
    return res


if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'runs':
        for (db, name), (c, ss, ls) in sorted(runs_mode(sys.argv[2]).items()):
            print(db, name, c, 'SS' if ss else '--', 'LS:' + (','.join(ls) or '-'))
    elif mode == 'probe':
        per = probe_mode(sys.argv[2])
        item_class = {it: combine(ks.values()) for it, ks in per.items()}
        for it in sorted(per):
            print('%s %s %s cuts: %s' % (it[0], it[1], item_class[it], ' '.join('F%d:%s' % (k, c) for k, c in sorted(per[it].items()))))
        if len(sys.argv) > 3:
            for label, (np_, S, longest) in outcome(sys.argv[3], item_class).items():
                print('ub_fp_only with %s removed: provable cuts %d, S %d, longest %s s' % (label, np_, S, longest))
    else:
        sys.exit('usage: classes.py probe RUN [SCAN_JSON] | classes.py runs DIR')
