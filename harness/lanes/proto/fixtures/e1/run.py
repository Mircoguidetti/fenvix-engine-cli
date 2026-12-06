#!/srv/rdo2-review/venv/bin/python
# run.py FIXTURE_DIR : runs one fixture on the review server (port 25499) and applies the round-2 rule as the plan states it.
#  - serial: every file in order on one copy of fresh;
#  - lanes: each slice on its own copy of fresh (pass 1);
#  - e1 (R2-1, R2-4, R2-5): for each cut k, the differing items D_k (lane k-1's end against fresh: relations by the
#    fp2-style hash in ctid order, rows as a multiset, sequences by last_value/is_called) and every statement of every
#    slice m >= k in the lane logs that names a relation of D_k. CLEARED / READS per statement; a sequence is read by
#    nextval (explicit, or an INSERT that leaves a nextval-default column out);
#  - residual: empty -> held by e1; sequences only -> b-seq; rows -> b-rows;
#  - b-seq (when fx.json says "bseq"): pass 2 of that slice from fresh with setval(fresh + sum of pass-1 advances),
#    the cut fingerprinted again against lane k-1's end (sequences);
#  - the outcome per file: serial against the lane's final pass, with FALSE GREEN marked.
# The parser is libpg_query through pglast (installed in ./venv); values are compared as text, as RL1 does.
import json, os, re, subprocess, sys, collections
from pglast.parser import parse_sql_json

PSQL = '/usr/lib/postgresql/16/bin/psql'
FX = os.path.abspath(sys.argv[1]); NAME = os.path.basename(FX)
CFG = json.load(open(os.path.join(FX, 'fx.json')))
LOG = '/srv/rdo2-review/pg.log'


def q(db, sql, app='harness'):
    r = subprocess.run([PSQL, '-h', '/tmp', '-p', '25499', '-U', 'postgres', '-d', db, '-qAtX', '-v', 'ON_ERROR_STOP=1', '-c', sql],
                       capture_output=True, text=True, env=dict(os.environ, PGAPPNAME=app))
    if r.returncode: raise RuntimeError(r.stderr)
    return r.stdout


def run_file(db, f):
    env = dict(os.environ, PGAPPNAME='test')
    user = CFG.get('role', {}).get(f, 'postgres')
    if f in CFG.get('pgoptions', {}): env['PGOPTIONS'] = CFG['pgoptions'][f]
    r = subprocess.run([PSQL, '-h', '/tmp', '-p', '25499', '-U', user, '-d', db, '-qAtX', '-f', os.path.join(FX, 'files', f + '.sql')],
                       capture_output=True, text=True, env=env)
    m = re.search(r'RESULT \S+ (PASS|FAIL)', r.stdout)
    return m.group(1) if m else 'FAIL(no result: %s)' % r.stderr.strip()[:120]


def mkdb(db):
    q('postgres', 'drop database if exists %s' % db); q('postgres', 'create database %s template %s_fresh' % (db, NAME))


def state(db):
    """relations: name -> (ctid-ordered hash, multiset of row json); sequences: name -> (last_value, is_called)"""
    rels = q(db, "select n.nspname||'.'||c.relname from pg_class c join pg_namespace n on n.oid=c.relnamespace where c.relkind='r' "
                 "and n.nspname not in ('pg_catalog','information_schema','pg_toast') order by 1").split()
    out = {}
    for r in rels:
        h = q(db, "select md5(coalesce(string_agg(t::text, '|' order by t.ctid),'')) from %s t" % r).strip()
        rows = [json.loads(x) for x in q(db, 'select to_jsonb(t)::text from %s t' % r).splitlines()]
        out[r] = ('R', h, rows)
    for s in q(db, "select n.nspname||'.'||c.relname from pg_class c join pg_namespace n on n.oid=c.relnamespace where c.relkind='S' order by 1").split():
        out[s] = ('S',) + tuple(q(db, 'select last_value||\' \'||is_called from %s' % s).split())
    return out


def counters(db):
    return {r.split('|')[0]: r.split('|', 1)[1] for r in q(db, "select schemaname||'.'||relname||'|'||seq_scan||','||coalesce(idx_scan,0)||','||n_tup_ins||','||n_tup_upd||','||n_tup_del from pg_stat_user_tables").splitlines()}


