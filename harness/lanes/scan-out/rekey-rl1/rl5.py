# rl5.py RUN PROTO PORT VARIANT : RL5 (coordinator 12:46; "Amendment after RL4", new-brain e40fcaf), RL4's analysis
# (rl4.py, every patch on) with R2-13 and R2-14, MEASURED on RL5's run (/srv/tri/rekey-rl5-1/run), whose lane Postgres
# logs nested statements (auto_explain: log_nested_statements, log_min_duration 0, JSON plans, row counts without timing).
# rl5.py fixtures PORT : MF23-MF26 and MP5 on the scratch server (tables fx5_*, created and dropped by the run).
#
# R2-13  a DO block is judged by the statements it executes (the auto_explain entries whose PL/pgSQL context is the
#        block, in log order), by the existing rules. Its own catalog reads are catalog reads (I5/I6 does not apply to
#        them). It READS everything only when its nested statements cannot be accounted for:
#          - its body is not parsed (a form this parser does not take: EXCEPTION, CASE statement, a non-$-quoted body);
#          - the block raised an error;
#          - the count does not match: a site that must run n times (n from the row counts of the FOR queries that
#            enclose it) is logged a different number of times; that covers a missing log (0 logged);
#          - a utility site (TRUNCATE, ALTER, CREATE, ...: auto_explain cannot log it) ran or may have run.
#        Branches are decided from the log only: a branch with a logged site ran; a branch ending in RETURN did not run
#        when a site after its IF is logged; `IF v` / `IF NOT v` / `EXIT WHEN v` where v was last set from a logged
#        EXISTS query (its InitPlan's row count).
#        VARIANT strict: the rule above. VARIANT utiltext: a utility site that ran or may have run is judged by R2-11's
#        line on its text instead (outside R2-13's letter: "never by its text"); reported beside strict.
# R2-14  a full `DELETE FROM t` (no WHERE, USING, RETURNING; top level or nested) reads no row of t except through a user
#        ON DELETE trigger or DELETE rule or a policy on t (READS t, and what the body names: B3), and every FK that
#        references t (READS the referencing table). After it, t's differing items are cleared for the rest of the
#        slice, when nothing read t before. A nested `setval(seq, const, ...)` is a constant write: the sequence is
#        cleared (b-seq).
import json, os, re, sys, collections, subprocess, datetime, tempfile
FIX = len(sys.argv) > 1 and sys.argv[1] == 'fixtures'
if FIX: sys.argv = ['rl5', '/nonexistent', os.environ.get('RL5_PROTO', '/srv/pb34/harness/lanes/proto'), sys.argv[2], 'strict']
VARIANT = sys.argv[4] if len(sys.argv) > 4 else 'strict'
HERE = os.path.dirname(os.path.abspath(__file__))
_argv = sys.argv; sys.argv = sys.argv[:4]
exec(open(HERE + '/rl4.py').read().rsplit('\nmain()', 1)[0])   # rl3 + rl4: catalog, explain, dumps, scratch copy, checks
sys.argv = _argv

# ---------------------------------------------------------------- more catalog: what a full DELETE of t fires
deluser = collections.defaultdict(list)   # rel -> ['trigger x', 'rule y', 'policy z'] that see t's deleted rows
for sql_, kind in (("select c.relname, t.tgname from pg_trigger t join pg_class c on c.oid=t.tgrelid join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and not t.tgisinternal and (t.tgtype & 8) <> 0", 'trigger'),
                   ("select c.relname, r.rulename from pg_rewrite r join pg_class c on c.oid=r.ev_class join pg_namespace n on n.oid=c.relnamespace where n.nspname='public' and r.ev_type='4'", 'rule'),
                   ("select c.relname, p.polname from pg_policy p join pg_class c on c.oid=p.polrelid where p.polcmd in ('d','*')", 'policy')):
    for l in q(sql_).splitlines():
        if '|' in l: r, x = l.split('|', 1); deluser[r].append('%s %s' % (kind, x))

# ---------------------------------------------------------------- the JSON log with nested statements
PARAM = re.compile(r"\$(\d+) = (NULL|'((?:[^']|'')*)')", re.S)
def pparams(s):
    return {int(m.group(1)): None if m.group(2) == 'NULL' else m.group(3).replace("''", "'") for m in PARAM.finditer(s or '')}
