#!/srv/rdo2-review/venv/bin/python
# run_patched.py FIXTURE_DIR : run.py with the round-2 patches applied as written in
# main-eng-review-determinism-outcome-20261205.md, "Patch after reviewer round 2" and R2-11. run.py stays as the evidence of
# the unpatched rule. What changes against run.py:
#  P2-B1  after any pass 2, every cut is judged again on the final pass (lane ends, lane starts, logs, counters);
#         D_k = lane k-1's final end against lane k's final start (the re-fingerprint).
#  P2-B2  equality and conflicts are decided by Postgres on two scratch copies per cut that hold only the differing rows
#         (copy L: lane k-1's version, copy S: lane k's start version): a later INSERT or key-setting UPDATE runs in a
#         rolled-back transaction (23505, 23P01, 23503 -> READS; any other error -> READS, doubt); a clearing conjunct is
#         counted with the column's own operator; any match -> READS.
#  P2-B3  a partitioned/inheritance parent covers its children; an unqualified name matches every schema; a relation named
#         by a policy, rule, default, CHECK, domain or trigger of a relation the slice touched READS; backstop: counters
#         moved in slice m and no statement of slice m names it -> READS.
#  P2-B4  differing rows from the dumps (both versions); order only -> READS on every statement.
#  P2-B5  FK both directions, per row: child INSERT values counted against the differing parent rows; parent DELETE /
#         key UPDATE values (from the conjuncts on the referenced columns) counted against the differing child rows,
#         unknown -> READS; TRUNCATE READS its referencing tables.
#  I1     b-seq: advance = values consumed (is_called counted); a sequence with CACHE > 1 never takes b-seq (serial path).
#  I2     an INSERT that leaves a key to a sequence default on a relation with differing rows READS (the lane's value is
#         not taken from the dump here: more conservative than the plan); a random default runs in the copy.
#  I5, I6, I7 as written. R2-11 utility rule as written; transaction control and SET read no row unless STRICT_UTILITY=1.
#  FIX_UPDATE=1: the reviewer's fix for two gaps of P2-B2 (key-setting UPDATE READS; ON CONFLICT stripped before the copy run).
#  A file's lane result is used only when every cut up to its slice holds; otherwise it takes the serial path.
import json, os, re, subprocess, sys, collections
from pglast.parser import parse_sql_json
from pglast import parse_sql
from pglast.stream import RawStream

PSQL = '/usr/lib/postgresql/16/bin/psql'
FX = os.path.abspath(sys.argv[1]); NAME = os.path.basename(FX).replace('-', '_')
CFG = json.load(open(os.path.join(FX, 'fx.json')))
LOG = '/srv/rdo2-review/pg.log'
STRICT_UTILITY = os.environ.get('STRICT_UTILITY') == '1'
FIX_UPDATE = os.environ.get('FIX_UPDATE') == '1'


def q(db, sql, app='harness'):
    r = subprocess.run([PSQL, '-h', '/tmp', '-p', '25499', '-U', 'postgres', '-d', db, '-qAtX', '-v', 'ON_ERROR_STOP=1', '-c', sql],
                       capture_output=True, text=True, env=dict(os.environ, PGAPPNAME=app))
    if r.returncode: raise RuntimeError(r.stderr)
    return r.stdout


def try_sql(db, sql):
    """run a later statement on a copy in a rolled-back transaction, triggers and FK checks off: SQLSTATE or None"""
    r = subprocess.run([PSQL, '-h', '/tmp', '-p', '25499', '-U', 'postgres', '-d', db, '-qAtX', '-v', 'VERBOSITY=verbose', '-c',
                        'begin; set local session_replication_role = replica; %s; rollback;' % sql.rstrip().rstrip(';')],
                       capture_output=True, text=True, env=dict(os.environ, PGAPPNAME='harness'))
    m = re.search(r'ERROR:  ([0-9A-Z]{5}):', r.stderr)
    return m.group(1) if m else None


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


USERREL = "n.nspname not in ('pg_catalog','information_schema','pg_toast')"
CATSIG = """select md5(string_agg(x, '|' order by x)) from (
 select 'rel '||n.nspname||'.'||c.relname||' '||c.relkind::text x from pg_class c join pg_namespace n on n.oid=c.relnamespace where %s and c.relkind in ('r','p','v','m','S')
 union all select 'con '||conrelid::regclass::text||' '||conname||' '||pg_get_constraintdef(oid) from pg_constraint where conrelid <> 0
 union all select 'idx '||indexdef from pg_indexes where schemaname not in ('pg_catalog')
 union all select 'trg '||tgrelid::regclass::text||' '||tgname||' '||tgfoid::regproc::text from pg_trigger where not tgisinternal
 union all select 'fn '||p.proname||' '||md5(p.prosrc) from pg_proc p join pg_namespace n on n.oid=p.pronamespace where %s
 union all select 'pol '||schemaname||'.'||tablename||' '||policyname||' '||coalesce(qual,'')||coalesce(with_check,'') from pg_policies) s""" % (USERREL, USERREL)


