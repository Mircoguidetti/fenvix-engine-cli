# bound_rl1.py PROTO : RL1's counterfactual (coordinator 05:05, item 3), saved data only. As bound.py's counterfactual 2
# (every classed item removable except the unresolved ones and security_events where scheduling noise reaches it), but a cut
# k after the noise writer W is accepted for security_events whenever no file from k on READS W's rows (rl1.py: only F32,
# test/list-pagination.test.ts, `WHERE 1=1`). Writer: F16 in det-1 and det-2 (Cross-run noise), F9 in rl1-1 (this run).
import json, sys
sys.path.insert(0, sys.argv[1]); import classes, scan
READS = {32}
RESOLVED = {'security_events', 'signing_keys', 'tenant_mcp_refresh_tokens', 'tenant_oauth_auth_codes', 'tenant_oauth_clients'}
def fp_only(v):
    w = v.get('why') or ''
    return not v.get('provable') and w.startswith('service fingerprint') and 'did not reach' not in w and 'unflushed' not in w and 'bytes since' not in w
for run, W in (('/srv/tri/rekey-det-1/run', 16), ('/srv/tri/rekey-det-2/run', 16), ('/srv/tri/rekey-rl1-1/run', 9)):
    per = classes.probe_mode(run + '/scan')
    ic = {name.replace('"', '').rsplit(':', 1)[-1]: classes.combine(ks.values()) for (db, name), ks in per.items()}
    unresolved = {n for n, cl in ic.items() if cl in ('noise', 'mixed') and n not in RESOLVED and not n.startswith('pg_')}
    d = json.load(open(run + '/scan.json')); c = d['cuts']
    for label, rl in (('counterfactual 2 (no row-level read-set)', False), ('RL1: accepted when no file from k on READS', True)):
        prov = {}
        for k, v in c.items():
            k = int(k); ok = bool(v.get('provable'))
            if not ok and fp_only(v):
                diff = [x.split('.', 1)[-1] for x in v.get('differing') or []]
                def removable(x):
                    n = x if x in ic else 'public.' + x
                    if ic.get(n) not in ('leftover', 'mixed', 'noise'): return False
                    if x in unresolved: return False
                    if x == 'security_events' and k > W:
                        return rl and not any(r >= k for r in READS)
                    return True
                ok = bool(diff) and all(removable(x) for x in diff)
            prov[k] = {'provable': ok}
        r = scan.largest(d['times_s'], prov, {}, [])
        pk = sorted(k for k, p in prov.items() if p['provable'])
        print('%s (writer F%d) | %s: provable cuts %d, S %d, longest %s s; cuts > 32: %d' % (run.split('/')[3], W, label, len(pk), r['S'], round(r['longest'], 1), sum(k > 32 for k in pk)))
    print('   unresolved kept:', len(unresolved), '| fp-only cuts', sum(fp_only(v) for v in c.values()))