def tsns(d): return int(datetime.datetime.strptime(d['timestamp'][:23], '%Y-%m-%d %H:%M:%S.%f').replace(tzinfo=datetime.timezone.utc).timestamp() * 1e9)
CTXL = re.compile(r'PL/pgSQL function (.+?) line (\d+) at (.*)$')
def jstatements5(path, lines=None):
    out, last = [], {}
    src = lines if lines is not None else (open(path, errors='replace') if os.path.exists(path) else [])
    for l in src:
        try: d = json.loads(l)
        except ValueError: continue
        m = d.get('message') or ''; pid = d.get('pid')
        if m.startswith('statement: ') or re.match(r'execute [^:]*: ', m):
            rec = {'ns': tsns(d), 'pid': pid, 'app': d.get('application_name') or '', 'sql': m.split(': ', 1)[1],
                   'params': pparams(d.get('detail')), 'nested': False, 'children': [], 'err': False}
            out.append(rec); last[pid] = rec
        elif m.startswith('duration: ') and ' plan:' in m and d.get('context'):
            try: j = json.loads(m.split(' plan:', 1)[1])
            except ValueError: continue
            ctx = d['context'].splitlines()[-1]; mm = CTXL.match(ctx)
            rec = {'ns': tsns(d), 'pid': pid, 'app': d.get('application_name') or '', 'sql': j.get('Query Text', ''),
                   'params': pparams(j.get('Query Parameters')), 'nested': True, 'plan': j.get('Plan') or {},
                   'fn': mm.group(1) if mm else ctx, 'line': int(mm.group(2)) if mm else None, 'at': mm.group(3) if mm else '',
                   'parent': last.get(pid)}
            if rec['parent'] is not None: rec['parent']['children'].append(rec)
            out.append(rec)
        elif d.get('error_severity') in ('ERROR', 'FATAL') and pid in last: last[pid]['err'] = True
    return out

# ---------------------------------------------------------------- PL/pgSQL body: pieces, tree, accounting
def do_body(sql):
    m = re.match(r'\s*DO\s+(?:LANGUAGE\s+\w+\s+)?(\$\w*\$)(.*)\1\s*(?:LANGUAGE\s+\w+\s*)?;?\s*$', sql, re.S | re.I)
    return m.group(2) if m else None
WORD = re.compile(r'[A-Za-z_][A-Za-z0-9_$]*')
def pieces(body):
    out, cur, start, line, i, depth, case = [], '', None, 1, 0, 0, 0
    def flush(extra=''):
        nonlocal cur, start
        t = (cur + extra).strip()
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
                elif case == 0 and w in ('THEN',) : cur += body[i:j]; i = j; flush(); continue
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
    elif w in ('RETURN',): n['ret'] = True; n['kind'] = 'expr' if re.search(r'\bSELECT\b', u) else 'none'
    elif w in ('EXIT', 'CONTINUE'):
        mw = re.search(r'\bWHEN\b(.*)$', t, re.I | re.S); n['exit'] = (w, mw.group(1).strip() if mw else None)
    elif w in ('RAISE', 'NULL', 'GET', 'ASSERT', 'COMMIT', 'ROLLBACK'): n['kind'] = 'none'
    elif w in ('SELECT', 'INSERT', 'UPDATE', 'DELETE', 'WITH', 'VALUES', 'MERGE', 'TABLE'):
        n['kind'] = 'plan'
        if mi and w == 'SELECT': n['assign'] = mi.group(1)
    elif w in UTILW: n['kind'] = 'util'
    elif ma and w not in ('IF', 'FOR', 'WHILE', 'LOOP', 'END', 'ELSE', 'ELSIF', 'BEGIN'):
        n['assign'] = ma.group(1); n['kind'] = 'expr'
    elif w in ('OPEN', 'FETCH', 'CLOSE', 'MOVE', 'FOREACH', 'CASE', 'RETURN NEXT', 'EXCEPTION'): raise Unparsed('%s at line %d' % (w, line))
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
    b = block(('END',))
    return b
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
def lines_in(block): return {n['line'] for n in sites(block)} | {n['line'] for n in block if n['t'] == 'loop'} | {l for n in block if n['t'] == 'loop' for l in lines_in(n['body'])} | {l for n in block if n['t'] == 'if' for b in [x[2] for x in n['br']] + [n['else'] or []] for l in lines_in(b)} | {l for n in block if n['t'] == 'blk' for l in lines_in(n['body'])}
def leaves(block):
    # RETURN anywhere, or EXIT / CONTINUE not inside a loop of its own: the rest of the enclosing block or loop body may not run
    for n in block:
        if n['t'] == 'site' and (n['ret'] or n['exit']): return True
        if n['t'] == 'if' and any(leaves(b) for b in [x[2] for x in n['br']] + [n['else'] or []]): return True
        if n['t'] == 'blk' and leaves(n['body']): return True
        if n['t'] == 'loop' and any(x['ret'] for x in sites(n['body'])): return True
    return False
