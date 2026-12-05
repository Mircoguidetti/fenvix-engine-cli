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
def q(db, sql):
    return subprocess.run(['psql', '-h', HOST, '-p', PORT, '-U', USER, '-d', db, '-qAtX', '-c', sql],
                          capture_output=True, text=True, env=ENV, check=True).stdout
USER0 = os.environ.get('FP_DB', 'rekey')
dbs = q(USER0, 'select datname from pg_database where datallowconn order by 1').split()
PGC = "select c.oid, c.relfilenode, (%s)::text from pg_class c"
cols = [x for x in q(USER0, "select attname from pg_attribute where attrelid='pg_class'::regclass and attnum>0 and not attisdropped order by attnum").split()
        if x not in ('relpages', 'reltuples', 'relallvisible', 'relfrozenxid', 'relminmxid')]
if '--jobstart' in sys.argv:
    with open(JS, 'w') as f:
        for db in dbs:
            for line in q(db, 'select oid, relfilenode from pg_class order by oid').splitlines():
                f.write('%s %s\n' % (db, line.replace('|', ' ')))
    sys.exit(0)
js = {}
for line in open(JS):
    db, o, fn = line.split(); js[(db, o)] = fn
DETAIL = os.environ.get('FP_ITEMS')   # a file: every hashed item, to name what differs (diagnostic)
# cap probe harness (patch P2): with an items file, fp2.sh also writes " n=<count(*)>" / " lv=<last_value>" on the item
# lines (FP_COUNTS); the items file keeps them, the hashes below are taken without them (the same as at the pin)
fp2 = subprocess.run(['sh', os.path.join(H, 'fp2.sh'), HOST, PORT, USER, USER0], capture_output=True, text=True,
                     env=dict(ENV, FP_DETAIL='1', **({'FP_COUNTS': '1'} if DETAIL else {})), check=True).stdout.splitlines()
if DETAIL: open(DETAIL, 'w').write('\n'.join(fp2) + '\n')
fp2 = [re.sub(r' (n|lv)=\S*$', '', x) if x.startswith('item ') else x for x in fp2]
for db in dbs:
    items = sorted(x for x in fp2 if x.startswith('item %s ' % db))
    md5 = lambda ls: hashlib.md5(('\n'.join(ls) + '\n').encode()).hexdigest()[:12]
    print('plain %s %s' % (db, md5(items)))
    canon_rows = []
    for line in q(db, PGC % ','.join('c.' + a for a in cols if a != 'relfilenode')).splitlines():
        o, fn, row = line.split('|', 2)
        canon_rows.append('%s %s' % (row, 'jobstart' if js.get((db, o)) == fn else 'new'))
    pgc = 'item %s pg_class %s' % (db, hashlib.md5('|'.join(sorted(canon_rows)).encode()).hexdigest())
    print('canon %s %s' % (db, md5(sorted([x for x in items if not x.startswith('item %s pg_class ' % db)] + [pgc]))))
    if DETAIL: open(DETAIL, 'a').write('c' + pgc + '\n')   # "citem <db> pg_class <hash>": the canonical pg_class item (readset.py)
    # reset-hold review O1 (rule 10): fp2.sh hashes only permanent relations, so an unlogged or temp relation's content
    # is invisible to the fingerprint. Each one is printed ("unlogged <db> <rel>", "temp <db> <rel>"); the judge does not
    # hold a boundary while any is present (boundary.judge).
    for line in q(db, "select c.relpersistence, n.nspname||'.'||c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace "
                      "where c.relpersistence in ('u', 't') and c.relkind in ('r', 'p', 'm', 'S') order by 2").splitlines():
        kind, rel = line.split('|', 1)
        print('%s %s %s' % ('unlogged' if kind == 'u' else 'temp', db, rel))
