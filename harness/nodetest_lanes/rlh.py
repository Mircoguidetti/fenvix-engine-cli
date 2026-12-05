# rlh.py OUT SERIAL_JSONL... : block H, H-10 c. The row-level read-set (e1) and b for the residual, judged per cut on one
# laned step's records (run_n.sh OUT), with rl4.py's logic (claude/scan-b harness/lanes/scan-out/rekey-rl1/rl4.py, the
# method of new-brain main-eng-review-determinism-outcome-20261205.md round 2 as the coordinator relayed it) and
# fenvix-app's layout in place of rekey's constants: two servers, several databases, schema-qualified names.
# A measurement: it decides nothing for the job (decide_m.py does); it reports, per cut, which rule decides it.
#
# Cut k (slice k >= 2): the differing items D_k are the fingerprint items (svcfp's items files at the reset hold of slice
# k's first file) that differ between lane k (fresh: from the step start) and its verification lane v_k (lane k-1's end).
# Rows (P2-B4): each differing relation's full dumps on both sides (fdump-<key>), as row multisets; equal multisets with a
# differing hash (order only) READ on every statement. A differing item that is not a dumped relation or a sequence
# (pg_class, the server item) READS (doubt) and cannot be cleared.
# Statements: every statement of every slice m >= k, from lane m's jsonlog (lane k: after the reset hold of its first file;
# lane m > k: from the open of its first slice file, after its overlap run), the harness's left out by application_name
# (I3). Per statement and per differing relation of its database: CLEARED or READS.
#   transaction control, SET/RESET/SHOW, a SELECT of no relation: no row (R2-11).
#   TRUNCATE: READS the tables named and their FK-referencing tables (R2-11).
#   DELETE FROM t with no WHERE/USING/RETURNING (R2-14): reads no row of t (but a user trigger/rule/policy on t, or an FK
#     referencing t, READS); afterwards t's items are cleared if nothing read them before.
#   DO, CALL (R2-13): judged by their nested statements (auto_explain); none found: READS everything.
#   other utility: READS everything of its database.
#   SELECT/INSERT/UPDATE/DELETE: EXPLAIN (GENERIC_PLAN, VERBOSE, FORMAT JSON) on the scratch server (Postgres 16; the
#     Supabase server is 15: no GENERIC_PLAN, its statements cannot be placed and READ everything of their database).
#     A plan node on a differing relation is CLEARED only by a top-level conjunct `col = v` / `col = ANY(v)` whose values are
#     disjoint from the differing rows on col in both versions, decided in Postgres (P2-B2: count(*) on scratch copies of
#     the differing rows, the column's own operator); LIMIT/ORDER BY on an uncleared node, OR, ranges, LIKE: no clearing.
#     INSERT into a differing relation (R2-1): run with ON CONFLICT removed into the copies in a rolled-back transaction;
#     23505/23P01 READS; an FK of the table to a differing parent READS the parent (23503, not run: doubt); a sequence or
#     identity default READS the sequence (I2). UPDATE setting a key column of a differing relation READS it.
#   Hidden reads (P2-B3): policies, rules, defaults, CHECKs, triggers of a relation the statement touches that name a
#     differing relation READ it (EXECUTE in a trigger body: everything). A user function in a plan: what its body names.
#   I7: a SELECT on a relation with fresh-only differing rows with no ORDER BY READS it.
#   Backstop: a differing relation no statement of slice m names whose counters moved in slice m (readset.py stats at the
#   slice's start and at the lane's end) READS.
# b (R2-3): residual empty: held by e1; only sequences: b-seq (CACHE > 1: serial path); rows: b-rows when the replay of
# the rows' writers (each differing row's first change in the WJ lane's dump at every hold, the serial run from the step
# start) plus the slice fits 2x the slice (RL3's target; durations: the serial runs' median); otherwise the cut is not used.
import json, os, re, sys, glob, collections, subprocess, datetime, statistics
O = sys.argv[1]; R = O + '/rec'; SERIAL = sys.argv[2:]
H = os.path.dirname(os.path.abspath(__file__))
slices = json.load(open(R + '/slices.json')); keys = json.load(open(R + '/keys.json')); inv = {v: k for k, v in keys.items()}
plan = json.load(open(R + '/plan.json')); LANES = {int(l): ks.split() for l, ks in plan['lanes'].items()}
SVC = {'scratch': ('postgres', ''), 'supa': ('supabase_admin', 'postgres')}
# ---------------------------------------------------------------- durations (serial medians, ms) and hold times
dur = collections.defaultdict(list)
for p in SERIAL:
    per = collections.Counter()
    for l in open(p):
        try: e = json.loads(l)
        except ValueError: continue
        if e.get('ev') == 'test:complete' and e.get('nesting', 0) == 0 and e.get('file'): per[os.path.realpath(e['file'])] += e.get('duration_ms') or 0
    for f, d in per.items(): dur[f].append(d)
