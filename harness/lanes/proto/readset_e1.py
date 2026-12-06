# readset_e1.py : e1, the row-level read-set (new-brain specs/20261205-e1-readset.md work 3; the plan is
# main-eng-review-determinism-outcome-20261205.md, round 2 and its amendments). Imported by readset.py only (plan, red
# flag 7). One cut: the differing rows of the two sides (P2-B4: full dumps, both versions kept), judged statement by
# statement over the later slices' Postgres logs (I4: jsonlog; R2-13: nested statements through auto_explain). Each
# statement READS or CLEARS each differing item; any READS, and any doubt, fails the cut (it goes to the serial path).
# Nothing is masked: a cleared item stays in the fingerprint; it is only proven unread.
#
# The rules, each where it is applied below:
#   R2-1   an INSERT, and an UPDATE that sets a key, read every unique and exclusion key and FK of their table;
#   R2-4   Postgres's own analyser: EXPLAIN (GENERIC_PLAN, VERBOSE, FORMAT JSON) on a scratch copy of the schema; each
#          scan node of a differing relation is judged by its own conditions. A statement EXPLAIN refuses, a user
#          function call and a view READ (everything, or the view's relations);
#   R2-5   a conjunct `col = v` or `col = ANY(...)` clears a scan when Postgres finds no differing row with that value
#          (both versions); OR, NOT, ranges and LIKE never clear; LIMIT and ORDER BY clear nothing;
#   R2-6   values come from different lanes: a literal equal across lanes collides and READS (no exemption exists);
#   P2-B2  equality is Postgres's: two scratch databases hold only the differing rows (L: one side, S: the other); a
#          conjunct is a count(*) with the column's own operator; an INSERT runs there in a rolled-back transaction with
#          ON CONFLICT removed (23505, 23P01, 23503, or any other error: READS); a key-setting UPDATE on a relation with
#          differing rows READS;
#   P2-B3  hidden reads: partitions and inheritance (EXPLAIN scans the children); an unqualified name matches that name
#          in every schema; a relation named by a policy, rule, default, CHECK, domain or trigger of a relation the slice
#          touched READS; backstop: counters moved in the slice and no statement names it: READS;
#   P2-B4  an order-only difference READS on every statement that names the relation;
#   P2-B5  FKs per row, both ways: a child INSERT whose FK value meets a differing parent row (Postgres's join operator)
#          READS the parent; a parent DELETE or key UPDATE whose referenced values meet a differing child row, or whose
#          values are unknown, READS the child; TRUNCATE reads its FK-referencing tables (R2-11);
#   I2     a key left to a sequence default reads the sequence; the INSERT runs on the copies with the copies' sequences
#          at the lane's start values, so the key it gets is the one the lane produced;
#   I3     the harness is recognised by application_name only (fenvix-harness); anything else is the job's;
#   I5     statistics and size reads READ everything; I6: COPY, INSERT ... SELECT, data-modifying CTEs, CALL READ;
#   I7     a relation with differing rows only on the fresh side: a statement on it without ORDER BY on a unique key READS;
#   R2-11  utility statements by the fixed lines, with the added line (transaction control, SET, RESET, SHOW: no row);
#   R2-13  a DO block is judged by the statements it executes (auto_explain's nested entries); a body this parser does
#          not take, a count that does not match, an error, or a utility site that ran or may have ran: everything
#          (R2-18: strict). The accounting is scan-b's rl5.py (6dd303beb), reused;
#   R2-14  a full `DELETE FROM t` reads no row of t except through its ON DELETE triggers, rules and policies and the FKs
#          that reference t; afterwards t's differing rows are gone on both sides, so they are cleared for the rest of the
#          slice when nothing read them before;
#   R2-20  a differing relation whose rows the scratch copy refuses (MF27) READS, the refusal named; a dump that cannot be
#          read sends the cut to the serial path (MF28).
# Stricter than the plan, on purpose (fail-closed, reported): a user function called by a top-level statement READS
# everything (R2-4), it is not judged by its nested statements (R2-13 names functions too); a sequence that differs READS
# whenever a statement draws from it (b-seq is not built, R2-16).
import collections, datetime, json, os, re, subprocess

HARNESS_APP = 'fenvix-harness'
EVERY = '*'   # an item name meaning every differing item


class Unreadable(Exception):
    """a dump or log the proof path cannot read: the cut goes to the serial path"""


# ---------------------------------------------------------------- the scratch server
class DB:
    """One database on the scratch server: psycopg2 when installed, else one psql call per query."""
    def __init__(self, scr, db):
        self.scr, self.db, self.cn = scr, db, None
        try:
            import psycopg2
            self.cn = psycopg2.connect(host=scr['host'], port=scr['port'], user=scr['user'], password=scr.get('password') or '',
                                       dbname=db, application_name=HARNESS_APP)
            self.cn.autocommit = True
        except ImportError: self.cn = None

    def run(self, sql, params=None):
        """-> (sqlstate or None, rows): rows as lists of text"""
        if self.cn is not None:
            import psycopg2
            cur = self.cn.cursor()
            try:
                cur.execute(sql, params) if params is not None else cur.execute(sql)
                rows = cur.fetchall() if cur.description else []
                return None, [[None if v is None else (json.dumps(v) if isinstance(v, (list, dict)) else str(v)) for v in r] for r in rows]
            except psycopg2.Error as e:
                return (e.pgcode or 'XXXXX'), str(e).strip()
            finally: cur.close()
        if params is not None: raise ValueError('params need psycopg2')
        r = subprocess.run(['psql', '-h', str(self.scr['host']), '-p', str(self.scr['port']), '-U', self.scr['user'], '-d', self.db,
                            '-qAtX', '-v', 'ON_ERROR_STOP=1', '-v', 'VERBOSITY=verbose', '-F', '\x1f', '-c', sql],
                           capture_output=True, text=True, env=dict(os.environ, PGPASSWORD=self.scr.get('password') or '', PGAPPNAME=HARNESS_APP))
        if r.returncode:
            m = re.search(r'ERROR:  ([0-9A-Z]{5}):', r.stderr); return (m.group(1) if m else 'XXXXX'), r.stderr.strip()
        return None, [l.split('\x1f') for l in r.stdout.split('\n') if l != '']

    def one(self, sql, params=None):
        e, rows = self.run(sql, params)
        if e: raise RuntimeError('%s: %s' % (sql[:120], rows))
        return rows

    def close(self):
        if self.cn is not None: self.cn.close()