def catalog(db):
    cons = collections.defaultdict(list)
    for l in q(db, """select n.nspname||'.'||c.relname, k.contype, (select string_agg(a.attname, ',' order by u.o) from unnest(k.conkey) with ordinality u(a,o) join pg_attribute a on a.attrelid=k.conrelid and a.attnum=u.a),
        coalesce((select nn.nspname||'.'||cc.relname from pg_class cc join pg_namespace nn on nn.oid=cc.relnamespace where cc.oid=k.confrelid),''),
        coalesce((select string_agg(a.attname, ',' order by u.o) from unnest(k.confkey) with ordinality u(a,o) join pg_attribute a on a.attrelid=k.confrelid and a.attnum=u.a),'')
        from pg_constraint k join pg_class c on c.oid=k.conrelid join pg_namespace n on n.oid=c.relnamespace where k.contype in ('p','u','x','f')""").splitlines():
        rel, t, cols, ref, rcols = l.split('|'); cons[rel].append((t, cols.split(','), ref, rcols.split(',') if rcols else []))
    cols = collections.defaultdict(dict)
    for l in q(db, """select n.nspname||'.'||c.relname, a.attname, coalesce(pg_get_expr(d.adbin, d.adrelid),'') from pg_attribute a join pg_class c on c.oid=a.attrelid
        join pg_namespace n on n.oid=c.relnamespace left join pg_attrdef d on d.adrelid=a.attrelid and d.adnum=a.attnum
        where a.attnum>0 and not a.attisdropped and c.relkind in ('r','p') and n.nspname not in ('pg_catalog','information_schema')""").splitlines():
        rel, a, dflt = l.split('|', 2); cols[rel][a] = dflt
    userfn = set(q(db, "select proname from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname not in ('pg_catalog','information_schema')").split())
    views = set(q(db, "select n.nspname||'.'||c.relname from pg_class c join pg_namespace n on n.oid=c.relnamespace where c.relkind in ('v','m')").split())
    return cons, cols, userfn, views


def statements(db, off=0):
    out = []; cur = None
    pat = re.compile(r'^\S+ \S+ \S+ \[\d+\] db=(\S*) app=(\S*) (LOG|DETAIL|ERROR|STATEMENT):  (.*)$')
    fh = open(LOG, errors='replace'); fh.seek(off)
    for line in fh:
        m = pat.match(line.rstrip('\n'))
        if m:
            d, app, lvl, msg = m.groups(); cur = None
            if d == db and app == 'test' and lvl == 'LOG' and (msg.startswith('statement: ') or msg.startswith('execute ')):
                cur = {'sql': msg.split(': ', 1)[1]}; out.append(cur)
        elif cur is not None and line.startswith('\t'):
            cur['sql'] += '\n' + line.strip()
    return [s['sql'] for s in out]


def sval(v):
    if v is None: return None
    if isinstance(v, bool): return 'true' if v else 'false'
    return str(v)


def const(n):
    if 'TypeCast' in n: return const(n['TypeCast']['arg'])
    if 'A_Const' in n:
        c = n['A_Const']
        if c.get('isnull'): return None
        if 'ival' in c: return str(c['ival'].get('ival', 0))
        if 'sval' in c: return c['sval'].get('sval', '')
        if 'fval' in c: return c['fval'].get('fval', '')
        if 'boolval' in c: return 'true' if c['boolval'].get('boolval') else 'false'
    raise ValueError('not a constant')


def colname(n):
    f = [x['String']['sval'] for x in n['ColumnRef']['fields'] if 'String' in x]
    return f


def conjuncts(w):
    if w is None: return []
    if 'BoolExpr' in w:
        b = w['BoolExpr']
        if b['boolop'] == 'AND_EXPR': return [c for a in b['args'] for c in conjuncts(a)]
        return [w]
    return [w]