DUR = {keys[f]: statistics.median(v) for f, v in dur.items() if f in keys}
def holds(lane):
    h = {}
    for l in open('%s/%s/holdtimes' % (R, lane)):
        a, k, t = l.split(); h.setdefault((a, k), int(t))
    return h
# ---------------------------------------------------------------- statements (jsonlog)
def tsns(ts): return int(datetime.datetime.strptime(ts[:23], '%Y-%m-%d %H:%M:%S.%f').replace(tzinfo=datetime.timezone.utc).timestamp() * 1e9)
PRM = re.compile(r"\$(\d+) = (NULL|'((?:[^']|'')*)')", re.S)
def statements(lane, svc):
    out = []
    try: f = open('%s/%s/pg-%s.json' % (R, lane, svc), errors='replace')
    except OSError: return None
    for l in f:
        try: e = json.loads(l)
        except ValueError: continue
        m = e.get('message', '')
        if m.startswith('statement: ') or re.match(r'execute [^:]*: ', m): sql = m.split(': ', 1)[1]; nested = False
        elif m.startswith('duration: ') and 'plan:' in m:   # auto_explain: a nested statement's plan, with its text
            try: pj = json.loads(m.split('plan:', 1)[1])
            except ValueError: continue
            if not pj.get('Query Text'): continue
            sql = pj['Query Text']; nested = True
        else: continue
        params = {}
        for pm in PRM.finditer(e.get('detail', '') or ''):
            params[int(pm.group(1))] = None if pm.group(2) == 'NULL' else pm.group(3).replace("''", "'")
        out.append({'ns': tsns(e['timestamp']), 'db': e.get('dbname', ''), 'app': e.get('application_name', '') or '', 'sql': sql,
                    'params': params, 'nested': nested, 'pid': e.get('pid')})
    return out
# ---------------------------------------------------------------- scratch server (EXPLAIN, P2-B2): the step's end copy
SCR = 'rlh-scratch-%d' % os.getpid(); SPORT = '25499'
def scratch_up():
    d = '/srv/nt/rlh/%d' % os.getpid(); subprocess.run(['rm', '-rf', d]); os.makedirs(d)
    subprocess.run(['cp', '-a', O + '/endcopy/scratch/base', d + '/base'], check=True)
    hba = d + '/base/pg_hba.conf'; open(hba, 'w').write('local all all trust\nhost all all 0.0.0.0/0 trust\n')
    subprocess.run(['docker', 'run', '-d', '--name', SCR, '-p', '127.0.0.1:%s:5432' % SPORT, '-v', d + '/base:/var/lib/postgresql/data', 'postgres:16'], capture_output=True, check=True)
    for _ in range(300):
        if subprocess.run(['pg_isready', '-q', '-h', '127.0.0.1', '-p', SPORT]).returncode == 0: return d
        subprocess.run(['sleep', '0.1'])
    raise SystemExit('scratch server did not start')
