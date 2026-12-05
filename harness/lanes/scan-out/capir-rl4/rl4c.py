# rl4c.py (scan-c, capir): rl4.py per database (RL_DB: statements by the JSON log's dbname, items by their 'db:' prefix;
# the combiner rl4comb.py takes the union per cut) and, with RL_R213=1, R2-13 (amendment after RL4): a user function or trigger
# is judged by the statements it executed (auto_explain nested entries of the same backend between the statement's log line
# and its own plan entry, each EXPLAINed and judged as a statement), never by its text; the foreign-key checks' internal
# queries (SELECT 1 FROM ONLY ... FOR KEY SHARE) are left to the FK value rule; a function or trigger whose body names a
# relation but that logged no nested statement READS everything.
#   A statement is accounted when its own plan entry was logged: its nested list is then complete, and a function or trigger
#   that logged nothing executed nothing; one without its own plan entry (an error, ...) READS everything.
# rl4.py RUN PROTO PORT [OFF] : RL4, the patched row-level read-set (e1) of rekey 1/4, MEASURED on RL4's run
# (/srv/tri/rekey-rl4-1/run). Postgres is the parser: EXPLAIN (GENERIC_PLAN, VERBOSE, FORMAT JSON) on the scratch server
# 127.0.0.1:PORT (rekey's migrated schema; nothing of the job executed there). OFF: a comma-separated list of patches
# switched off for the per-patch count (B4,B2,B3,I2,I3,I56,I7).
#
# Patches (coordinator 08:00, 08:01, 08:11; reviewer round 2):
#   B4  the differing rows come from the dumps (fdump-F<k>: serial A at its reset hold k, fresh-at-k at its hold k); a
#       differing relation without both dumps, or whose rows are equal as multisets (order only), READS.
#   B2  equality is decided in Postgres: a scratch copy per cut holds each version's differing rows (schemas ds, df: LIKE
#       the table, with its defaults, CHECKs and unique/exclusion indexes); a clearing conjunct is a count(*) with the
#       column's own operator (a literal coerced to the column's type); each later INSERT into a differing relation runs
#       there (ON CONFLICT removed) inside a rolled-back transaction, and 23505 / 23P01 READS; an INSERT's foreign-key value
#       found among the parent's differing rows (count(*)) READS the parent (the 23503 case); a key-setting UPDATE (a key:
#       any column a unique index or exclusion constraint names, in an expression too) on a relation with differing rows
#       READS it.
#   B3  hidden reads: a relation named by a policy, rule, default, CHECK, domain or trigger of a relation the statement
#       touches; a partition parent with its children; the parent side of a foreign key (a DELETE, key UPDATE or TRUNCATE
#       on a parent whose differing children's FK values it may hit: no clearing conjunct, or a match); backstop: a
#       differing relation whose counters moved in the slice with no statement touching it.
#   I2  generated keys: a key a sequence or identity default fills READS the relation (its value is not in the log);
#       a random default (gen_random_uuid, uuid_generate) is disjoint; both counted.
#   I3  the harness's statements are recognised by application_name (fenvix-harness); a statement with no application
#       name outside a file window READS everything.
#   I56 stats and size reads (pg_stat*, pg_*_size, reltuples), COPY FROM, INSERT ... SELECT, data-modifying CTEs, DO and
#       CALL READ everything.
#   I7  a statement on a relation with fresh-only differing rows (by primary key) without an ORDER BY on a unique key of
#       it READS it.
#   R2-11 utility statements: transaction control, SET/RESET/SHOW, LOCK, CREATE/DROP FUNCTION/TRIGGER (constraint
#       triggers too, tracked from the log: a write on the table fires the body, plpgsql EXECUTE = everything) read no row;
#       ADD CONSTRAINT (not NOT VALID), VALIDATE, CREATE UNIQUE INDEX, ALTER COLUMN SET NOT NULL/TYPE read the tables they
#       name; TRUNCATE also its FK children; anything else READS everything.
import json, os, re, sys, collections, subprocess, datetime, tempfile
RUN, PROTO, PORT = sys.argv[1], sys.argv[2], sys.argv[3]
OFF = set(x for x in (sys.argv[4] if len(sys.argv) > 4 else '').split(',') if x)
HERE = os.path.dirname(os.path.abspath(__file__))
_argv = sys.argv; sys.argv = ['rl3', RUN, PROTO, PORT]
exec(open(HERE + '/rl3.py').read().replace('\nmain()\n', '\n'))   # catalog, explain, nodes, conjuncts, bound, ukind, plnamed
sys.argv = _argv
R213 = bool(os.environ.get('RL_R213')); REC = RUN + '/scan/rec'; DB = os.environ['RL_DB']   # scan-c: app from the environment
def qsql(sql):
    r = subprocess.run(Q[:-2] + ['-f', '-'], input=sql, capture_output=True, text=True); return r.stdout, r.stderr   # no ON_ERROR_STOP: one refused check must not stop the rest

