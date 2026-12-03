"""The engine proxy per lane and per service (method change M2; amendment 20261203, database session, third bullet).

The proxy sits between a lane's job and that lane's private service, outside the job's tree. It relays bytes both
ways unchanged and hashes, per connection and per hold interval, the bytes the service sent to the job, minus
Postgres BackendKeyData. These tests run the proxy in process against fake upstream servers (no Docker).
"""
import asyncio
import hashlib
import os
import socket
import struct
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'runner'))

from lanes import svcproxy  # noqa: E402


def msg(t, payload):
    return t + struct.pack('!I', len(payload) + 4) + payload


class Upstream(threading.Thread):
    """A TCP server on 127.0.0.1 that answers each connection with a fixed script: send `reply` after reading `expect` bytes."""
    def __init__(self, script):
        super().__init__(daemon=True)
        self.s = socket.socket(); self.s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.s.bind(('127.0.0.1', 0)); self.s.listen(8); self.port = self.s.getsockname()[1]
        self.script = script; self.got = []
    def run(self):
        while True:
            try: c, _ = self.s.accept()
            except OSError: return
            threading.Thread(target=self.serve, args=(c,), daemon=True).start()
    def serve(self, c):
        data = b''
        for expect, reply in self.script:
            while len(data) < expect:
                d = c.recv(65536)
                if not d: break
                data += d
            self.got.append(data[:expect]); data = data[expect:]
            c.sendall(reply)
        c.close()


class Proxy:
    def __init__(self, upstream_port, protocol):
        self.loop = asyncio.new_event_loop()
        self.p = svcproxy.ServiceProxy('127.0.0.1', 0, '127.0.0.1', upstream_port, protocol)
        self.loop.run_until_complete(self.p.start())
        self.port = self.p.port
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
    def mark(self):
        return asyncio.run_coroutine_threadsafe(self._mark(), self.loop).result(5)
    async def _mark(self):
        return self.p.mark()


def talk(port, sends):
    c = socket.create_connection(('127.0.0.1', port))
    out = b''
    for data, want in sends:
        if data: c.sendall(data)
        while len(out) < want:
            d = c.recv(65536)
            if not d: break
            out += d
    c.close()
    return out


def test_bytes_pass_unchanged_both_ways():
    """card: protects=the job sees the service's exact bytes and the service the job's; fails_when=the proxy alters,
    drops or reorders a byte in either direction (here a Postgres stream with BackendKeyData, which is only left out
    of the HASH); no_claim=behaviour under TLS (the lane server offers none)."""
    startup = struct.pack('!II', 8 + 4, 196608) + b'\x00\x00\x00\x00'
    reply = msg(b'R', struct.pack('!I', 0)) + msg(b'K', struct.pack('!II', 4242, 999)) + msg(b'Z', b'I')
    up = Upstream([(len(startup), reply)]); up.start()
    px = Proxy(up.port, 'postgres')
    got = talk(px.port, [(startup, len(reply))])
    assert got == reply
    assert up.got[0] == startup


def test_postgres_backendkeydata_left_out_of_the_hash():
    """card: protects=two serial-equal sessions hash equal although their backend pid and secret differ; fails_when=
    BackendKeyData is hashed (every boundary would fail) or anything else is dropped from the hash; no_claim=that no
    other per-run random value exists in a Postgres session (SCRAM nonces do: they stay in the hash)."""
    startup = struct.pack('!II', 8 + 4, 196608) + b'\x00\x00\x00\x00'
    rest = msg(b'S', b'server_version\x0016.16\x00') + msg(b'Z', b'I')
    up1 = Upstream([(len(startup), msg(b'R', struct.pack('!I', 0)) + msg(b'K', struct.pack('!II', 1, 2)) + rest)]); up1.start()
    up2 = Upstream([(len(startup), msg(b'R', struct.pack('!I', 0)) + msg(b'K', struct.pack('!II', 777, 888)) + rest)]); up2.start()
    a, b = Proxy(up1.port, 'postgres'), Proxy(up2.port, 'postgres')
    n = len(msg(b'R', struct.pack('!I', 0))) + len(msg(b'K', struct.pack('!II', 1, 2))) + len(rest)
    talk(a.port, [(startup, n)])
    talk(b.port, [(startup, n)])
    ha, hb = a.mark(), b.mark()
    assert len(ha) == 1 and len(hb) == 1
    assert ha[0]['sha256'] == hb[0]['sha256']
    want = hashlib.sha256(msg(b'R', struct.pack('!I', 0)) + rest).hexdigest()
    assert ha[0]['sha256'] == want
    # a changed byte outside 'K' changes the hash
    up3 = Upstream([(len(startup), msg(b'R', struct.pack('!I', 0)) + msg(b'K', struct.pack('!II', 1, 2)) +
                     msg(b'S', b'server_version\x0016.17\x00') + msg(b'Z', b'I'))]); up3.start()
    c = Proxy(up3.port, 'postgres')
    talk(c.port, [(startup, n)])
    assert c.mark()[0]['sha256'] != want