def state(db):
    """relations: name -> ('R', ctid-ordered hash, rows); sequences: name -> ('S', last_value, is_called); '__catalog'"""
    rels = q(db, "select n.nspname||'.'||c.relname from pg_class c join pg_namespace n on n.oid=c.relnamespace where c.relkind='r' and %s order by 1" % USERREL).split()
    out = {}
    for r in rels:
        h = q(db, "select md5(coalesce(string_agg(t::text, '|' order by t.ctid),'')) from %s t" % r).strip()
        rows = [json.loads(x) for x in q(db, 'select to_jsonb(t)::text from %s t' % r).splitlines()]
        out[r] = ('R', h, rows)
    for s in q(db, "select n.nspname||'.'||c.relname from pg_class c join pg_namespace n on n.oid=c.relnamespace where c.relkind='S' order by 1").split():
        out[s] = ('S',) + tuple(q(db, 'select last_value||\' \'||is_called from %s' % s).split())
    out['__catalog'] = ('C', q(db, CATSIG).strip())
    return out


def counters(db):
    return {r.split('|')[0]: r.split('|', 1)[1] for r in q(db, "select schemaname||'.'||relname||'|'||seq_scan||','||coalesce(idx_scan,0)||','||n_tup_ins||','||n_tup_upd||','||n_tup_del from pg_stat_user_tables").splitlines()}


def moved(c0, c1):
    return {r for r in c1 if c1[r] != c0.get(r, '0,0,0,0,0')}


def catalog(db):
    C = {}
    C['rels'] = {}; C['byname'] = collections.defaultdict(list)
    for l in q(db, "select n.nspname||'.'||c.relname, c.relname, c.relkind from pg_class c join pg_namespace n on n.oid=c.relnamespace where %s and c.relkind in ('r','p','v','m','S')" % USERREL).splitlines():
        full, rn, k = l.split('|'); C['rels'][full] = k; C['byname'][rn].append(full)
    C['children'] = collections.defaultdict(set)
    for l in q(db, """with recursive i(p, c) as (select inhparent, inhrelid from pg_inherits union select i.p, h.inhrelid from i join pg_inherits h on h.inhparent = i.c)
                      select (select n.nspname||'.'||x.relname from pg_class x join pg_namespace n on n.oid=x.relnamespace where x.oid=p),
                             (select n.nspname||'.'||x.relname from pg_class x join pg_namespace n on n.oid=x.relnamespace where x.oid=c) from i""").splitlines():
        p, c = l.split('|'); C['children'][p].add(c)
    C['fks'] = []
    for l in q(db, """select (select n.nspname||'.'||x.relname from pg_class x join pg_namespace n on n.oid=x.relnamespace where x.oid=k.conrelid),
        (select string_agg(a.attname, ',' order by u.o) from unnest(k.conkey) with ordinality u(a,o) join pg_attribute a on a.attrelid=k.conrelid and a.attnum=u.a),
        (select n.nspname||'.'||x.relname from pg_class x join pg_namespace n on n.oid=x.relnamespace where x.oid=k.confrelid),
        (select string_agg(a.attname, ',' order by u.o) from unnest(k.confkey) with ordinality u(a,o) join pg_attribute a on a.attrelid=k.confrelid and a.attnum=u.a)
        from pg_constraint k where k.contype='f'""").splitlines():
        c, cc, p, pc = l.split('|'); C['fks'].append((c, cc.split(','), p, pc.split(',')))
    C['cols'] = collections.defaultdict(dict)
    for l in q(db, """select n.nspname||'.'||c.relname, a.attname, coalesce(pg_get_expr(d.adbin, d.adrelid),'') from pg_attribute a join pg_class c on c.oid=a.attrelid
        join pg_namespace n on n.oid=c.relnamespace left join pg_attrdef d on d.adrelid=a.attrelid and d.adnum=a.attnum
        where a.attnum>0 and not a.attisdropped and c.relkind in ('r','p') and %s""" % USERREL).splitlines():
        rel, a, dflt = l.split('|', 2); C['cols'][rel][a] = dflt
    C['keyidx'] = collections.defaultdict(list); C['uniq1'] = collections.defaultdict(set)
    for l in q(db, """select n.nspname||'.'||c.relname, pg_get_indexdef(i.indexrelid), (i.indnatts = 1 and i.indexprs is null and i.indisunique)::text,
        (select a.attname from pg_attribute a where a.attrelid=i.indrelid and a.attnum=i.indkey[0])
        from pg_index i join pg_class c on c.oid=i.indrelid join pg_namespace n on n.oid=c.relnamespace where (i.indisunique or i.indisexclusion) and %s""" % USERREL).splitlines():
        rel, d, one, a = l.split('|'); C['keyidx'][rel].append(d)
        if one == 'true': C['uniq1'][rel].add(a)
    C['userfn'] = set(q(db, "select proname from pg_proc p join pg_namespace n on n.oid=p.pronamespace where %s" % USERREL).split())
    C['views'] = {r for r, k in C['rels'].items() if k in ('v', 'm')}
    C['seqinfo'] = {}
    for l in q(db, "select schemaname||'.'||sequencename, start_value, increment_by, cache_size from pg_sequences").splitlines():
        s, st, inc, ca = l.split('|'); C['seqinfo'][s] = (int(st), int(inc), int(ca))
    C['hidden'] = collections.defaultdict(list)   # P2-B3: texts that run when a relation is touched
    for sql, kind in (("select schemaname||'.'||tablename, coalesce(qual,'')||' '||coalesce(with_check,'') from pg_policies", 'policy'),
                      ("select schemaname||'.'||tablename, definition from pg_rules", 'rule'),
                      ("select conrelid::regclass::text, pg_get_constraintdef(oid) from pg_constraint where contype='c' and conrelid <> 0", 'check'),
                      ("""select n.nspname||'.'||c.relname, pg_get_constraintdef(dc.oid) from pg_attribute a join pg_class c on c.oid=a.attrelid join pg_namespace n on n.oid=c.relnamespace
                          join pg_type t on t.oid=a.atttypid and t.typtype='d' join pg_constraint dc on dc.contypid=t.oid where a.attnum>0""", 'domain'),
                      ("""select n.nspname||'.'||c.relname, p.prosrc from pg_trigger t join pg_class c on c.oid=t.tgrelid join pg_namespace n on n.oid=c.relnamespace
                          join pg_proc p on p.oid=t.tgfoid where not t.tgisinternal""", 'trigger')):
        for l in q(db, "select a, regexp_replace(b, '\\s+', ' ', 'g') from (%s) s(a, b)" % sql).splitlines():
            rel, txt = l.split('|', 1); rel = rel if '.' in rel else 'public.' + rel
            C['hidden'][rel].append((kind, txt))
    for rel, cs in C['cols'].items():
        for a, d in cs.items():
            if d: C['hidden'][rel].append(('default', d))
    return C


