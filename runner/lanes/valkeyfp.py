"""The Redis/Valkey fingerprint of a lane's private server (method change M2, block A trip section 5; probe P6).

Per logical database with keys (INFO keyspace): every key (SCAN, all pages), its TYPE, its DUMP payload, and whether a
TTL is set (PTTL >= 0), not the remaining time. A key that is gone between SCAN and DUMP is hashed as gone. The
server's own state (run id, uptime, stats, config) is not part of it. The engine talks to the lane server's own port,
never through the lane's proxy. Any error raises FingerprintError (fail-closed).
"""
from __future__ import annotations

import hashlib
import socket


class FingerprintError(Exception):
    pass


class Client:
    """A minimal RESP2 client (no dependency): enough for PING, SELECT, INFO, SCAN, TYPE, DUMP, PTTL and test setup."""

    def __init__(self, host, port, db=0, timeout=30.0):
        if host.startswith('/'):           # a unix socket path (the lane server's)
            self.s = socket.socket(socket.AF_UNIX); self.s.settimeout(timeout); self.s.connect(host)
        else:
            self.s = socket.create_connection((host, port), timeout=timeout)
        self.f = self.s.makefile('rb')
        if db:
            self.call('SELECT', str(db))

    def close(self):
        try:
            self.f.close(); self.s.close()
        except OSError:
            pass

    def call(self, *args):
        out = b'*%d\r\n' % len(args)
        for a in args:
            b = a if isinstance(a, bytes) else str(a).encode()
            out += b'$%d\r\n%s\r\n' % (len(b), b)
        self.s.sendall(out)
        return self._read()

    def _read(self):
        line = self.f.readline()
        if not line:
            raise ConnectionError('connection closed')
        t, rest = line[:1], line[1:-2]
        if t == b'+':
            return rest.decode()
        if t == b'-':
            raise FingerprintError('server error: ' + rest.decode(errors='replace'))
        if t == b':':
            return int(rest)
        if t == b'$':
            n = int(rest)
            if n < 0:
                return None
            data = self.f.read(n + 2)
            return data[:-2]
        if t == b'*':
            n = int(rest)
            return None if n < 0 else [self._read() for _ in range(n)]
        raise FingerprintError('unexpected reply %r' % line[:20])


def _dbs(c: Client) -> list[int]:
    info = c.call('INFO', 'keyspace')
    info = info.decode() if isinstance(info, bytes) else info
    return sorted(int(l.split(':', 1)[0][2:]) for l in info.splitlines() if l.startswith('db') and ':' in l)


def fingerprint(host, port, detail=False, password=None):
    """{db_index: hash} for every database that holds keys ({} for an empty server), or with detail=True
    {db_index: [(key, type, dump_sha256, ttl_set), ...]}."""
    try:
        c = Client(host, port)
    except OSError as e:
        raise FingerprintError('connect %s:%s: %s' % (host, port, e))
    try:
        if password:
            c.call('AUTH', password)
        out = {}
        for db in _dbs(c):
            c.call('SELECT', str(db))
            keys, cur = set(), '0'
            while True:
                cur, page = c.call('SCAN', cur, 'COUNT', '1000')
                cur = cur.decode() if isinstance(cur, bytes) else cur
                keys.update(page)
                if cur == '0':
                    break
            rows = []
            for k in sorted(keys):
                typ = c.call('TYPE', k)
                dump = c.call('DUMP', k)
                pttl = c.call('PTTL', k)
                rows.append((k.hex(), typ, hashlib.sha256(dump).hexdigest() if dump is not None else 'gone',
                             'gone' if pttl == -2 else ('ttl' if pttl >= 0 else 'none')))
            out[db] = rows if detail else hashlib.sha256(repr(rows).encode()).hexdigest()[:16]
        return out
    except (OSError, ConnectionError, ValueError) as e:
        raise FingerprintError('fingerprint %s:%s: %s' % (host, port, e))
    finally:
        c.close()


def digest(fp: dict) -> str:
    """The one string per service the hook contract carries (hook interface amendment point 1)."""
    return hashlib.sha256(repr(sorted(fp.items())).encode()).hexdigest()[:32]
