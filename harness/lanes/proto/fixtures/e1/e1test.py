# e1test.py PROTO FIXTURE_DIR... : e1 step 1, the tests (work order new-brain specs/20261205-e1-readset.md).
# Each fixture runs end to end on a scratch PostgreSQL 16 configured as the lane's Postgres is with the e1 switch on
# (jsonlog, log_statement=all, auto_explain nested statements: scan-b RL5's settings), and PROTO's classifier judges each
# cut through its CLI: `python3 PROTO/readset.py e1 CUT.json` (the proof path's entry; it prints the verdict as JSON).
#   - fresh: a database from fx/<name>/fresh.sql (the prelude's state), run as the harness (application_name
#     fenvix-harness, I3);
#   - serial: the files in order on one copy of fresh;
#   - lanes: slice i on its own copy of fresh. Each lane records its start and end dumps (PROTO/fulldump.sh, the dump the
#     proof path uses), its statement log (the jsonlog records of its database, job connections only) and its counters
#     (readset.stats) before and after;
#   - cut k (2..n): lane k-1's end against lane k's start (fresh), judged over the logs of slices k..n.
# A file's lane result is used only when every cut up to its slice holds; otherwise it takes the serial path.
# Checks, per fixture (expect.json beside fx.json, or fx.json's "expect"):
#   - always: no FALSE GREEN (serial FAIL, lane result used and PASS);
#   - "must": "fail": every listed cut (default: every cut) is not held;
#   - "must": "hold": every listed cut is held, the lane results are used, and the items in "cleared" are cleared;
#   - "variants": [files]: the fixture runs once per variant, the variant alone in the last slice.
# Value card of every must-fail (the work order): protects=no cut is held when a later slice can observe a differing row;
# fails_when=e1, b-rows or a re-judgement clears a statement that reads a differing row; no_claim=a fixture is a toy
# schema, so green does not prove the classifier's coverage of statement shapes the fixtures do not hold.
# Server: E1PG (default /srv/e1pg), port E1PORT (default 25599), trust, superuser postgres; started if not running.
import json, os, re, shutil, subprocess, sys, time

PROTO = os.path.abspath(sys.argv[1]); FXS = [os.path.abspath(x) for x in sys.argv[2:]]
B = '/usr/lib/postgresql/16/bin'; PGD = os.environ.get('E1PG', '/srv/e1pg'); PORT = os.environ.get('E1PORT', '25599')
LOGD = PGD + '-log'; LOG = LOGD + '/pg.json'; WORK = os.environ.get('E1WORK', '/srv/e1work')
HARNESS = 'fenvix-harness'
os.environ['PGAPPNAME'] = HARNESS   # every harness connection is named, as the lane's E1 switch exports it (I3)
# the lane's Postgres logging with the e1 switch on (scan-b RL4 + RL5, 8f5ac037f and 39eca7c0b), log outside PGDATA
PGLOG = ['-c', 'log_statement=all', '-c', 'log_parameter_max_length=-1', '-c', 'log_destination=jsonlog', '-c', 'logging_collector=on',
         '-c', 'log_directory=' + LOGD, '-c', 'log_filename=pg', '-c', 'log_rotation_size=0', '-c', 'log_rotation_age=0',
         '-c', 'shared_preload_libraries=auto_explain', '-c', 'auto_explain.log_min_duration=0', '-c', 'auto_explain.log_nested_statements=on',
         '-c', 'auto_explain.log_format=json', '-c', 'auto_explain.log_analyze=on', '-c', 'auto_explain.log_timing=off', '-c', 'auto_explain.log_triggers=on']


def sh(cmd, **kw): return subprocess.run(cmd, capture_output=True, text=True, **kw)


def server():
    if sh([B + '/pg_isready', '-q', '-h', '127.0.0.1', '-p', PORT]).returncode == 0: return
    if not os.path.exists(PGD + '/PG_VERSION'):
        os.makedirs(PGD, exist_ok=True); shutil.chown(PGD, 'postgres')
        r = sh(['su', 'postgres', '-c', '%s/initdb -D %s -A trust -U postgres' % (B, PGD)]); assert r.returncode == 0, r.stderr
    os.makedirs(LOGD, exist_ok=True); shutil.chown(LOGD, 'postgres')
    opts = ' '.join("%s '%s'" % (a, b) for a, b in zip(PGLOG[::2], PGLOG[1::2]))
    r = sh(['su', 'postgres', '-c', "%s/pg_ctl -D %s -l %s/server.log -w -t 60 -o \"-p %s -k /tmp -c listen_addresses=127.0.0.1 %s\" start" % (B, PGD, LOGD, PORT, opts)])
    assert r.returncode == 0, r.stdout + r.stderr