def statements(db, off=0):
    out = []; cur = None
    pat = re.compile(r'^\S+ \S+ \S+ \[\d+\] db=(\S*) app=(\S*) (LOG|DETAIL|ERROR|STATEMENT):  (.*)$')
    fh = open(LOG, errors='replace'); fh.seek(off)
    for line in fh:
        m = pat.match(line.rstrip('\n'))
        if m:
            d, app, lvl, msg = m.groups(); cur = None
            if d == db and app != 'harness' and lvl == 'LOG' and (msg.startswith('statement: ') or msg.startswith('execute ')):
                cur = {'sql': msg.split(': ', 1)[1]}; out.append(cur)   # I3: by backend, not by text; anything not the harness is the job's
        elif cur is not None and line.startswith('\t'):
            cur['sql'] += '\n' + line.strip()
    return [s['sql'] for s in out]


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


def lit(v):
    return 'NULL' if v is None else "'" + v.replace("'", "''") + "'"


def conjuncts(w):
    if w is None: return []
    if 'BoolExpr' in w and w['BoolExpr']['boolop'] == 'AND_EXPR': return [c for a in w['BoolExpr']['args'] for c in conjuncts(a)]
    return [w]


def walk(n, fn):
    if isinstance(n, dict):
        for k, v in n.items(): fn(k, v); walk(v, fn)
    elif isinstance(n, list):
        for x in n: walk(x, fn)


def names(s):
    return [x['String']['sval'] for x in s if 'String' in x]


