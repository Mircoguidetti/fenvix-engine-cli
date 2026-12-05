"""Block J, J-5: the hold controller that writes M0's record layout, so M0's judge (m0/scan.py, m0/rl3.py,
m0/readset.py, m0/boundary.py, copied unchanged from claude/scan-b) runs on Jest's records.

m0rec.py DIR MODE        MODE = serial | fresh

Holds come from holdenv.js / runner.js over DIR/hold and DIR/ack (as ctl.py): "P <pre>", "S <file>", "R <file>",
"E <file>". The lane's Postgres is on 127.0.0.1:15432 (unix socket DIR/sock), the proxy's control socket DIR/proxy.sock.

What is written, in M0's names (run_lane_m.sh / scan.py):
  keys.json             {file: "F<i>"}: serial -- in the order the files START (S holds); fresh -- copied from the
                        serial record (the lane runs one file, its key is the serial one)
  holdtimes             "arr <key> <ns>" / "ack <key> <ns>" for the main holds (pre, and F<i> = the hold after file i),
                        "rarr <key> <ns>" / "rack <key> <ns>" for the reset hold of file i
  stats-pre.json, stats-F<i>.json   readset.stats(...) at the pre hold and at the hold after file i (serial only)
  unflushed             main holds whose sample was taken with client backends still connected
  catalog.json          readset.catalog(...) at the job's last hold (serial only)
  rfp-F<i>.txt/.items   svcfp.py on a pg_basebackup COPY of the lane server taken at file i's reset hold (M0: "the
                        fingerprint at the reset hold is taken from a copy", so the engine's reads stay out of the
                        lane's counters)
  rbytes-F<i>.json      the proxy's interval at file i's reset hold
  jobstart-fn.txt       svcfp --jobstart (relfilenodes at job start), taken once before the runner starts
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import time

D, MODE = sys.argv[1], sys.argv[2]
H = os.path.dirname(os.path.abspath(__file__))
M0 = os.path.join(H, 'm0')
sys.path.insert(0, M0)
import readset  # noqa: E402

PW = 'postgres'
DB = os.environ.get('READSET_DB', 'backenly_test')
BIN = '/usr/lib/postgresql/16/bin'
COPYPORT = int(os.environ.get('M0REC_COPYPORT', '25432'))
ENV = dict(os.environ, PGPASSWORD=PW, FP_HOST='127.0.0.1', FP_USER='postgres', FP_PASSWORD=PW, FP_DB='postgres')


def now():
    return time.time_ns()


def ht(ev, key):
    with open(os.path.join(D, 'holdtimes'), 'a') as f:
        f.write('%s %s %d\n' % (ev, key, now()))


def hj(kind, f, **kw):
    """holds.jsonl, ctl.py's format (kind, key, t), for c0.py."""
    with open(os.path.join(D, 'holds.jsonl'), 'a') as out:
        out.write(json.dumps(dict(kind=kind, key=f, t=now(), **kw)) + '\n')


def proxy_mark():
    c = socket.socket(socket.AF_UNIX)
    c.connect(os.path.join(D, 'proxy.sock'))
    c.sendall(b'mark\n')
    data = b''
    while not data.endswith(b'\n'):
        d = c.recv(65536)
        if not d:
            break
        data += d
    c.close()
    return json.loads(data)


def settle():
    t0 = time.time()
    while time.time() - t0 < 5:
        r = subprocess.run(['psql', '-h', '127.0.0.1', '-p', '15432', '-U', 'postgres', '-d', 'postgres', '-qAtX', '-c',
                            "select count(*) from pg_stat_activity where backend_type='client backend' and pid<>pg_backend_pid()"],
                           capture_output=True, text=True, env=ENV)
        if r.stdout.strip() == '0':
            return True
        time.sleep(0.02)
    return False