# ---------------------------------------------------------------- the catalog of the job's schema (scratch template)
CAT_SQL = {
 'rels': """select n.nspname||'.'||c.relname, c.relname, c.relkind::text, c.oid::regclass::text from pg_class c join pg_namespace n on n.oid=c.relnamespace
            where c.relkind in ('r','p','v','m','S','f') and n.nspname not in ('pg_catalog','information_schema','pg_toast')""",
 'children': """with recursive i(p, c) as (select inhparent, inhrelid from pg_inherits union select i.p, h.inhrelid from i join pg_inherits h on h.inhparent = i.c)
            select pn.nspname||'.'||pc.relname, cn.nspname||'.'||cc.relname from i join pg_class pc on pc.oid=i.p join pg_namespace pn on pn.oid=pc.relnamespace
            join pg_class cc on cc.oid=i.c join pg_namespace cn on cn.oid=cc.relnamespace""",
 'fks': """select an.nspname||'.'||ca.relname, (select string_agg(a.attname, ',' order by u.o) from unnest(k.conkey) with ordinality u(a,o) join pg_attribute a on a.attrelid=k.conrelid and a.attnum=u.a),
            bn.nspname||'.'||cb.relname, (select string_agg(a.attname, ',' order by u.o) from unnest(k.confkey) with ordinality u(a,o) join pg_attribute a on a.attrelid=k.confrelid and a.attnum=u.a)
            from pg_constraint k join pg_class ca on ca.oid=k.conrelid join pg_namespace an on an.oid=ca.relnamespace
            join pg_class cb on cb.oid=k.confrelid join pg_namespace bn on bn.oid=cb.relnamespace where k.contype='f'""",
 'cols': """select n.nspname||'.'||c.relname, a.attname, coalesce(pg_get_expr(d.adbin, d.adrelid),''), format_type(a.atttypid, a.atttypmod) from pg_attribute a join pg_class c on c.oid=a.attrelid
            join pg_namespace n on n.oid=c.relnamespace left join pg_attrdef d on d.adrelid=a.attrelid and d.adnum=a.attnum
            where a.attnum>0 and not a.attisdropped and c.relkind in ('r','p') and n.nspname not in ('pg_catalog','information_schema','pg_toast') order by a.attnum""",
 'keys': """select n.nspname||'.'||c.relname, pg_get_indexdef(i.indexrelid), (i.indnatts = 1 and i.indexprs is null and i.indisunique)::text,
            (select a.attname from pg_attribute a where a.attrelid=i.indrelid and a.attnum=i.indkey[0])
            from pg_index i join pg_class c on c.oid=i.indrelid join pg_namespace n on n.oid=c.relnamespace where (i.indisunique or i.indisexclusion)
            and n.nspname not in ('pg_catalog','information_schema','pg_toast')""",
 'userfn': """select distinct p.proname from pg_proc p join pg_namespace n on n.oid=p.pronamespace where n.nspname not in ('pg_catalog','information_schema')
            and not exists (select 1 from pg_depend d where d.objid=p.oid and d.deptype='e')""",
 'hidden': """select a, kind, regexp_replace(b, '\\s+', ' ', 'g') from (
            select schemaname||'.'||tablename a, 'policy' kind, coalesce(qual,'')||' '||coalesce(with_check,'') b from pg_policies
            union all select schemaname||'.'||tablename, 'rule', definition from pg_rules where schemaname not in ('pg_catalog','information_schema')
            union all select n.nspname||'.'||c.relname, 'check', pg_get_constraintdef(k.oid) from pg_constraint k join pg_class c on c.oid=k.conrelid join pg_namespace n on n.oid=c.relnamespace where k.contype='c'
            union all select n.nspname||'.'||c.relname, 'domain', pg_get_constraintdef(dc.oid) from pg_attribute a join pg_class c on c.oid=a.attrelid join pg_namespace n on n.oid=c.relnamespace
                join pg_type t on t.oid=a.atttypid and t.typtype='d' join pg_constraint dc on dc.contypid=t.oid where a.attnum>0
            union all select n.nspname||'.'||c.relname, 'trigger '||t.tgname||(case when t.tgtype & 8 <> 0 then ' delete' else '' end), p.prosrc from pg_trigger t join pg_class c on c.oid=t.tgrelid join pg_namespace n on n.oid=c.relnamespace
                join pg_proc p on p.oid=t.tgfoid where not t.tgisinternal
            union all select n.nspname||'.'||c.relname, 'default', pg_get_expr(d.adbin, d.adrelid) from pg_attrdef d join pg_class c on c.oid=d.adrelid join pg_namespace n on n.oid=c.relnamespace
                where n.nspname not in ('pg_catalog','information_schema')) s""",
 'seqs': """select schemaname||'.'||sequencename, start_value::text, increment_by::text from pg_sequences""",
}


class Catalog:
    def __init__(self, db):
        self.rels, self.kind, self.byname, self.regclass = {}, {}, collections.defaultdict(set), {}
        for full, rn, k, rc in db.one(CAT_SQL['rels']):
            self.kind[full] = k; self.byname[rn].add(full); self.regclass[rc] = full
        self.children = collections.defaultdict(set)
        for p, c in db.one(CAT_SQL['children']): self.children[p].add(c)
        self.fks = [(c, cc.split(','), p, pc.split(',')) for c, cc, p, pc in db.one(CAT_SQL['fks'])]
        self.cols, self.types, self.defaults = collections.defaultdict(list), {}, {}
        for r, a, d, t in db.one(CAT_SQL['cols']):
            self.cols[r].append(a); self.types[(r, a)] = t; self.defaults[(r, a)] = d
        self.keyidx, self.uniq1 = collections.defaultdict(list), collections.defaultdict(set)
        for r, d, one, a in db.one(CAT_SQL['keys']):
            self.keyidx[r].append(d)
            if one == 'true': self.uniq1[r].add(a)
        self.userfn = {x[0] for x in db.one(CAT_SQL['userfn'])}
        self.hidden = collections.defaultdict(list)
        for r, k, t in db.one(CAT_SQL['hidden']): self.hidden[r].append((k, t or ''))
        self.views = {r for r, k in self.kind.items() if k in ('v', 'm')}

    def full(self, name):
        """a relation name as a log or dump spells it (regclass text, schema.rel, or rel) -> {schema.rel}"""
        n = name.replace('"', '')
        if n in self.kind: return {n}
        if n in self.regclass: return {self.regclass[n]}
        return set(self.byname.get(n.split('.')[-1], ())) if '.' not in n else set()

    def keycols(self, r):
        """every column a unique index or exclusion constraint of r names, in an expression too (P2-B2 amended)"""
        return {c for c in self.cols.get(r, []) if any(re.search(r'\b%s\b' % re.escape(c), d) for d in self.keyidx.get(r, []))}


# ---------------------------------------------------------------- the dumps (fulldump.sh), both sides (P2-B4)
def read_dump(d, dbs):
    """{(db, schema.rel or regclass text): [lines]} and {(db, sequence): (last_value, is_called)}; raises Unreadable"""
    if not d or not os.path.isdir(d): raise Unreadable('dump directory missing: %s' % d)
    rels, seqs = {}, {}
    for db in dbs:
        log = os.path.join(d, db + '.copy.log')
        if os.path.exists(log) and open(log, errors='replace').read().strip(): raise Unreadable('dump of %s reported: %s' % (db, open(log, errors='replace').read().strip()[:200]))
        for n in os.listdir(d):
            if n.startswith(db + '.') and n.endswith('.copy') and n != db + '.copy.sql':
                try: txt = open(os.path.join(d, n), 'rb').read().decode('utf-8')
                except UnicodeDecodeError as e: raise Unreadable('dump %s is not UTF-8: %s' % (n, e))
                rels[(db, n[len(db) + 1:-5])] = [] if txt == '' else (txt.split('\n')[:-1] if txt.endswith('\n') else txt.split('\n'))
        sq = os.path.join(d, db + '.sequences.txt')
        if os.path.exists(sq):
            for l in open(sq, errors='replace').read().split('\n'):
                if not l: continue
                p = l.split('|')
                if len(p) != 3: raise Unreadable('sequence line not readable: %r' % l[:120])
                seqs[(db, p[0])] = (p[1], p[2])
    return rels, seqs


class Item:
    def __init__(self, db, rel, kind):
        self.db, self.rel, self.kind = db, rel, kind   # kind 'R' relation, 'S' sequence, 'X' not dumped
        self.lane, self.start, self.order_only, self.seq = [], [], False, None
        self.refused = None   # R2-20: the scratch copy refused these rows

    @property
    def name(self): return self.rel

    def rows(self): return self.lane + self.start


def differing(end, start, cat, db):
    """D: {schema.rel: Item}. end = the side the later slices must not observe (lane k-1's end), start = lane k's start."""
    (ra, sa), (rb, sb) = end, start
    D = {}
    for k in set(ra) | set(rb):
        if k[0] != db: continue
        a, b = ra.get(k), rb.get(k)
        if a == b: continue
        names = cat.full(k[1])
        if len(names) != 1: it = Item(db, k[1], 'X'); D[k[1]] = it; continue
        r = next(iter(names))
        if cat.kind.get(r) in ('p', 'm', 'v', 'f'): continue   # a partitioned parent or a view repeats its children's rows
        it = Item(db, r, 'R')
        if a is None or b is None: it.kind = 'X'; D[r] = it; continue   # dumped on one side only: doubt
        ca, cb = collections.Counter(a), collections.Counter(b)
        it.lane, it.start = list((ca - cb).elements()), list((cb - ca).elements())
        it.order_only = not it.lane and not it.start
        D[r] = it
    for k in set(sa) | set(sb):
        if k[0] != db: continue
        if sa.get(k) == sb.get(k): continue
        names = cat.full(k[1]); r = next(iter(names)) if len(names) == 1 else k[1]
        it = Item(db, r, 'S'); it.seq = (sa.get(k), sb.get(k)); D[r] = it
    return D