def scratch_down(d): subprocess.run(['docker', 'rm', '-f', SCR], capture_output=True); subprocess.run(['rm', '-rf', d])
def Q(db): return ['psql', '-h', '127.0.0.1', '-p', SPORT, '-U', 'postgres', '-d', db, '-AtX']
def q(db, sql): return subprocess.run(Q(db) + ['-c', sql], capture_output=True, text=True).stdout.strip()
def qf(db, sql): r = subprocess.run(Q(db) + ['-f', '-'], input=sql, capture_output=True, text=True); return r.stdout, r.stderr
CAT = {}
def catalog(db):
    if db in CAT: return CAT[db]
    c = {'exists': q('postgres', "select 1 from pg_database where datname='%s'" % db) == '1'}
    if c['exists']:
        c['fks'] = [(a, b, x.split(','), y.split(',')) for a, b, x, y in (l.split('|') for l in q(db, "select k.conrelid::regclass::text, k.confrelid::regclass::text, (select string_agg(a.attname, ',' order by x.n) from unnest(k.conkey) with ordinality x(v, n) join pg_attribute a on a.attrelid=k.conrelid and a.attnum=x.v), (select string_agg(a.attname, ',' order by x.n) from unnest(k.confkey) with ordinality x(v, n) join pg_attribute a on a.attrelid=k.confrelid and a.attnum=x.v) from pg_constraint k where k.contype='f'").splitlines() if l)]
        c['keycols'] = collections.defaultdict(set)
        for l in q(db, "select i.indrelid::regclass::text, a.attname from pg_index i join pg_attribute a on a.attrelid=i.indrelid and a.attnum = any(i.indkey) where i.indisunique or i.indisexclusion").splitlines():
            if l: r, a = l.split('|'); c['keycols'][norm(r)].add(a)
        c['hidden'] = collections.defaultdict(str)
        for sq in ("select c.oid::regclass::text, pg_get_expr(p.polqual, p.polrelid)||' '||coalesce(pg_get_expr(p.polwithcheck, p.polrelid),'') from pg_policy p join pg_class c on c.oid=p.polrelid",
                   "select r.ev_class::regclass::text, pg_get_ruledef(r.oid) from pg_rewrite r where r.rulename<>'_RETURN'",
                   "select d.adrelid::regclass::text, pg_get_expr(d.adbin, d.adrelid) from pg_attrdef d",
                   "select k.conrelid::regclass::text, pg_get_constraintdef(k.oid) from pg_constraint k where k.contype='c' and k.conrelid<>0",
                   "select t.tgrelid::regclass::text, p.prosrc from pg_trigger t join pg_proc p on p.oid=t.tgfoid where not t.tgisinternal"):
            for l in subprocess.run(Q(db) + ['-F', '\x1f', '-c', sq], capture_output=True, text=True).stdout.split('\n'):
                if '\x1f' in l: r, t = l.split('\x1f', 1); c['hidden'][norm(r)] += ' ' + t
        c['ufun'] = {}
        for l in subprocess.run(Q(db) + ['-F', '\x1f', '-c', "select p.proname, p.prosrc from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname not in ('pg_catalog','information_schema') and p.prolang <> 13"], capture_output=True, text=True).stdout.split('\n'):
            if '\x1f' in l: f, src = l.split('\x1f', 1); c['ufun'][f] = src
        c['seqdef'] = collections.defaultdict(set)   # relation -> sequences its defaults call (I2)
        for l in q(db, "select d.adrelid::regclass::text, pg_get_expr(d.adbin, d.adrelid) from pg_attrdef d where pg_get_expr(d.adbin, d.adrelid) like 'nextval%'").splitlines():
            if l:
                r, x = l.split('|', 1); m = re.search(r"nextval\('([^']+)'", x)
                if m: c['seqdef'][norm(r)].add(norm(m.group(1)))
        c['seqcache'] = {norm(l.split('|')[0]): int(l.split('|')[1]) for l in q(db, "select schemaname||'.'||sequencename, cache_size from pg_sequences").splitlines() if l}
    CAT[db] = c; return c
def norm(n):
    n = n.replace('"', '')
    return n if '.' in n else 'public.' + n
# ---------------------------------------------------------------- differing items and rows
def items(lane, k, svc):
    out = {}
    try: f = open('%s/%s/rfp-%s.txt.%s.items' % (R, lane, k, svc))
    except OSError: return None
    for l in f:
        p = l.split()
        if p and p[0] == 'item' and len(p) >= 4: out[(p[1], p[2])] = p[3]
        elif p and p[0] == 'citem' and len(p) >= 4: out[(p[1], 'pg_class(canon)')] = p[3]
    # the cut's fingerprint is the canonical one (boundary.py FP=canon): pg_class enters through its canonical item only
    for db in {d for d, r in out if r == 'pg_class(canon)'}: out.pop((db, 'pg_class'), None)
    return out
CATALOG = lambda rel: '.' not in rel and rel.startswith('pg_')   # a catalog relation of fp2's items (not a dumped relation)
def dumprows(lane, k, svc, db, rel):
    sch, nm = norm(rel).split('.', 1)
    for cand in ('%s.%s.%s.%s.txt' % (svc, db, sch, nm), '%s.%s.%s.txt' % (svc, db, rel)):
        p = '%s/%s/fdump-%s/%s' % (R, lane, k, cand)
        if os.path.exists(p): return collections.Counter(open(p, errors='replace').read().split('\n')[:-1])
    return None