def ends_return(block): return bool(block) and block[-1]['t'] == 'site' and block[-1]['ret']
def initplan_true(plan):
    roots = [n for n in nodes(plan) if n.get('Parent Relationship') == 'InitPlan' or str(n.get('Subplan Name', '')).startswith('InitPlan')]
    if not roots: return None
    return any((n.get('Actual Rows') or 0) > 0 for n in roots)
def account(do):
    """-> (ok, reason, utils): utils [(line, text, 'ran'|'maybe')]"""
    st, tr = parsed(do['sql'])
    if st != 'ok': return False, 'not parsed: ' + tr, []
    if do['err']: return False, 'the block raised an error', []
    ent = [e for e in do['children'] if e['fn'] == 'inline_code_block']
    cnt = collections.Counter(e['line'] for e in ent)
    pos = {id(e): j for j, e in enumerate(ent)}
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
        # n: how many times this block runs (exact when `exact`, an upper bound otherwise; None: unknown)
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
                    v = value(cond, l) if len(node['br']) == 1 else None
                    taken.append(v)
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

# ---------------------------------------------------------------- one slice under the rules
FULLDEL = re.compile(r'\s*DELETE\s+FROM\s+(?:ONLY\s+)?(?:"?\w+"?\.)?"?(\w+)"?\s*;?\s*$', re.I | re.S)
CATALOG = re.compile(r'^(pg_|information_schema)')
def judge_slice(later, diff, rows, freshonly, unnamed_out=(), t=None, stats=None):
    reads, why, cleared, falls, log = set(), {}, set(), set(), []
    def R(rels, w):
        for r in rels:
            if r in cleared: continue
            if r not in reads: reads.add(r); why[r] = w
    if unnamed_out and any(s['ns'] >= (t or 0) for s in unnamed_out): R(diff, 'I3: an unnamed statement outside a file window')
    checks, owners, ins, i7 = [], [], [], set()
    for s in later:
        eff = diff - cleared
        if reads >= eff: break
        par = s.get('parent') if s['nested'] else None
        if par is not None and id(par) in falls: continue
        if s['nested']:
            p = s['plan']; inDO = par is not None and par['sql'].lstrip().upper().startswith('DO')
        else:
            sq0 = s['sql']; u0 = sq0.lstrip().upper()
            if u0.startswith('DO') and re.match(r'DO\b', u0):
                ok, why_, utils = account(s)
                acc_stats[(dotag(sq0), 'accounted' if ok and not (utils and VARIANT == 'strict') else 'READ everything')] += 1
                if not ok: falls.add(id(s)); R(eff, 'R2-13 DO not accounted (%s): %s' % (why_, dotag(sq0))); continue
                if utils:
                    if VARIANT == 'strict': falls.add(id(s)); R(eff, 'R2-13 DO not accounted (utility site %s, line %d, unlogged): %s' % (utils[0][2], utils[0][0], dotag(sq0))); continue
                    for (l, txt, st_) in utils: R(util_reads(txt, eff), 'R2-13/R2-11 %s utility at line %d (%s): %s' % (dotag(sq0), l, st_, txt[:50]))
                continue
            p = plans[s['sql']]; inDO = False
            if p == 'UTIL': continue
            if not isinstance(p, dict):
                R(util_reads(s['sql'], eff), 'R2-11 %s: %s' % (ukind(s['sql']), s['sql'][:60])); continue
        sq = s['sql']; u = sq.lstrip().upper(); w8 = '%sF%s %s' % ('nested ' if s['nested'] else '', s.get('k'), re.sub(r'\s+', ' ', sq)[:90])
        # R2-14: a full DELETE FROM t
        md = FULLDEL.match(sq)
        mt = [n for n in nodes(p) if n.get('Node Type') == 'ModifyTable' and n.get('Operation') == 'Delete']
        if md and mt:
            T = mt[0].get('Relation Name')
            if deluser.get(T): R({T} & eff, 'R2-14 %s on %s sees its rows: %s' % (deluser[T][0], T, w8))
            R({r for r in eff if re.search(r'\b%s\b' % re.escape(r), hidden.get(T, ''))}, 'B3 hidden (of %s): %s' % (T, w8))
            for ch, fc, pr, pcs in fks:
                if pr == T and ch in eff: R([ch], 'R2-14 FK %s -> %s: %s' % (ch, T, w8))
            if T in eff and T not in reads: cleared.add(T); log.append('cleared %s by %s' % (T, w8[:70]))
            continue
        if s['nested'] and re.match(r'\s*SELECT\s+setval\s*\(', sq, re.I):
            for v in s['params'].values():
                if v and v.split('.')[-1].strip('"') in eff and not v.split('.')[-1].strip('"') in reads: cleared.add(v.split('.')[-1].strip('"'))
            continue
        if not inDO and 'I56' not in OFF and (re.search(r'pg_stat|pg_\w*_size\(|reltuples|pg_class', sq, re.I) or re.match(r'(COPY\b.*\bFROM\b|CALL\b)', u, re.S)
                                 or (u.startswith('INSERT') and re.search(r'\bSELECT\b', u) and ' VALUES' not in u)
                                 or (u.startswith('WITH') and re.search(r'\b(INSERT|UPDATE|DELETE)\b', u))):
            R(eff, 'I5/I6: ' + w8); continue
        if not s['nested']:
            fired = set()
            if s.get('trig'):
                for n in nodes(p):
                    if n.get('Node Type') == 'ModifyTable' and n.get('Relation Name') in s['trig']:
                        for body in s['trig'][n['Relation Name']]: fired |= plnamed(body, eff)
            R(fired, 'test trigger fired: ' + w8)
            for f_, src in ufun.items():
                if re.search(r'\b%s\(' % re.escape(f_), json.dumps(p)): R(named(src, eff), 'user function %s: %s' % (f_, w8))
        touched = {n.get('Relation Name') for n in nodes(p) if n.get('Relation Name')}
        if 'B3' not in OFF:
            for T in touched:
                R({r for r in eff if re.search(r'\b%s\b' % re.escape(r), hidden.get(T, ''))}, 'B3 hidden (policy/rule/default/check/domain/trigger of %s): %s' % (T, w8))
                R(children.get(T, set()) & eff, 'B3 partition parent %s: %s' % (T, w8))
        try: w = s['w'] if 'w' in s else write_of(s)
        except Exception: w = None
        for n in nodes(p):
            rel = n.get('Relation Name')
            if not rel: continue
            if n.get('Node Type') == 'ModifyTable':
                op = n.get('Operation')
                if op == 'Insert' and rel in eff:
                    if rel in rows: ins.append((len(ins), rel, sq, s['params'])); owners.append(('ins', rel, w8))
                    omitted = set(keycols.get(rel, set())) - set((w[1][0].keys() if w and w[1] else []))
                    for c in omitted:
                        g = seqdef.get(rel, {}).get(c, 'other')
                        I2c[g] += 1
                        if 'I2' not in OFF and g in ('seq', 'other'): R([rel], 'I2 key %s.%s from a %s default: %s' % (rel, c, g, w8))
                if op in ('Insert', 'Update') and w and not w[2]:
                    setc = set().union(*[set(x) for x in w[1]]) if w[1] else set()
                    if op == 'Update' and rel in rows and (setc & keycols.get(rel, set())) and 'B2' not in OFF: R([rel], 'B2 key-setting UPDATE: ' + w8)
                    for ch, fc, pr, pcs in fks:
                        if ch != rel or pr not in eff: continue
                        if pr not in rows: R([pr], 'FK parent without rows: ' + w8); continue
                        for c, pc in zip(fc, pcs):
                            vals = [x.get(c) for x in w[1] if c in x]
                            if not vals: continue
                            if any(v is UNK for v in vals): R([pr], 'FK value unknown: ' + w8); continue
                            vs = [v for v in vals if v is not None]
                            if vs: checks.append((pr, pc, vs)); owners.append(('fk', pr, w8))
                elif op in ('Insert', 'Update') and rel in eff: R([rel], 'write not read: ' + w8)
                if 'B3' not in OFF and op in ('Delete', 'Update'):
                    for ch, fc, pr, pcs in fks:
                        if pr == rel and ch in eff:
                            if op == 'Update' and not (set((w[1][0] if w and w[1] else {}).keys()) & set(pcs)): continue
                            R([ch], 'B3 parent-side %s on %s: %s' % (op, rel, w8))
                continue
            if rel not in eff: continue
            if rel not in rows: R([rel], ('catalog read: ' if CATALOG.match(rel) else 'no differing rows to judge against: ') + w8); continue
            cs = []
            for kk in ('Index Cond', 'Recheck Cond', 'Filter'):
                if kk in n: cs += conjuncts(n[kk])
            cands = [b for b in (bound(c, s['params']) for c in cs) if b and b[0] in cols[rel]]
            if not cands: R([rel], 'no clearing conjunct: ' + w8); continue
            checks.append(('?', rel, cands)); owners.append(('scan', rel, w8))
            if 'I7' not in OFF and freshonly.get(rel) and not u.startswith(('INSERT', 'UPDATE', 'DELETE')):
                ob = re.search(r'ORDER\s+BY\s+(.*?)(LIMIT|OFFSET|FOR\s|$)', sq, re.I | re.S)
                if not (ob and any(re.search(r'\b"?%s"?\b' % re.escape(c), ob.group(1)) for c in keycols.get(rel, set()))): i7.add(rel); R([rel], 'I7 no ORDER BY on a unique key, fresh-only rows: ' + w8)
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
        if it.get(i): R([rel], 'B2 INSERT %s on the copy: %s' % (it[i], re.sub(r'\s+', ' ', sq)[:80]))
    return reads, why, cleared, i7, log
