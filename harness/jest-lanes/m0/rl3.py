# rl3.py RUN PROTO PORT : RL3, the row-level read-set (e1) on every differing item of rekey 1/4 (coordinator 07:44 and
# 07:5x, rule 10: Postgres itself is the parser). RUN = /srv/tri/rekey-rl1-1/run. A scratch server on 127.0.0.1:PORT holds
# rekey's migrated schema (job-start copy + the app's migrations, nothing executed but EXPLAIN).
#
# Statements: every lane-side log record (log_statement=all, bind parameters in DETAIL), serial A (rec/1) and fresh-at-k
# (rec/f<k>). The harness's own connections (fingerprints, stats, counts) are left out by pid. Each distinct text gets
# EXPLAIN (GENERIC_PLAN, VERBOSE, FORMAT JSON); never ANALYZE, never executed.
# Cut k (a fingerprint-only cut of scan.json): differing items = scan.json's `differing`. Differing rows: every row written
#   (INSERT, UPDATE) by serial A up to its reset hold k, and by fresh-at-k up to its reset hold k (both versions), as value
#   sets per column; a column a write leaves to a default, or a write the tool cannot read, makes that column UNKNOWN.
#   Judged statements: serial A's statements after its reset hold k (the slice from k on).
# A statement READS a differing relation R unless every plan node on R is cleared:
#   scan node: a top-level AND-conjunct `col = $n`, `col = ANY ($n)` or `col = const` in Index Cond / Recheck Cond / Filter,
#     whose bound values are disjoint from R's differing rows on col (col not UNKNOWN);
#   ModifyTable on R (R2-1): the written values disjoint from R's differing rows on every unique / primary / exclusion
#     constraint (one column of the constraint disjoint suffices); for an UPDATE or DELETE, its scan as above;
#   ModifyTable on any T: each foreign key of T whose parent P is differing: the written value disjoint from P's rows on
#     the referenced column, else READS P; T's user triggers: READS every differing relation their function names
#     (EXECUTE: all); variant A also applies readset.py's relation-level rule: READS every differing relation linked to T by
#     a foreign-key chain (both directions, transitively); variant B does not.
#   a user (non-pg_catalog) function in the plan: READS every differing relation its source names (EXECUTE: all).
#   EXPLAIN refused (parse error, COPY, TRUNCATE, DDL, ...): READS every differing relation; transaction control (BEGIN,
#   COMMIT, ROLLBACK, SAVEPOINT, RELEASE, SET, SHOW, RESET, DEALLOCATE, DISCARD) touches no relation and is counted apart.
import json, os, re, sys, datetime, subprocess, collections
RUN, PROTO, PORT = sys.argv[1], sys.argv[2], sys.argv[3]
REC = RUN + '/scan/rec'
sys.path.insert(0, PROTO); import scan
OUT = os.path.dirname(os.path.abspath(__file__))
Q = ['psql', '-h', '127.0.0.1', '-p', PORT, '-U', os.environ.get('RL3_USER', 'rekey'), '-d', os.environ.get('RL3_DB', 'rekey_test'), '-AtX', '-v', 'ON_ERROR_STOP=1']
def q(sql): return subprocess.run(Q + ['-c', sql], capture_output=True, text=True).stdout.strip()

# ---------------------------------------------------------------- catalog
rels = set(q("select relname from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and c.relkind in ('r','p','v','m')").split())
uniq = collections.defaultdict(list)   # rel -> [ [cols] ] unique / primary / exclusion (constraints and unique indexes)
for l in q("""select c.relname, array_to_string(array(select a.attname from unnest(i.indkey) k join pg_attribute a on a.attrelid=c.oid and a.attnum=k),',')
  from pg_index i join pg_class c on c.oid=i.indrelid join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and (i.indisunique or i.indisexclusion)""").splitlines():
    r, cols = l.split('|'); uniq[r].append([x for x in cols.split(',') if x] or ['<expr>'])
fks = []   # (child, [cols], parent, [pcols])
for l in q("""select c.relname, array_to_string(array(select a.attname from unnest(k.conkey) x join pg_attribute a on a.attrelid=k.conrelid and a.attnum=x),','),
  p.relname, array_to_string(array(select a.attname from unnest(k.confkey) x join pg_attribute a on a.attrelid=k.confrelid and a.attnum=x),',')
  from pg_constraint k join pg_class c on c.oid=k.conrelid join pg_class p on p.oid=k.confrelid where k.contype='f'""").splitlines():
    a, b, c, d = l.split('|'); fks.append((a, b.split(','), c, d.split(',')))