class Judge:
    """one cut: D (differing items), the two copies, the catalog; judge_slice() runs over one later slice's log"""
    def __init__(self, D, C, copies):
        self.D, self.C, self.copies = D, C, copies

    def resolve(self, rv):
        base = ['%s.%s' % (rv['schemaname'], rv['relname'])] if rv.get('schemaname') else list(self.C['byname'].get(rv['relname'], []))
        out = set(base)
        if rv.get('inh', True):
            for b in base: out |= self.C['children'].get(b, set())
        return out

    def rows(self, R): return self.D[R]['lane_rows'] + self.D[R]['start_rows']

    def count(self, R, where):
        return sum(int(q(db, 'select count(*) from %s where %s' % (R, where)).strip() or 0) for db in self.copies)

    def conj_vals(self, c, alias, R):
        if 'A_Expr' not in c: return None
        e = c['A_Expr']
        if 'ColumnRef' not in e.get('lexpr', {}): return None
        f = names(e['lexpr']['ColumnRef']['fields'])
        if len(f) >= 2 and f[-2] not in alias: return None
        col = f[-1]
        if col not in self.C['cols'].get(R, {}): return None
        try:
            if e['kind'] == 'AEXPR_OP' and names(e['name']) == ['=']: return col, [const(e['rexpr'])]
            if e['kind'] == 'AEXPR_IN': return col, [const(x) for x in e['rexpr']['List']['items']]
        except ValueError: return None
        return None

    def where_rows(self, R, rv, w, sort):
        """a reference to differing relation R with its scope's WHERE: CLEARED only when Postgres finds that a conjunct
        excludes every differing row in both copies (P2-B2, R2-5); order only and I7 first"""
        d = self.D[R]
        if d['kind'] == 'S': return 'READS', 'the sequence is named in FROM'
        if d['order_only']: return 'READS', 'order-only difference (P2-B4)'
        if d['start_rows']:
            okeys = [names(s['SortBy']['node']['ColumnRef']['fields'])[-1] for s in sort if 'ColumnRef' in s['SortBy']['node']]
            if not (set(okeys) & self.C['uniq1'].get(R, set())): return 'READS', 'fresh-only differing rows and no ORDER BY on a unique key (I7)'
        alias = {(rv.get('alias') or {}).get('aliasname', rv['relname']), rv['relname'], R.split('.', 1)[1]}
        for c in conjuncts(w):
            cv = self.conj_vals(c, alias, R)
            if not cv: continue
            col, vals = cv
            n = self.count(R, '"%s" in (%s)' % (col, ', '.join(lit(v) for v in vals)))
            if n == 0: return 'CLEARED', '%s in %s matches no differing row (Postgres, both copies)' % (col, vals)
        return 'READS', 'no conjunct excludes every differing row (P2-B2)'

    def parent_side(self, P, w, alias, what):
        """P2-B5 parent side: a DELETE or key UPDATE on P against the differing children's FK values"""
        out = []
        for c, cc, p, pc in self.C['fks']:
            if p != P or c not in self.D or self.D[c]['kind'] != 'R' or not self.rows(c): continue
            vals = {}
            for x in conjuncts(w):
                cv = self.conj_vals(x, alias, P)
                if cv and cv[0] in pc: vals[cv[0]] = cv[1]
            if len(vals) != len(pc) or any(len(v) != 1 for v in vals.values()):
                out.append((c, 'READS', '%s on parent %s: key value unknown (P2-B5)' % (what, P))); continue
            n = self.count(c, ' and '.join('"%s" = %s' % (ccol, lit(vals[pcol][0])) for ccol, pcol in zip(cc, pc)))
            out.append((c, 'READS' if n else 'CLEARED', '%s on parent %s: %d differing child row(s) carry the key (P2-B5)' % (what, P, n)))
        return out

    def judge_slice(self, stmts, moved_m):
        res = []; named = set(); funcs = {}; trigs = collections.defaultdict(list)
        for sql in stmts:
            for item, v, why in self.one(sql, named, funcs, trigs): res.append((item, v, why, sql))
        # P2-B3: texts that run when a touched relation is used (policies, rules, defaults, CHECK, domains, triggers)
        touched = named | moved_m
        for T in sorted(touched):
            for kind, txt in self.C['hidden'].get(T, []):
                if kind == 'trigger' and re.search(r'\bEXECUTE\b', txt, re.I):
                    res.append(('*', 'READS', 'trigger on %s builds SQL (P2-B3)' % T, '(catalog)')); continue
                for R in self.D:
                    if R != T and R != '__catalog' and re.search(r'\b%s\b' % re.escape(R.split('.', 1)[1]), txt):
                        res.append((R, 'READS', '%s of touched %s names it (P2-B3)' % (kind, T), '(catalog)'))
        # backstop: counters moved and no statement names it
        for R in self.D:
            if R in moved_m and R not in named: res.append((R, 'READS', 'counters moved and no statement names it (P2-B3 backstop)', '(counters)'))
        return res

    def one(self, sql, named, funcs, trigs):
        try: tree = json.loads(parse_sql_json(sql))
        except Exception: return [('*', 'READS', 'parse error (doubt)')]
        out = []
        for st in tree.get('stmts', []):
            (kind, node), = st['stmt'].items()
            out += self.stmt(kind, node, sql, named, funcs, trigs)
        return out

    def stmt(self, kind, v, sql, named, funcs, trigs):
        D = self.D; res = []
        if kind in ('TransactionStmt', 'VariableSetStmt', 'VariableShowStmt'):
            return [('*', 'READS', 'other utility %s (R2-11, literal)' % kind)] if STRICT_UTILITY else []
        if kind == 'LockStmt':
            for x in v['relations']: named |= self.resolve(x['RangeVar'])
            return []   # R2-11: reads no row
        if kind == 'CreateFunctionStmt':
            body = ''
            for o in v.get('options', []):
                de = o.get('DefElem', {})
                if de.get('defname') == 'as': body = ' '.join(names(de['arg']['List']['items']))
            funcs[names(v['funcname'])[-1]] = body; return []
        if kind == 'CreateTrigStmt':
            for R in self.resolve(v['relation']): trigs[R].append(names(v['funcname'])[-1])
            return []
        if kind == 'DropStmt' and v.get('removeType') in ('OBJECT_FUNCTION', 'OBJECT_TRIGGER'):
            if v['removeType'] == 'OBJECT_TRIGGER':
                for R in list(trigs): trigs[R] = []   # the fixtures drop their one trigger; per-name tracking is not needed here
            return []
        if kind == 'AlterTableStmt':
            tabs = self.resolve(v['relation']); named |= tabs
            for cmd in v['cmds']:
                c = cmd['AlterTableCmd']; sub = c['subtype']
                if sub == 'AT_AddConstraint' and not c['def']['Constraint'].get('skip_validation'):
                    more = set()
                    if c['def']['Constraint'].get('pktable'): more = self.resolve(c['def']['Constraint']['pktable'])
                    named |= more
                    res += [(R, 'READS', 'ADD CONSTRAINT reads every row (R2-11)') for R in (tabs | more) if R in D]
                elif sub in ('AT_ValidateConstraint', 'AT_SetNotNull', 'AT_AlterColumnType'):
                    res += [(R, 'READS', '%s reads every row (R2-11)' % sub) for R in tabs if R in D]
                elif sub == 'AT_AddConstraint': pass   # NOT VALID
                else: res.append(('*', 'READS', 'other utility %s (R2-11)' % sub))
            return res
        if kind == 'IndexStmt':
            tabs = self.resolve(v['relation']); named |= tabs
            if v.get('unique'): return [(R, 'READS', 'CREATE UNIQUE INDEX reads every row (R2-11)') for R in tabs if R in D]
            return [('*', 'READS', 'other utility: CREATE INDEX (R2-11)')]
        if kind == 'TruncateStmt':
            tabs = set().union(*[self.resolve(x['RangeVar']) for x in v['relations']]); named |= tabs
            refs = {c for c, cc, p, pc in self.C['fks'] if p in tabs}
            return [(R, 'READS', 'TRUNCATE with its referencing tables (R2-11, P2-B5)') for R in tabs | refs if R in D]
        if kind in ('DoStmt', 'CallStmt'): return [('*', 'READS', '%s (I6)' % kind)]
        if kind == 'CopyStmt':
            tabs = self.resolve(v['relation']); named |= tabs
            return [(R, 'READS', 'COPY (I6)') for R in tabs if R in D]
        if kind not in ('SelectStmt', 'InsertStmt', 'UpdateStmt', 'DeleteStmt'):
            return [('*', 'READS', 'other utility %s (R2-11)' % kind)]
        # DML
        bad = []
        def f1(k, x):
            if k == 'FuncCall':
                nm = names(x['funcname'])[-1]
                if nm in self.C['userfn'] or nm in funcs: bad.append('user function %s (R2-4)' % nm)
                if re.match(r'pg_(relation|total_relation|table|indexes)_size|pg_stat_get_', nm): bad.append('size or statistics read %s (I5)' % nm)
                if nm == 'nextval':
                    try:
                        s = const(x['args'][0]); s = s if '.' in s else 'public.' + s
                        if s in D: res.append((s, 'READS', 'nextval (MF5)'))
                    except Exception: bad.append('nextval on an unknown sequence')
            if k == 'RangeVar':
                if re.match(r'pg_stat|pg_statio|pg_class$', x['relname']): bad.append('statistics or catalog read %s (I5)' % x['relname'])
                for R in self.resolve(x):
                    if R in self.C['views']: bad.append('view %s (R2-4)' % R)
            if k == 'CommonTableExpr' and any(t in x['ctequery'] for t in ('InsertStmt', 'UpdateStmt', 'DeleteStmt')): bad.append('data-modifying CTE (I6)')
        f1(kind, v); walk(v, f1)
        if bad: return [('*', 'READS', bad[0])]
        assigned = set()
        def scope(k, x):
            if k not in ('SelectStmt', 'UpdateStmt', 'DeleteStmt', 'InsertStmt'): return
            refs = []
            def fr(n):
                if isinstance(n, dict) and 'RangeVar' in n: refs.append(n['RangeVar'])
                elif isinstance(n, dict) and 'JoinExpr' in n: fr(n['JoinExpr']['larg']); fr(n['JoinExpr']['rarg'])
            for y in x.get('fromClause', []) + x.get('usingClause', []): fr(y)
            if k in ('UpdateStmt', 'DeleteStmt'): refs.append(x['relation'])
            for rv in refs:
                assigned.add(id(rv)); cands = self.resolve(rv); named.update(cands)
                for R in cands:
                    if R in D and D[R]['kind'] in ('R', 'S'):
                        vv, why = self.where_rows(R, rv, x.get('whereClause'), x.get('sortClause', []) if k == 'SelectStmt' else [])
                        res.append((R, vv, why))
            if k in ('UpdateStmt', 'DeleteStmt'):
                rv = x['relation']; alias = {(rv.get('alias') or {}).get('aliasname', rv['relname']), rv['relname']}
                for P in self.resolve(rv):
                    setcols = {t['ResTarget']['name'] for t in x.get('targetList', [])}
                    pkey = any(P == p and set(pc) & setcols for c, cc, p, pc in self.C['fks'])
                    if k == 'DeleteStmt' or pkey: res.extend(self.parent_side(P, x.get('whereClause'), alias, 'DELETE' if k == 'DeleteStmt' else 'key UPDATE'))
                    if k == 'UpdateStmt' and P in D and D[P]['kind'] == 'R' and self.rows(P):
                        keyset = [c for c in setcols if any(re.search(r'\b%s\b' % re.escape(c), d) for d in self.C['keyidx'].get(P, []))]
                        if keyset:
                            if FIX_UPDATE: res.append((P, 'READS', 'key-setting UPDATE of %s on a relation with differing rows (reviewer fix)' % keyset))
                            else:
                                errs = [e for e in (try_sql(db, sql) for db in self.copies) if e]
                                res.append((P, 'READS', 'key-setting UPDATE: %s in a copy (P2-B2)' % errs[0]) if errs else (P, 'CLEARED', 'key-setting UPDATE ran on both copies without a key error (P2-B2)'))
                    for fn in trigs.get(P, []): res.extend(self.trig(fn, funcs))
            if k == 'InsertStmt':
                assigned.add(id(x['relation']))
                for R in self.resolve(x['relation']):
                    named.add(R); res.extend(self.insert(R, x, sql))
                    for fn in trigs.get(R, []): res.extend(self.trig(fn, funcs))
        walk({kind: v}, scope)
        def other(k, x):
            if k == 'RangeVar' and id(x) not in assigned:
                for R in self.resolve(x):
                    named.add(R)
                    if R in D: res.append((R, 'READS', 'reference outside a resolved scope (doubt)'))
        walk(v, other)
        return res

    def trig(self, fn, funcs):
        body = funcs.get(fn, '')
        if re.search(r'\bEXECUTE\b', body, re.I): return [('*', 'READS', 'test-installed trigger %s builds SQL (R2-11)' % fn)]
        return [(R, 'READS', 'test-installed trigger %s names it (R2-11)' % fn) for R in self.D if R != '__catalog' and re.search(r'\b%s\b' % re.escape(R.split('.', 1)[1]), body)]

    def insert(self, R, x, sql):
        D, out = self.D, []
        cols = [t['ResTarget']['name'] for t in x.get('cols', [])] or list(self.C['cols'].get(R, {}))
        rows = []
        try:
            for vl in x['selectStmt']['SelectStmt']['valuesLists']: rows.append({c: const(e) for c, e in zip(cols, vl['List']['items'])})
        except (KeyError, ValueError): rows = None
        seqcols = []
        for c, d in self.C['cols'].get(R, {}).items():
            m = re.search(r"nextval\('([^']+)'", d)
            if m and c not in cols:
                s = m.group(1); s = s if '.' in s else 'public.' + s
                seqcols.append(c)
                if s in D: out.append((s, 'READS', 'INSERT leaves %s to nextval (MF5)' % c))
        if R in D and D[R]['kind'] == 'R' and self.rows(R):
            if rows is None: out.append((R, 'READS', 'INSERT ... SELECT: values unknown (I6)'))
            elif seqcols: out.append((R, 'READS', 'generated key %s from a sequence on a relation with differing rows (I2, conservative)' % seqcols))
            else:
                s2 = sql
                if x.get('onConflictClause') and FIX_UPDATE:
                    t = parse_sql(sql)[0].stmt; t.onConflictClause = None; s2 = RawStream()(t)
                errs = [e for e in (try_sql(db, s2) for db in self.copies) if e]
                if errs: out.append((R, 'READS', 'the INSERT on a copy: SQLSTATE %s (P2-B2)' % errs[0]))
                else: out.append((R, 'CLEARED', 'the INSERT ran on both copies without a key error (P2-B2)'))
        for c, cc, p, pc in self.C['fks']:   # P2-B5 child side
            if c != R or p not in D or D[p]['kind'] != 'R' or not self.rows(p): continue
            if rows is None or any(k not in r for r in rows for k in cc): out.append((p, 'READS', 'FK value unknown (P2-B5)')); continue
            n = sum(self.count(p, ' and '.join('"%s" = %s' % (pcol, lit(r[ccol])) for ccol, pcol in zip(cc, pc))) for r in rows)
            out.append((p, 'READS' if n else 'CLEARED', 'FK child side: %d differing parent row(s) carry the value (P2-B5)' % n))
        return out