def resolve(k, F, svc, db, rel):
    """an fp2 item name (regclass text: unqualified when its schema is on the search path) -> schema.name, from the
    relations dumped on both sides (one schema holding the name); else public."""
    if '.' in rel: return rel.replace('"', '')
    hits = set()
    for lane in (k, 'v%d' % k):
        for p in glob.glob('%s/%s/fdump-%s/%s.%s.*.%s.txt' % (R, lane, F, svc, db, rel)):
            hits.add(os.path.basename(p)[len(svc) + len(db) + 2:-4])
    for lane in (k, 'v%d' % k):   # a sequence: the sequence dump names it schema-qualified
        for nm in (seqs(lane, F, svc, db) or {}):
            if nm.split('.', 1)[1] == rel: hits.add(nm)
    return hits.pop() if len(hits) == 1 else norm(rel)
def seqs(lane, k, svc, db):
    try: return {norm(l.split('|')[0]): l.split('|', 1)[1] for l in open('%s/%s/fdump-%s/%s.%s.__sequences.txt' % (R, lane, k, svc, db)) if '|' in l}
    except OSError: return None
# ---------------------------------------------------------------- judging one statement
UTIL = re.compile(r'^\s*(BEGIN|COMMIT|ROLLBACK|SAVEPOINT|RELEASE|SET|SHOW|RESET|DEALLOCATE|DISCARD|START TRANSACTION|END|LISTEN|UNLISTEN)\b', re.I)
PLANS = {}
def explain(db, sql):
    if (db, sql) in PLANS: return PLANS[(db, sql)]
    t = re.sub(r"'(?:[^']|'')*'", "''", re.sub(r'(\$\w*\$).*?\1', "''", sql, flags=re.S))
    if len([x for x in t.split(';') if x.strip()]) > 1: PLANS[(db, sql)] = ('REFUSED', 'several statements in one text'); return PLANS[(db, sql)]
    r = subprocess.run(Q(db) + ['-c', 'EXPLAIN (GENERIC_PLAN, VERBOSE, FORMAT JSON) ' + sql], capture_output=True, text=True)
    PLANS[(db, sql)] = ('REFUSED', (r.stderr.strip().splitlines() or ['?'])[0][:120]) if r.returncode else json.loads(r.stdout)[0]['Plan']
    return PLANS[(db, sql)]
def nodes(p):
    yield p
    for c in p.get('Plans', []): yield from nodes(c)
# conjuncts() and bound(): rl3.py's, as they are
def conjuncts(cond):
    c = cond.strip()
    while c.startswith('(') and c.endswith(')'):
        d, ok = 0, True
        for i, ch in enumerate(c):
            d += ch == '('; d -= ch == ')'
            if d == 0 and i < len(c) - 1: ok = False; break
        if not ok: break
        c = c[1:-1].strip()
    out, d, cur, i = [], 0, '', 0
    while i < len(c):
        if c[i] == '(': d += 1
        if c[i] == ')': d -= 1
        if d == 0 and c[i:i + 5] == ' AND ': out.append(cur); cur = ''; i += 5; continue
        cur += c[i]; i += 1
    out.append(cur); return [x.strip() for x in out]
EQ = re.compile(r'^\(*\s*(?:\(\s*)?(?:\w+\.)?"?(\w+)"?\s*\)?(?:::[\w\s\[\]"]+)?\s*=\s*(ANY\s*\()?\s*(\$\d+|\'(?:[^\']|\'\')*\')(?:::[\w\s\[\]"]+)?\s*\)*$')
def bound(conj, params):
    m = EQ.match(conj)
    if not m: return None
    col, anyp, tok = m.group(1), m.group(2), m.group(3)
    if tok.startswith('$'):
        n = int(tok[1:])
        if n not in params or params[n] is None: return None
        v = params[n]
    else: v = tok[1:-1].replace("''", "'")
    if anyp:
        if not (v.startswith('{') and v.endswith('}')): return None
        return col, [x.strip().strip('"') for x in v[1:-1].split(',') if x.strip()]
    return col, [v]
INSCOLS = re.compile(r'(?is)^\s*insert\s+into\s+[\w."]+\s*\(([^)]*)\)\s*values\s*\((.*?)\)\s*(on\s+conflict|returning|;|$)')
def fk_values(sql, params, ccols):
    """the values a single-row INSERT writes into the FK columns ($n or a literal); None when they cannot be read."""
    m = INSCOLS.match(sql)
    if not m: return None
    cols = [x.strip().strip('"') for x in m.group(1).split(',')]; toks = [x.strip() for x in m.group(2).split(',')]
    if len(cols) != len(toks): return None
    out = []
    for c in ccols:
        if c not in cols: return None
        t = toks[cols.index(c)]; mm = re.fullmatch(r'\$(\d+)(::[\w\s]+)?', t)
        if mm: out.append(params.get(int(mm.group(1))))
        elif re.fullmatch(r"'(?:[^']|'')*'(::[\w\s]+)?", t): out.append(t.split("'")[1])
        else: return None
    return out