# ---------------------------------------------------------------- more catalog
cols = collections.defaultdict(list)   # rel -> columns in attnum order (the COPY order)
for l in q("select c.relname, a.attname from pg_attribute a join pg_class c on c.oid=a.attrelid join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and c.relkind in ('r','p') and a.attnum>0 and not a.attisdropped order by c.relname, a.attnum").splitlines():
    r, a = l.split('|'); cols[r].append(a)
pk = {}
for l in q("select c.relname, array_to_string(array(select a.attname from unnest(i.indkey) k join pg_attribute a on a.attrelid=c.oid and a.attnum=k),',') from pg_index i join pg_class c on c.oid=i.indrelid join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and i.indisprimary").splitlines():
    r, c = l.split('|'); pk[r] = c.split(',')
keycols = collections.defaultdict(set)   # every column a unique index or exclusion constraint names (expressions too)
for l in q("select c.relname, pg_get_indexdef(i.indexrelid) from pg_index i join pg_class c on c.oid=i.indrelid join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and (i.indisunique or i.indisexclusion)").splitlines():
    r, d = l.split('|', 1)
    on = d.split(' USING ', 1)[-1]
    for c in cols.get(r, []):
        if re.search(r'\b"?%s"?\b' % re.escape(c), on): keycols[r].add(c)
hidden = collections.defaultdict(str)    # rel -> text of its policies, rules, defaults, CHECKs, domain CHECKs, trigger bodies
for sql_ in ("select c.relname, pg_get_expr(p.polqual, p.polrelid)||' '||coalesce(pg_get_expr(p.polwithcheck, p.polrelid),'') from pg_policy p join pg_class c on c.oid=p.polrelid",
             "select c.relname, pg_get_ruledef(r.oid) from pg_rewrite r join pg_class c on c.oid=r.ev_class join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and r.rulename<>'_RETURN'",
             "select c.relname, pg_get_expr(d.adbin, d.adrelid) from pg_attrdef d join pg_class c on c.oid=d.adrelid join pg_namespace n on n.oid=c.relnamespace where n.nspname='public'",
             "select c.relname, pg_get_constraintdef(k.oid) from pg_constraint k join pg_class c on c.oid=k.conrelid join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and k.contype='c'",
             "select c.relname, pg_get_constraintdef(k.oid) from pg_attribute a join pg_class c on c.oid=a.attrelid join pg_namespace n on n.oid=c.relnamespace join pg_type t on t.oid=a.atttypid join pg_constraint k on k.contypid=t.oid where n.nspname='public' and t.typtype='d'",
             "select c.relname, p.prosrc from pg_trigger t join pg_class c on c.oid=t.tgrelid join pg_proc p on p.oid=t.tgfoid where not t.tgisinternal"):
    for l in q(sql_.replace('\n', ' ')).splitlines():
        if '|' in l: r, x = l.split('|', 1); hidden[r] += ' ' + x
hidden_nt = collections.defaultdict(str)   # R2-13: the same without trigger bodies (those are judged by their nested statements)
for sql_ in ("select c.relname, pg_get_expr(p.polqual, p.polrelid)||' '||coalesce(pg_get_expr(p.polwithcheck, p.polrelid),'') from pg_policy p join pg_class c on c.oid=p.polrelid",
             "select c.relname, pg_get_ruledef(r.oid) from pg_rewrite r join pg_class c on c.oid=r.ev_class join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and r.rulename<>'_RETURN'",
             "select c.relname, pg_get_expr(d.adbin, d.adrelid) from pg_attrdef d join pg_class c on c.oid=d.adrelid join pg_namespace n on n.oid=c.relnamespace where n.nspname='public'",
             "select c.relname, pg_get_constraintdef(k.oid) from pg_constraint k join pg_class c on c.oid=k.conrelid join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and k.contype='c'",
             "select c.relname, pg_get_constraintdef(k.oid) from pg_attribute a join pg_class c on c.oid=a.attrelid join pg_namespace n on n.oid=c.relnamespace join pg_type t on t.oid=a.atttypid join pg_constraint k on k.contypid=t.oid where n.nspname='public' and t.typtype='d'"):
    for l in q(sql_.replace('\n', ' ')).splitlines():
        if '|' in l: r, x = l.split('|', 1); hidden_nt[r] += ' ' + x