def dotag(sql):
    m = re.match(r'\s*DO\s+(\$\w*\$)', sql, re.I); return 'DO %s' % (m.group(1) if m else '(other)')
acc_stats = collections.Counter(); I2c = collections.Counter()

# ---------------------------------------------------------------- main: rekey 1/4, RL5's run
def main5():
    allA = jstatements5(REC + '/1/pg.json')
    harness = sum(1 for s in allA if not s['nested'] and s['app'] == 'fenvix-harness')
    allA = [s for s in allA if s['app'] != 'fenvix-harness']
    sA = [s for s in allA if not s['nested']]
    nested = [s for s in allA if s['nested']]
    HA = holds(REC + '/1/holdtimes')
    d = json.load(open(RUN + '/scan.json')); cuts = d['cuts']
    keys = json.load(open(REC + '/keys.json')); inv = {v: k_.split('/apps/api/')[-1] for k_, v in keys.items()}
    win, prev = {}, HA.get(('ack', 'pre'))
    for k in range(0, 200):
        a = HA.get(('arr', 'F%d' % k))
        if a is None: continue
        win[k] = (prev, a); prev = HA.get(('ack', 'F%d' % k), a)
    dur = {k: (b - a) / 1e9 for k, (a, b) in win.items() if a}
    fileof = lambda ns: next((k for k, (a, b) in win.items() if a and a <= ns <= b), None)
    for s in allA:
        s['k'] = fileof(s['ns'])
        if not s['nested']: s['w'] = write_of(s)
    track_triggers(sA)
    for s in sA:
        if not re.match(r'\s*DO\b', s['sql'], re.I): explain(s['sql'])
    kinds = collections.Counter()
    for s in sA:
        if re.match(r'\s*DO\b', s['sql'], re.I): kinds['DO (R2-13)'] += 1; continue
        p = plans[s['sql']]
        kinds['EXPLAIN accepted' if isinstance(p, dict) else ('transaction control' if p == 'UTIL' else 'utility: ' + ukind(s['sql']))] += 1
    nk = collections.Counter('in %s' % (dotag(s['parent']['sql']) if s['parent'] is not None and re.match(r'\s*DO\b', s['parent']['sql'], re.I) else ('function/trigger ' + s['fn'].split('(')[0])) for s in nested)
    print('RL5 serial A: %d top-level statements (harness, by application_name: %d left out), %d nested; by kind: %s; nested: %s' % (len(sA), harness, len(nested), dict(kinds), dict(nk)))
    # every DO invocation, accounted or not, over the whole log (not only the slices)
    allacc = collections.Counter()
    for s in sA:
        if re.match(r'\s*DO\b', s['sql'], re.I):
            ok, w_, ut = account(s)
            allacc[(dotag(s['sql']), 'accounted' if ok and not ut else ('utility site %s' % ','.join(sorted({x[2] for x in ut})) if ok else re.sub(r'line \d+.*', 'line ...', w_)[:70]))] += 1
    print('R2-13 accounting, every DO in serial A: %s' % dict(allacc))
    unnamed_out = [s for s in sA if not s['app'] and s['k'] is None]
    print('unnamed statements outside a file window: %d' % len(unnamed_out))
    def fp_only(v):
        w = v.get('why') or ''
        return not v.get('provable') and w.startswith('service fingerprint') and 'did not reach' not in w and 'unflushed' not in w and 'bytes since' not in w
    fpk = sorted(int(k) for k, v in cuts.items() if fp_only(v))
    res = {}; clr = collections.Counter()
    for k in fpk:
        t = HA.get(('rarr', 'F%d' % k))
        diff = {x.split('.', 1)[-1].strip('"') for x in cuts[str(k)].get('differing') or []}
        pre, prewhy = set(), {}
        rows, freshonly = {}, collections.defaultdict(set)
        for r in sorted(diff):
            if r not in cols: continue
            a, f = dump(1, k, r), dump('f%d' % k, k, r)
            if a is None or f is None: pre.add(r); prewhy[r] = 'B4: no dump at hold %d' % k; continue
            da, df_ = list((a - f).elements()), list((f - a).elements())
            if not da and not df_: pre.add(r); prewhy[r] = 'B4: rows equal, order only'; continue
            rows[r] = (da, df_)
            pa = {pkof(r, x) for x in a.elements()}
            freshonly[r] = {pkof(r, x) for x in df_ if pkof(r, x) not in pa}
        err = build_copy(rows)
        if err: print('cut %d: scratch copy: %s' % (k, err[:200]))
        later = [s for s in allA if t is not None and s['ns'] >= t]
        reads, why, cleared, i7, log = judge_slice(later, diff, rows, freshonly, unnamed_out, t)
        for r in pre:
            if r not in reads: reads.add(r); why[r] = prewhy[r]
        for r in cleared: clr[r] += 1
        # backstop: counters moved with no statement naming the relation
        try:
            st0 = json.load(open('%s/1/stats-F%d.json' % (REC, k))); st1 = json.load(open('%s/1/stats-end.json' % REC))
            touched_all = set()
            for s in later:
                p = s['plan'] if s['nested'] else plans.get(s['sql'])
                if isinstance(p, dict): touched_all |= {n.get('Relation Name') for n in nodes(p)}
            for r in diff - touched_all - cleared:
                a0, a1 = st0.get('public.' + r) or st0.get(r), st1.get('public.' + r) or st1.get(r)
                if a0 is not None and a1 is not None and a0 != a1 and r not in reads: reads.add(r); why[r] = 'B3 backstop: counters moved, no statement names it'
        except (OSError, ValueError): pass
        writers = set()
        for r in reads:
            for line in (rows.get(r) or ([], []))[0]:
                for j in range(0, k + 1):
                    a = dump(1, j, r)
                    if a is not None and line in a: writers.add(max(j - 1, 0)); break
        res[k] = {'differing': sorted(diff), 'reads': sorted(reads), 'why': why, 'cleared': sorted(cleared), 'clearlog': log[:5],
                  'writers': sorted(writers), 'replay_s': round(sum(dur.get(x, 0) for x in writers), 1)}
        print('cut %3d %-40s diff %d | READS %d %s | cleared %s | writers %d, %.1f s' % (k, inv.get('F%d' % k, '?')[:40], len(diff), len(reads), ','.join(sorted(reads))[:70], ','.join(sorted(cleared)) or '-', len(writers), res[k]['replay_s']))
    print('R2-13 in the slices (%s): %s; R2-14 cleared (cuts): %s' % (VARIANT, dict(acc_stats), dict(clr)))
    print('I2 generated keys on INSERT into differing relations: %s' % dict(I2c))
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
        if res[k]['replay_s'] + sl <= 2 * sl: iii[k] = True
    out = {}
    for lab, pr in (('(i) e1 alone', i_), ('(ii) + b-seq (%d sequences-only cuts)' % len(seqonly), ii), ('(iii) + b-rows', iii)):
        n_, s_, lg = S(pr); out[lab] = (n_, s_, lg); print('%s [%s]: provable cuts %d, S %d, longest %s s' % (lab, VARIANT, n_, s_, lg))
    print('e1-clear cuts:', sorted(k for k in res if not res[k]['reads']))
    print('(iii) provable cuts:', sorted(k for k, v in iii.items() if v))
    json.dump({'cuts': res, 'dur': dur, 'S': out}, open(HERE + '/rl5-%s.json' % VARIANT, 'w'))