def lit(v): return "'" + str(v).replace("'", "''") + "'"
def subst(sql, params): return re.sub(r'\$(\d+)\b', lambda m: 'NULL' if params.get(int(m.group(1))) is None else lit(params[int(m.group(1))]), sql)
COPIES = {}
def copies(db, cut, rows):   # P2-B2: per cut, schemas rlh_s<k> / rlh_f<k> hold each version's differing rows
    key = (db, cut)
    if key in COPIES: return COPIES[key]
    sql = []
    for side in ('s', 'f'):
        sch = 'rlh_%s%s' % (side, cut.lower()); sql.append('drop schema if exists %s cascade; create schema %s;' % (sch, sch))
        for rel, (sv, fv) in rows.items():
            t = sch + '.' + rel.split('.', 1)[1]
            sql.append('create table %s (like %s including defaults including constraints including indexes);' % (t, rel))
            vals = (sv - fv) if side == 's' else (fv - sv)
            for v in vals.elements(): sql.append('insert into %s select (%s::%s).*;' % (t, lit(v), rel))
    out, err = qf(db, '\n'.join(sql))
    COPIES[key] = 'ERROR' not in err or err; return COPIES[key]
def count_match(db, cut, rel, col, vals):
    n = 0
    for side in ('s', 'f'):
        sch = 'rlh_%s%s' % (side, cut.lower()); t = sch + '.' + rel.split('.', 1)[1]
        ty = q(db, "select format_type(atttypid, atttypmod) from pg_attribute where attrelid = %s::regclass and attname = %s and not attisdropped" % (lit(rel), lit(col)))
        if not ty: return None   # the column is not the relation's: no clearing
        # P2-B2: Postgres decides, with the column's own type and = operator (a value that does not cast: no clearing)
        r = subprocess.run(Q(db) + ['-v', 'ON_ERROR_STOP=1', '-c', 'select count(*) from %s where %s = any(%s::%s[])' % (t, '"%s"' % col, lit('{' + ','.join('"%s"' % v.replace('\\', '\\\\').replace('"', '\\"') for v in vals) + '}'), ty)], capture_output=True, text=True)
        if r.returncode: return None
        n += int(r.stdout.strip() or 0)
    return n
def insert_conflict(db, cut, rel, sql, params):
    s2 = re.sub(r'\s+ON\s+CONFLICT\b.*?(?=\s+RETURNING\b|$)', '', subst(sql, params), flags=re.I | re.S)
    for side in ('s', 'f'):
        sch = 'rlh_%s%s' % (side, cut.lower())
        r = subprocess.run(Q(db) + ['-v', 'VERBOSITY=verbose', '-f', '-'], input='begin; set local search_path = %s, public; %s; rollback;' % (sch, s2), capture_output=True, text=True)
        m = re.search(r'ERROR:\s+(\w{5}):', r.stderr)
        if m and m.group(1) in ('23505', '23P01', '23503'): return m.group(1)
        if m: return 'refused ' + m.group(1)
    return ''