trig = collections.defaultdict(list)
for l in q("select c.relname, replace(replace(p.prosrc, chr(10), ' '), '|', ' ') from pg_trigger t join pg_class c on c.oid=t.tgrelid join pg_proc p on p.oid=t.tgfoid where not t.tgisinternal").splitlines():
    r, src = l.split('|', 1); trig[r].append(src)
ufun = {}
for l in q("select p.proname, replace(replace(p.prosrc, chr(10), ' '), '|', ' ') from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname not in ('pg_catalog','information_schema')").splitlines():
    n, src = l.split('|', 1); ufun[n] = src
def named(src, among):
    if re.search(r'\bEXECUTE\b', src, re.I): return set(among)
    return {r for r in among if re.search(r'\b%s\b' % re.escape(r), src)}
adj = collections.defaultdict(set)
for a, _, c, _ in fks: adj[a].add(c); adj[c].add(a)
def chain(t):
    seen, st = {t}, [t]
    while st:
        x = st.pop()
        for y in adj[x]:
            if y not in seen: seen.add(y); st.append(y)
    return seen - {t}

# ---------------------------------------------------------------- logs
LINE = re.compile(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3}) UTC_\[(\d+)\]_(\w+):  (.*)$')
# the harness's own statements at holds (fingerprints fp2/svcfp, the read-set's stats and catalog, the scan's backend count)
HARN = re.compile(r"string_agg\(t::text|pg_stat_activity|pg_stat_user_tables|pg_statio_|md5\(coalesce\(string_agg|json_build_object\(\s*'rels'|relpersistence='u'|from pg_sequences")
UTIL = re.compile(r'^\s*(BEGIN|COMMIT|ROLLBACK|SAVEPOINT|RELEASE|SET|SHOW|RESET|DEALLOCATE|DISCARD|START TRANSACTION|END)\b', re.I)
def records(path):
    cur = None
    for l in open(path, errors='replace'):
        m = LINE.match(l.rstrip('\n'))
        if m:
            if cur: yield cur
            cur = list(m.groups())
        elif cur: cur[3] += '\n' + l.rstrip('\n')
    if cur: yield cur
def statements(path):
    out, last = [], {}
    harness = set()
    for ts, pid, lvl, msg in records(path):
        if lvl == 'LOG' and (msg.startswith('statement: ') or re.match(r'execute [^:]*: ', msg)):
            sql = msg.split(': ', 1)[1]
            if HARN.search(sql): harness.add(len(out)); continue
            ns = int(datetime.datetime.strptime(ts, '%Y-%m-%d %H:%M:%S.%f').replace(tzinfo=datetime.timezone.utc).timestamp() * 1e9)
            s = {'ns': ns, 'pid': pid, 'sql': sql, 'params': {}}; out.append(s); last[pid] = s
        elif lvl == 'DETAIL' and msg.startswith('parameters: ') and pid in last:
            for pm in re.finditer(r"\$(\d+) = (NULL|'((?:[^']|'')*)')", msg, re.S):
                last[pid]['params'][int(pm.group(1))] = None if pm.group(2) == 'NULL' else pm.group(3).replace("''", "'")
    return out, len(harness)
def holds(path):
    h = {}
    for l in open(path):
        a, k, t = l.split()
        h[(a, k)] = int(t)
    return h

# ---------------------------------------------------------------- writes -> value sets
UNK = object()
INS = re.compile(r'^\s*INSERT\s+INTO\s+(?:"?public"?\.)?"?(\w+)"?\s*\(([^)]*)\)\s*VALUES\s*(.*?)(?:\s+ON\s+CONFLICT\b.*?)?(?:\s+RETURNING\b.*)?$', re.I | re.S)
UPD = re.compile(r'^\s*UPDATE\s+(?:"?public"?\.)?"?(\w+)"?\s+SET\s+(.*?)\s+WHERE\b', re.I | re.S)
def tuples(vals):
    out, depth, cur, inq = [], 0, '', False
    for ch in vals:
        if ch == "'" : inq = not inq
        if not inq and ch == '(':
            depth += 1
            if depth == 1: cur = ''; continue
        if not inq and ch == ')':
            depth -= 1
            if depth == 0: out.append(cur); continue
        if depth >= 1: cur += ch
    return out
