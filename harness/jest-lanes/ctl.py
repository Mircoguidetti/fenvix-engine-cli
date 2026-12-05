"""Block J, J-4: the hold controller of the Jest lanes prototype (holdenv.js is the other end).

ctl.py DIR PGHOST PGPORT PGUSER PGPASSWORD [REDISPORT]

Creates DIR/hold and DIR/ack (FIFOs). For every hold line "<kind> <key> <pid>" it records, into DIR/holds.jsonl, what
the services look like at that moment, then acks:
  * Postgres (the lane's server), per connectable non-template database: pg_stat_user_tables and
    pg_statio_user_tables counters (reads: seq_scan, seq_tup_read, idx_scan, idx_tup_fetch and the block counters;
    writes: n_tup_ins/upd/del) and pg_statio_user_sequences, each relation's relfilenode (a TRUNCATE or a rewrite
    changes it and moves no write counter), and a catalog hash (relations, columns, constraints, triggers, functions,
    policies, namespaces); cluster-wide: the database list and the role list.
  * at an E hold it first waits (up to 5 s) until no client backend of the server is left but its own, so the file's
    backends have exited and flushed their counters (PostgreSQL 16 flushes at backend exit); `settled` records it.
  * Redis (when REDISPORT is given): INFO commandstats (any command a file sent moves it) and DEBUG DIGEST-VALUE-less
    dataset digest (`DEBUG DIGEST`, when allowed; otherwise the key count, which is weaker and is marked).
The engine's own reads go through its own connections and touch no user relation.
With CTL_PROXY (the lane proxy's control socket) every hold also closes the proxy's interval: `proxy` holds
[[conn, sha256, bytes, diag_sha256, ssl_answers], ...] for the connections that received bytes since the last hold.
With CTL_ONLY_PROXY=1 every hold records only the proxy interval (J-7's serial reference).
With CTL_R_FULL=0 an R hold records only the proxy interval and the time (the database rule uses S and E).
"""
import json
import socket
import os
import subprocess
import sys
import time

D, HOST, PORT, USER, PW = sys.argv[1:6]
RPORT = sys.argv[6] if len(sys.argv) > 6 else None
ENV = dict(os.environ, PGPASSWORD=PW)

STAT = """select coalesce(json_object_agg(k, v), '{}'::json) from (
 select s.schemaname||'.'||s.relname k, json_build_array(s.seq_scan, coalesce(s.seq_tup_read,0), coalesce(s.idx_scan,0),
   coalesce(s.idx_tup_fetch,0), s.n_tup_ins, s.n_tup_upd, s.n_tup_del, coalesce(i.heap_blks_read,0)+coalesce(i.heap_blks_hit,0)
   +coalesce(i.idx_blks_read,0)+coalesce(i.idx_blks_hit,0)+coalesce(i.toast_blks_read,0)+coalesce(i.toast_blks_hit,0),
   (select relfilenode from pg_class where oid = s.relid)) v
 from pg_stat_user_tables s join pg_statio_user_tables i using (relid)
 union all
 select 'seq:'||schemaname||'.'||relname, json_build_array(coalesce(blks_read,0)+coalesce(blks_hit,0)) from pg_statio_user_sequences) x"""
CAT = """select md5(concat_ws('|',
 (select string_agg(c.oid||':'||n.nspname||'.'||c.relname||':'||c.relkind||':'||c.relnatts||':'||c.relrowsecurity, ',' order by c.oid)
   from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname not in ('pg_catalog','information_schema','pg_toast')
   and n.nspname not like 'pg_temp%' and n.nspname not like 'pg_toast_temp%'),
 (select string_agg(a.attrelid||':'||a.attname||':'||a.atttypid||':'||a.attnotnull, ',' order by a.attrelid, a.attnum)
   from pg_attribute a join pg_class c on c.oid=a.attrelid join pg_namespace n on n.oid=c.relnamespace
   where a.attnum>0 and not a.attisdropped and n.nspname not in ('pg_catalog','information_schema','pg_toast')),
 (select string_agg(conname||':'||pg_get_constraintdef(oid), ',' order by oid) from pg_constraint where connamespace not in (11, 13)),
 (select string_agg(tgname||':'||tgrelid||':'||tgfoid, ',' order by oid) from pg_trigger where not tgisinternal),
 (select string_agg(p.oid||':'||proname||':'||md5(coalesce(prosrc,'')), ',' order by p.oid) from pg_proc p join pg_namespace n on n.oid=p.pronamespace
   where n.nspname not in ('pg_catalog','information_schema')),
 (select string_agg(polname||':'||polrelid||':'||coalesce(pg_get_expr(polqual, polrelid),''), ',' order by oid) from pg_policy),
 (select string_agg(nspname, ',' order by oid) from pg_namespace),
 (select string_agg(extname||':'||extversion, ',' order by oid) from pg_extension)))"""


def q(db, sql):
    r = subprocess.run(['psql', '-h', HOST, '-p', PORT, '-U', USER, '-d', db, '-qAtX', '-c', sql],
                       capture_output=True, text=True, env=ENV)
    if r.returncode != 0:
        return None
    return r.stdout.strip()