# ---------------------------------------------------------------- the two scratch copies (P2-B2)
class Copies:
    def __init__(self, scr, cat, D, start_seqs, db, tag):
        self.scr, self.cat, self.D = scr, cat, D
        self.names = ['e1_%s_%d_%s' % (tag, os.getpid(), s) for s in ('l', 's')]
        adm = DB(scr, scr.get('admin_db', 'postgres'))
        for n in self.names:
            adm.one('drop database if exists "%s" with (force)' % n)
            e, m = adm.run('create database "%s" template "%s"' % (n, scr['template']))
            if e: adm.close(); raise Unreadable('scratch copy not made: %s' % m)
        adm.close()
        self.dbs = [DB(scr, n) for n in self.names]
        for side, cdb in zip(('lane', 'start'), self.dbs):
            tabs = [r for r, k in cat.kind.items() if k == 'r']
            if tabs:
                cdb.one('set session_replication_role = replica; truncate %s cascade' % ', '.join(qid(r) for r in tabs))
            # I2: the copies' sequences stand where the lane's did at its start (the start side's values)
            for (sdb, s), (lv, ic) in start_seqs.items():
                if sdb != db: continue
                cdb.run("select setval(%s, %s, %s)" % (lit(s), lv, 'true' if ic == 't' else 'false'))
            for r, it in D.items():
                if it.kind != 'R': continue
                rows = getattr(it, side)
                if not rows: continue
                e, m = self._copy(cdb, r, rows)
                if e: it.refused = '%s side: %s' % (side, str(m).strip().splitlines()[0][:200] if m else e)

    def _copy(self, cdb, r, rows):
        """COPY the dumped lines into r on the copy (the dump's own text format; nothing parsed here)"""
        if cdb.cn is not None:
            import io, psycopg2
            cur = cdb.cn.cursor()
            try:
                cur.execute('set session_replication_role = replica')
                cur.copy_expert('copy %s from stdin' % qid(r), io.StringIO('\n'.join(rows) + '\n'))
                return None, None
            except psycopg2.Error as e:
                return (e.pgcode or 'XXXXX'), str(e)
            finally: cur.close()
        p = subprocess.run(['psql', '-h', str(self.scr['host']), '-p', str(self.scr['port']), '-U', self.scr['user'], '-d', cdb.db, '-qAtX',
                            '-v', 'ON_ERROR_STOP=1', '-c', 'set session_replication_role = replica', '-c', 'copy %s from stdin' % qid(r)],
                           input='\n'.join(rows) + '\n\\.\n', capture_output=True, text=True,
                           env=dict(os.environ, PGPASSWORD=self.scr.get('password') or '', PGAPPNAME=HARNESS_APP))
        return ('XXXXX', p.stderr) if p.returncode else (None, None)

    def count(self, r, where, params=None):
        """matches of a condition among the differing rows of r, both copies (Postgres's operators)"""
        n = 0
        for d in self.dbs:
            e, rows = d.run('select count(*) from %s where %s' % (qid(r), where), params)
            if e: return None
            n += int(rows[0][0])
        return n

    def try_write(self, sql, params):
        """run a later write on both copies in a rolled-back transaction, triggers and FK checks off -> [sqlstate]"""
        out = []
        for d in self.dbs:
            if d.cn is None:
                e, m = d.run('begin; set local session_replication_role = replica; %s; rollback' % ';'.join(as_exec(sql, params)))
            else: e, m = _tx(d, sql, params)
            out.append(e)
        return out

    def drop(self):
        for d in self.dbs: d.close()
        adm = DB(self.scr, self.scr.get('admin_db', 'postgres'))
        for n in self.names: adm.run('drop database if exists "%s" with (force)' % n)
        adm.close()


def _tx(d, sql, params, after=None):
    """psycopg2: BEGIN; replica; the write; optional checks in the same transaction; ROLLBACK -> sqlstate (or (sqlstate, rows))"""
    import psycopg2
    cur = d.cn.cursor(); res = None
    try:
        cur.execute('begin'); cur.execute('set local session_replication_role = replica')
        for x in as_exec(sql, params): cur.execute(x)
        if after:
            res = []
            for q_ in after: cur.execute(q_); res.append(cur.fetchall())
        e = None
    except psycopg2.Error as x: e = x.pgcode or 'XXXXX'
    finally:
        try: cur.execute('rollback')
        except psycopg2.Error: d.cn.rollback()
        try: cur.execute('deallocate all')
        except psycopg2.Error: pass
        cur.close()
    return (e, res) if after is not None else (e, None)


def qid(r): return '.'.join('"%s"' % p.replace('"', '""') for p in r.split('.', 1))
def lit(v): return 'NULL' if v is None else "'" + str(v).replace("'", "''") + "'"


# ---------------------------------------------------------------- the log (I4 jsonlog, R2-13 nested entries)
PARAM = re.compile(r"\$(\d+) = (NULL|'((?:[^']|'')*)')", re.S)
CTXL = re.compile(r'PL/pgSQL function (.+?) line (\d+) at (.*)$')


def pparams(s): return {int(m.group(1)): None if m.group(2) == 'NULL' else m.group(3).replace("''", "'") for m in PARAM.finditer(s or '')}


def tsns(d): return int(datetime.datetime.strptime(d['timestamp'][:23], '%Y-%m-%d %H:%M:%S.%f').replace(tzinfo=datetime.timezone.utc).timestamp() * 1e9)


def statements(path, dbnames, t0=None, t1=None):
    """the job's statements in log order: [{sql, params, nested, children, err, plan, fn, line, app, user}]; I3: the
    harness by application_name only. t0/t1 (ns): the window of the slice. Raises Unreadable on a log that is missing."""
    if not path or not os.path.exists(path): raise Unreadable('statement log missing: %s' % path)
    out, last = [], {}
    for l in open(path, errors='replace'):
        try: d = json.loads(l)
        except ValueError: continue
        if d.get('dbname') not in dbnames: continue
        try: t = tsns(d)
        except (KeyError, ValueError): t = None
        if t is not None and ((t0 is not None and t < t0) or (t1 is not None and t > t1)): continue
        m = d.get('message') or ''; pid = d.get('pid'); app = d.get('application_name') or ''
        if app == HARNESS_APP: continue
        if m.startswith('statement: ') or re.match(r'execute [^:]*: ', m):
            rec = {'sql': m.split(': ', 1)[1], 'params': pparams(d.get('detail')), 'nested': False, 'children': [], 'err': False,
                   'app': app, 'user': d.get('user'), 'pid': pid}
            out.append(rec); last[pid] = rec
        elif m.startswith('duration: ') and ' plan:' in m and d.get('context'):
            try: j = json.loads(m.split(' plan:', 1)[1])
            except ValueError: continue
            ctx = d['context'].splitlines()[-1]; mm = CTXL.match(ctx)
            rec = {'sql': j.get('Query Text', ''), 'params': pparams(j.get('Query Parameters')), 'nested': True, 'plan': j.get('Plan') or {},
                   'fn': mm.group(1) if mm else ctx, 'line': int(mm.group(2)) if mm else None, 'at': mm.group(3) if mm else '',
                   'parent': last.get(pid), 'children': [], 'err': False, 'app': app, 'user': d.get('user'), 'pid': pid}
            if rec['parent'] is not None: rec['parent']['children'].append(rec)
            out.append(rec)
        elif d.get('error_severity') in ('ERROR', 'FATAL') and pid in last: last[pid]['err'] = True
    return out


# ---------------------------------------------------------------- R2-13: a DO block's accounting (scan-b rl5.py, reused)
# pieces(), classify(), tree(), sites(), lines_in(), leaves(), ends_return(), initplan_true() and account() are scan-b's
# (claude/scan-b 6dd303beb, harness/lanes/scan-out/rekey-rl1/rl5.py lines 72-281), unchanged in substance.
def do_body(sql):
    m = re.match(r'\s*DO\s+(?:LANGUAGE\s+\w+\s+)?(\$\w*\$)(.*)\1\s*(?:LANGUAGE\s+\w+\s*)?;?\s*$', sql, re.S | re.I)
    return m.group(2) if m else None


WORD = re.compile(r'[A-Za-z_][A-Za-z0-9_$]*')


def pieces(body):
    out, cur, start, line, i, depth, case = [], '', None, 1, 0, 0, 0
    def flush():
        nonlocal cur, start
        t = cur.strip()
        if t: out.append((start, t))
        cur, start = '', None
    while i < len(body):
        ch = body[i]
        if ch == '\n': line += 1
        if start is None and not ch.isspace(): start = line
        if body.startswith('--', i):
            j = body.find('\n', i); j = len(body) if j < 0 else j; i = j; continue
        if body.startswith('/*', i):
            j = body.find('*/', i); j = len(body) if j < 0 else j + 2; line += body[i:j].count('\n'); i = j; continue
        if ch == "'":
            j = i + 1
            while j < len(body):
                if body[j] == "'" and body[j + 1:j + 2] == "'": j += 2; continue
                if body[j] == "'": break
                j += 1
            cur += body[i:j + 1]; line += body[i:j + 1].count('\n'); i = j + 1; continue
        mq = re.match(r'\$\w*\$', body[i:])
        if mq:
            tag = mq.group(0); j = body.find(tag, i + len(tag)); j = len(body) if j < 0 else j + len(tag)
            cur += body[i:j]; line += body[i:j].count('\n'); i = j; continue
        if ch == '(': depth += 1
        if ch == ')': depth -= 1
        if ch == ';' and depth == 0: flush(); i += 1; continue
        mw = WORD.match(body, i) if (ch.isalpha() or ch == '_') and (i == 0 or not (body[i - 1].isalnum() or body[i - 1] in '_$.')) else None
        if mw:
            w = mw.group(0).upper(); j = mw.end()
            if depth == 0:
                head = cur.strip().upper()
                if w == 'CASE': case += 1
                elif w == 'END' and case > 0: case -= 1
                elif case == 0 and w == 'THEN': cur += body[i:j]; i = j; flush(); continue
                elif case == 0 and w == 'LOOP' and not head.startswith('END'): cur += body[i:j]; i = j; flush(); continue
                elif case == 0 and w in ('ELSE', 'BEGIN', 'DECLARE', 'EXCEPTION') and not head:
                    start = line; cur = body[i:j]; i = j; flush(); continue
            cur += body[i:j]; i = j; continue
        cur += ch; i += 1
    flush()
    return out