def splitc(s):
    out, depth, cur, inq = [], 0, '', False
    for ch in s:
        if ch == "'": inq = not inq
        if not inq and ch == '(': depth += 1
        if not inq and ch == ')': depth -= 1
        if not inq and depth == 0 and ch == ',': out.append(cur.strip()); cur = ''; continue
        cur += ch
    if cur.strip(): out.append(cur.strip())
    return out
def val(tok, params):
    tok = tok.strip()
    m = re.fullmatch(r'\$(\d+)(?:::[\w\s\[\]"."]+)?', tok)
    if m: return params.get(int(m.group(1)), UNK) if int(m.group(1)) in params else UNK
    m = re.fullmatch(r"'((?:[^']|'')*)'(?:::[\w\s\[\]\".]+)?", tok)
    if m: return m.group(1).replace("''", "'")
    if tok.upper() == 'NULL': return None
    return UNK
def write_of(s):
    """(rel, [ {col: value|UNK} per row ], all_cols_unknown) or None when the statement writes nothing."""
    sql = s['sql']; u = sql.lstrip().upper()
    if u.startswith('INSERT'):
        m = INS.match(sql)
        if not m:
            r = re.match(r'^\s*INSERT\s+INTO\s+(?:"?public"?\.)?"?(\w+)"?', sql, re.I)
            return (r.group(1), [], True) if r else None
        rel, cols = m.group(1), [c.strip().strip('"') for c in m.group(2).split(',')]
        rows = []
        for t in tuples(m.group(3)):
            vs = splitc(t)
            rows.append({c: val(v, s['params']) for c, v in zip(cols, vs)} if len(vs) == len(cols) else {c: UNK for c in cols})
        return rel, rows or [{c: UNK for c in cols}], False
    if u.startswith('UPDATE'):
        m = UPD.match(sql)
        if not m:
            r = re.match(r'^\s*UPDATE\s+(?:"?public"?\.)?"?(\w+)"?', sql, re.I)
            return (r.group(1), [], True) if r else None
        row = {}
        for a in splitc(m.group(2)):
            mm = re.match(r'"?(\w+)"?\s*=\s*(.*)$', a, re.S)
            if mm: row[mm.group(1)] = val(mm.group(2), s['params'])
        return m.group(1), [row], False
    if re.match(r'^\s*(WITH|COPY|MERGE)\b', u):
        r = re.search(r'\b(?:INSERT\s+INTO|UPDATE|COPY|MERGE\s+INTO)\s+(?:"?public"?\.)?"?(\w+)"?', sql, re.I)
        return (r.group(1), [], True) if r else ('*', [], True)
    return None
class Vals:
    def __init__(self): self.v = collections.defaultdict(lambda: collections.defaultdict(set)); self.unk = collections.defaultdict(set); self.allunk = set()
    def add(self, w):
        rel, rows, allu = w
        if allu: self.allunk.add(rel); return
        for row in rows:
            for c, x in row.items():
                if x is UNK: self.unk[rel].add(c)
                else: self.v[rel][c].add(x)
            # a column an INSERT leaves out takes a default or NULL: unknown here
            if rel in rels: self.unk[rel].add('__omitted__')
    def known(self, rel, col, other=None):
        for V in (self, other) if other else (self,):
            if rel in V.allunk or '*' in V.allunk or col in V.unk.get(rel, ()): return None
        s = set(self.v[rel].get(col, ())) | (set(other.v[rel].get(col, ())) if other else set())
        return s
    def disjoint(self, rel, col, values, other=None):
        s = self.known(rel, col, other)
        return s is not None and not (set(values) & s)

# ---------------------------------------------------------------- plans
plans, refused = {}, collections.Counter()
def several(sql):
    """more than one statement in the text (outside quotes, dollar quotes and comments): never sent to EXPLAIN, since psql
    would run the statements after the first."""
    t = re.sub(r'--[^\n]*', ' ', sql); t = re.sub(r'/\*.*?\*/', ' ', t, flags=re.S)
    t = re.sub(r'(\$\w*\$).*?\1', "''", t, flags=re.S); t = re.sub(r"'(?:[^']|'')*'", "''", t)
    return len([x for x in t.split(';') if x.strip()]) > 1