children = collections.defaultdict(set)
for l in q("select p.relname, c.relname from pg_inherits i join pg_class c on c.oid=i.inhrelid join pg_class p on p.oid=i.inhparent").splitlines():
    a, b = l.split('|'); children[a].add(b)
seqdef = collections.defaultdict(dict)   # rel -> {col: 'seq' | 'random' | 'other'} for defaults
for l in q("select c.relname, a.attname, pg_get_expr(d.adbin, d.adrelid), a.attidentity from pg_attribute a join pg_class c on c.oid=a.attrelid join pg_namespace n on n.oid=c.relnamespace left join pg_attrdef d on d.adrelid=a.attrelid and d.adnum=a.attnum where n.nspname='public' and a.attnum>0 and not a.attisdropped and (d.adbin is not null or a.attidentity<>'')").splitlines():
    r, a, e, ident = (l.split('|') + ['', '', '', ''])[:4]
    seqdef[r][a] = 'seq' if ('nextval' in e or ident) else ('random' if re.search(r'gen_random_uuid|uuid_generate', e) else 'other')

# ---------------------------------------------------------------- the JSON statement log
def jstatements(path):
    out = []
    if not os.path.exists(path): return out
    for LN[0], l in enumerate(open(path, errors='replace')):
        try: d = json.loads(l)
        except ValueError: continue
        m = d.get('message') or ''
        if not (m.startswith('statement: ') or re.match(r'execute [^:]*: ', m)): continue
        params = {}
        for pm in re.finditer(r"\$(\d+) = (NULL|'((?:[^']|'')*)')", d.get('detail') or '', re.S):
            params[int(pm.group(1))] = None if pm.group(2) == 'NULL' else pm.group(3).replace("''", "'")
        ns = int(datetime.datetime.strptime(d['timestamp'][:23], '%Y-%m-%d %H:%M:%S.%f').replace(tzinfo=datetime.timezone.utc).timestamp() * 1e9)
        out.append({'ns': ns, 'pid': d.get('pid'), 'app': d.get('application_name') or '', 'sql': m.split(': ', 1)[1], 'params': params, 'db': d.get('dbname'), 'line': LN[0]})
    return out
LN = [0]; CLOSED = set()   # statements whose own auto_explain plan entry was logged: their nested list is complete
def nested_map(path):
    """(pid, statement line number) -> [nested query texts] from auto_explain entries."""
    cur, out = {}, collections.defaultdict(list)
    for i, l in enumerate(open(path, errors='replace')):
        try: d = json.loads(l)
        except ValueError: continue
        m = d.get('message') or ''; pid = d.get('pid')
        if m.startswith('statement: ') or re.match(r'execute [^:]*: ', m): cur[pid] = (i, m.split(': ', 1)[1]); continue
        if m.startswith('duration: ') and ' plan:' in m and pid in cur:
            body = m.split(' plan:\n', 1)[-1]
            q = re.match(r'Query Text: (.*?)\n(?:Query Parameters: (.*?)\n)?(?=\S[^\n]*\(cost=)', body, re.S)
            if not q: out[(pid, cur[pid][0])].append(('?', {}, None)); continue   # not parsed: READS everything (judged below)
            qt, qp = q.group(1), q.group(2) or ''
            if qt.strip() == cur[pid][1].strip(): CLOSED.add((pid, cur[pid][0])); cur.pop(pid); continue   # the statement's own plan: its nested list is closed
            params = {int(a): (None if b == 'NULL' else c.replace("''", "'")) for a, b, c in re.findall(r"\$(\d+) = (NULL|'((?:[^']|'')*)')", qp, re.S)}
            out[(pid, cur[pid][0])].append((qt, params, textplan(body[q.end():])))
    return out