class Judge:
    def __init__(self, D, cons, cols, userfn, views):
        self.D, self.cons, self.cols, self.userfn, self.views = D, cons, cols, userfn, views

    def rel(self, rv):
        return '%s.%s' % (rv.get('schemaname', 'public'), rv['relname'])

    def diffvals(self, R, col):
        return {sval(r.get(col)) for r in self.D[R]['rows']}

    def judge(self, sql):
        """-> list of (item, verdict, why) for the items of D this statement touches"""
        res = []
        try: tree = json.loads(parse_sql_json(sql))
        except Exception as e: return [('*', 'READS', 'parse error (doubt)')]
        seen = []

        def walk(n, fn):
            if isinstance(n, dict):
                for k, v in n.items():
                    fn(k, v); walk(v, fn)
            elif isinstance(n, list):
                for x in n: walk(x, fn)
        # user functions and views: READ everything (R2-4)
        bad = []
        def f1(k, v):
            if k == 'FuncCall':
                nm = [x['String']['sval'] for x in v['funcname'] if 'String' in x][-1]
                if nm in self.userfn: bad.append('user function %s (R2-4)' % nm)
                if nm == 'nextval':
                    try: seen.append(('seqcall', const(v['args'][0])))
                    except Exception: bad.append('nextval on an unknown sequence')
            if k == 'RangeVar' and self.rel(v) in self.views: bad.append('view %s (R2-4)' % self.rel(v))
        walk(tree, f1)
        if bad: return [('*', 'READS', bad[0])]
        for k, s in seen:
            name = s if '.' in s else 'public.' + s
            if name in self.D: res.append((name, 'READS', 'nextval (MF5)'))
        assigned = set()
        def scope(k, v):
            if k in ('SelectStmt', 'UpdateStmt', 'DeleteStmt', 'InsertStmt'):
                refs = []
                def fr(n):
                    if isinstance(n, dict) and 'RangeVar' in n: refs.append(n['RangeVar'])
                    elif isinstance(n, dict) and 'JoinExpr' in n: fr(n['JoinExpr']['larg']); fr(n['JoinExpr']['rarg'])
                for x in v.get('fromClause', []) + v.get('usingClause', []): fr(x)
                if k in ('UpdateStmt', 'DeleteStmt'): refs.append(v['relation'])
                for rv in refs:
                    assigned.add(id(rv)); R = self.rel(rv)
                    if R in self.D and self.D[R]['kind'] == 'R': res.append(self.where(R, rv, refs, v.get('whereClause')))
                if k == 'InsertStmt':
                    assigned.add(id(v['relation'])); R = self.rel(v['relation'])
                    res.extend(self.insert(R, v))
        walk(tree, scope)
        def other(k, v):
            if k == 'RangeVar' and id(v) not in assigned and self.rel(v) in self.D: res.append((self.rel(v), 'READS', 'reference outside a resolved scope (doubt)'))
        walk(tree, other)
        return res

    def where(self, R, rv, refs, w):
        alias = (rv.get('alias') or {}).get('aliasname', rv['relname'])
        if not self.D[R]['rows']: return (R, 'CLEARED', 'no differing row in %s' % R)
        for c in conjuncts(w):
            if 'BoolExpr' in c: continue
            if 'A_Expr' not in c: continue
            e = c['A_Expr']; op = [x['String']['sval'] for x in e.get('name', [])]
            if 'ColumnRef' not in e.get('lexpr', {}): continue
            f = colname(e['lexpr'])
            if len(f) == 2 and f[0] != alias: continue
            col = f[-1]
            if col not in self.cols.get(R, {}): continue
            try:
                if e['kind'] == 'AEXPR_OP' and op == ['=']: vals = {const(e['rexpr'])}
                elif e['kind'] == 'AEXPR_IN': vals = {const(x) for x in e['rexpr']['List']['items']}
                else: continue
            except ValueError: continue
            if vals & self.diffvals(R, col): return (R, 'READS', '%s = a differing row\'s value %s' % (col, sorted(vals & self.diffvals(R, col))))
            return (R, 'CLEARED', '%s IN %s, disjoint from the differing rows (R2-5)' % (col, sorted(vals)))
        return (R, 'READS', 'no clearing conjunct (MF3/MF4)')

    def insert(self, R, v):
        out = []
        cols = [x['ResTarget']['name'] for x in v.get('cols', [])] or list(self.cols.get(R, {}))
        rows = []
        try:
            for vl in v['selectStmt']['SelectStmt']['valuesLists']:
                rows.append({c: const(x) for c, x in zip(cols, vl['List']['items'])})
        except (KeyError, ValueError): return [(R, 'READS', 'INSERT without literal VALUES (doubt)')] if R in self.D else []
        for c, d in self.cols.get(R, {}).items():
            if c not in cols:
                m = re.search(r"nextval\('([^']+)'", d)
                if m:
                    s = m.group(1); s = s if '.' in s else 'public.' + s
                    if s in self.D: out.append((s, 'READS', 'INSERT leaves %s to nextval (MF5)' % c))
        if R in self.D and self.D[R]['kind'] == 'R':
            why = None
            for t, kc, ref, rc in self.cons.get(R, []):
                if t == 'f': continue
                for r in rows:
                    if any(c not in r for c in kc):
                        if self.D[R]['rows']: why = why or 'generated key %s: value unknown (doubt)' % kc
                        continue
                    tup = tuple(r[c] for c in kc)
                    if any(tuple(sval(d.get(c)) for c in kc) == tup for d in self.D[R]['rows']): why = why or 'key %s=%s collides with a differing row (R2-1)' % (kc, tup)
            out.append((R, 'READS', why) if why else (R, 'CLEARED', 'every unique/exclusion key disjoint from the differing rows (R2-1)'))
        for t, kc, ref, rc in self.cons.get(R, []):
            if t == 'f' and ref in self.D and self.D[ref]['kind'] == 'R':
                hit = [r for r in rows if any(tuple(r.get(c) for c in kc) == tuple(sval(d.get(c)) for c in rc) for d in self.D[ref]['rows'])]
                out.append((ref, 'READS', 'FK value is a differing parent row (R2-1)') if hit else (ref, 'CLEARED', 'FK values disjoint from the differing parent rows (R2-1)'))
        return out