def fingerprint_copy(key):
    """svcfp.py on a pg_basebackup copy of the lane server, on a throwaway server; then the copy is removed."""
    c = os.path.join(D, 'fpcopy')
    shutil.rmtree(c, ignore_errors=True)
    os.makedirs(c)
    shutil.chown(c, 'postgres', 'postgres')
    os.chmod(c, 0o700)
    sock = os.path.join(D, 'sock')
    r = subprocess.run(['su', 'postgres', '-s', '/bin/sh', '-c',
                        '%s/pg_basebackup -h %s -p 15432 -U postgres -D %s -X stream -c fast' % (BIN, sock, c)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        open(os.path.join(D, 'rsnap-%s.log' % key), 'w').write(r.stdout + r.stderr)
        return
    csock = os.path.join(D, 'csock')
    os.makedirs(csock, exist_ok=True)
    shutil.chown(csock, 'postgres', 'postgres')
    srv = subprocess.Popen(['su', 'postgres', '-s', '/bin/sh', '-c',
                            '%s/postgres -D %s -c config_file=/etc/postgresql/16/main/postgresql.conf -c data_directory=%s '
                            '-c port=%d -c ssl=off -c listen_addresses=127.0.0.1 -c unix_socket_directories=%s '
                            "-c external_pid_file= -c log_statement=none -c hba_file=/etc/postgresql/16/main/pg_hba.conf"
                            % (BIN, c, c, COPYPORT, csock)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(600):
            if subprocess.run([BIN + '/pg_isready', '-q', '-h', '127.0.0.1', '-p', str(COPYPORT)]).returncode == 0:
                break
            time.sleep(0.05)
        out = subprocess.run([sys.executable, os.path.join(M0, 'svcfp.py'), str(COPYPORT), os.path.join(D, 'jobstart-fn.txt')],
                             capture_output=True, text=True, env=dict(ENV, FP_ITEMS=os.path.join(D, 'rfp-%s.items' % key)))
        open(os.path.join(D, 'rfp-%s.txt' % key), 'w').write(out.stdout)
        if out.returncode != 0:
            open(os.path.join(D, 'rsnap-%s.log' % key), 'w').write(out.stderr)
    finally:
        subprocess.run(['su', 'postgres', '-s', '/bin/sh', '-c', '%s/pg_ctl -D %s stop -m immediate' % (BIN, c)],
                       capture_output=True)
        srv.wait(timeout=60)
        shutil.rmtree(c, ignore_errors=True)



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

def stats(name):
    s = readset.stats('127.0.0.1', '15432', 'postgres', PW, DB)
    json.dump(s, open(os.path.join(D, 'stats-%s.json' % name), 'w'))


def main():
    for n in ('hold', 'ack'):
        p = os.path.join(D, n)
        if not os.path.exists(p):
            os.mkfifo(p)
        os.chmod(p, 0o666)
    subprocess.run([sys.executable, os.path.join(M0, 'svcfp.py'), '15432', os.path.join(D, 'jobstart-fn.txt'), '--jobstart'],
                   env=ENV, capture_output=True)
    keys = {} if MODE == 'serial' else json.load(open(os.path.join(D, 'keys.json')))
    started = []
    unflushed = []
    fd = os.open(os.path.join(D, 'hold'), os.O_RDWR)
    buf = b''
    last_main = None
    while True:
        chunk = os.read(fd, 4096)
        if not chunk:
            break
        buf += chunk
        while b'\n' in buf:
            line, buf = buf.split(b'\n', 1)
            parts = line.decode().split(' ')
            if parts[0] == 'QUIT':
                if MODE == 'serial':
                    json.dump(keys, open(os.path.join(D, 'keys.json'), 'w'))
                    json.dump(readset.catalog('127.0.0.1', '15432', 'postgres', PW, DB), open(os.path.join(D, 'catalog.json'), 'w'))
                    open(os.path.join(D, 'unflushed'), 'w').write(' '.join(unflushed) + '\n')
                return
            kind, f = parts[0], parts[1]
            if kind == 'P':
                if os.path.exists(os.path.join(D, 'lane.next')):
                    os.rename(os.path.join(D, 'lane.next'), os.path.join(D, 'lane'))
                ht('arr', 'pre')
                # M0 (run_lane_m.sh): the proxy is marked at every main hold, so a reset hold's interval starts at
                # the file's start (block J: J-5's first record marked only at reset holds -- every cut's bytes then
                # spanned the previous file's end, a defect of this recorder)
                json.dump(proxy_mark(), open(os.path.join(D, 'bytes-pre.json'), 'w'))
                if MODE == 'serial':
                    stats('pre')
                last_main = 'pre'
                ht('ack', 'pre')
            elif kind == 'S':
                hj('S', f, ss=sockets())
                if MODE == 'serial' and f not in keys:
                    keys[f] = 'F%d' % len(keys)
                started.append(f)
            elif kind == 'R':
                key = keys.get(f, 'X-' + f.replace('/', '_'))
                ht('rarr', key)
                json.dump(proxy_mark(), open(os.path.join(D, 'rbytes-%s.json' % key), 'w'))
                fingerprint_copy(key)
                ht('rack', key)
            elif kind == 'E':
                hj('E', f)
                key = keys.get(f, 'X-' + f.replace('/', '_'))
                ht('arr', key)
                json.dump(proxy_mark(), open(os.path.join(D, 'bytes-%s.json' % key), 'w'))
                if MODE == 'serial':
                    if not settle():
                        unflushed.append(key)
                    stats(key)
                last_main = key
                ht('ack', key)
            a = os.open(os.path.join(D, 'ack'), os.O_WRONLY)
            os.write(a, b'ok\n')
            os.close(a)


main()