SCANRE = re.compile(r'^(?:->\s+)?(Seq Scan|Index Scan|Index Only Scan|Bitmap Heap Scan|Tid Scan|Tid Range Scan|Sample Scan)(?: Backward)?(?: using \S+)? on (?:"?\w+"?\.)?"?(\w+)"?')
MODRE = re.compile(r'^(?:->\s+)?(Insert|Update|Delete|Merge) on (?:"?\w+"?\.)?"?(\w+)"?')
FSRE = re.compile(r'^(?:->\s+)?Function Scan on (\S+)')
def textplan(t):
    """auto_explain's text plan -> {'Node Type': 'Result', 'Plans': [nodes]} with the node keys rl4 reads."""
    nodes_, cur = [], None
    for line in t.splitlines():
        x = line.strip()
        m = SCANRE.match(x)
        if m: cur = {'Node Type': m.group(1), 'Relation Name': m.group(2)}; nodes_.append(cur); continue
        m = MODRE.match(x)
        if m: cur = {'Node Type': 'ModifyTable', 'Operation': m.group(1), 'Relation Name': m.group(2)}; nodes_.append(cur); continue
        m = FSRE.match(x)
        if m: cur = {'Node Type': 'Function Scan', 'Function Name': m.group(1)}; nodes_.append(cur); continue
        if re.match(r'^(?:->\s+)?[A-Z]', x) and '(cost=' in x: cur = {'Node Type': x.split('  (')[0].lstrip('-> ').strip()}; nodes_.append(cur); continue
        m = re.match(r'^(Index Cond|Recheck Cond|Filter): (.*)$', x)
        if m and cur is not None: cur[m.group(1)] = (cur.get(m.group(1), '') + ' AND ' if cur.get(m.group(1)) else '') + m.group(2)
    return {'Node Type': 'Result', 'Plans': nodes_, 'plan_text': t}

# ---------------------------------------------------------------- dumps
def dump(side, k, rel):
    p = '%s/%s/fdump-F%d/%s.%s.copy' % (REC, side, k, DB, rel)
    if not os.path.exists(p): return None
    return collections.Counter(open(p, errors='replace').read().splitlines())
def pkof(rel, line):
    c = cols[rel]; v = line.split('\t')
    if len(v) != len(c): return ('<row shape differs from the catalog>', line)   # scan-c: the whole line is its key
    return tuple(v[c.index(x)] for x in pk.get(rel, c) if x in c)

# ---------------------------------------------------------------- per-cut scratch copy and Postgres checks
def lit(v): return "'" + str(v).replace("'", "''") + "'"
def build_copy(rows):   # rows: {rel: (serial_lines, fresh_lines)}
    sql = 'set client_min_messages=warning; drop schema if exists ds cascade; drop schema if exists df cascade; create schema ds; create schema df;\n'
    files = []
    for rel, (a, f) in rows.items():
        for sch, lines in (('ds', a), ('df', f)):
            sql += 'create table %s."%s" (like public."%s" including defaults including constraints including indexes);\n' % (sch, rel, rel)
            fd, fn = tempfile.mkstemp(prefix='rl4-', dir='/tmp'); os.write(fd, ('\n'.join(lines) + ('\n' if lines else '')).encode()); os.close(fd); files.append(fn)
            sql += "\\copy %s.\"%s\" from '%s'\n" % (sch, rel, fn)
    o, e = qsql(sql)
    for fn in files: os.unlink(fn)
    return e.strip()
def counts(checks):   # [(rel, col, [values])] -> {i: total matches over ds and df}
    if not checks: return {}
    sql = ''
    for i, (rel, col, vals) in enumerate(checks):
        cond = '"%s" in (%s)' % (col, ','.join(lit(v) for v in vals))
        sql += 'select %d, (select count(*) from ds."%s" where %s) + (select count(*) from df."%s" where %s);\n' % (i, rel, cond, rel, cond)
    o, e = qsql(sql); res = {}
    for l in o.splitlines():
        if '|' in l: a, b = l.split('|'); res[int(a)] = int(b)
    for i in range(len(checks)): res.setdefault(i, 1)   # a check Postgres refused (type error, ...): treated as a match
    return res
def subst(sql, params):
    return re.sub(r'\$(\d+)', lambda m: 'NULL' if params.get(int(m.group(1))) is None else lit(params[int(m.group(1))]), sql)