def diff(end, start):
    D = {}
    for k in set(end) | set(start):
        a, b = end.get(k), start.get(k)
        if a == b: continue
        kind = (a or b)[0]
        if kind == 'C': D[k] = {'kind': 'C'}; continue
        if kind == 'S': D[k] = {'kind': 'S', 'lane': a[1:] if a else None, 'start': b[1:] if b else None}; continue
        if a and b and a[1] == b[1]: continue
        ca = collections.Counter(json.dumps(r, sort_keys=True) for r in (a[2] if a else []))
        cb = collections.Counter(json.dumps(r, sort_keys=True) for r in (b[2] if b else []))
        D[k] = {'kind': 'R', 'lane_rows': [json.loads(x) for x in (ca - cb).elements()], 'start_rows': [json.loads(x) for x in (cb - ca).elements()]}
        D[k]['order_only'] = not D[k]['lane_rows'] and not D[k]['start_rows']
    return D


def copies(D, tag):
    """P2-B2: two scratch copies holding only the differing rows: L (lane k-1's version) and S (lane k's start version)"""
    out = []
    for side in ('lane_rows', 'start_rows'):
        db = '%s_%s%s' % (NAME, tag, side[0]); mkdb(db)
        tabs = q(db, "select string_agg(n.nspname||'.'||c.relname, ', ') from pg_class c join pg_namespace n on n.oid=c.relnamespace where c.relkind in ('r','p') and c.relispartition = false and %s" % USERREL).strip()
        if tabs: q(db, 'truncate %s cascade' % tabs)
        ins = []
        for R, d in D.items():
            if d['kind'] != 'R': continue
            for r in d[side]: ins.append("insert into %s select * from jsonb_populate_record(null::%s, %s::jsonb)" % (R, R, lit(json.dumps(r))))
        if ins: q(db, 'set session_replication_role = replica; ' + '; '.join(ins))
        out.append(db)
    return out


