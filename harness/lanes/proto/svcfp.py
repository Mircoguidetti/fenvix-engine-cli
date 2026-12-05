# svcfp.py PORT JOBSTART_FILE [--jobstart] : one lane's Postgres fingerprint (trip section 5, M2), a prototype stand-in for
# the database session's piece: rule11-iso-probes/d1docker/fp2.sh (the plan's fingerprint v2) run as it is (FP_DETAIL=1,
# every hashed item of every connectable database), printed twice:
#   "plain <db> <hash>"  fp2's items as they are
#   "canon <db> <hash>"  fp2's items with pg_class's item replaced by the same rows with relfilenode written as
#                        "jobstart" (equal to the value at job start for that oid) or "new"; every other column kept
# FP_HOST, FP_USER, FP_PASSWORD, FP_DB (defaults: rekey's lane server) name the server for other jobs and the tests.
# --jobstart writes JOBSTART_FILE (oid relfilenode per database) instead: taken once per lane before the runner starts.
# The engine's own connection goes to the server's port directly, never through the proxy, so it adds no hashed bytes.
import hashlib, os, re, subprocess, sys
PORT, JS = sys.argv[1], sys.argv[2]
H = os.path.dirname(os.path.abspath(__file__))
USER = os.environ.get('FP_USER', 'rekey'); HOST = os.environ.get('FP_HOST', '127.0.0.1')
ENV = dict(os.environ, PGPASSWORD=os.environ.get('FP_PASSWORD', 'rekey'))
def lines(t):   # CR-M0-5: the lines of psql's output, split on '\n' only, the final newline dropped
    ls = t.split('\n')
    return ls[:-1] if ls and ls[-1] == '' else ls
def q(db, sql):
    return subprocess.run(['psql', '-h', HOST, '-p', PORT, '-U', USER, '-d', db, '-qAtX', '-c', sql],
                          capture_output=True, text=True, env=ENV, check=True).stdout
USER0 = os.environ.get('FP_DB', 'rekey')
# NF-2 (main-eng-review-newline-framing-20261205.md amendment 1): fp2.sh's output is read by lines, so a name holding a
# byte below 0x20 or 0x7f (a newline could forge an item line) fails the fingerprint closed: "svcfp fail-closed: <why>"
# and exit 3 (decide_m.py turns the line into a WJ reason). Checked on the names (databases; every relation's schema and
# name in every database) and on fp2.sh's raw output (any such byte but the line ends).
def fail(why):
    print('svcfp fail-closed: ' + why.encode('unicode_escape').decode('ascii')); sys.exit(3)
CTRL_SQL = "~ '[\\x01-\\x1f\\x7f\\u0085\\u2028\\u2029]'"   # CR-M0-5 (D5): also the code points str.splitlines splits on (U+0085, U+2028, U+2029)
def main():
    global dbs, cols, js
    bad = q(USER0, 'select datname from pg_database where datname %s' % CTRL_SQL)
    if bad.strip(): fail('a database name holds a control byte: %r' % bad.strip()[:80])
    dbs = q(USER0, 'select datname from pg_database where datallowconn order by 1').split()
    for db in dbs:
        bad = q(db, "select n.nspname||'.'||c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname %s or c.relname %s" % (CTRL_SQL, CTRL_SQL))
        if bad.strip(): fail('a relation name in %s holds a control byte: %r' % (db, bad.strip()[:80]))
    PGC = "select c.oid, c.relfilenode, (%s)::text from pg_class c"
    cols = [x for x in q(USER0, "select attname from pg_attribute where attrelid='pg_class'::regclass and attnum>0 and not attisdropped order by attnum").split()
            if x not in ('relpages', 'reltuples', 'relallvisible', 'relfrozenxid', 'relminmxid')]
    if '--jobstart' in sys.argv:
        with open(JS, 'w') as f:
            for db in dbs:
                for line in lines(q(db, 'select oid, relfilenode from pg_class order by oid')):
                    f.write('%s %s\n' % (db, line.replace('|', ' ')))
        sys.exit(0)
    print('dbs %d' % len(dbs))   # CR-M0-5 (D5): the judge requires one canon line per database
    js = {}
    for line in open(JS):
        db, o, fn = line.split(); js[(db, o)] = fn
    DETAIL = os.environ.get('FP_ITEMS')   # a file: every hashed item, to name what differs (diagnostic)
    # cap probe harness (patch P2): with an items file, fp2.sh also writes " n=<count(*)>" / " lv=<last_value>" on the item
    # lines (FP_COUNTS); the items file keeps them, the hashes below are taken without them (the same as at the pin)
    fp2 = subprocess.run(['sh', os.path.join(H, 'fp2.sh'), HOST, PORT, USER, USER0], capture_output=True, text=True,
                         env=dict(ENV, FP_DETAIL='1', **({'FP_COUNTS': '1'} if DETAIL else {})), check=True).stdout.split('\n')   # NF-2: lines end at '\n' only (splitlines also splits on U+0085, U+2028)
    if fp2 and fp2[-1] == '': fp2.pop()
    if re.search(r'[\x00-\x09\x0b-\x1f\x7f]', '\n'.join(fp2)): fail('fp2.sh printed a control byte inside a line')
    if DETAIL: open(DETAIL, 'w').write('\n'.join(fp2) + '\n')
    fp2 = [re.sub(r' (n|lv)=\S*$', '', x) if x.startswith('item ') else x for x in fp2]
    for db in dbs:
        items = sorted(x for x in fp2 if x.startswith('item %s ' % db))
        md5 = lambda ls: hashlib.md5(('\n'.join(ls) + '\n').encode()).hexdigest()[:12]
        print('plain %s %s' % (db, md5(items)))
        canon_rows = []
        for line in lines(q(db, PGC % ','.join('c.' + a for a in cols if a != 'relfilenode'))):
            o, fn, row = line.split('|', 2)
            canon_rows.append('%s %s' % (row, 'jobstart' if js.get((db, o)) == fn else 'new'))
        pgc = 'item %s pg_class %s' % (db, hashlib.md5('|'.join(sorted(canon_rows)).encode()).hexdigest())
        print('canon %s %s' % (db, md5(sorted([x for x in items if not x.startswith('item %s pg_class ' % db)] + [pgc]))))
        if DETAIL: open(DETAIL, 'a').write('c' + pgc + '\n')   # "citem <db> pg_class <hash>": the canonical pg_class item (readset.py)
        # reset-hold review O1 (rule 10): fp2.sh hashes only permanent relations, so an unlogged or temp relation's content
        # is invisible to the fingerprint. Each one is printed ("unlogged <db> <rel>", "temp <db> <rel>"); the judge does not
        # hold a boundary while any is present (boundary.judge).
        for line in lines(q(db, "select c.relpersistence, n.nspname||'.'||c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace "
                          "where c.relpersistence in ('u', 't') and c.relkind in ('r', 'p', 'm', 'S') order by 2")):
            kind, rel = line.split('|', 1)
            print('%s %s %s' % ('unlogged' if kind == 'u' else 'temp', db, rel.encode('unicode_escape').decode('ascii').replace(' ', '\\x20')))   # CR-M0-1 (D1): escaped, one field


try: main()   # CR-M0-5 (D5): any exception fails the fingerprint closed (a partial fingerprint is never printed as whole)
except SystemExit: raise
except BaseException as e_: fail('%s: %s' % (type(e_).__name__, str(e_)[:200]))
