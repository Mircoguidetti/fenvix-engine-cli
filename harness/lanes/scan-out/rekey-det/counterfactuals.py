# counterfactuals.py RUN SCAN_JSON PROTO : the determinism counterfactuals of rekey 1/4 (coordinator 2026-12-05 02:52).
# classes.py's own probe_mode and combine, imported unchanged; the per-set computation is classes.outcome()'s body with
# the removed class set as a parameter (outcome() itself only takes its two fixed sets; it is also run as is, below).
# Item names are passed with and without their double quotes (scan-c 43ee2181b, outcome_unquoted.py). Not proof code.
import json, sys
sys.path.insert(0, sys.argv[3]); import classes, scan
per = classes.probe_mode(sys.argv[1])
def fp_only(v):   # verbatim from classes.outcome
    w = v.get('why') or ''
    return not v.get('provable') and w.startswith('service fingerprint') and 'did not reach' not in w and 'unflushed' not in w and 'bytes since' not in w
def outcome_set(scan_json, item_class, removed):   # classes.outcome's loop body for one removed set
    d = json.load(open(scan_json)); c = d['cuts']
    names = {name.rsplit(':', 1)[-1]: cl for (db, name), cl in item_class.items()}
    prov = {}
    for k, v in c.items():
        ok = bool(v.get('provable'))
        if not ok and fp_only(v):
            diff = [x.split('.', 1)[-1] for x in v.get('differing') or []]
            ok = bool(diff) and all(names.get(x) in removed or names.get('public.' + x) in removed for x in diff)
        prov[int(k)] = {'provable': ok}
    r = scan.largest(d['times_s'], prov, {}, [])
    return sum(p['provable'] for p in prov.values()), r['S'], round(r['longest'], 1)
quoted = {it: classes.combine(ks.values()) for it, ks in per.items()}
unq = {(db, n.replace('"', '')): c for (db, n), c in quoted.items()}
print('items', len(quoted), 'with a double quote in the name:', sum('"' in n for _, n in quoted))
for lab, ic in (('quoted (as classes.py)', quoted), ('unquoted', unq)):
    for label, (np_, S, lg) in classes.outcome(sys.argv[2], ic).items():
        print('%s, classes.outcome: %s removed: provable cuts %d, S %d, longest %s s' % (lab, label, np_, S, lg))
    for label, rem in (('1 leftover only', {'leftover'}), ('2 leftover and mixed', {'leftover', 'mixed'}),
                       ('3 noise and mixed', {'noise', 'mixed'}), ('4 everything', {'noise', 'leftover', 'mixed', 'needs-count'})):
        print('%s, counterfactual %s removed: provable cuts %d, S %d, longest %s s' % ((lab, label) + outcome_set(sys.argv[2], ic, rem)))
d = json.load(open(sys.argv[2])); print('fingerprint-only cuts (fp_only):', sum(fp_only(v) for v in d['cuts'].values()), 'of', len(d['cuts']), '; run S', d.get('S'))