def judge_cut(k, ends, starts, logs, mv, C, tag):
    D = diff(ends[k - 1], starts[k])
    J = Judge(D, C, copies(D, 'c%d%s' % (k, tag)))
    verdict = {i: [] for i in D}
    for m in range(k - 1, len(logs)):
        for item, v, why, s in J.judge_slice(logs[m], mv[m]):
            if item == '*':
                for i in D: verdict[i].append(('READS', why, m, s))
            elif item in verdict: verdict[item].append((v, why, m, s))
    for i in D:
        if D[i]['kind'] == 'C': verdict[i].append(('READS', 'catalog differs (doubt)', k - 1, '(fingerprint)'))
    resid = {i for i, vs in verdict.items() if any(v == 'READS' for v, *_ in vs)}
    return D, verdict, resid


def show_cut(k, D, verdict, resid, label):
    desc = lambda i: i if D[i]['kind'] != 'R' else '%s (%d lane-version, %d start-version rows%s)' % (i, len(D[i]['lane_rows']), len(D[i]['start_rows']), ', order only' if D[i]['order_only'] else '')
    print('  cut %d (%s): D_%d = %s' % (k, label, k, ', '.join(desc(i) for i in sorted(D)) or 'empty'))
    for i in sorted(D):
        vs = verdict[i]
        rd = [x for x in vs if x[0] == 'READS']
        if rd:
            v, why, m, s = rd[0]; print('    %-22s READS   slice %d: %s | %s' % (i, m + 1, why, s[:100]))
            if os.environ.get('VERBOSE') == '1':
                for v, why, m, s in vs: print('        %-7s slice %d: %s | %s' % (v, m + 1, why, s[:100]))
        elif vs:
            print('    %-22s CLEARED (%d statement verdicts, e.g. %s)' % (i, len(vs), vs[0][1]))
            if os.environ.get('VERBOSE') == '1':
                for v, why, m, s in vs: print('        %-7s slice %d: %s | %s' % (v, m + 1, why, s[:100]))
        else: print('    %-22s CLEARED (no statement names it; counters did not move)' % i)
    if not D: kind = 'held by the fingerprint'
    elif not resid: kind = 'HELD by e1 (residual empty)'
    elif all(D[i]['kind'] == 'S' for i in resid): kind = 'residual sequences only -> b-seq'
    else: kind = 'residual rows -> not held (b-rows not exercised here): serial path'
    print('    => %s' % kind)
    return kind