def judge(s, diff, cut, rows, cat):
    """{relation: rule} the statement READS among diff (a set of normalized names); 'ALL' reads every one."""
    sql = s['sql'].strip(); u = re.sub(r'\s+', ' ', sql).upper()
    if UTIL.match(sql): return {}
    if u.startswith('TRUNCATE'):
        named = {norm(x) for x in re.findall(r'([\w."]+)', re.sub(r'(?i)^\s*truncate\s+(table\s+)?(only\s+)?', '', sql).split(' restart')[0].split(' cascade')[0]) if x.upper() not in ('TABLE', 'ONLY', 'CASCADE', 'RESTRICT', 'RESTART', 'IDENTITY', 'CONTINUE')}
        ch = {norm(c) for c, p, _, _ in cat['fks'] if norm(p) in named}
        return {r: 'R2-11 TRUNCATE' for r in (named | ch) & diff}
    if re.match(r'^DELETE FROM [\w."]+\s*;?$', u):
        t = norm(re.match(r'(?i)^\s*delete\s+from\s+([\w."]+)', sql).group(1)); out = {}
        if any(norm(c) in diff for c, p, _, _ in cat['fks'] if norm(p) == t): out.update({norm(c): 'R2-14 FK referencing' for c, p, _, _ in cat['fks'] if norm(p) == t and norm(c) in diff})
        if t in diff and cat['hidden'].get(t, '').strip(): out[t] = 'R2-14 trigger/rule/policy on t'
        return out or {'__clear__' + t: 'R2-14'}
    if u.startswith('DO ') or u.startswith('CALL '): return {'__nested__': 'R2-13'}
    if not re.match(r'^(WITH|SELECT|INSERT|UPDATE|DELETE|VALUES|TABLE)\b', u): return {'ALL': 'R2-11 other utility: ' + u[:40]}
    if re.search(r'\bCOPY\b', u) or re.match(r'^INSERT .* SELECT\b', u) or (u.startswith('WITH') and re.search(r'\b(INSERT|UPDATE|DELETE)\b', u)): return {'ALL': 'I6'}
    if re.search(r'PG_STAT|PG_\w*_SIZE|RELTUPLES', u): return {'ALL': 'I5'}
    p = explain(s['db'], sql)
    if isinstance(p, tuple): return {'ALL': 'parser cannot place it: ' + p[1]}
    out = {}; txt = json.dumps(p); touched = set()
    mods = {norm('%s.%s' % (x.get('Schema', 'public'), x['Relation Name'])) for x in nodes(p) if x.get('Node Type') == 'ModifyTable' and x.get('Relation Name')}
    for f, src in cat['ufun'].items():
        if re.search(r'\b%s\(' % re.escape(f), txt):
            if re.search(r'\bEXECUTE\b(?!\s+(FUNCTION|PROCEDURE)\b)', src, re.I): return {'ALL': 'user function with EXECUTE: ' + f}
            out.update({r: 'user function ' + f for r in diff if re.search(r'\b%s\b' % re.escape(r.split('.', 1)[1]), src)})
    for n in nodes(p):
        rel = n.get('Relation Name')
        if not rel: continue
        rel = norm('%s.%s' % (n.get('Schema', 'public'), rel)); touched.add(rel)
        if rel not in diff: continue
        if rel not in rows: out[rel] = 'not a dumped relation (or equal multisets): doubt'; continue
        if n.get('Node Type') == 'ModifyTable':
            op = n.get('Operation')
            if op == 'Insert':
                r = insert_conflict(s['db'], cut, rel, sql, s['params'])
                if r: out[rel] = 'R2-1 insert ' + r
                for sq in cat['seqdef'].get(rel, ()):
                    if sq in diff: out[sq] = 'I2 sequence default'
                continue
            if op == 'Update':
                sets = re.search(r'(?is)\bSET\b(.*?)(\bWHERE\b|\bFROM\b|\bRETURNING\b|$)', sql)
                cols = set(re.findall(r'"?(\w+)"?\s*=', sets.group(1))) if sets else {'?'}
                if cols & cat['keycols'].get(rel, set()) or '?' in cols: out[rel] = 'P2-B2 key-setting UPDATE'; continue
            continue   # the scan below it judges the rows it reaches
        if re.search(r'\bLIMIT\b', sql, re.I) and not any(bound(c, s['params']) for c in conjuncts(n.get('Index Cond', '') or n.get('Filter', '') or 'x')):
            out[rel] = 'LIMIT on an uncleared reference'; continue
        cleared = False
        for fld in ('Index Cond', 'Recheck Cond', 'Filter'):
            if not n.get(fld) or ' OR ' in n[fld]: continue
            for c in conjuncts(n[fld]):
                b = bound(c, s['params'])
                if b and copies(s['db'], cut, rows) is True:
                    m = count_match(s['db'], cut, rel, b[0], b[1])
                    if m == 0: cleared = True; break
            if cleared: break
        if not cleared: out[rel] = 'R2-5 no disjoint clearing conjunct'
        elif rows[rel][1] - rows[rel][0] and not re.search(r'\bORDER\s+BY\b', sql, re.I) and u.startswith('SELECT'): out[rel] = 'I7 fresh-only rows, no ORDER BY'
    for t in touched:   # P2-B3 hidden reads
        h = cat['hidden'].get(t, '')
        if re.search(r'\bEXECUTE\b(?!\s+(FUNCTION|PROCEDURE)\b)', h, re.I): return {'ALL': 'P2-B3 EXECUTE in a trigger of ' + t}
        for r in diff:
            if r != t and re.search(r'\b%s\b' % re.escape(r.split('.', 1)[1]), h): out.setdefault(r, 'P2-B3 hidden read from ' + t)
        for c, par, ccols, pcols in cat['fks']:
            if norm(c) != t or norm(par) not in diff or t not in mods: continue
            vals = fk_values(sql, s['params'], ccols)
            if vals is None or norm(par) not in rows or copies(s['db'], cut, rows) is not True: out.setdefault(norm(par), 'P2-B5 FK child side: value unknown'); continue
            hit = any(count_match(s['db'], cut, norm(par), pc, [v]) != 0 for pc, v in zip(pcols, vals) if v is not None)
            if hit: out.setdefault(norm(par), 'P2-B5 FK child side: the written key is among the differing rows')
    return out