class Unparsed(Exception): pass


UTILW = ('TRUNCATE', 'CREATE', 'ALTER', 'DROP', 'COMMENT', 'GRANT', 'REVOKE', 'LOCK', 'ANALYZE', 'VACUUM', 'REFRESH',
         'CALL', 'COPY', 'SET', 'RESET', 'CLUSTER', 'REINDEX', 'DISCARD', 'NOTIFY', 'LISTEN', 'SECURITY', 'IMPORT')


def classify(line, t):
    u = t.upper(); w = (WORD.match(u) or re.match('', u)).group(0)
    n = {'t': 'site', 'line': line, 'text': t, 'kind': 'none', 'assign': None, 'exit': None, 'ret': False}
    mi = re.search(r'\bINTO\s+(?:STRICT\s+)?([A-Za-z_]\w*)\s*$', t, re.I | re.S) or re.search(r'\bINTO\s+(?:STRICT\s+)?([A-Za-z_]\w*)\b', t, re.I)
    ma = re.match(r'([A-Za-z_][\w.]*)\s*:?=\s*(.*)$', t, re.S)
    if w == 'PERFORM': n['kind'] = 'plan'
    elif w == 'EXECUTE':
        n['kind'] = 'plan'
        if mi: n['assign'] = mi.group(1)
    elif w == 'RETURN': n['ret'] = True; n['kind'] = 'expr' if re.search(r'\bSELECT\b', u) else 'none'
    elif w in ('EXIT', 'CONTINUE'):
        mw = re.search(r'\bWHEN\b(.*)$', t, re.I | re.S); n['exit'] = (w, mw.group(1).strip() if mw else None)
    elif w in ('RAISE', 'NULL', 'GET', 'ASSERT', 'COMMIT', 'ROLLBACK'): n['kind'] = 'none'
    elif w in ('SELECT', 'INSERT', 'UPDATE', 'DELETE', 'WITH', 'VALUES', 'MERGE', 'TABLE'):
        n['kind'] = 'plan'
        if mi and w == 'SELECT': n['assign'] = mi.group(1)
    elif w in UTILW: n['kind'] = 'util'
    elif ma and w not in ('IF', 'FOR', 'WHILE', 'LOOP', 'END', 'ELSE', 'ELSIF', 'BEGIN'):
        n['assign'] = ma.group(1); n['kind'] = 'expr'
    else: raise Unparsed('statement %r at line %d' % (t[:30], line))
    return n


def tree(pcs):
    i = 0
    if pcs and pcs[0][1].upper() == 'DECLARE':
        while i < len(pcs) and pcs[i][1].upper() != 'BEGIN': i += 1
    if i >= len(pcs) or pcs[i][1].upper() != 'BEGIN': raise Unparsed('no BEGIN')
    i += 1
    def block(stops):
        nonlocal i
        nodes_ = []
        while i < len(pcs):
            line, t = pcs[i]; U = re.sub(r'\s+', ' ', t.upper())
            if any(U == s or U.startswith(s + ' ') for s in stops): return nodes_
            if U == 'EXCEPTION': raise Unparsed('EXCEPTION at line %d' % line)
            if U.startswith('IF ') and U.endswith(' THEN'):
                i += 1; br = [(line, t[2:-4].strip(), block(('ELSIF', 'ELSE', 'END IF')))]; els = None
                while True:
                    if i >= len(pcs): raise Unparsed('IF without END IF')
                    l2, t2 = pcs[i]; U2 = re.sub(r'\s+', ' ', t2.upper())
                    if U2.startswith('ELSIF ') or U2.startswith('ELSEIF '):
                        i += 1; br.append((l2, re.sub(r'^\w+\s+|\s+THEN$', '', t2, flags=re.I).strip(), block(('ELSIF', 'ELSEIF', 'ELSE', 'END IF'))))
                    elif U2 == 'ELSE': i += 1; els = block(('END IF',))
                    elif U2.startswith('END IF'): i += 1; nodes_.append({'t': 'if', 'line': line, 'end': l2, 'br': br, 'else': els}); break
                    else: raise Unparsed('IF at line %d' % line)
                continue
            if U.endswith(' LOOP') or U == 'LOOP':
                i += 1; body = block(('END LOOP',))
                if i >= len(pcs): raise Unparsed('LOOP without END LOOP')
                endl = pcs[i][0]; i += 1
                mf = re.match(r'FOR\s+[\w,\s]+?\s+IN\s+(EXECUTE\s+)?(.*)\s+LOOP$', t, re.I | re.S)
                if U.startswith('FOR ') and mf and not re.match(r'(REVERSE\s+)?-?[\w.]+\s*\.\.', mf.group(2).strip()):
                    hk = 'for-exec' if mf.group(1) else 'for-query'
                elif U.startswith('FOR '): hk = 'for-int'
                else: hk = 'while' if U.startswith('WHILE ') else 'loop'
                nodes_.append({'t': 'loop', 'line': line, 'end': endl, 'hk': hk, 'text': t, 'body': body}); continue
            if U == 'BEGIN':
                i += 1; b = block(('END',)); i += 1; nodes_.append({'t': 'blk', 'body': b}); continue
            nodes_.append(classify(line, t)); i += 1
        return nodes_
    return block(('END',))


_trees = {}


def parsed(sql):
    if sql not in _trees:
        body = do_body(sql)
        try:
            if body is None: raise Unparsed('not a $-quoted DO body')
            _trees[sql] = ('ok', tree(pieces(body)))
        except Unparsed as e: _trees[sql] = ('unparsed', str(e))
    return _trees[sql]


def sites(block):
    for n in block:
        if n['t'] == 'site': yield n
        elif n['t'] == 'if':
            for _, _, b in n['br']: yield from sites(b)
            if n['else']: yield from sites(n['else'])
        else: yield from sites(n['body'])


def lines_in(block):
    out = {n['line'] for n in sites(block)}
    for n in block:
        if n['t'] == 'loop': out |= {n['line']} | lines_in(n['body'])
        elif n['t'] == 'if':
            for b in [x[2] for x in n['br']] + [n['else'] or []]: out |= lines_in(b)
        elif n['t'] == 'blk': out |= lines_in(n['body'])
    return out


def leaves(block):
    for n in block:
        if n['t'] == 'site' and (n['ret'] or n['exit']): return True
        if n['t'] == 'if' and any(leaves(b) for b in [x[2] for x in n['br']] + [n['else'] or []]): return True
        if n['t'] == 'blk' and leaves(n['body']): return True
        if n['t'] == 'loop' and any(x['ret'] for x in sites(n['body'])): return True
    return False


def ends_return(block): return bool(block) and block[-1]['t'] == 'site' and block[-1]['ret']


def nodes(p):
    yield p
    for c in p.get('Plans', []): yield from nodes(c)


def initplan_true(plan):
    roots = [n for n in nodes(plan) if n.get('Parent Relationship') == 'InitPlan' or str(n.get('Subplan Name', '')).startswith('InitPlan')]
    if not roots: return None
    return any((n.get('Actual Rows') or 0) > 0 for n in roots)