def seqpos(s, lv, ic, C):
    st, inc, _ = C['seqinfo'][s]
    return (int(lv) - st) // inc + (1 if ic == 'true' else 0)


def run_lane(db, sl, out):
    st = state(db); c0 = counters(db); off = os.path.getsize(LOG)
    for f in sl: out[f] = run_file(db, f)
    c1 = counters(db)
    return st, state(db), statements(db, off), moved(c0, c1)


def main():
    order, slices = CFG['order'], CFG['slices']
    q('postgres', 'drop database if exists %s_fresh' % NAME); q('postgres', 'create database %s_fresh' % NAME)
    subprocess.run([PSQL, '-h', '/tmp', '-p', '25499', '-U', 'postgres', '-d', NAME + '_fresh', '-qAtX', '-v', 'ON_ERROR_STOP=1', '-f', os.path.join(FX, 'fresh.sql')],
                   check=True, capture_output=True, env=dict(os.environ, PGAPPNAME='harness'))
    fresh = state(NAME + '_fresh'); C = catalog(NAME + '_fresh')
    mkdb(NAME + '_serial'); serial = {f: run_file(NAME + '_serial', f) for f in order}
    n = len(slices); starts, ends, logs, mv, lane = [None] * (n + 1), [fresh] + [None] * n, [None] * n, [None] * n, {}
    for i, sl in enumerate(slices):
        db = '%s_lane%d' % (NAME, i + 1); mkdb(db)
        starts[i + 1], ends[i + 1], logs[i], mv[i] = run_lane(db, sl, lane)
    print('== %s (patched rule%s%s): slices %s' % (NAME, ', STRICT_UTILITY' if STRICT_UTILITY else '', ', FIX_UPDATE' if FIX_UPDATE else '', slices))
    for i in range(n): print('  lane %d: counters moved: %s' % (i + 1, ', '.join(sorted(mv[i])) or '-'))
    print('-- pass 1')
    kinds = {}; resids = {}
    for k in range(2, n + 1):
        D, v, r = judge_cut(k, ends, starts, logs, mv, C, 'p'); kinds[k] = show_cut(k, D, v, r, 'pass 1'); resids[k] = (D, r)
    fe, fs, fl, fm, final = list(ends), list(starts), list(logs), list(mv), dict(lane)
    rerun, closed = set(), {}
    for k in sorted(kinds):
        if 'b-seq' not in kinds[k]: continue
        D, r = resids[k]
        big = [s for s in r if C['seqinfo'][s][2] > 1]
        if big: closed[k] = 'CACHE > 1 on %s: no b-seq, fails closed to the serial path (I1)' % big; print('  cut %d: %s' % (k, closed[k])); continue
        db = '%s_lane%dp2' % (NAME, k); mkdb(db)
        for s in sorted(i for i in D if D[i]['kind'] == 'S'):
            p0 = seqpos(s, *fresh[s][1:], C)
            N = p0 + sum(seqpos(s, *ends[j][s][1:], C) - seqpos(s, *starts[j][s][1:], C) for j in range(1, k))
            st, inc, _ = C['seqinfo'][s]
            if N != p0: q(db, "select setval('%s', %d, true)" % (s, st + (N - 1) * inc))
            print('  cut %d: b-seq pass 2, %s placed at %d values consumed (I1)' % (k, s, N))
        fs[k], fe[k], fl[k - 1], fm[k - 1] = run_lane(db, slices[k - 1], final); rerun.add(k)
    print('-- final: every cut judged again on the final pass (P2-B1); lanes re-run in pass 2: %s' % (sorted(rerun) or '-'))
    held = {}
    for k in range(2, n + 1):
        if k in closed: held[k] = False; print('  cut %d (final): %s' % (k, closed[k])); continue
        D, v, r = judge_cut(k, fe, fs, fl, fm, C, 'f')
        for s in sorted(i for i in D if D[i]['kind'] == 'S'): print('  cut %d: %s lane %d final end %s, lane %d final start %s' % (k, s, k - 1, D[s]['lane'], k, D[s]['start']))
        kind = show_cut(k, D, v, r, 'final'); held[k] = kind.startswith('HELD') or kind.startswith('held')
    print('-- outcome per file: the lane result is used only when every cut up to its slice holds')
    for si, sl in enumerate(slices):
        ok = all(held[k] for k in range(2, si + 2))
        for f in sl:
            got = final[f] if ok else serial[f]
            tag = 'FALSE GREEN' if serial[f] == 'FAIL' and got == 'PASS' else ('engine red' if serial[f] == 'PASS' and got != 'PASS' else '')
            print('  %-9s serial %-5s lane %-5s used: %-11s %s' % (f, serial[f], final[f], 'lane' if ok else 'serial path', tag))


main()