def explain(sql):
    if sql in plans: return plans[sql]
    if several(sql): plans[sql] = ('REFUSED', 'SEVERAL', 'several statements in one text: not sent'); return plans[sql]
    if UTIL.match(sql): plans[sql] = 'UTIL'; return 'UTIL'
    e = 'EXPLAIN (GENERIC_PLAN, VERBOSE, FORMAT JSON) ' + sql
    if len(e) < 100000:
        r = subprocess.run(Q + ['-c', e], capture_output=True, text=True)
    else:   # block J: a text longer than the OS allows in argv goes through stdin (same single statement, same flags)
        r = subprocess.run(Q + ['-f', '-'], input=e + ';', capture_output=True, text=True)
    if r.returncode != 0:
        kind = sql.lstrip().split(None, 1)[0].upper() if sql.strip() else '?'
        plans[sql] = ('REFUSED', kind, (r.stderr.strip().splitlines() or ['?'])[0][:160]); return plans[sql]
    p = json.loads(r.stdout)[0]['Plan']; plans[sql] = p; return p
def nodes(p):
    yield p
    for c in p.get('Plans', []): yield from nodes(c)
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
    out.append(cur)
    return [x.strip() for x in out]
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


# ---------------------------------------------------------------- RL3b: utility statements (R2-11, coordinator 07:56)
def plnamed(body, among):
    """relations a plpgsql body names; EXECUTE (dynamic SQL) means everything; `EXECUTE FUNCTION/PROCEDURE` is syntax."""
    if re.search(r'\bEXECUTE\b(?!\s+(FUNCTION|PROCEDURE)\b)', body, re.I): return set(among)
    return {r for r in among if re.search(r'\b%s\b' % re.escape(r), body)}
def tables_in(sql):
    return {m for m in re.findall(r'(?:"?public"?\.)?"?(\w+)"?', sql) if m in rels}
UKIND = collections.Counter()
def ukind(sql):
    u = re.sub(r'\s+', ' ', sql.strip()).upper()
    if u.startswith('LOCK '): return 'LOCK TABLE'
    if re.match(r'(CREATE (OR REPLACE )?|DROP )FUNCTION', u): return 'CREATE/DROP FUNCTION'
    if u.startswith('CREATE CONSTRAINT TRIGGER'): return 'CREATE CONSTRAINT TRIGGER'
    if re.match(r'(CREATE (OR REPLACE )?|DROP )TRIGGER', u): return 'CREATE/DROP TRIGGER'
    if u.startswith('ALTER TABLE') and ' ADD CONSTRAINT' in u and ' NOT VALID' not in u: return 'ADD CONSTRAINT'
    if u.startswith('ALTER TABLE') and 'VALIDATE CONSTRAINT' in u: return 'VALIDATE CONSTRAINT'
    if u.startswith('CREATE UNIQUE INDEX'): return 'CREATE UNIQUE INDEX'
    if u.startswith('ALTER TABLE') and re.search(r'ALTER COLUMN \S+ (SET NOT NULL|TYPE|SET DATA TYPE)', u): return 'ALTER COLUMN'
    if u.startswith('TRUNCATE'): return 'TRUNCATE'
    return 'other'
def util_reads(sql, diff):
    k = ukind(sql)
    if k in ('LOCK TABLE', 'CREATE/DROP FUNCTION', 'CREATE/DROP TRIGGER'): return set()
    # coordinator 08:01 (rule 10): a user CREATE CONSTRAINT TRIGGER reads no row when created; it is tracked like CREATE TRIGGER
    if k == 'CREATE CONSTRAINT TRIGGER' and os.environ.get('RL3_CTRIG') == 'tracked': return set()
    if k in ('ADD CONSTRAINT', 'VALIDATE CONSTRAINT', 'CREATE UNIQUE INDEX', 'ALTER COLUMN'): return tables_in(sql) & set(diff)
    if k == 'TRUNCATE':
        t = tables_in(sql); return (t | {ch for ch, _, par, _ in fks if par in t}) & set(diff)
    return set(diff)   # CREATE CONSTRAINT TRIGGER (not in rule 2) and any other utility statement: everything