def account(do):
    """-> (ok, reason, utils [(line, text, 'ran'|'maybe')])"""
    st, tr = parsed(do['sql'])
    if st != 'ok': return False, 'not parsed: ' + tr, []
    if do['err']: return False, 'the block raised an error', []
    ent = [e for e in do['children'] if e['fn'] == 'inline_code_block']
    cnt = collections.Counter(e['line'] for e in ent)
    assigns = collections.defaultdict(set)
    for n in sites(tr):
        if n['assign']: assigns[n['assign'].lower()].add(n['line'])
    def value(cond, before_line):
        m = re.match(r'(NOT\s+)?([A-Za-z_]\w*)$', cond.strip(), re.I)
        if not m: return None
        al = {l for l in assigns.get(m.group(2).lower(), set()) if l < before_line}
        cands = [e for e in ent if e['line'] in al]
        if not cands: return None
        v = initplan_true(cands[-1]['plan'])
        return None if v is None else (not v if m.group(1) else v)
    probs, utils = [], []
    def run(block, n, exact):
        for node in block:
            if node['t'] == 'site':
                c = cnt[node['line']]
                if node['kind'] == 'plan':
                    if exact and c != n: probs.append('line %d logged %d times, must run %d' % (node['line'], c, n))
                    elif n is not None and c > n: probs.append('line %d logged %d times, at most %d' % (node['line'], c, n))
                elif node['kind'] == 'util' and n != 0:
                    utils.append((node['line'], node['text'], 'ran' if (exact and n) else 'maybe'))
                if node['ret'] or (node['exit'] and node['exit'][1] is None): n, exact = 0, True
                elif node['exit']: exact = False
            elif node['t'] == 'blk': run(node['body'], n, exact)
            elif node['t'] == 'loop':
                c = cnt[node['line']]
                if node['hk'] in ('for-query', 'for-exec'):
                    if exact and c != n: probs.append('FOR at line %d logged %d times, must run %d' % (node['line'], c, n))
                    hs = [e for e in ent if e['line'] == node['line']]
                    it = sum((e['plan'].get('Actual Rows') or 0) * (e['plan'].get('Actual Loops') or 1) for e in hs)
                    run(node['body'], it, not leaves(node['body']))
                else: run(node['body'], None, False)
                if any(x['ret'] for x in sites(node['body'])): exact = False
            elif node['t'] == 'if':
                after = any(l > node['end'] for l in cnt) if n else False
                taken = []
                for (l, cond, b) in node['br']:
                    if any(cnt[x] for x in lines_in(b)): taken.append(True); continue
                    if ends_return(b) and after: taken.append(False); continue
                    taken.append(value(cond, l) if len(node['br']) == 1 else None)
                others = node['else'] or []
                if len(node['br']) == 1:
                    v = taken[0]
                    if exact and n == 1 and v is True: run(node['br'][0][2], 1, True); run(others, 0, True)
                    elif exact and n == 1 and v is False: run(node['br'][0][2], 0, True); run(others, 1, True)
                    else: run(node['br'][0][2], n, False); run(others, n, False)
                else:
                    for (_, _, b) in node['br']: run(b, n, False)
                    run(others, n, False)
                if any(leaves(b) for b in [x[2] for x in node['br']] + [others]):
                    if not (len(node['br']) == 1 and taken[0] is False and not (others and leaves(others))): exact = False
    run(tr, 1, True)
    if probs: return False, 'count does not match: ' + '; '.join(probs[:3]), utils
    return True, '', utils


# ---------------------------------------------------------------- statement text helpers
def strip_sql(sql):
    """comments and quoted text removed (for keyword and name search), one line"""
    t = re.sub(r'--[^\n]*', ' ', sql); t = re.sub(r'/\*.*?\*/', ' ', t, flags=re.S)
    t = re.sub(r'(\$\w*\$).*?\1', " '' ", t, flags=re.S); t = re.sub(r"'(?:[^']|'')*'", " '' ", t)
    return re.sub(r'\s+', ' ', t).strip()


def several(sql):
    return len([x for x in strip_sql(sql).split(';') if x.strip()]) > 1


I5 = re.compile(r'\bpg_stat(io)?_(user|all|sys)_(tables|indexes|sequences)\b|\bpg_stat_get_\w+|\bpg_(relation|total_relation|table|indexes)_size\b|\breltuples\b|\brelpages\b', re.I)
REPLICA = re.compile(r"set_config\s*\(\s*'session_replication_role'\s*,\s*'replica'|\bSET\s+(SESSION\s+|LOCAL\s+)?session_replication_role\s*(=|TO)\s*'?replica", re.I)
NO_ROW = re.compile(r'^(BEGIN|START TRANSACTION|COMMIT|END|ROLLBACK|ABORT|SAVEPOINT|RELEASE|SET|RESET|SHOW|DEALLOCATE|PREPARE TRANSACTION|COMMIT PREPARED|ROLLBACK PREPARED)\b', re.I)
CONJ_EQ = re.compile(r'''^\(*\s*(?:"?(\w+)"?\.)?"?(\w+)"?\s*\)?(?:::[\w\s\[\]"]+)?\s*=\s*(ANY\s*\(\s*)?(\$\d+|'(?:[^']|'')*'|-?\d+(?:\.\d+)?)(?:::[\w\s\[\]"(),]+)?\s*\)*$''')


def conjuncts(cond):
    c = cond.strip()
    while c.startswith('(') and c.endswith(')'):
        d, ok = 0, True
        for i, ch in enumerate(c):
            d += ch == '('; d -= ch == ')'
            if d == 0 and i < len(c) - 1: ok = False; break
        if not ok: break
        c = c[1:-1].strip()
    out, d, cur, i, inq = [], 0, '', 0, False
    while i < len(c):
        ch = c[i]
        if ch == "'": inq = not inq
        if not inq and ch == '(': d += 1
        if not inq and ch == ')': d -= 1
        if not inq and d == 0 and c[i:i + 5] == ' AND ': out.append(cur); cur = ''; i += 5; continue
        cur += ch; i += 1
    out.append(cur)
    return [x.strip() for x in out if x.strip()]


def bound(conj, params, aliases):
    """`col = v` or `col = ANY(v)` on the scanned relation -> (col, [values]) or None (never clears)"""
    if re.search(r'\b(OR|NOT)\b', conj): return None
    m = CONJ_EQ.match(conj)
    if not m: return None
    qual, col, anyp, tok = m.groups()
    if qual and qual not in aliases: return None
    if tok.startswith('$'):
        n = int(tok[1:])
        if n not in params or params[n] is None: return None
        v = params[n]
    elif tok.startswith("'"): v = tok[1:-1].replace("''", "'")
    else: v = tok
    if anyp:
        if not (v.startswith('{') and v.endswith('}')): return None
        inner = v[1:-1]
        if '"' in inner or '\\' in inner: return None   # an array literal with quoting: not split here (doubt)
        return col, [x.strip() for x in inner.split(',') if x.strip()]
    return col, [v]