def diff(end, fresh):
    D = {}
    for k in set(end) | set(fresh):
        a, b = end.get(k), fresh.get(k)
        if a == b: continue
        if (a or b)[0] == 'S': D[k] = {'kind': 'S', 'lane': a[1:] if a else None, 'fresh': b[1:] if b else None}; continue
        if a and b and a[1] == b[1]: continue
        ca = collections.Counter(json.dumps(r, sort_keys=True) for r in (a[2] if a else []))
        cb = collections.Counter(json.dumps(r, sort_keys=True) for r in (b[2] if b else []))
        rows = [json.loads(x) for x in (ca - cb) + (cb - ca)]   # both versions: lane-only rows and fresh-only rows
        D[k] = {'kind': 'R', 'rows': rows, 'order_only': not rows}
    return D


def judge_cut(k, ends, logs, cat):
    D = diff(ends[k - 1], ends[0])
    J = Judge(D, *cat)
    verdict = {i: [] for i in D}
    for m in range(k - 1, len(logs)):
        for s in logs[m]:
            for item, v, why in J.judge(s):
                if item == '*':
                    for i in D: verdict[i].append(('READS', why, m, s))
                else: verdict[item].append((v, why, m, s))
    resid = {i for i, vs in verdict.items() if any(v == 'READS' for v, *_ in vs)}
    return D, verdict, resid


def show_cut(k, D, verdict, resid, label):
    print('  cut %d (%s): D_%d = %s' % (k, label, k, ', '.join('%s%s' % (i, '' if D[i]['kind'] == 'S' else ' (%d differing rows%s)' % (len(D[i]['rows']), ', order only' if D[i]['order_only'] else '')) for i in sorted(D)) or 'empty'))
    for i in sorted(D):
        vs = verdict[i]
        if not vs: print('    %-24s no statement of a later slice names it -> CLEARED' % i)
        for v, why, m, s in vs: print('    %-24s %-7s slice %d: %s | %s' % (i, v, m + 1, why, s[:110]))
    if not D: kind = 'held by the fingerprint'
    elif not resid: kind = 'HELD by e1 (residual empty)'
    elif all(D[i]['kind'] == 'S' for i in resid): kind = 'residual sequences only -> b-seq'
    else: kind = 'residual rows -> b-rows (or not used)'
    print('    => %s' % kind)
    return kind


