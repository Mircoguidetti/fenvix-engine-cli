# readset.py : Probe Q's read-set rule (specs/20261203-probe-q.md, point 3). A boundary whose only failure is the
# service fingerprint holds when every relation and sequence that differs between lane i and its verification lane is
# proven unread by slice i:
#   - its counters in lane i's server (pg_stat_user_tables, pg_statio_user_tables, pg_statio_user_sequences: scans,
#     tuples fetched or changed, heap/index/toast blocks) did not move between the boundary and the end of slice i;
#   - no foreign key chain (either direction, transitively) links it to a relation slice i touched;
#   - no user trigger on a relation slice i touched runs a function that names it or builds SQL at run time (EXECUTE);
#   - for a sequence: no column default of a touched relation calls it, and its own counters did not move.
# Anything not mappable to a user relation of the job's database (a catalog, another database, the server item), or
# counters not tracked: doubt, so the boundary fails. Any read or any doubt: unproven, never an exemption.
# Stats in PostgreSQL 16 are flushed by a backend at transaction end when idle for a while and always at backend exit:
# the end counters are taken after the job's backends have exited; an unflushed count from before the boundary that
# lands after it counts as slice i's (the safe side).
# CLI: readset.py stats|catalog HOST PORT USER DB  -> JSON on stdout (password from PGPASSWORD)
import json, os, re, subprocess, sys

STAT = """select json_object_agg(k, v) from (
 select s.schemaname||'.'||s.relname k, json_build_array(s.seq_scan, coalesce(s.seq_tup_read,0), coalesce(s.idx_scan,0),
   coalesce(s.idx_tup_fetch,0), s.n_tup_ins, s.n_tup_upd, s.n_tup_del, coalesce(i.heap_blks_read,0), coalesce(i.heap_blks_hit,0),
   coalesce(i.idx_blks_read,0), coalesce(i.idx_blks_hit,0), coalesce(i.toast_blks_read,0), coalesce(i.toast_blks_hit,0),
   coalesce(i.tidx_blks_read,0), coalesce(i.tidx_blks_hit,0)) v
 from pg_stat_user_tables s join pg_statio_user_tables i using (relid)
 union all
 select schemaname||'.'||relname, json_build_array(coalesce(blks_read,0), coalesce(blks_hit,0)) from pg_statio_user_sequences
 union all
 select '__track_counts', to_json(current_setting('track_counts'))) x"""
CAT = """select json_build_object(
 'rels', (select json_object_agg(c.oid::regclass::text, json_build_array(n.nspname||'.'||c.relname, c.relkind::text))
          from pg_class c join pg_namespace n on n.oid = c.relnamespace
          where c.relkind in ('r','p','m','S') and n.nspname not in ('pg_catalog','information_schema','pg_toast')),
 'fks', (select coalesce(json_agg(json_build_array(a.nspname||'.'||ca.relname, b.nspname||'.'||cb.relname)), '[]'::json)
          from pg_constraint k join pg_class ca on ca.oid = k.conrelid join pg_namespace a on a.oid = ca.relnamespace
          join pg_class cb on cb.oid = k.confrelid join pg_namespace b on b.oid = cb.relnamespace where k.contype = 'f'),
 'triggers', (select coalesce(json_agg(json_build_array(n.nspname||'.'||c.relname, t.tgname, p.prosrc)), '[]'::json)
          from pg_trigger t join pg_class c on c.oid = t.tgrelid join pg_namespace n on n.oid = c.relnamespace
          join pg_proc p on p.oid = t.tgfoid where not t.tgisinternal),
 'defaults', (select coalesce(json_agg(json_build_array(n.nspname||'.'||c.relname, pg_get_expr(d.adbin, d.adrelid))), '[]'::json)
          from pg_attrdef d join pg_class c on c.oid = d.adrelid join pg_namespace n on n.oid = c.relnamespace),
 'seqowner', (select coalesce(json_object_agg(ns.nspname||'.'||s.relname, nt.nspname||'.'||t.relname), '{}'::json)
          from pg_depend dp join pg_class s on s.oid = dp.objid and s.relkind = 'S' join pg_namespace ns on ns.oid = s.relnamespace
          join pg_class t on t.oid = dp.refobjid and dp.refclassid = 'pg_class'::regclass join pg_namespace nt on nt.oid = t.relnamespace
          where dp.deptype in ('a','i')))"""


def _q(host, port, user, password, db, sql):
    r = subprocess.run(['psql', '-h', str(host), '-p', str(port), '-U', user, '-d', db, '-qAtX', '-v', 'ON_ERROR_STOP=1', '-c', sql],
                       capture_output=True, text=True, env=dict(os.environ, PGPASSWORD=password or ''))
    if r.returncode: raise RuntimeError('readset query failed: %s' % r.stderr.strip())
    return json.loads(r.stdout)


def _dbs(db):
    return db.split(',') if isinstance(db, str) else list(db)