# ---------------------------------------------------------------- one cut
class Judge:
    def __init__(self, cat, D, cp, explain_db):
        self.cat, self.D, self.cp, self.ex = cat, D, cp, explain_db
        self.plans = {}
        self.funcs, self.trigs = {}, collections.defaultdict(list)   # R2-11: test-installed functions and triggers
        self.verdicts = collections.defaultdict(list)   # item -> [(verdict, why, slice, sql)]
        self.gone = set()   # R2-14: items whose differing rows a full DELETE removed in this slice
        self.replica = {}   # pid -> 'session' | id(top statement): session_replication_role = replica is in force (no FK check fires)

    # -- verdict bookkeeping
    def reads(self, items, why, m, sql):
        for i in items:
            if i == EVERY:
                for r in self.D:
                    if r not in self.gone: self.verdicts[r].append(('READS', why, m, sql))
            elif i in self.D and i not in self.gone: self.verdicts[i].append(('READS', why, m, sql))

    def clears(self, i, why, m, sql):
        if i in self.D: self.verdicts[i].append(('CLEARED', why, m, sql))

    def read_before(self, i, m): return any(v == 'READS' and s == m for v, _, s, _ in self.verdicts.get(i, []))

    # -- EXPLAIN (R2-4)
    def explain(self, sql):
        if sql in self.plans: return self.plans[sql]
        if several(sql): self.plans[sql] = ('REFUSED', 'several statements in one text'); return self.plans[sql]
        e, rows = self.ex.run('EXPLAIN (GENERIC_PLAN, VERBOSE, FORMAT JSON) ' + sql)
        if e:
            msg = rows if isinstance(rows, str) else str(rows)
            self.plans[sql] = ('REFUSED', msg.strip().splitlines()[0][:200] if msg.strip() else e); return self.plans[sql]
        try: p = json.loads(rows[0][0])[0]['Plan']
        except (ValueError, IndexError, KeyError, TypeError): p = ('REFUSED', 'no plan')
        self.plans[sql] = p; return p

    # -- one slice
    def slice(self, stmts, m, moved):
        named = set()
        self.gone = set()
        for s in stmts:
            pid = s.get('pid')
            if not s['nested'] and self.replica.get(pid) not in (None, 'session'): del self.replica[pid]   # SET LOCAL / set_config(.., true) ended with its transaction
            if REPLICA.search(s['sql'] or ''):
                local = bool(re.search(r'\bLOCAL\b|,\s*true\s*\)', s['sql'], re.I)) or s['nested']
                self.replica[pid] = id(s.get('parent') or s) if local else 'session'
            elif not s['nested'] and re.match(r'\s*(RESET\s+(session_replication_role|ALL)|SET\s+(SESSION\s+)?session_replication_role\s*(=|TO)\s*\'?(origin|local|DEFAULT))', s['sql'], re.I):
                self.replica.pop(pid, None)
            if s['nested']:
                par = s.get('parent')
                if par is not None and par.get('do_failed'): continue   # already everything
                if par is not None and par.get('is_do') is False and par.get('fn_everything'): continue
                self.dml(s, s['sql'], s['params'], m, named, nested=True)
                continue
            self.top(s, m, named)
        # P2-B3: texts that run when a touched relation is used
        touched = named | {r for r in moved}
        for T in sorted(touched):
            for kind, txt in self.cat.hidden.get(T, []):
                if kind.startswith('trigger') and re.search(r'\bEXECUTE\b(?!\s+(FUNCTION|PROCEDURE)\b)', txt, re.I):
                    self.reads([EVERY], '%s on touched %s builds SQL (P2-B3)' % (kind, T), m, '(catalog)'); continue
                for R in self.D:
                    if R != T and re.search(r'\b%s\b' % re.escape(R.split('.', 1)[-1]), txt):
                        self.reads([R], '%s of touched %s names it (P2-B3)' % (kind, T), m, '(catalog)')
        for T in sorted(named):   # R2-11: a test-installed trigger, from CREATE to DROP, reads what its body names
            for fn in self.trigs.get(T, []): self.fnbody(fn, m, 'test-installed trigger %s on %s' % (fn, T))
        for R in self.D:   # backstop
            if R in moved and R not in named and R not in self.gone:
                self.reads([R], 'counters moved and no statement names it (P2-B3 backstop)', m, '(counters)')

    def fnbody(self, fn, m, what):
        body = self.funcs.get(fn)
        if body is None: return
        if re.search(r'\bEXECUTE\b', body, re.I): self.reads([EVERY], '%s builds SQL (R2-11)' % what, m, '(function body)'); return
        for R in self.D:
            if re.search(r'\b%s\b' % re.escape(R.split('.', 1)[-1]), body): self.reads([R], '%s names it (R2-11)' % what, m, '(function body)')

    def top(self, s, m, named):
        sql = s['sql']; t = strip_sql(sql); u = t.upper()
        if not t: return
        if NO_ROW.match(u) and not u.startswith('SET ROLE') and not u.startswith('SET SESSION AUTHORIZATION'):
            return   # R2-11 added line: transaction control, SET, RESET, SHOW
        if u.startswith('LOCK '):
            for x in re.findall(r'(?:LOCK\s+(?:TABLE\s+)?(?:ONLY\s+)?|,\s*)([\w."]+)', t, re.I):
                named |= self.cat.full(x)
            return
        mfn = re.match(r'CREATE (?:OR REPLACE )?FUNCTION ([\w."]+)', u)
        if mfn:
            b = re.search(r'(\$\w*\$)(.*?)\1', sql, re.S)
            self.funcs[mfn.group(1).split('.')[-1].strip('"').lower()] = b.group(2) if b else 'EXECUTE'   # unknown body: everything
            return
        if re.match(r'DROP FUNCTION', u): return
        mtg = re.match(r'CREATE (?:OR REPLACE )?(?:CONSTRAINT )?TRIGGER \S+ .*? ON ([\w."]+) .*?EXECUTE (?:FUNCTION|PROCEDURE) ([\w."]+)', u)
        if mtg:
            for R in self.cat.full(mtg.group(1).lower()) or {mtg.group(1).lower()}: self.trigs[R].append(mtg.group(2).split('.')[-1].strip('"').lower())
            return
        mdt = re.match(r'DROP TRIGGER (?:IF EXISTS )?(\S+) ON ([\w."]+)', u)
        if mdt:
            for R in self.cat.full(mdt.group(2).lower()): self.trigs[R] = []
            return
        if u.startswith('DO'):
            s['is_do'] = True
            ok, why, utils = account(s)
            if not ok: s['do_failed'] = True; self.reads([EVERY], 'DO block not accounted for: %s (R2-13)' % why, m, sql); return
            if utils: s['do_failed'] = True; self.reads([EVERY], 'DO block: utility site %s at line %d (R2-13, R2-18 strict)' % (utils[0][2], utils[0][0]), m, sql); return
            return   # its nested statements are judged in order (they follow in the log)
        if u.startswith('CALL'): self.reads([EVERY], 'CALL (I6)', m, sql); return
        if u.startswith('TRUNCATE'):
            tabs = set()
            for x in re.findall(r'([\w."]+)', re.sub(r'^TRUNCATE\s+(TABLE\s+)?(ONLY\s+)?', '', t, flags=re.I).split(' RESTART')[0].split(' CONTINUE')[0].split(' CASCADE')[0].split(' RESTRICT')[0]):
                tabs |= self.cat.full(x)
            named |= tabs
            refs = {c for c, cc, p, pc in self.cat.fks if p in tabs}
            self.reads(tabs | refs, 'TRUNCATE reads its tables and their FK-referencing tables (R2-11)', m, sql); return
        if u.startswith('ALTER TABLE'):
            mt = re.match(r'ALTER TABLE (?:IF EXISTS )?(?:ONLY )?([\w."]+)', t, re.I)
            tabs = self.cat.full(mt.group(1)) if mt else set(); named |= tabs
            if ' ADD CONSTRAINT' in u or re.search(r' ADD (PRIMARY KEY|UNIQUE|CHECK|FOREIGN KEY|EXCLUDE)', u):
                if ' NOT VALID' in u: return
                more = set()
                for x in re.findall(r'REFERENCES ([\w."]+)', t, re.I): more |= self.cat.full(x)
                named |= more; self.reads(tabs | more, 'ADD CONSTRAINT reads every row (R2-11)', m, sql); return
            if 'VALIDATE CONSTRAINT' in u or re.search(r'ALTER (COLUMN )?\S+ (SET NOT NULL|TYPE|SET DATA TYPE)', u):
                self.reads(tabs, 'ALTER TABLE reads every row (R2-11)', m, sql); return
            self.reads([EVERY], 'other utility: %s (R2-11)' % u[:60], m, sql); return
        if u.startswith('CREATE UNIQUE INDEX'):
            mt = re.search(r' ON (?:ONLY )?([\w."]+)', t, re.I); tabs = self.cat.full(mt.group(1)) if mt else set(); named |= tabs
            self.reads(tabs if mt else [EVERY], 'CREATE UNIQUE INDEX reads every row (R2-11)', m, sql); return
        if u.startswith('COPY'):
            mt = re.match(r'COPY\s+([\w."]+)', t, re.I); tabs = self.cat.full(mt.group(1)) if mt else set(); named |= tabs
            self.reads(tabs if tabs else [EVERY], 'COPY (I6)', m, sql); return
        if re.match(r'(SELECT|INSERT|UPDATE|DELETE|WITH|VALUES|TABLE|MERGE)\b', u):
            self.dml(s, sql, s['params'], m, named, nested=False); return
        self.reads([EVERY], 'other utility: %s (R2-11)' % u[:60], m, sql)

    def dml(self, s, sql, params, m, named, nested):
        t = strip_sql(sql); u = t.upper()
        if I5.search(t): self.reads([EVERY], 'statistics or size read (I5)', m, sql); return
        if re.match(r'WITH\b', u) and re.search(r'\b(INSERT|UPDATE|DELETE)\b', u): self.reads([EVERY], 'data-modifying CTE (I6)', m, sql); return
        if re.match(r'INSERT\b', u) and re.search(r'\bSELECT\b', u) and not re.search(r'\bVALUES\b', u):
            self.reads([EVERY], 'INSERT ... SELECT (I6)', m, sql); return
        if re.match(r'MERGE\b', u): self.reads([EVERY], 'MERGE (R2-4: not placed)', m, sql); return
        if not nested:
            fns = {f.lower() for f in re.findall(r'\b([A-Za-z_]\w*)\s*\(', t)}
            uf = sorted((fns & ({f.lower() for f in self.cat.userfn} | set(self.funcs))) - {'nextval', 'currval', 'setval', 'count'})
            if uf: self.reads([EVERY], 'user function %s (R2-4)' % uf[0], m, sql); return
        if re.search(r'\b(currval|lastval)\s*\(', t, re.I): self.reads([r for r, it in self.D.items() if it.kind == 'S'] or [], 'currval/lastval reads a sequence', m, sql)
        # a nested statement is judged on the plan that ran (auto_explain logged it): PL/pgSQL keeps its variable names in
        # the query text, which EXPLAIN cannot place; a top-level statement on EXPLAIN's generic plan (R2-4)
        p = s.get('plan') if nested and s.get('plan') else self.explain(sql)
        if nested and not p: self.reads([EVERY], 'nested statement without a logged plan (R2-13: not accounted for)', m, sql); return
        if isinstance(p, tuple): self.reads([EVERY], 'EXPLAIN refused: %s (R2-4)' % p[1], m, sql); return
        # views (R2-4) and unqualified names in several schemas (P2-B3)
        words = set(re.findall(r'(?<![\w."])"?([A-Za-z_]\w*)"?(?![\w"]*\.)', t))
        for w in words:
            cands = self.cat.byname.get(w) or self.cat.byname.get(w.lower()) or set()
            for c in cands:
                if c in self.cat.views: self.reads([EVERY], 'view %s (R2-4)' % c, m, sql); return
            if len(cands) > 1 and not re.search(r'\b\w+\.%s\b' % re.escape(w), t):
                named |= cands
                self.reads([c for c in cands if c in self.D], 'unqualified %s matches %s (P2-B3)' % (w, ', '.join(sorted(cands))), m, sql)
        mod = next((n for n in nodes(p) if n.get('Node Type') == 'ModifyTable'), None)
        target = self.target_of(p)
        if mod and target is None: self.reads([EVERY], 'a write whose table is not placed in one schema (P2-B3)', m, sql); return
        sortcols = ' '.join(x for n in nodes(p) for x in (n.get('Sort Key') or []))
        fulldel = re.match(r'DELETE FROM (?:ONLY )?[\w."]+\s*;?$', t, re.I) is not None   # R2-14: its own scan reads no row
        for n in nodes(p):
            if not n.get('Relation Name') or n.get('Node Type') == 'ModifyTable': continue
            rs = self.rel_of(n)
            if len(rs) != 1:
                named |= rs; self.reads([r for r in rs if r in self.D], 'a scan of %s, not placed in one schema (P2-B3)' % n['Relation Name'], m, sql); continue
            R = next(iter(rs)); named.add(R)
            if fulldel and R == self.target_of(p): continue
            for out_ in n.get('Output') or []:
                for sq in re.findall(r"nextval\('([^']+)'", out_): self.seqread(sq, m, sql)
            if R not in self.D or R in self.gone: continue
            it = self.D[R]
            if it.kind != 'R': self.reads([R], 'not a dumped relation on both sides (doubt)', m, sql); continue
            if it.refused: self.reads([R], 'the scratch copy refused its rows: %s (R2-20)' % it.refused, m, sql); continue
            if it.order_only: self.reads([R], 'order-only difference (P2-B4)', m, sql); continue
            if it.start and not self.ordered(R, sortcols, t): self.reads([R], 'fresh-only differing rows and no ORDER BY on a unique key (I7)', m, sql); continue
            aliases = {n.get('Alias'), n['Relation Name']}
            conds = []
            for k in ('Index Cond', 'Recheck Cond', 'Filter'):
                if n.get(k): conds += conjuncts(n[k])
            for c in nodes_under_bitmap(n):
                conds += conjuncts(c)
            cleared = None
            for c in conds:
                b = bound(c, params, aliases)
                if not b: continue
                col, vals = b
                if col not in self.cat.cols.get(R, []): continue
                k = self.cp.count(R, '%s in (%s)' % (quote_col(col), ', '.join(lit(v) for v in vals)))
                if k == 0: cleared = '%s in %s matches no differing row (Postgres, both copies; R2-5, P2-B2)' % (col, vals); break
            if cleared: self.clears(R, cleared, m, sql)
            else: self.reads([R], 'no conjunct excludes every differing row (R2-5, P2-B2)', m, sql)
        if mod:
            for out_ in [x for n in nodes(p) for x in (n.get('Output') or [])]:
                for sq in re.findall(r"nextval\('([^']+)'", out_): self.seqread(sq, m, sql)
            op = mod.get('Operation'); named.add(target)
            if op == 'Insert': self.insert(target, sql, params, m, t)
            elif op == 'Update': self.update(target, t, m, sql, p, params)
            elif op == 'Delete': self.delete(target, t, m, sql, p, params, s.get('pid'))
            for fn in self.trigs.get(target, []): self.fnbody(fn, m, 'test-installed trigger %s on %s' % (fn, target))

    def rel_of(self, n):
        """the relations a plan node scans: schema.rel, or every schema's when the plan does not name the schema"""
        if n.get('Schema'): return {'%s.%s' % (n['Schema'], n['Relation Name'])}
        return set(self.cat.byname.get(n['Relation Name'], ()))

    def target_of(self, p):
        mod = next((n for n in nodes(p) if n.get('Node Type') == 'ModifyTable'), None)
        if not mod or not mod.get('Relation Name'): return None
        rs = self.rel_of(mod)
        return next(iter(rs)) if len(rs) == 1 else None

    def seqread(self, sq, m, sql):
        for S in self.cat.full(sq):
            if S in self.D: self.reads([S], 'nextval draws from the sequence (MF5, I2)', m, sql)

    def ordered(self, R, sortcols, t):
        uq = self.cat.uniq1.get(R, set())
        return any(re.search(r'\b%s\b' % re.escape(c), sortcols) for c in uq) and re.search(r'\bORDER BY\b', t, re.I)

    def insert(self, R, sql, params, m, t):
        it = self.D.get(R)
        if it is not None and it.kind == 'R' and it.rows() and R not in self.gone:
            if it.refused: self.reads([R], 'the scratch copy refused its rows: %s (R2-20)' % it.refused, m, sql); return
            s2 = strip_conflict(sql)
            if s2 is None: self.reads([R], 'ON CONFLICT not removable here (doubt)', m, sql)
            else:
                errs = [e for e in self.cp.try_write(s2, params) if e]
                if errs: self.reads([R], 'the INSERT on a copy: SQLSTATE %s (R2-1, P2-B2)' % errs[0], m, sql)
                else: self.clears(R, 'the INSERT ran on both copies without a key error (R2-1, P2-B2)', m, sql)
        # P2-B5 child side: the inserted rows' FK values against the differing parent rows (Postgres's join operator)
        for c, cc, P, pc in self.cat.fks:
            if c != R or P not in self.D or self.D[P].kind != 'R' or not self.D[P].rows() or P in self.gone: continue
            n = self.fkhits(R, cc, P, pc, sql, params)
            if n is None: self.reads([P], 'FK value unknown (P2-B5)', m, sql)
            elif n: self.reads([P], 'FK child side: %d differing parent row(s) carry the value (P2-B5)' % n, m, sql)
            else: self.clears(P, 'FK child side: no differing parent row carries the value (P2-B5)', m, sql)

    def fkhits(self, R, cc, P, pc, sql, params):
        """run the INSERT on each copy (rolled back) and join its new rows to the differing parent rows"""
        s2 = strip_conflict(sql)
        if s2 is None: return None
        total = 0
        for d in self.cp.dbs:
            if d.cn is None: return None
            on = ' and '.join('p.%s = c.%s' % (quote_col(a), quote_col(b)) for a, b in zip(pc, cc))
            e, res = _tx(d, s2, params, after=['select count(*) from %s c join %s p on %s where c.xmin = pg_current_xact_id()::xid' % (qid(R), qid(P), on)])
            if e or res is None: return None
            total += int(res[0][0][0])
        return total

    def update(self, R, t, m, sql, p, params):
        it = self.D.get(R)
        setcols = set()
        ms = re.search(r'\bSET\b(.*?)(?:\bWHERE\b|\bFROM\b|\bRETURNING\b|$)', t, re.I | re.S)
        if ms:
            for a in split_top(ms.group(1)):
                mm = re.match(r'\s*\(?\s*"?(\w+)"?', a)
                if mm: setcols.add(mm.group(1))
                if a.strip().startswith('('): setcols |= {x.strip().strip('"') for x in a.split('=')[0].strip(' ()').split(',')}
        if it is not None and it.kind == 'R' and it.rows() and R not in self.gone and setcols & self.cat.keycols(R):
            self.reads([R], 'key-setting UPDATE of %s on a relation with differing rows (P2-B2 amended)' % sorted(setcols & self.cat.keycols(R)), m, sql)
        for c, cc, P, pc in self.cat.fks:   # P2-B5 parent side: a key UPDATE
            if P == R and set(pc) & setcols and c in self.D and self.D[c].rows():
                self.reads([c], 'key UPDATE on parent %s: the differing children may change (P2-B5)' % R, m, sql)
            if c == R and set(cc) & setcols and P in self.D and self.D[P].rows():
                self.reads([P], 'UPDATE sets an FK value of %s: the differing parent rows are checked (P2-B5)' % R, m, sql)

    def delete(self, R, t, m, sql, p, params, pid=None):
        full = re.match(r'DELETE FROM (?:ONLY )?[\w."]+\s*;?$', t, re.I) is not None
        if full:   # R2-14
            for kind, txt in self.cat.hidden.get(R, []):
                if kind.startswith('trigger') and kind.endswith(' delete') or kind in ('rule', 'policy'):
                    self.reads([R], 'full DELETE: %s on %s sees the deleted rows (R2-14)' % (kind, R), m, sql)
                    if re.search(r'\bEXECUTE\b', txt, re.I): self.reads([EVERY], 'full DELETE: %s builds SQL (R2-14)' % kind, m, sql)
                    for X in self.D:
                        if X != R and re.search(r'\b%s\b' % re.escape(X.split('.', 1)[-1]), txt): self.reads([X], 'full DELETE: %s on %s names it (R2-14)' % (kind, R), m, sql)
            for fn in self.trigs.get(R, []): self.reads([R], 'full DELETE: test-installed trigger %s sees the rows (R2-14)' % fn, m, sql)
            for c, cc, P, pc in self.cat.fks:
                if P == R and c in self.D:
                    if pid in self.replica and os.environ.get('E1_STRICT_R214') != '1':   # no FK check fires under replica (reported)
                        self.clears(c, 'full DELETE on %s under session_replication_role = replica: no FK check reads %s (R2-14, replica)' % (R, c), m, sql)
                    else: self.reads([c], 'full DELETE on %s reads the rows that reference it (R2-14)' % R, m, sql)
            if R in self.D and not self.read_before(R, m):
                self.clears(R, 'full DELETE: no row of it remains on either side (R2-14)', m, sql); self.gone.add(R)
            return
        for c, cc, P, pc in self.cat.fks:   # P2-B5 parent side
            if P != R or c not in self.D or self.D[c].kind != 'R' or not self.D[c].rows() or c in self.gone: continue
            vals = {}
            mod = next((n for n in nodes(p) if n.get('Relation Name') and n.get('Node Type') != 'ModifyTable' and self.rel_of(n) == {R}), None)
            conds = []
            if mod:
                for k in ('Index Cond', 'Recheck Cond', 'Filter'):
                    if mod.get(k): conds += conjuncts(mod[k])
                conds += [x for x in nodes_under_bitmap(mod)]
            for x in conds:
                b = bound(x, params, {mod.get('Alias'), mod.get('Relation Name')} if mod else set())
                if b and b[0] in pc: vals[b[0]] = b[1]
            if len(vals) != len(pc):
                self.reads([c], 'DELETE on parent %s: key value unknown (P2-B5)' % R, m, sql); continue
            where = ' and '.join('%s in (%s)' % (quote_col(ccol), ', '.join(lit(v) for v in vals[pcol])) for ccol, pcol in zip(cc, pc))
            k = self.cp.count(c, where)
            if k is None or k: self.reads([c], 'DELETE on parent %s: %s differing child row(s) carry the key (P2-B5)' % (R, k), m, sql)
            else: self.clears(c, 'DELETE on parent %s: no differing child row carries the key (P2-B5)' % R, m, sql)