def main():
    order, slices = CFG['order'], CFG['slices']
    q('postgres', 'drop database if exists %s_fresh' % NAME); q('postgres', 'create database %s_fresh' % NAME)
    subprocess.run([PSQL, '-h', '/tmp', '-p', '25499', '-U', 'postgres', '-d', NAME + '_fresh', '-qAtX', '-v', 'ON_ERROR_STOP=1', '-f', os.path.join(FX, 'fresh.sql')],
                   check=True, capture_output=True, env=dict(os.environ, PGAPPNAME='harness'))
    fresh = state(NAME + '_fresh'); cat = catalog(NAME + '_fresh')
    mkdb(NAME + '_serial'); serial = {f: run_file(NAME + '_serial', f) for f in order}
    ends, logs, lane, ctr = [fresh], [], {}, []
    for i, sl in enumerate(slices):
        db = '%s_lane%d' % (NAME, i + 1); mkdb(db); c0 = counters(db); off = os.path.getsize(LOG)
        for f in sl: lane[f] = run_file(db, f)
        c1 = counters(db); ends.append(state(db)); logs.append(statements(db, off))
        ctr.append(sorted(r for r in c1 if c1[r] != c0.get(r, '0,0,0,0,0')))
    # ends[i] = lane i's end (ends[0] = fresh); logs[m] = slice m+1's statements
    ends_slices = [fresh] + ends[1:]
    print('== %s: slices %s' % (NAME, slices))
    for i, c in enumerate(ctr): print('  lane %d: relations whose counters moved: %s' % (i + 1, ', '.join(c) or '-'))
    print('-- pass 1, e1 per cut, as the plan states it (statements on D_k\'s relations, every later slice)')
    kinds = {}
    for k in range(2, len(slices) + 1):
        D, v, r = judge_cut(k - 1 + 1, ends_slices, logs, cat) if False else judge_cut(k, ends_slices, logs, cat)
        kinds[k] = show_cut(k, D, v, r, 'pass 1')
    final_ends, final_logs, final = list(ends_slices), list(logs), dict(lane)
    if CFG.get('bseq'):
        print('-- b-seq pass 2 (R2-3): slice k again from fresh, setval to fresh + sum of pass-1 advances of slices < k')
        for k in sorted(kinds):
            if 'b-seq' not in kinds[k]: continue
            db = '%s_lane%dp2' % (NAME, k); mkdb(db); off = os.path.getsize(LOG)
            for s, (_, lv0, ic0) in [(s, fresh[s]) for s in fresh if fresh[s][0] == 'S']:
                adv = sum(int(ends_slices[j][s][1]) - int(lv0) for j in range(1, k))
                if adv: q(db, "select setval('%s', %d)" % (s, int(lv0) + adv))
                st = state(db)[s][1:]; prev = final_ends[k - 1][s][1:]
                print('  cut %d: %s setval %d; lane %d start %s, lane %d final end %s -> %s' % (k, s, int(lv0) + adv, k, st, k - 1, prev, 'equal: HELD' if st == prev else 'differ: fails closed'))
            for f in slices[k - 1]: final[f] = run_file(db, f)
            final_ends[k] = state(db); final_logs[k - 1] = statements(db, off)
        print('-- the plan does not re-judge later cuts on the pass-2 ends; the same cuts re-judged on the final pass, for comparison:')
        for k in range(2, len(slices) + 1):
            D, v, r = judge_cut(k, final_ends, final_logs, cat); show_cut(k, D, v, r, 're-judged on final pass')
    print('-- outcome per file: serial against the lane (final pass)')
    for f in order:
        tag = 'FALSE GREEN' if serial[f] == 'FAIL' and final[f] == 'PASS' else ('engine red' if serial[f] == 'PASS' and final[f] != 'PASS' else '')
        print('  %-8s serial %-5s lane %-5s %s' % (f, serial[f], final[f], tag))


main()