def q(db, sql, app=HARNESS, user='postgres'):
    r = sh(['psql', '-h', '127.0.0.1', '-p', PORT, '-U', user, '-d', db, '-qAtX', '-v', 'ON_ERROR_STOP=1', '-c', sql], env=dict(os.environ, PGAPPNAME=app))
    if r.returncode: raise RuntimeError('%s: %s' % (sql[:80], r.stderr.strip()))
    return r.stdout


def mkdb(db, tmpl):
    q('postgres', 'drop database if exists "%s" with (force)' % db); q('postgres', 'create database "%s" template "%s"' % (db, tmpl))


def logsize():
    try: return os.path.getsize(LOG)
    except OSError: return 0


def settle():
    """the jsonlog is written by the logging collector: wait until it stops growing"""
    s = -1
    for _ in range(50):
        n = logsize()
        if n == s: return
        s = n; time.sleep(0.15)


def run_file(fx, cfg, db, f):
    env = dict(os.environ, PGAPPNAME='')   # a job connection: no harness name (I3)
    if f in cfg.get('pgoptions', {}): env['PGOPTIONS'] = cfg['pgoptions'][f]
    user = cfg.get('role', {}).get(f, 'postgres')
    r = sh(['psql', '-h', '127.0.0.1', '-p', PORT, '-U', user, '-d', db, '-qAtX', '-f', os.path.join(fx, 'files', f + '.sql')], env=env)
    m = re.search(r'RESULT \S+ (PASS|FAIL)', r.stdout)
    return m.group(1) if m else 'FAIL'


def dump(db, out):
    shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
    env = dict(os.environ, DBNAME=db, DBUSER='postgres', DBPASS='', PGAPPNAME=HARNESS)
    r = sh(['bash', PROTO + '/fulldump.sh', 'k', out, PORT], env=env)
    if r.returncode: raise RuntimeError('fulldump: ' + r.stderr)
    for n in os.listdir(out):   # the proof path names a database by its job name: one name, "app", on both sides
        if n.startswith(db + '.'): os.rename(os.path.join(out, n), os.path.join(out, 'app.' + n[len(db) + 1:]))


def stats(db):
    sys.path.insert(0, PROTO); import readset
    return readset.stats('127.0.0.1', PORT, 'postgres', '', db)


def jlines(off, db):
    with open(LOG, errors='replace') as fh:
        fh.seek(off); return [l for l in fh if '"dbname":"%s"' % db in l]


def run(fx, cfg, slices, tag, edit=None):
    name = re.sub(r'\W', '_', os.path.basename(fx)) + tag; W = os.path.join(WORK, name); shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
    fresh = name + '_fresh'
    q('postgres', 'drop database if exists "%s" with (force)' % fresh); q('postgres', 'create database "%s"' % fresh)
    r = sh(['psql', '-h', '127.0.0.1', '-p', PORT, '-U', 'postgres', '-d', fresh, '-qAtX', '-v', 'ON_ERROR_STOP=1', '-f', os.path.join(fx, 'fresh.sql')],
           env=dict(os.environ, PGAPPNAME=HARNESS))
    assert r.returncode == 0, r.stderr
    order = [f for s in slices for f in s]
    mkdb(name + '_serial', fresh); serial = {f: run_file(fx, cfg, name + '_serial', f) for f in order}
    dump(fresh, W + '/fresh')
    lanes = []
    for i, sl in enumerate(slices, 1):
        db = '%s_lane%d' % (name, i); mkdb(db, fresh)
        before = stats(db); settle(); off = logsize(); res = {}
        for f in sl: res[f] = run_file(fx, cfg, db, f)
        settle(); after = stats(db)
        open('%s/lane%d.log' % (W, i), 'w').writelines(jlines(off, db))
        dump(db, '%s/end%d' % (W, i))
        if edit and edit.get('side') == 'end':   # MF27/MF28: a dump fault of the kind capir's RL4 met (R2-20)
            fn = '%s/end%d/app.%s.copy' % (W, i, edit['rel'])
            if os.path.exists(fn): t = open(fn).read(); open(fn, 'w').write(t.replace(edit['from'], edit['to']))
        lanes.append({'slice': i, 'db': db, 'files': sl, 'res': res, 'before': before, 'after': after, 'log': '%s/lane%d.log' % (W, i)})
    sys.path.insert(0, PROTO); import readset
    cat = readset.catalog('127.0.0.1', PORT, 'postgres', '', fresh)
    held, out = {}, {}
    for k in range(2, len(slices) + 1):
        cut = {'k': k, 'dbs': ['app'], 'end_dump': '%s/end%d' % (W, k - 1), 'start_dump': W + '/fresh',
               'scratch': {'host': '127.0.0.1', 'port': PORT, 'user': 'postgres', 'password': '', 'template': fresh},
               'catalog': cat, 'harness_app': HARNESS,
               'slices': [{'slice': L['slice'], 'db': L['db'], 'log': L['log'], 'before': L['before'], 'after': L['after']} for L in lanes[k - 1:]]}
        json.dump(cut, open('%s/cut%d.json' % (W, k), 'w'))
        r = sh([sys.executable, PROTO + '/readset.py', 'e1', '%s/cut%d.json' % (W, k)])
        open('%s/cut%d.out' % (W, k), 'w').write(r.stdout + r.stderr)
        try: v = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError): v = {'held': False, 'why': 'classifier gave no verdict: %s' % (r.stderr.strip().splitlines() or ['?'])[-1], 'items': []}
        held[k] = bool(v.get('held')); out[k] = v
    files = {}
    for L in lanes:
        ok = all(held[k] for k in range(2, L['slice'] + 1))
        for f in L['files']:
            files[f] = {'serial': serial[f], 'lane': L['res'][f], 'used': 'lane' if ok else 'serial path',
                        'false_green': serial[f] == 'FAIL' and ok and L['res'][f] == 'PASS'}
    for db in [fresh, name + '_serial'] + [L['db'] for L in lanes]: q('postgres', 'drop database if exists "%s" with (force)' % db)
    return held, out, files