def settle():
    t0 = time.time()
    while time.time() - t0 < 5:
        n = q('postgres', "select count(*) from pg_stat_activity where backend_type='client backend' and pid<>pg_backend_pid()")
        if n == '0':
            return round((time.time() - t0) * 1000)
        time.sleep(0.02)
    return -1


def redis():
    if not RPORT:
        return None
    def r(*a):
        p = subprocess.run(['redis-cli', '-p', RPORT, *a], capture_output=True, text=True)
        return p.stdout.strip()
    calls = 0
    for ln in r('INFO', 'commandstats').splitlines():
        if ln.startswith('cmdstat_') and not ln.startswith(('cmdstat_info', 'cmdstat_debug', 'cmdstat_dbsize')):
            calls += int(ln.split('calls=')[1].split(',')[0])
    dig = r('DEBUG', 'DIGEST')
    if not dig or 'ERR' in dig:
        dig = 'keys:' + r('DBSIZE')
    return {'calls': calls, 'digest': dig}


def proxy_mark():
    p = os.environ.get('CTL_PROXY')
    if not p:
        return None
    c = socket.socket(socket.AF_UNIX)
    c.connect(p)
    c.sendall(b'mark\n')
    data = b''
    while not data.endswith(b'\n'):
        d = c.recv(65536)
        if not d:
            break
        data += d
    c.close()
    return json.loads(data)



def sockets():
    """The lane's listening sockets (M0 R8-1: the socket table at the hold before a window): TCP ports and unix paths."""
    tcp, unix = set(), set()
    try:
        for ln in subprocess.run(['ss', '-tlnH'], capture_output=True, text=True).stdout.splitlines():
            p = ln.split()
            if len(p) >= 4:
                tcp.add(int(p[3].rsplit(':', 1)[1]))
        for ln in subprocess.run(['ss', '-xlH'], capture_output=True, text=True).stdout.splitlines():
            p = ln.split()
            if len(p) >= 5 and p[4].startswith(('/', '@')):
                unix.add(p[4])
    except Exception:   # noqa: BLE001 -- no table: c0.py then treats every connect of the window as a door
        return None
    return {'tcp': sorted(tcp), 'unix': sorted(unix)}

def snapshot(kind):
    s = {}
    if kind == 'S':
        s['ss'] = sockets()
    if os.environ.get('CTL_ONLY_PROXY') == '1':
        # J-7: the serial reference with the proxy's per-connection hashes per file and nothing else (cheap holds)
        s['proxy'] = proxy_mark()
        return s
    if kind == 'R' and os.environ.get('CTL_R_FULL') == '0':
        s['proxy'] = proxy_mark()
        return s
    if kind == 'E':
        s['settled'] = settle()
    s['proxy'] = proxy_mark()
    dbs = (q('postgres', 'select datname from pg_database where datallowconn and not datistemplate order by 1') or '').split('\n')
    s['dbs'] = dbs
    s['roles'] = q('postgres', "select md5(string_agg(rolname||':'||rolsuper||':'||rolcanlogin, ',' order by oid)) from pg_roles")
    s['stat'] = {}
    s['cat'] = {}
    for db in dbs:
        st = q(db, STAT)
        s['stat'][db] = json.loads(st) if st else None
        s['cat'][db] = q(db, CAT)
    s['redis'] = redis()
    return s


def main():
    for n in ('hold', 'ack'):
        p = os.path.join(D, n)
        if not os.path.exists(p):
            os.mkfifo(p)
        os.chmod(p, 0o666)   # the job runs as its own user
    out = open(os.path.join(D, 'holds.jsonl'), 'a')
    out.write(json.dumps({'kind': 'J', 'key': '<jobstart>', 't': time.time_ns(), **snapshot('J')}) + '\n')
    out.flush()
    fd = os.open(os.path.join(D, 'hold'), os.O_RDWR)
    buf = b''
    while True:
        chunk = os.read(fd, 4096)
        if not chunk:
            break
        buf += chunk
        while b'\n' in buf:
            line, buf = buf.split(b'\n', 1)
            parts = line.decode().split(' ')
            if parts[0] == 'QUIT':
                return
            kind, key = parts[0], parts[1]
            if kind == 'P' and os.path.exists(os.path.join(D, 'lane.next')):
                # the lane's file list reaches the runner only now, after everything before the first file ran
                os.rename(os.path.join(D, 'lane.next'), os.path.join(D, 'lane'))
            t0 = time.time_ns()
            rec = {'kind': kind, 'key': key, 'pid': parts[2] if len(parts) > 2 else None, 't': t0, **snapshot(kind)}
            rec['cost_ms'] = round((time.time_ns() - t0) / 1e6)
            out.write(json.dumps(rec) + '\n')
            out.flush()
            a = os.open(os.path.join(D, 'ack'), os.O_WRONLY)
            os.write(a, b'ok\n')
            os.close(a)


main()