def track_triggers(sA):
    """per statement, the test's own triggers active at it: {table: [function body]} (CREATE ... DROP in the log)."""
    funcs, active, cur = {}, {}, {}
    for s in sA:
        q = s['sql']; u = re.sub(r'\s+', ' ', q.strip())
        m = re.match(r'CREATE (?:OR REPLACE )?FUNCTION (?:"?public"?\.)?"?(\w+)"?\s*\(.*?\$(\w*)\$(.*)\$\2\$', q.strip(), re.I | re.S)
        if m: funcs[m.group(1)] = m.group(3)
        m = re.match(r'DROP FUNCTION (?:IF EXISTS )?(?:"?public"?\.)?"?(\w+)"?', u, re.I)
        if m: funcs.pop(m.group(1), None)
        m = re.match(r'CREATE (?:OR REPLACE )?(?:CONSTRAINT )?TRIGGER "?(\w+)"? .*? ON (?:"?public"?\.)?"?(\w+)"? .*?EXECUTE (?:FUNCTION|PROCEDURE) (?:"?public"?\.)?"?(\w+)"?', u, re.I)
        if m: active[(m.group(1), m.group(2))] = m.group(3); cur = None
        m = re.match(r'DROP TRIGGER (?:IF EXISTS )?"?(\w+)"? ON (?:"?public"?\.)?"?(\w+)"?', u, re.I)
        if m and (m.group(1), m.group(2)) in active: active.pop((m.group(1), m.group(2))); cur = None
        if cur is None:
            cur = {}
            for (tg, tb), fn in active.items(): cur.setdefault(tb, []).append(funcs.get(fn, 'EXECUTE (body not in the log)'))
        s['trig'] = cur

# ---------------------------------------------------------------- judging
REACH, UFUN = {}, {}
def reach(sql, p):
    """every relation a plan can make a statement read, by any rule below (a superset; cached per text)."""
    if sql in REACH: return REACH[sql]
    txt = json.dumps(p); out = set(); uf = set()
    for f, src in ufun.items():
        if re.search(r'\b%s\(' % re.escape(f), txt): uf |= named(src, rels)
    out |= uf
    for n in nodes(p):
        r = n.get('Relation Name')
        if not r: continue
        out.add(r)
        if n.get('Node Type') == 'ModifyTable':
            out |= {par for ch, _, par, _ in fks if ch == r} | chain(r)
            for src in trig.get(r, []): out |= named(src, rels)
    REACH[sql] = out; UFUN[sql] = uf
    return out
def judge(s, diff, V, F, variant):
    """the differing relations statement s READS at a cut (diff: set of relation names)."""
    p = explain(s['sql'])
    if p == 'UTIL': return set()
    if isinstance(p, tuple):
        mode = os.environ.get('RL3_REFUSED', 'reads')
        if mode == 'r211': return util_reads(s['sql'], diff)
        # refused by EXPLAIN: READS every differing relation (RL3's rule); sensitivity 'named': only what its text names
        return named(s['sql'], diff) if mode == 'named' else set(diff)
    fired = set()
    if s.get('trig'):
        for n in nodes(p):
            if n.get('Node Type') == 'ModifyTable' and n.get('Relation Name') in s['trig']:
                for body in s['trig'][n['Relation Name']]: fired |= plnamed(body, diff)
    if not (reach(s['sql'], p) & diff): return fired
    reads = set(UFUN[s['sql']] & diff) | fired
    w = write_of(s)
    for n in nodes(p):
        rel = n.get('Relation Name')
        if n.get('Node Type') == 'ModifyTable' and rel:
            op = n.get('Operation')
            if op in ('Insert', 'Update') and w and w[0] == rel and not w[2]:
                written = w[1]
                if rel in diff:
                    setc = set().union(*[set(r) for r in written]) if written else set()
                    for cols in uniq.get(rel, []) or [['<none>']]:
                        if op == 'Update' and not (set(cols) & setc): continue   # an UPDATE that sets no column of this key
                        if not any(all(r.get(c, UNK) is not UNK for r in written) and V.disjoint(rel, c, [r[c] for r in written], F) for c in cols): reads.add(rel); break
                for child, cols, par, pcols in fks:
                    if child != rel or par not in diff: continue
                    for c, pc in zip(cols, pcols):
                        vals = [r.get(c, UNK) for r in written if c in r]
                        if not vals: continue
                        if any(v is UNK for v in vals) or not V.disjoint(par, pc, [v for v in vals if v is not None], F): reads.add(par)
            elif op in ('Insert', 'Update') and rel in diff: reads.add(rel)
            for src in trig.get(rel, []): reads |= named(src, diff)
            if variant == 'A': reads |= chain(rel) & set(diff)
            continue
        if rel and rel in diff:
            cs = []
            for k in ('Index Cond', 'Recheck Cond', 'Filter'):
                if k in n: cs += conjuncts(n[k])
            ok = False
            for c in cs:
                b = bound(c, s['params'])
                if b and V.disjoint(rel, b[0], b[1], F): ok = True; break
            if not ok: reads.add(rel)
    return reads

