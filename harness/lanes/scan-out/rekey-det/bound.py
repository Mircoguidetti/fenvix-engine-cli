# bound.py PROTO : "Bound with scheduling noise" (coordinator 05:03), saved data only, both rekey 1/4 determinism runs.
# classes.py's probe_mode and combine (imported unchanged) give each run's item classes; the per-cut test is classes.outcome's
# (fp_only verbatim, a fingerprint-only cut provable when every item it names is removable), with removability per (item, k):
#   1: every classed item (leftover, mixed: the writer-replay stand-in; noise: clock/random columns at their upper bound)
#      is removable, except security_events at every cut k >= 17 (scheduling noise, support-cases.test.ts:335);
#   2: as 1, and also kept failing: the items whose A/B difference is not resolved to a clock or random column by the
#      CAPDUMP rows (no dump of their differing rows: the noise-class relations and webauthn_challenges).
import json, sys
sys.path.insert(0, sys.argv[1]); import classes, scan
RESOLVED = {'security_events', 'signing_keys', 'tenant_mcp_refresh_tokens', 'tenant_oauth_auth_codes', 'tenant_oauth_clients'}  # noise.json
def fp_only(v):
    w = v.get('why') or ''
    return not v.get('provable') and w.startswith('service fingerprint') and 'did not reach' not in w and 'unflushed' not in w and 'bytes since' not in w
for run in ('/srv/tri/rekey-det-1/run', '/srv/tri/rekey-det-2/run'):
    per = classes.probe_mode(run + '/scan')
    ic = {name.replace('"', '').rsplit(':', 1)[-1]: classes.combine(ks.values()) for (db, name), ks in per.items()}
    d = json.load(open(run + '/scan.json')); c = d['cuts']
    unresolved = sorted(n for n, cl in ic.items() if cl in ('noise', 'mixed') and n not in RESOLVED and not n.startswith('pg_'))
    for label, keep in (('1 security_events kept from F17', set()), ('2 also unresolved kept', set(unresolved))):
        prov = {}
        for k, v in c.items():
            k = int(k); ok = bool(v.get('provable'))
            if not ok and fp_only(v):
                diff = [x.split('.', 1)[-1] for x in v.get('differing') or []]
                def removable(x):
                    n = x if x in ic else ('public.' + x if 'public.' + x in ic else x)
                    if ic.get(n) not in ('leftover', 'mixed', 'noise'): return False
                    if x == 'security_events' and k >= 17: return False
                    return x not in keep
                ok = bool(diff) and all(removable(x) for x in diff)
            prov[k] = {'provable': ok}
        r = scan.largest(d['times_s'], prov, {}, [])
        pk = sorted(k for k, p in prov.items() if p['provable'])
        print('%s | %s: provable cuts %d, S %d, longest %s s; last provable cut %s; provable cuts >= 17: %d' % (
            run.split('/')[3], label, len(pk), r['S'], round(r['longest'], 1), max(pk) if pk else None, sum(k >= 17 for k in pk)))
    print('%s | unresolved items (kept in 2): %s' % (run.split('/')[3], ', '.join(unresolved)))
    print('%s | fp-only cuts %d of %d; cuts naming security_events: %d (from F17: %d)' % (run.split('/')[3], sum(fp_only(v) for v in c.values()), len(c),
          sum('security_events' in ' '.join(v.get('differing') or []) for v in c.values()),
          sum('security_events' in ' '.join(v.get('differing') or []) for k, v in c.items() if int(k) >= 17)))