def nodes_under_bitmap(n):
    return [x for c in n.get('Plans', []) if c.get('Node Type', '').startswith('Bitmap') for k in ('Index Cond',) if c.get(k) for x in conjuncts(c[k])]


def quote_col(c): return '"%s"' % c.replace('"', '""')


def split_top(s):
    out, d, cur, inq = [], 0, '', False
    for ch in s:
        if ch == "'": inq = not inq
        if not inq and ch == '(': d += 1
        if not inq and ch == ')': d -= 1
        if not inq and d == 0 and ch == ',': out.append(cur); cur = ''; continue
        cur += ch
    if cur.strip(): out.append(cur)
    return out


def strip_conflict(sql):
    """P2-B2 amended: ON CONFLICT removed before the INSERT runs on a copy (RETURNING kept). None: not found cleanly."""
    t = sql
    m = re.search(r'\bON\s+CONFLICT\b', t, re.I)
    if not m: return sql
    rest = t[m.start():]
    r = re.search(r'\bRETURNING\b', rest, re.I)
    if re.search(r'(\$\w*\$|--|/\*)', rest): return None
    return t[:m.start()] + (rest[r.start():] if r else '')


def as_exec(sql, params):
    """the statement as Postgres runs it with the logged parameters: PREPARE + EXECUTE with literal values (unknown-typed
    literals take the parameter's own type), or the text itself when it has no parameter"""
    sql = sql.rstrip().rstrip(';')
    if not params: return [sql]
    n = max(params)
    if any(i not in params for i in range(1, n + 1)): raise ValueError('a parameter is missing from the log')
    return ['prepare e1w as ' + sql, 'execute e1w(%s)' % ', '.join(lit(params[i]) for i in range(1, n + 1))]