# ---------------------------------------------------------------- fixtures MF23-MF26, MP5 (real logs from the scratch server)
def fixtures():
    LOGD = os.environ.get('RL5_FIXLOG')   # the scratch server's jsonlog file (auto_explain on, as the lane)
    def runsql(sql):
        n0 = sum(1 for _ in open(LOGD, errors='replace'))
        r = subprocess.run(Q + ['-q'], input=sql, capture_output=True, text=True, env=dict(os.environ, PGAPPNAME=''))
        import time; time.sleep(1.2)
        ls = open(LOGD, errors='replace').read().splitlines()[n0:]
        return jstatements5(None, ls), r.stderr.strip()
    def lines_of(rel):
        o = subprocess.run(Q + ['-c', 'copy (select * from %s) to stdout' % rel], capture_output=True, text=True).stdout
        return o.splitlines()
    setup = '''
drop table if exists fx5_u, fx5_t, fx5_c, fx5_p, fx5_r cascade;
create table fx5_t (id int primary key, v text); create table fx5_u (id int, v text);
create function fx5_copy() returns trigger language plpgsql as $f$ begin insert into fx5_u values (old.id, old.v); return old; end $f$;
create trigger fx5_t_del after delete on fx5_t for each row execute function fx5_copy();
create table fx5_p (id int primary key); create table fx5_c (id int primary key, p int references fx5_p(id) on delete restrict);
create table fx5_r (id int primary key, v text);
'''
    o = subprocess.run(Q + ['-q'], input=setup, capture_output=True, text=True); assert o.returncode == 0, o.stderr
    # reload the catalog maps the rules use (deluser, hidden, fks, cols, pk)
    global deluser
    for l in q("select c.relname, t.tgname from pg_trigger t join pg_class c on c.oid=t.tgrelid where not t.tgisinternal and (t.tgtype & 8) <> 0 and c.relname like 'fx5_%'").splitlines():
        r, x = l.split('|', 1); deluser[r].append('trigger ' + x)
    for l in q("select c.relname, p.prosrc from pg_trigger t join pg_class c on c.oid=t.tgrelid join pg_proc p on p.oid=t.tgfoid where not t.tgisinternal and c.relname like 'fx5_%'").splitlines():
        r, x = l.split('|', 1); hidden[r] += ' ' + x
    for l in q("select c.relname, a.attname from pg_attribute a join pg_class c on c.oid=a.attrelid where c.relname like 'fx5_%' and c.relkind='r' and a.attnum>0 and not a.attisdropped order by c.relname, a.attnum").splitlines():
        r, a = l.split('|'); cols[r].append(a)
    for l in q("select c.relname, a.attname from pg_index i join pg_class c on c.oid=i.indrelid join pg_attribute a on a.attrelid=c.oid and a.attnum=any(i.indkey) where i.indisprimary and c.relname like 'fx5_%'").splitlines():
        r, a = l.split('|'); pk[r] = [a]; keycols[r].add(a)
    fks.append(('fx5_c', ['p'], 'fx5_p', ['id']))
    def judge(sql, diff, rows):
        st, err = runsql(sql)
        later = [s for s in st if not s['nested'] and not re.match(r'\s*DO\b', s['sql'], re.I)]
        for s in later: explain(s['sql']); s['w'] = None
        for s in st:
            s['k'] = 0
            if not s['nested']:
                try: s['w'] = write_of(s)
                except Exception: s['w'] = None
        build_copy(rows)
        fo = {r: {pkof(r, x) for x in rows[r][1]} - {pkof(r, x) for x in rows[r][0]} for r in rows}
        return judge_slice(st, set(diff), rows, fo), err
    out = []
    def show(name, must, res, err, ok):
        reads, why, cleared, _, _ = res
        out.append((name, ok)); print('%s: %s | READS %s | cleared %s | %s%s' % (name, 'PASS' if ok else 'FAIL', sorted(reads) or '-', sorted(cleared) or '-', must, (' | psql: ' + err[:80]) if err else ''))
        for r, w in why.items(): print('    %s: %s' % (r, w[:150]))
    # MF23: full DELETE on t, ON DELETE trigger copies the deleted rows into u; t differs -> not PROVEN (reads t)
    subprocess.run(Q + ['-q', '-c', "insert into fx5_t values (1,'a'),(2,'b')"], capture_output=True)
    r_, e_ = judge('DELETE FROM fx5_t;', {'fx5_t'}, {'fx5_t': (['2\tb'], ['2\tc'])})
    show('MF23', 'must: not PROVEN (reads fx5_t)', r_, e_, 'fx5_t' in r_[0])
    # MF24: full DELETE on parent p with an FK RESTRICT from c; c holds a differing row; serial errors, the lane does not
    subprocess.run(Q + ['-q', '-c', "delete from fx5_c; delete from fx5_p; insert into fx5_p values (1),(2)"], capture_output=True)
    r_, e_ = judge('DELETE FROM fx5_p;', {'fx5_c'}, {'fx5_c': (['7\t1'], [])})
    show('MF24', 'must: not PROVEN', r_, e_, bool(r_[0]))
    # MF25: a DO block whose nested EXECUTE is missing from the log (logging off for that session)
    subprocess.run(Q + ['-q', '-c', "insert into fx5_r values (1,'a') on conflict do nothing"], capture_output=True)
    r_, e_ = judge("SET auto_explain.log_min_duration = -1;\nDO $x$\nBEGIN\n  EXECUTE format('DELETE FROM %s', 'fx5_r');\nEND $x$;", {'fx5_r', 'fx5_t'}, {'fx5_r': (['1\ta'], []), 'fx5_t': (['2\tb'], ['2\tc'])})
    show('MF25', 'must: READ everything', r_, e_, r_[0] >= {'fx5_r', 'fx5_t'})
    # MF26: a DO block that reads a differing table through EXECUTE before deleting it
    subprocess.run(Q + ['-q', '-c', "insert into fx5_r values (1,'a') on conflict do nothing"], capture_output=True)
    r_, e_ = judge("DO $x$\nDECLARE n int;\nBEGIN\n  EXECUTE format('SELECT count(*) FROM %s', 'fx5_r') INTO n;\n  EXECUTE format('DELETE FROM %s', 'fx5_r');\nEND $x$;", {'fx5_r'}, {'fx5_r': (['1\ta'], [])})
    show('MF26', 'must: not PROVEN', r_, e_, 'fx5_r' in r_[0])
    # MP5: rekey's truncateDomainTables (DO $delete$, the text from RL5's log) after a file that left differing rows in
    # the reached tables (tenants, applications)
    dsql = open(os.environ['RL5_DELSQL']).read()
    seed = subprocess.run(Q + ['-q'], input=open(os.environ['RL5_SEED']).read(), capture_output=True, text=True)
    r_, e_ = judge(dsql + ';', {'tenants', 'applications'}, {'tenants': (lines_of('tenants'), []), 'applications': (lines_of('applications'), [])})
    show('MP5', 'must: the rows are cleared (seed: %s)' % ('ok' if seed.returncode == 0 else seed.stderr.strip()[:80]), r_, e_, r_[2] >= {'tenants', 'applications'} and not (r_[0] & {'tenants', 'applications'}))
    subprocess.run(Q + ['-q', '-c', 'drop table if exists fx5_u, fx5_t, fx5_c, fx5_p, fx5_r cascade; drop function if exists fx5_copy()'], capture_output=True)
    print('fixtures: %d of %d pass' % (sum(1 for _, ok in out if ok), len(out)))

if FIX: fixtures()
else: main5()