def test_ssl_request_answer_is_hashed_and_relayed():
    """card: protects=a client that asks for SSL first (libpq's default, Prisma's too) is parsed right: the one-byte
    'N' answer is relayed and hashed, and the message stream after it is still parsed; fails_when=the proxy treats 'N'
    as a message type and loses the framing, so 'K' is hashed or the hash covers garbage; no_claim=GSSENC beyond the
    same one-byte answer."""
    sslreq = struct.pack('!II', 8, 80877103)
    startup = struct.pack('!II', 8 + 4, 196608) + b'\x00\x00\x00\x00'
    tail = msg(b'R', struct.pack('!I', 0)) + msg(b'K', struct.pack('!II', 5, 6)) + msg(b'Z', b'I')
    up = Upstream([(8, b'N'), (len(startup), tail)]); up.start()
    px = Proxy(up.port, 'postgres')
    got = talk(px.port, [(sslreq, 1), (startup, 1 + len(tail))])
    assert got == b'N' + tail
    h = px.mark()
    assert h[0]['sha256'] == hashlib.sha256(b'N' + msg(b'R', struct.pack('!I', 0)) + msg(b'Z', b'I')).hexdigest()


def test_intervals_and_connections_are_separate():
    """card: protects=the hash is per connection and per hold interval (a mark closes an interval; a live connection
    keeps its number); fails_when=bytes leak across intervals or connections, so a boundary compares the wrong span;
    no_claim=ordering of connections opened at the same instant (accept order is used)."""
    up = Upstream([(1, b'+OK\r\n'), (1, b'+TWO\r\n')]); up.start()
    px = Proxy(up.port, 'raw')
    c = socket.create_connection(('127.0.0.1', px.port))
    c.sendall(b'a'); assert c.recv(100) == b'+OK\r\n'
    first = px.mark()
    c.sendall(b'b'); assert c.recv(100) == b'+TWO\r\n'
    second = px.mark()
    c.close()
    assert [x['conn'] for x in first] == [1] and [x['conn'] for x in second] == [1]
    assert first[0]['sha256'] == hashlib.sha256(b'+OK\r\n').hexdigest()
    assert second[0]['sha256'] == hashlib.sha256(b'+TWO\r\n').hexdigest()
    assert first[0]['bytes'] == 5 and second[0]['bytes'] == 6
    assert px.mark() == []   # an interval with no bytes from any connection lists nothing


def test_raw_protocol_hashes_every_byte():
    """card: protects=for Redis/Valkey (protocol 'raw') every byte the service sent is hashed; fails_when=a Postgres
    rule ('K' removal) is applied to a non-Postgres stream; no_claim=RESP3 push messages beyond being bytes."""
    payload = b'K\x00\x00\x00\x0cabcdefgh' + b'$3\r\nfoo\r\n'
    up = Upstream([(1, payload)]); up.start()
    px = Proxy(up.port, 'raw')
    assert talk(px.port, [(b'x', len(payload))]) == payload
    assert px.mark()[0]['sha256'] == hashlib.sha256(payload).hexdigest()


def test_unix_socket_upstream(tmp_path):
    """card: protects=the proxy reaches a lane server that listens only on a unix socket, unchanged and hashed;
    fails_when=a unix upstream is refused or altered (the lane servers have no TCP port); no_claim=abstract sockets."""
    path = str(tmp_path / 'up.sock')
    srv = socket.socket(socket.AF_UNIX); srv.bind(path); srv.listen(1)
    def serve():
        c, _ = srv.accept(); c.recv(10); c.sendall(b'+PONG\r\n'); c.close()
    threading.Thread(target=serve, daemon=True).start()
    px = Proxy(0, 'raw')
    px.p.uh = path
    assert talk(px.port, [(b'*1\r\n$4\r\nPING\r\n', 7)]) == b'+PONG\r\n'
    assert px.mark()[0]['sha256'] == hashlib.sha256(b'+PONG\r\n').hexdigest()
