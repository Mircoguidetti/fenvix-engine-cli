# q_report.py RUN : Probe Q's per-relation report for one run (run_m.sh's OUT with C1=1): for each relation that differs
# at slice 2's boundary, its read counters (seq_scan, seq_tup_read, idx_scan, idx_tup_fetch) and write counters
# (n_tup_ins/upd/del) in lane 2 between the boundary and the end of slice 2, the files whose interval moved each kind,
# and the job's statements in lane 2's server log that name it (the engine's own fingerprint and counter queries left
# out), by kind (read: SELECT/EXISTS/JOIN/WHERE-reaching; write: INSERT/UPDATE/DELETE/TRUNCATE).
import json, re, sys
R = sys.argv[1]; A = R + '/rec/2'
ld = lambda p: json.load(open(p))
b = ld(R + '/boundary.json')[0]; sl = ld(R + '/rec/slices.json')[1]
base = sl.get('overlap') or 'pre'
samples = [(base, ld('%s/stats-%s.json' % (A, base)))] + [(k, ld('%s/stats-%s.json' % (A, k))) for k in sl['keys']] + [('end', ld(A + '/stats-end.json'))]
RD, WR = (0, 1, 2, 3), (4, 5, 6)
ENGINE = re.compile(r"md5\(coalesce\(string_agg|json_object_agg|json_build_object\('rels'|pg_stat_activity where backend_type|from pg_class order by oid|pg_database where datallowconn|relpersistence|pg_statio_all_sequences|pg_settings")
log = [l for l in open(A + '/pg.log', errors='replace') if ('statement:' in l or ' execute ' in l) and not ENGINE.search(l)]
out = {'run': R, 'boundary_why': b['why'], 'differing': []}
for r in b.get('readset', []):
    name = r['item']; short = name.split('.', 1)[1]
    d = lambda idx: [k for (k0, s0), (k, s1) in zip(samples, samples[1:]) if any((s1.get(name) or [0]*15)[i] != (s0.get(name) or [0]*15)[i] for i in idx)]
    tot = lambda idx: {i: (samples[-1][1].get(name) or [0]*15)[i] - (samples[0][1].get(name) or [0]*15)[i] for i in idx}
    pat = re.compile(r'"?\b%s\b"?' % re.escape(short))
    sts = [l.split('LOG:', 1)[1].strip() for l in log if pat.search(l)]
    rd = [x for x in sts if re.search(r'\b(select|exists)\b', x, re.I) and not re.match(r'(statement: |execute \S+: )\s*(insert|update|delete|truncate)\b', x, re.I)]
    wr = [x for x in sts if x not in rd]
    norm = lambda xs: sorted({re.sub(r'\s+', ' ', x)[:300] for x in xs})
    out['differing'].append({'relation': name, 'read_counters_delta': dict(zip(['seq_scan', 'seq_tup_read', 'idx_scan', 'idx_tup_fetch'], tot(RD).values())),
        'write_counters_delta': dict(zip(['n_tup_ins', 'n_tup_upd', 'n_tup_del'], tot(WR).values())),
        'files_reading': d(RD), 'files_writing': d(WR), 'read_statements': len(rd), 'write_statements': len(wr),
        'read_statement_forms': norm(rd)[:6], 'write_statement_forms': norm(wr)[:3]})
print(json.dumps(out, indent=1))