def check(fx):
    cfg = json.load(open(fx + '/fx.json'))
    ex = cfg.get('expect') or (json.load(open(fx + '/expect.json')) if os.path.exists(fx + '/expect.json') else None)
    if ex is None: return [('%s' % os.path.basename(fx), False, 'no expectation (expect.json)')]
    runs = []
    if ex.get('variants'):
        for v in ex['variants']:
            sl = [list(s) for s in cfg['slices']]; base = [f for f in sl[-1] if f not in ex['variants']]
            sl[-1] = base + [v]; runs.append(('_' + re.sub(r'\W', '_', v), sl, v))
    else: runs.append(('', cfg['slices'], None))
    res = []
    for tag, sl, v in runs:
        label = os.path.basename(fx) + (':' + v if v else '')
        held, out, files = run(fx, cfg, sl, tag, ex.get('dump_edit'))
        bad = [f for f, x in files.items() if x['false_green']]
        cuts = [int(c) for c in ex.get('cuts', range(2, len(sl) + 1))]
        why = []
        if bad: why.append('FALSE GREEN: %s' % ', '.join(bad))
        if ex['must'] == 'fail':
            if any(held.get(c) for c in cuts): why.append('cut %s held' % [c for c in cuts if held.get(c)])
        else:
            if not all(held.get(c) for c in cuts): why.append('cut %s not held: %s' % ([c for c in cuts if not held.get(c)], '; '.join(str(out[c].get('why'))[:300] for c in cuts if not held.get(c))))
            for it in ex.get('cleared', []):
                st = [i for c in cuts for i in out[c].get('items', []) if i.get('item') == it]
                if not st or any(i.get('verdict') != 'CLEARED' for i in st): why.append('%s not cleared' % it)
        ok = not why
        res.append((label, ok, '; '.join(why) or ('must %s: %s' % (ex['must'], ', '.join('cut %d %s' % (c, 'held' if held[c] else 'not held') for c in sorted(held))))))
        for c in sorted(out):
            for i in out[c].get('items', [])[:8]: print('      cut %d %-28s %-8s %s' % (c, i.get('item'), i.get('verdict'), str(i.get('why'))[:150]))
        for f, x in files.items(): print('      %-10s serial %-4s lane %-4s used %-11s%s' % (f, x['serial'], x['lane'], x['used'], ' FALSE GREEN' if x['false_green'] else ''))
        print('%-5s %-28s %s' % ('pass' if ok else 'FAIL', label, res[-1][2]), flush=True)
    return res


if __name__ == '__main__':
    server(); os.makedirs(WORK, exist_ok=True)
    allr = [r for fx in FXS for r in check(fx)]
    print('e1 tests: %d of %d pass' % (sum(1 for _, ok, _ in allr if ok), len(allr)))
    sys.exit(0 if all(ok for _, ok, _ in allr) else 1)