def main():
    sA, hA = statements(REC + '/1/pg.log')
    HA = holds(REC + '/1/holdtimes')
    d = json.load(open(RUN + '/scan.json')); cuts = d['cuts']
    keys = json.load(open(REC + '/keys.json')); inv = {v: k.split('/apps/api/')[-1] for k, v in keys.items()}
    TAG = os.environ.get('RL3_REFUSED', 'reads')
    def fp_only(v):
        w = v.get('why') or ''
        return not v.get('provable') and w.startswith('service fingerprint') and 'did not reach' not in w and 'unflushed' not in w and 'bytes since' not in w
    # file windows (serial A): file k from the ack of the previous main hold to arr Fk
    win, prev = {}, HA.get(('ack', 'pre'))
    for k in range(0, 200):
        a = HA.get(('arr', 'F%d' % k))
        if a is None: continue
        win[k] = (prev, a); prev = HA.get(('ack', 'F%d' % k), a)
    dur = {k: (b - a) / 1e9 for k, (a, b) in win.items() if a}
    fileof = lambda ns: next((k for k, (a, b) in win.items() if a and a <= ns <= b), None)
    for s in sA: s['k'] = fileof(s['ns']); s['w'] = write_of(s)
    track_triggers(sA)
    # EXPLAIN every distinct text once
    for s in sA: explain(s['sql'])
    acc = sum(1 for x in plans.values() if isinstance(x, dict)); util = sum(1 for x in plans.values() if x == 'UTIL')
    ref = collections.Counter(x[1] for x in plans.values() if isinstance(x, tuple))
    refex = {}
    for x in plans.values():
        if isinstance(x, tuple): refex.setdefault(x[1], x[2])
    print('statements (serial A, harness statements left out: %d): %d; distinct texts %d: EXPLAIN accepted %d, transaction control %d, refused %d %s' % (
        hA, len(sA), len(plans), acc, util, sum(ref.values()), dict(ref)))
    for k_, e in refex.items(): print('   refused %s: %s' % (k_, e))
    rf = collections.Counter((s['k'], re.sub(r'\s+', ' ', s['sql'])[:70]) for s in sA if isinstance(plans.get(s['sql']), tuple))
    for (k_, t_), n in sorted(rf.items(), key=lambda x: (x[0][0] if x[0][0] is not None else -1)): print('   refused in F%s (%s): %dx %s [%s]' % (k_, inv.get('F%s' % k_, '?'), n, t_, ukind(t_ if False else next(x['sql'] for x in sA if x['k'] == k_ and re.sub(r'\s+', ' ', x['sql'])[:70] == t_))))
    kinds = collections.Counter(ukind(x['sql']) for x in sA if isinstance(plans.get(x['sql']), tuple)); print('   refused executions by kind:', dict(kinds))
    fires = collections.Counter((x['k'], tb) for x in sA if x.get('trig') for tb in x['trig'] if re.search(r'^\s*(INSERT|UPDATE|DELETE)\b.*?\b%s\b' % tb, x['sql'], re.I | re.S))
    print('   writes on a table with an active test trigger:', dict(fires))
    fpk = sorted(int(k) for k, v in cuts.items() if fp_only(v))
    res = {}
    VA = Vals(); order = sorted(range(len(sA)), key=lambda i: sA[i]['ns']); ptr = 0
    for k in sorted(int(x) for x in cuts):
        t = HA.get(('rarr', 'F%d' % k))
        if t is None: continue
        while ptr < len(order) and sA[order[ptr]]['ns'] < t:
            w = sA[order[ptr]]['w']
            if w: VA.add(w)
            ptr += 1
        if k not in fpk: continue
        diff = {x.split('.', 1)[-1].strip('"') for x in cuts[str(k)].get('differing') or []}
        VF = Vals(); fl = REC + '/f%d/pg.log' % k
        if os.path.exists(fl):
            sF, _ = statements(fl); HF = holds(REC + '/f%d/holdtimes' % k) if os.path.exists(REC + '/f%d/holdtimes' % k) else {}
            tf = HF.get(('rarr', 'F%d' % k))
            for s in sF:
                if tf is None or s['ns'] < tf:
                    w = write_of(s)
                    if w: VF.add(w)
        else: VF.allunk.add('*')
        out = {}
        for variant in ('A', 'B'):
            rd = set()
            why = {}
            for s in sA:
                if s['ns'] < t: continue
                new = judge(s, diff, VA, VF, variant) - rd
                for r in new: why[r] = 'F%s %s' % (s['k'], re.sub(r'\s+', ' ', s['sql'])[:110])
                rd |= new
                if rd >= diff: break
            out[variant] = sorted(rd); out['why' + variant] = why
        writers = sorted({sA[i]['k'] for i in range(len(sA)) if sA[i]['ns'] < t and sA[i]['w'] and sA[i]['w'][0] in set(out['B']) and sA[i]['k'] is not None})
        res[k] = {'differing': sorted(diff), 'reads_A': out['A'], 'reads_B': out['B'], 'why_B': out['whyB'], 'writers_B': writers, 'replay_s_B': round(sum(dur.get(x, 0) for x in writers), 1)}
        print('cut %3d %-45s diff %2d | READ A %2d B %2d %s | writers(B) %d files, %.1f s' % (k, inv.get('F%d' % k, '?')[:45], len(diff), len(out['A']), len(out['B']), ','.join(out['B'])[:80], len(writers), res[k]['replay_s_B']))
    json.dump({'cuts': res, 'dur': dur}, open(OUT + '/rl3-%s%s.json' % (TAG, '-ctrig' if os.environ.get('RL3_CTRIG') == 'tracked' else ''), 'w'))
    # counterfactual S
    times = d['times_s']
    for variant in ('A', 'B'):
        base = {int(k): bool(v.get('provable')) for k, v in cuts.items()}
        i_ = {k: base[k] or (k in res and not res[k]['reads_' + variant]) for k in base}
        def S(prov):
            r = scan.largest(times, {k: {'provable': v} for k, v in prov.items()}, {}, []); return sum(prov.values()), r['S'], round(r['longest'], 1)
        ii = dict(i_)   # b-seq: no sequence is named at any cut of rekey (step 1): (ii) = (i)
        iii = dict(ii); acc_ = sorted(k for k, v in ii.items() if v)
        for k in sorted(res):
            if ii[k] or not res[k]['reads_' + variant]: continue
            nxt = min([x for x in acc_ if x > k] + [max(base) + 1])
            slice_s = sum(dur.get(x, 0) for x in range(k, nxt))
            replay = res[k]['replay_s_B'] if variant == 'B' else sum(dur.get(x, 0) for x in sorted({sA[i]['k'] for i in range(len(sA)) if sA[i]['w'] and sA[i]['w'][0] in set(res[k]['reads_A']) and sA[i]['k'] is not None and sA[i]['k'] < k}))
            if replay + slice_s <= 2 * slice_s: iii[k] = True
        for lab, pr in (('(i) e1 alone', i_), ('(ii) + b-seq', ii), ('(iii) + b-rows (replay + slice <= 2x slice)', iii)):
            n, s_, lg = S(pr); print('variant %s %s: provable cuts %d, S %d, longest %s s' % (variant, lab, n, s_, lg))
    # step 4: RL1's INSERT ... VALUES on security_events, judged by R2-1 at the cut after F16 (cut 17)
    k = 17
    if str(k) in cuts:
        t = HA.get(('rarr', 'F17')); diff = {x.split('.', 1)[-1].strip('"') for x in cuts[str(k)].get('differing') or []}
        ins = [s for s in sA if s['ns'] >= t and re.match(r'^\s*INSERT\s+INTO\s+"public"\."security_events"', s['sql']) and ' VALUES ' in s['sql']]
        VA2 = Vals()
        for s in sA:
            if s['ns'] < t and s['w']: VA2.add(s['w'])
        clear = sum(1 for s in ins if not judge(s, diff, VA2, None, 'B'))
        print('step 4: security_events INSERT ... VALUES after hold 17: %d; CLEARED by R2-1 (variant B): %d' % (len(ins), clear))
main()