def stats(host, port, user, password, db):
    """Per-relation and per-sequence access counters of the server, as one dict (name -> list of counters). `db` with
    several names (comma-separated or a list: every database the suite touches): each name prefixed '<db>:'."""
    dbs = _dbs(db)
    if len(dbs) == 1: return _q(host, port, user, password, dbs[0], STAT)
    out = {}
    for d in dbs:
        for k, v in _q(host, port, user, password, d, STAT).items():
            if k == '__track_counts': out[k] = v if out.get(k, 'on') == 'on' else out[k]
            else: out['%s:%s' % (d, k)] = v
    return out


def catalog(host, port, user, password, db):
    dbs = _dbs(db)
    if len(dbs) == 1: return _q(host, port, user, password, dbs[0], CAT)
    out = {'rels': {}, 'fks': [], 'triggers': [], 'defaults': [], 'seqowner': {}}
    for d in dbs:
        c = _q(host, port, user, password, d, CAT); p = lambda x: '%s:%s' % (d, x)
        out['rels'].update({p(k): [p(v[0]), v[1]] for k, v in (c.get('rels') or {}).items()})
        out['fks'] += [[p(a), p(b)] for a, b in c.get('fks') or []]
        out['triggers'] += [[p(r), t, src] for r, t, src in c.get('triggers') or []]
        out['defaults'] += [[p(r), e] for r, e in c.get('defaults') or []]
        out['seqowner'].update({p(k): p(v) for k, v in (c.get('seqowner') or {}).items()})
    return out


def differing(items_lane, items_verif):
    """The fingerprint items that differ: {(db, name)}; pg_class compared by its canonical item when present."""
    def idx(lines):
        d = {}
        for l in lines:
            p = l.split(' ')
            if p[0] == 'item' and len(p) >= 4: d.setdefault((p[1], p[2]), ' '.join(p[3:]))
        for l in lines:
            p = l.split(' ')
            if p[0] == 'citem' and len(p) >= 4: d[(p[1], p[2])] = 'canon ' + ' '.join(p[3:])
        return d
    a, b = idx(items_lane), idx(items_verif)
    # the server item (settings, port included) is not part of the per-database fingerprint the boundary judges
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k) and k[0] != 'server')


def touched(before, after):
    """Relations and sequences whose counters moved between the two samples (a new one counts as moved)."""
    return {k for k, v in after.items() if not k.startswith('__') and before.get(k) != v}


def judge(diff, db, before, after, cat):
    """(proven, reasons): proven only when no differing item is read or reachable from what slice i touched."""
    items = per_item(diff, db, before, after, cat)
    why = [r for _, _, r in items if r]
    return not why, why


def per_item(diff, db, before, after, cat):
    """[(name, kind, reason or None)] for every differing item: None = proven unread by slice i."""
    if before.get('__track_counts') != 'on' or after.get('__track_counts') != 'on':
        return [(n, '?', 'track_counts is off: reads cannot be seen (doubt)') for _, n in diff]
    rels = cat.get('rels') or {}
    t = touched(before, after)
    adj = {}   # foreign keys, both directions, transitively from what slice i touched
    for x, y in cat.get('fks') or []:
        adj.setdefault(x, set()).add(y); adj.setdefault(y, set()).add(x)
    reach, todo = set(t), list(t)
    while todo:
        for y in adj.get(todo.pop(), ()):
            if y not in reach: reach.add(y); todo.append(y)
    out = []
    dbs = _dbs(db); multi = len(dbs) > 1
    for d, name in diff:
        if d not in dbs: out.append((name, '?', 'database %s differs: %s (doubt)' % (d, name))); continue
        if multi: name = '%s:%s' % (d, name)
        if name not in rels: out.append((name, 'catalog', '%s differs and is not a user relation of %s (catalog or unknown: doubt)' % (name, db))); continue
        full, kind = rels[name]
        short = full.rsplit(':', 1)[-1].split('.', 1)[1]
        what = 'sequence' if kind == 'S' else 'relation'
        r = None
        if full in t: r = '%s %s differs and slice 2 read or wrote it (counters moved: %s)' % (what, full, _moved(before, after, full))
        elif kind != 'S' and full in reach: r = '%s %s differs and a foreign key chain links it to what slice 2 touched' % (what, full)
        elif kind == 'S':
            owner = (cat.get('seqowner') or {}).get(full)
            users = [x for x, e in cat.get('defaults') or [] if x in t and re.search(r'\b%s\b' % re.escape(short), e)]
            if users: r = 'sequence %s differs and slice 2 touched %s, whose default calls it' % (full, users[0])
            elif owner and owner in t: r = 'sequence %s differs and slice 2 touched its owner %s' % (full, owner)
        if r is None:
            for x, tg, src in cat.get('triggers') or []:
                if x not in t: continue
                if re.search(r'\bEXECUTE\b', src or '', re.I):
                    r = '%s %s differs and trigger %s on %s (touched by slice 2) builds SQL at run time (doubt)' % (what, full, tg, x); break
                if re.search(r'\b%s\b' % re.escape(short), src or ''):
                    r = '%s %s differs and trigger %s on %s (touched by slice 2) names it' % (what, full, tg, x); break
        out.append((full, what, r))
    return out