# ---------------------------------------------------------------- main
def main():
    d = scratch_up(); report = []
    try:
        for sl in slices[1:]:
            k = sl['slice']; F = sl['first']; cut = F
            res = {'cut': k, 'first': F, 'by_db': {}, 'residual': [], 'decided_by': None}
            diffs = []
            for svc in SVC:
                a, b = items(k, F, svc), items('v%d' % k, F, svc)
                if a is None or b is None: res['decided_by'] = 'no items on one side: not used'; break
                diffs += [(svc, db, rel) for (db, rel) in set(a) | set(b) if a.get((db, rel)) != b.get((db, rel))]
            if res['decided_by']: report.append(res); continue
            readall = []
            for (svc, db) in sorted({(s_, d_) for s_, d_, _ in diffs}):
                D = {('pg_catalog.' + rel.replace('(canon)', '')) if (rel == 'pg_class(canon)' or CATALOG(rel)) else resolve(k, F, svc, db, rel) for s_, d_, rel in diffs if (s_, d_) == (svc, db) and rel != 'server'}
                if any(r == 'server' for s_, d_, r in diffs if (s_, d_) == (svc, db)): D.add('server')
                rows, kinds = {}, {}
                sA, sB = seqs('v%d' % k, F, svc, db) or {}, seqs(k, F, svc, db) or {}
                seqnames = set(sA) | set(sB) | (set(catalog(db).get('seqcache', {})) if svc == 'scratch' else set())
                for r in D:
                    if r in seqnames: kinds[r] = 'sequence'; continue
                    a, b = dumprows('v%d' % k, F, svc, db, r), dumprows(k, F, svc, db, r)
                    if a is None or b is None: kinds[r] = 'not dumped'; continue
                    if a == b: kinds[r] = 'equal multisets'; continue
                    rows[r] = (a, b); kinds[r] = 'rows'
                cat = catalog(db) if svc == 'scratch' else {'exists': False}
                reads = {r: 'not a dumped relation: doubt' for r, kd in kinds.items() if kd in ('not dumped', 'equal multisets')}
                named_by = collections.defaultdict(set); cleared = set()
                for m in sorted(LANES):
                    if m < k: continue
                    h = holds(m)
                    start = h.get(('rack', F)) if m == k else min(t for (a_, kk), t in h.items() if a_ == 'arr' and kk != 'pre' and kk.startswith('O'))
                    st = statements(m, svc)
                    if st is None: reads.update({r: 'no statement log for lane %d: doubt' % m for r in D}); continue
                    for s in st:
                        if s['ns'] < (start or 0) or s['db'] != db or s['app'] == 'fenvix-harness': continue
                        if s['nested']: continue
                        if svc == 'supa' or not cat.get('exists'):
                            reads.update({r: 'Postgres 15 / no scratch schema: the parser cannot place it' for r in D if r not in reads}); continue
                        j = judge(s, D - set(reads) - cleared, F, rows, cat)
                        for r, why in j.items():
                            if r == 'ALL': reads.update({x: why for x in D if x not in reads}); continue
                            if r == '__nested__':
                                reads.update({x: 'R2-13 DO/CALL (nested statements not judged here: doubt)' for x in D if x not in reads}); continue
                            if r.startswith('__clear__'):
                                if r[9:] in D and r[9:] not in reads: cleared.add(r[9:])
                                continue
                            reads.setdefault(r, why)
                        for n_ in re.findall(r'[\w."]+', s['sql']): named_by[m].add(norm(n_))
                    # backstop: counters moved in slice m on a differing relation no statement of slice m named
                    Fm = slices[m - 1]['first']   # lane m's counters at its own first reset hold (the slice's start, after its overlap run)
                    try: st0 = json.load(open('%s/%s/stats-%s/%s.%s.json' % (R, m, Fm, svc, db)))
                    except (OSError, ValueError): st0 = None
                    try: st1 = json.load(open('%s/%s/stats-end/%s.%s.json' % (R, m, svc, db)))
                    except (OSError, ValueError): st1 = None
                    for r in D:
                        if r in reads or r in cleared or r in named_by[m]: continue
                        if st1 is None or st0 is None: reads[r] = 'backstop: counters missing: doubt'; continue
                        if r.startswith('pg_catalog.'): continue   # a catalog item READS already (not dumped)
                        if r not in st0 or r not in st1: reads[r] = 'backstop: relation not in the counters: doubt'; continue
                        if st0.get(r) != st1.get(r): reads[r] = 'backstop: counters moved in slice %d' % m
                res['by_db']['%s/%s' % (svc, db)] = {'differing': {r: kinds.get(r, '?') for r in sorted(D)}, 'reads': reads, 'cleared_by_R2-14': sorted(cleared)}
                for r, why in reads.items(): readall.append((svc, db, r, kinds.get(r, '?'), why))
            res['residual'] = readall
            kinds = {x[3] for x in readall}
            if not readall: res['decided_by'] = 'e1: residual empty: held'
            elif kinds <= {'sequence'}:
                big = [x for x in readall if CAT.get(x[1], {}).get('seqcache', {}).get(x[2], 1) > 1]
                res['decided_by'] = 'b-seq' if not big else 'serial path (a sequence with CACHE > 1)'
            elif kinds & {'not dumped', 'equal multisets', '?'}:   # a read on a doubt is a read; b cannot target these
                res['decided_by'] = 'not used: residual items b cannot target (%s)' % ', '.join(sorted({x[2] for x in readall if x[3] not in ('rows', 'sequence')}))[:200]
            else:
                writers = set(); unknown = []
                for svc, db, r, kd, why in readall:
                    if kd != 'rows': continue
                    a, b = rows_of(svc, db, r, k, F)
                    for row in (a - b) | (b - a):
                        w = first_change(svc, db, r, row, k)
                        if w is None: unknown.append(r)
                        else: writers.add(w)
                sl_ms = sum(DUR.get(x, 0) for x in sl['keys']); rep = sum(DUR.get(x, 0) for x in writers)
                res['b_rows'] = {'writers': sorted(writers), 'replay_ms': rep, 'slice_ms': sl_ms, 'unknown_writer': sorted(set(unknown))}
                res['decided_by'] = ('b-rows' if not unknown and rep + sl_ms <= 2 * sl_ms else 'not used: b-rows %s' % ('writer unknown' if unknown else 'replay %d ms + slice %d ms > 2x slice' % (rep, sl_ms)))
            report.append(res)
    finally:
        scratch_down(d)
    json.dump(report, open(O + '/rlh.json', 'w'), indent=1, default=str)
    for r in report:
        print('cut %s (%s): %s' % (r['cut'], r['first'], r['decided_by']))
        c = collections.Counter(x[4].split(':')[0] for x in r['residual'])
        print('   residual %d items; by rule: %s' % (len(r['residual']), dict(c)))
        if r.get('b_rows'): print('   b-rows: writers %s, replay %d ms, slice %d ms, unknown writer %s' % (r['b_rows']['writers'], r['b_rows']['replay_ms'], r['b_rows']['slice_ms'], r['b_rows']['unknown_writer']))
def rows_of(svc, db, r, k, F):
    return dumprows('v%d' % k, F, svc, db, r) or collections.Counter(), dumprows(k, F, svc, db, r) or collections.Counter()
WJD = {}
def first_change(svc, db, r, row, k):
    """the writer of a differing row: in lane k-1's own dumps at every main hold (FULLDUMP=1 capture), the file at whose end
    hold the row's presence first changes from the lane's start ('pre'); the overlap run O<key> is the file <key>."""
    lane = k - 1; order = ['pre'] + LANES[lane]
    have = []
    for h in order:
        if (lane, h, svc, db, r) not in WJD: WJD[(lane, h, svc, db, r)] = dumprows(lane, h, svc, db, r)
        have.append(WJD[(lane, h, svc, db, r)])
    if any(x is None for x in have): return None
    pres = [row in x for x in have]
    for i in range(1, len(pres)):
        if pres[i] != pres[i - 1]: return order[i].lstrip('O')
    return None
if __name__ == '__main__':
    main()