def judge_cut(c):
    """c: the cut (see readset.e1_cli). -> {held, why, items, residual}"""
    scr, dbs = c['scratch'], c['dbs']
    if len(dbs) != 1: return {'held': False, 'why': 'e1 judges one job database per cut here; %d named (doubt)' % len(dbs), 'items': []}
    db = dbs[0]
    try:
        end, start = read_dump(c['end_dump'], dbs), read_dump(c['start_dump'], dbs)
    except Unreadable as e: return {'held': False, 'why': 'serial path: %s (R2-20)' % e, 'items': []}
    tdb = DB(scr, scr['template'])
    try: cat = Catalog(tdb)
    finally: tdb.close()
    D = differing(end, start, cat, db)
    if c.get('only') is not None: D = {k: v for k, v in D.items() if k in set(c['only'])}   # I1: the items carried from an earlier cut
    extra = [x for x in c.get('fp_items', []) if x not in D]
    if not D and not extra: return {'held': True, 'why': 'no differing row or sequence in the dumps', 'items': []}
    cp = Copies(scr, cat, D, start[1], db, 'k%s' % c.get('k', 0))
    exdb = DB(scr, cp.names[0])
    J = Judge(cat, D, cp, exdb)
    try:
        for X in extra: J.verdicts[X].append(('READS', 'a fingerprint item the dumps do not hold (doubt)', 0, '(fingerprint)'))
        for r, it in D.items():
            if it.kind == 'X': J.verdicts[r].append(('READS', 'dumped on one side only, or not a single relation (doubt)', 0, '(dump)'))
        for sl in c['slices']:
            try:
                st = statements(sl['log'], set(sl.get('dbnames') or [sl.get('db')]), sl.get('t0'), sl.get('t1'))
            except Unreadable as e:
                J.reads([EVERY], 'statement log unreadable: %s' % e, sl['slice'], '(log)'); continue
            moved = {next(iter(cat.full(k.split(':', 1)[-1])), k) for k in (sl.get('after') or {}) if not k.startswith('__') and (sl.get('before') or {}).get(k) != sl['after'][k]}
            J.slice(st, sl['slice'], moved)
    finally:
        exdb.close(); cp.drop()
    items = []
    for r in sorted(set(D) | set(extra)):
        vs = J.verdicts.get(r, [])
        rd = [v for v in vs if v[0] == 'READS']
        if rd: v, why, m, sql = rd[0]; items.append({'item': r, 'kind': D[r].kind if r in D else 'X', 'verdict': 'READS', 'why': why, 'slice': m, 'sql': sql[:300]})
        else: items.append({'item': r, 'kind': D[r].kind if r in D else 'X', 'verdict': 'CLEARED', 'why': vs[0][1] if vs else 'no statement names it; counters did not move', 'slice': vs[0][2] if vs else None, 'sql': vs[0][3][:300] if vs else None})
    reads = [i for i in items if i['verdict'] == 'READS']
    kinds = {i['kind'] for i in reads}
    return {'held': not reads, 'items': items,
            'residual': 'empty' if not reads else ('sequences' if kinds == {'S'} else 'rows'),
            'why': '; '.join('%s: %s' % (i['item'], i['why']) for i in reads)[:2000] or 'every differing item proven unread (e1)'}