def insert_tests(ins):   # [(i, rel, sql, params)] -> {i: sqlstate or ''}
    if not ins: return {}
    sql = '\\set VERBOSITY verbose\n'
    for i, rel, s, params in ins:
        t = re.sub(r'\s+ON\s+CONFLICT\b.*?(?=\s+RETURNING\b|$)', '', s, flags=re.I | re.S)
        t = subst(t, params)
        for sch in ('ds', 'df'):
            u = re.sub(r'"public"\."%s"' % re.escape(rel), '"%s"."%s"' % (sch, rel), t)
            sql += '\\echo @@%d\nbegin;\nset local search_path=%s,public;\n%s;\nrollback;\n' % (i, sch, u.rstrip().rstrip(';'))
    r = subprocess.run(Q[:-2] + ['-f', '-'], input=sql, capture_output=True, text=True)
    res, cur = {}, None
    for l in (r.stdout + '\n' + r.stderr).splitlines():
        m = re.match(r'@@(\d+)', l)
        if m: cur = int(m.group(1)); res.setdefault(cur, ''); continue
        m = re.search(r'ERROR:\s+([0-9A-Z]{5}):', l)
        if m and cur is not None and m.group(1) in ('23505', '23P01'): res[cur] = m.group(1)
    return res

# ---------------------------------------------------------------- main
def main():
    sA = [s for s in jstatements(REC + '/1/pg.json') if s['db'] == DB]
    NM = nested_map(REC + '/1/pg.json') if R213 else {}
    RI = re.compile(r'^\s*SELECT\s+1\s+FROM\s+ONLY\b.*\bFOR\s+KEY\s+SHARE\b', re.I | re.S)
    for s in sA: s['nested'] = [q for q in NM.get((s['pid'], s['line']), []) if not RI.match(q[0])]
    print('R2-13: statements with nested entries %d, nested statements %d' % (sum(1 for s in sA if s['nested']), sum(len(s['nested']) for s in sA)))
    harness = sum(1 for s in sA if s['app'] == 'fenvix-harness')
    if 'I3' not in OFF: sA = [s for s in sA if s['app'] != 'fenvix-harness']
    else: sA = [s for s in sA if not HARN.search(s['sql'])]   # I3 off: the text rule of RL3
    HA = holds(REC + '/1/holdtimes')
    d = json.load(open(RUN + '/scan.json')); cuts = d['cuts']
    _a = open(REC + '/1/assign').read().split(); inv = {'F%d' % i: x.split('/' + os.environ.get('RL_APP', '') + '/')[-1] for i, x in enumerate(_a)}   # scan-c: names from the run's assign
    win, prev = {}, HA.get(('ack', 'pre'))
    for k in range(0, 400):
        a = HA.get(('arr', 'F%d' % k))
        if a is None: continue
        win[k] = (prev, a); prev = HA.get(('ack', 'F%d' % k), a)
    dur = {k: (b - a) / 1e9 for k, (a, b) in win.items() if a}
    fileof = lambda ns: next((k for k, (a, b) in win.items() if a and a <= ns <= b), None)
    for s in sA: s['k'] = fileof(s['ns']); s['w'] = write_of(s)
    track_triggers(sA)
    for s in sA: explain(s['sql'])
    kinds = collections.Counter()
    for s in sA:
        p = plans[s['sql']]
        kinds['EXPLAIN accepted' if isinstance(p, dict) else ('transaction control' if p == 'UTIL' else 'utility: ' + ukind(s['sql']))] += 1
    print('RL4 serial A: %d statements (harness, by application_name: %d left out), %d distinct texts; by kind: %s' % (len(sA), harness, len(set(s['sql'] for s in sA)), dict(kinds)))
    unnamed_out = [s for s in sA if not s['app'] and s['k'] is None]
    print('unnamed statements outside a file window: %d' % len(unnamed_out))
    def fp_only(v):
        w = v.get('why') or ''
        return not v.get('provable') and w.startswith('service fingerprint') and 'did not reach' not in w and 'unflushed' not in w and 'bytes since' not in w
    fpk = sorted(int(k) for k, v in cuts.items() if fp_only(v))
    I2c = collections.Counter(); I7only = 0; res = {}
    for k in fpk:
        t = HA.get(('rarr', 'F%d' % k))
        diff = {x.split('.', 1)[-1].strip('"') for x in cuts[str(k)].get('differing') or [] if x.split(':', 1)[0] == DB}
        if not diff: continue
        reads, why = set(), {}
        def R(rels, w):
            for r in rels:
                if r not in reads: reads.add(r); why[r] = w
        rows, freshonly = {}, collections.defaultdict(set)
        for r in sorted(diff):
            if r not in cols: R([r], 'not a dumped table (%s)' % r); continue
            a, f = dump(1, k, r), dump('f%d' % k, k, r)
            if a is None or f is None:
                if 'B4' not in OFF: R([r], 'B4: no dump at hold %d' % k)
                continue
            da, df_ = list((a - f).elements()), list((f - a).elements())
            if not da and not df_:
                if 'B4' not in OFF: R([r], 'B4: rows equal, order only')
                continue
            rows[r] = (da, df_)
            pa = {pkof(r, x) for x in a.elements()}
            freshonly[r] = {pkof(r, x) for x in df_ if pkof(r, x) not in pa}
        err = build_copy(rows)
        if err: print('cut %d: scratch copy: %s' % (k, err[:200]))
        later = [s for s in sA if t is not None and s['ns'] >= t]
        # I3: unnamed statements outside a file window
        if 'I3' not in OFF and any(s['ns'] >= (t or 0) for s in unnamed_out): R(diff, 'I3: an unnamed statement outside a file window')
        checks, owners, ins = [], [], []
        i7 = set()
        ex_later = []
        for s in later:
            ex_later.append(s)
            if R213:
                for qi, (q, qp, qplan) in enumerate(s['nested']):
                    key = '\x00nested %s %s %d' % (s['pid'], s['line'], qi)
                    plans[key] = qplan if qplan is not None else ('REFUSED', 'NESTED', 'nested entry not parsed')
                    ex_later.append({'ns': s['ns'], 'pid': s['pid'], 'app': s['app'], 'sql': key, 'text': q, 'params': qp, 'db': s['db'], 'k': s['k'], 'w': write_of({'sql': q, 'params': qp}), 'trig': None, 'nested': [], 'is_nested': True})
        for s in ex_later:
            if reads >= diff: break
            p = plans[s['sql']]
            if p == 'UTIL': continue
            if s.get('is_nested') and not isinstance(p, dict): R(diff, 'R2-13 nested entry not parsed'); continue
            if s.get('is_nested'):
                for n in nodes(p):
                    if n.get('Node Type') == 'ModifyTable' and n.get('Operation') == 'Insert' and n.get('Relation Name') in diff: R([n['Relation Name']], 'R2-13 nested INSERT (values not checkable): F%s %s' % (s['k'], re.sub(r'\s+', ' ', s['text'])[:80]))
            if not isinstance(p, dict):
                R(util_reads(s['sql'], diff), 'R2-11 %s: %s' % (ukind(s['sql']), s['sql'][:60])); continue
            sq = s.get('text', s['sql']); u = sq.lstrip().upper(); w8 = 'F%s %s' % (s['k'], re.sub(r'\s+', ' ', sq)[:90])
            if 'I56' not in OFF and (re.search(r'pg_stat|pg_\w*_size\(|reltuples|pg_class', sq, re.I) or re.match(r'(COPY\b.*\bFROM\b|DO\b|CALL\b)', u, re.S)
                                     or (u.startswith('INSERT') and re.search(r'\bSELECT\b', u) and ' VALUES' not in u)
                                     or (u.startswith('WITH') and re.search(r'\b(INSERT|UPDATE|DELETE)\b', u))):
                R(diff, 'I5/I6: ' + w8); continue
            fired = set()
            if R213 and not s.get('is_nested'):
                # functions and triggers: by their nested statements; one that names a relation but logged nothing reads everything
                bodies = [src for f_, src in ufun.items() if re.search(r'\b%s\(' % re.escape(f_), json.dumps(p))]
                for n in nodes(p):
                    if n.get('Node Type') == 'ModifyTable': bodies += trig.get(n.get('Relation Name'), []) + (s.get('trig') or {}).get(n.get('Relation Name'), [])
                # accounted when the statement's own plan entry was logged (its nested list is then complete; none = executed none)
                if bodies and (s['pid'], s['line']) not in CLOSED and any(named(b, rels) for b in bodies): R(diff, 'R2-13 function/trigger, statement not accounted (no plan entry of its own): ' + w8)
            if s.get('trig') and not R213:
                for n in nodes(p):
                    if n.get('Node Type') == 'ModifyTable' and n.get('Relation Name') in s['trig']:
                        for body in s['trig'][n['Relation Name']]: fired |= plnamed(body, diff)
            R(fired, 'test trigger fired: ' + w8)
            for f_, src in ufun.items():
                if not R213 and re.search(r'\b%s\(' % re.escape(f_), json.dumps(p)): R(named(src, diff), 'user function %s: %s' % (f_, w8))
            touched = {n.get('Relation Name') for n in nodes(p) if n.get('Relation Name')}
            if 'B3' not in OFF:
                for T in touched:
                    R({r for r in diff if re.search(r'\b%s\b' % re.escape(r), (hidden_nt if R213 else hidden).get(T, ''))}, 'B3 hidden (policy/rule/default/check/domain/trigger of %s): %s' % (T, w8))
                    R(children.get(T, set()) & diff, 'B3 partition parent %s: %s' % (T, w8))
            w = s['w']
            for n in nodes(p):
                rel = n.get('Relation Name')
                if not rel: continue
                if n.get('Node Type') == 'ModifyTable':
                    op = n.get('Operation')
                    if op == 'Insert' and rel in diff:
                        if rel in rows: ins.append((len(ins), rel, sq, s['params'])); owners.append(('ins', rel, w8))
                        omitted = set(keycols.get(rel, set())) - set((w[1][0].keys() if w and w[1] else []))
                        for c in omitted:
                            g = seqdef.get(rel, {}).get(c, 'other')
                            I2c[g] += 1
                            if 'I2' not in OFF and g in ('seq', 'other'): R([rel], 'I2 key %s.%s from a %s default: %s' % (rel, c, g, w8))
                    if op in ('Insert', 'Update') and w and not w[2]:
                        setc = set().union(*[set(x) for x in w[1]]) if w[1] else set()
                        if op == 'Update' and rel in rows and (setc & keycols.get(rel, set())) and 'B2' not in OFF: R([rel], 'B2 key-setting UPDATE: ' + w8)
                        for ch, fc, par, pcs in fks:
                            if ch != rel or par not in diff: continue
                            if par not in rows: R([par], 'FK parent without rows: ' + w8); continue
                            for c, pc in zip(fc, pcs):
                                vals = [x.get(c) for x in w[1] if c in x]
                                if not vals: continue
                                if any(v is UNK for v in vals): R([par], 'FK value unknown: ' + w8); continue
                                vs = [v for v in vals if v is not None]
                                if vs: checks.append((par, pc, vs)); owners.append(('fk', par, w8))
                    elif op in ('Insert', 'Update') and rel in diff: R([rel], 'write not read: ' + w8)
                    if 'B3' not in OFF and op in ('Delete', 'Update'):
                        for ch, fc, par, pcs in fks:
                            if par == rel and ch in diff:
                                if op == 'Update' and not (set((w[1][0] if w and w[1] else {}).keys()) & set(pcs)): continue
                                R([ch], 'B3 parent-side %s on %s: %s' % (op, rel, w8))
                    continue
                if rel not in diff: continue
                if rel not in rows: R([rel], 'no differing rows to judge against: ' + w8); continue
                cs = []
                for kk in ('Index Cond', 'Recheck Cond', 'Filter'):
                    if kk in n: cs += conjuncts(n[kk])
                cands = [b for b in (bound(c, s['params']) for c in cs) if b and b[0] in cols[rel]]
                if not cands: R([rel], 'no clearing conjunct: ' + w8); continue
                checks.append(('?', rel, cands)); owners.append(('scan', rel, w8))
                if 'I7' not in OFF and freshonly.get(rel) and not u.startswith(('INSERT', 'UPDATE', 'DELETE')):
                    ob = re.search(r'ORDER\s+BY\s+(.*?)(LIMIT|OFFSET|FOR\s|$)', sq, re.I | re.S)
                    if not (ob and any(re.search(r'\b"?%s"?\b' % re.escape(c), ob.group(1)) for c in keycols.get(rel, set()))): i7.add(rel); R([rel], 'I7 no ORDER BY on a unique key, fresh-only rows: ' + w8)
        # Postgres checks: scan conjuncts (cleared if one candidate has no match), FK values, INSERT rollbacks
        flat, idx = [], []
        for j, c in enumerate(checks):
            if c[0] == '?':
                for b in c[2]: idx.append((j, len(flat))); flat.append((c[1], b[0], b[1]))
            else: idx.append((j, len(flat))); flat.append(c)
        cnt = counts(flat) if 'B2' not in OFF else {i: 1 for i in range(len(flat))}
        per = collections.defaultdict(list)
        for j, fi in idx: per[j].append(cnt.get(fi, 1))
        for j, (kind, rel, w8) in enumerate(owners):
            if kind == 'ins': continue
            v = per.get(j, [1])
            if kind == 'scan' and not any(x == 0 for x in v): R([rel], 'B2 every candidate conjunct matches a differing row: ' + w8)
            if kind == 'fk' and any(x > 0 for x in v): R([rel], 'B2 FK value among the parent\'s differing rows: ' + w8)
        it = insert_tests(ins) if 'B2' not in OFF else {}
        for i, rel, sq, _ in ins:
            if it.get(i): R([rel], 'B2 INSERT %s on the copy: F? %s' % (it[i], re.sub(r'\s+', ' ', sq)[:80]))
        if i7 and reads == i7 and not (reads - i7): I7only += 1
        # backstop: counters moved with no statement naming the relation
        if 'B3' not in OFF:
            try:
                st0 = json.load(open('%s/1/stats-F%d.json' % (REC, k))); st1 = json.load(open('%s/1/stats-end.json' % REC))
                touched_all = set()
                for s in later:
                    p = plans[s['sql']]
                    if isinstance(p, dict): touched_all |= {n.get('Relation Name') for n in nodes(p)}
                for r in diff - touched_all:
                    a0, a1 = st0.get('public.' + r) or st0.get(r), st1.get('public.' + r) or st1.get(r)
                    if a0 is not None and a1 is not None and a0 != a1: R([r], 'B3 backstop: counters moved, no statement names it')
            except (OSError, ValueError): pass
        writers = set(); unknown = []
        for r in reads:
            if r.endswith('_seq'): continue
            found = False
            for line in (rows.get(r) or ([], []))[0]:
                for j in range(0, k + 1):
                    a = dump(1, j, r)
                    if a is not None and line in a: writers.add(max(j - 1, 0)); found = True; break
            if not found: unknown.append(r)   # scan-c: no writer found (not dumped, fresh-only rows, ...): the replay cost is unknown
        res[k] = {'differing': sorted(diff), 'reads': sorted(reads), 'why': why, 'writers': sorted(writers), 'replay_s': round(sum(dur.get(x, 0) for x in writers), 1), 'replay_unknown': unknown}
        print('cut %3d %-40s diff %d | READS %d %s | writers %d, %.1f s' % (k, inv.get('F%d' % k, '?')[:40], len(diff), len(reads), ','.join(sorted(reads))[:70], len(writers), res[k]['replay_s']))
    print('I2 generated keys on INSERT into differing relations: %s; I7 alone decides %d cut(s)' % (dict(I2c), I7only))
    times = d['times_s']; base = {int(k): bool(v.get('provable')) for k, v in cuts.items()}
    def S(prov):
        r = scan.largest(times, {k: {'provable': v} for k, v in prov.items()}, {}, []); return sum(prov.values()), r['S'], round(r['longest'], 1)
    i_ = {k: base[k] or (k in res and not res[k]['reads']) for k in base}
    seqonly = [k for k in res if res[k]['reads'] and all(r.endswith('_seq') for r in res[k]['reads'])]
    ii = dict(i_)
    for k in seqonly: ii[k] = True
    iii = dict(ii); acc = sorted(k for k, v in ii.items() if v)
    for k in sorted(res):
        if ii[k]: continue
        nxt = min([x for x in acc if x > k] + [max(base) + 1])
        sl = sum(dur.get(x, 0) for x in range(k, nxt))
        if res[k]['replay_unknown']: continue   # scan-c: an unknown replay is not admitted
        if res[k]['replay_s'] + sl <= 2 * sl: iii[k] = True
    tag = ('-off-' + '-'.join(sorted(OFF))) if OFF else ''
    for lab, pr in (('(i) e1 alone', i_), ('(ii) + b-seq (%d sequences-only cuts)' % len(seqonly), ii), ('(iii) + b-rows', iii)):
        n_, s_, lg = S(pr); print('%s%s: provable cuts %d, S %d, longest %s s' % (lab, (' [off: %s]' % ','.join(sorted(OFF))) if OFF else '', n_, s_, lg))
    print('e1-clear cuts:', sorted(k for k in res if not res[k]['reads']))
    json.dump({'cuts': res, 'dur': dur}, open(os.environ['RL_OUT'] + '%s.json' % tag, 'w'))
main()