def attribute(full, samples):
    """The files whose interval moved `full`'s counters: samples = [(hold id, stats)] in hold order; the interval that
    ends at hold k is file k's (the end sample is the slice's last interval: teardown)."""
    return [b[0] for a, b in zip(samples, samples[1:]) if a[1].get(full) != b[1].get(full)]


def _moved(before, after, k):
    return '%s -> %s' % (before.get(k), after.get(k))


def judge_boundary(held, why, items_lane, items_verif, before, after, cat, db='app'):
    """M2's verdict with Probe Q's rule: a boundary that failed on the fingerprint alone holds when every differing item
    is proven unread by slice 2; any other failure (bytes, doors, an unreadable side) stands."""
    if held: return True, None
    parts = [p for p in (why or '').split('; ') if p]
    if not parts or any(not p.startswith('service fingerprint') for p in parts): return False, why
    diff = differing(items_lane, items_verif)
    if not diff: return False, '%s, but no differing item is named (doubt)' % why
    ok, reasons = judge(diff, db, before, after, cat)
    if ok: return True, 'held by the read-set rule: %s differ, none read by slice 2' % ', '.join(n for _, n in diff)
    return False, '%s; read-set: %s' % (why, '; '.join(reasons))


def judge_boundary_e1(held, why, cut):
    """M2's verdict with e1 (the E1 switch): a boundary that failed on the fingerprint alone holds when e1 proves every
    differing row and sequence unread by the slice; any other failure (bytes, doors, an unreadable side) stands.
    -> (held, why, items)"""
    if held: return True, None, []
    parts = [p for p in (why or '').split('; ') if p]
    if not parts or any(not p.startswith('service fingerprint') for p in parts): return False, why, []
    if not cut.get('scratch'): return False, '%s; e1: no scratch server (E1_SCRATCH unset: doubt)' % why, []
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import readset_e1
    try: v = readset_e1.judge_cut(cut)
    except Exception as e: return False, '%s; e1 failed: %s: %s (doubt)' % (why, type(e).__name__, str(e)[:200]), []
    if v['held']: return True, 'held by e1: %s' % '; '.join('%s %s' % (i['item'], i['why']) for i in v['items'])[:1500], v['items']
    return False, '%s; e1: %s' % (why, v['why']), v['items']


def dumped(d):
    """A fulldump.sh directory as {(db, relation): content}: each relation's COPY text and each sequence's line."""
    out = {}
    for n in sorted(os.listdir(d)):
        if n.endswith('.copy'):
            db, rel = n[:-5].split('.', 1); out[(db, rel)] = open(os.path.join(d, n), 'rb').read()
        elif n.endswith('.sequences.txt'):
            db = n[:-len('.sequences.txt')]
            for l in open(os.path.join(d, n), errors='replace').read().split('\n'):
                if '|' in l: out[(db, l.split('|', 1)[0])] = l.encode()
    return out


def e1_cli(path):
    """e1 CUT.json: the verdict of one cut as JSON (held, why, items). The cut: lane k-1's end dump against lane k's start
    dump (fulldump.sh directories), judged over the later slices (each with its statement log and its counters before and
    after), on a scratch server holding the job's schema (scratch.template). The rule is e1 (readset_e1.py); E1_RULE=relation
    applies the relation-level rule above instead (the tests' "before")."""
    c = json.load(open(path))
    if os.environ.get('E1_RULE') != 'relation':
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import readset_e1
        v = readset_e1.judge_cut(c); v['k'] = c.get('k'); v['rule'] = 'e1'
        print(json.dumps(v)); return
    a, b = dumped(c['end_dump']), dumped(c['start_dump'])
    diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    items = {}
    for s in c['slices']:
        for name, kind, r in per_item(diff, ','.join(c['dbs']), s['before'], s['after'], c['catalog']):
            it = items.setdefault(name, {'item': name, 'kind': kind, 'verdict': 'CLEARED', 'why': None})
            if r and it['verdict'] != 'READS': it.update(verdict='READS', why='slice %d: %s' % (s['slice'], r))
    reads = [i for i in items.values() if i['verdict'] == 'READS']
    print(json.dumps({'k': c['k'], 'rule': 'relation-level', 'held': not reads,
                      'why': '; '.join(i['why'] for i in reads) or ('no differing item' if not diff else 'every differing item proven unread'),
                      'items': list(items.values())}))


if __name__ == '__main__' and sys.argv[1:2] == ['e1']:
    e1_cli(sys.argv[2]); sys.exit(0)
if __name__ == '__main__':
    cmd, host, port, user, db = sys.argv[1:6]
    f = {'stats': stats, 'catalog': catalog}[cmd]
    print(json.dumps(f(host, port, user, os.environ.get('PGPASSWORD', ''), db)))
