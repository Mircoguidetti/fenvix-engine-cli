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


# ---- hook interface amendment point 7: SCRAM and md5, the protocol-random fields canonicalised

def startup_msg():
    return struct.pack('!II', 8 + 4, 196608) + b'\x00\x00\x00\x00'


def sasl_initial(cnonce):
    data = b'n,,n=,r=' + cnonce
    body = b'SCRAM-SHA-256\x00' + struct.pack('!I', len(data)) + data
    return b'p' + struct.pack('!I', len(body) + 4) + body


def sasl_response(proof=b'c=biws,r=x,p=proof'):
    return b'p' + struct.pack('!I', len(proof) + 4) + proof


def scram_script(cnonce, snonce, salt=b'c2FsdHNhbHRzYWx0', iters=4096, sig=b'c2lnbmF0dXJlc2lnbmF0dXJlc2lnbmF0dXJlc2lnbmE=', refuse=False):
    first = msg(b'R', struct.pack('!I', 10) + b'SCRAM-SHA-256\x00\x00')
    cont = msg(b'R', struct.pack('!I', 11) + b'r=' + cnonce + snonce + b',s=' + salt + b',i=' + str(iters).encode())
    if refuse:
        tail = msg(b'E', b'SFATAL\x00C28P01\x00Mpassword authentication failed for user "app"\x00\x00')
    else:
        tail = msg(b'R', struct.pack('!I', 12) + b'v=' + sig) + msg(b'R', struct.pack('!I', 0)) + \
            msg(b'K', struct.pack('!II', 7, 8)) + msg(b'Z', b'I')
    return first, cont, tail


def run_scram(cnonce, snonce, **kw):
    first, cont, tail = scram_script(cnonce, snonce, **kw)
    a, b, c = startup_msg(), sasl_initial(cnonce), sasl_response()
    up = Upstream([(len(a), first), (len(b), cont), (len(c), tail)]); up.start()
    px = Proxy(up.port, 'postgres')
    got = talk(px.port, [(a, len(first)), (b, len(first) + len(cont)), (c, len(first) + len(cont) + len(tail))])
    assert got == first + cont + tail          # relayed unchanged: only the HASH is canonicalised
    return px.mark()[0]['sha256']


def test_two_equal_scram_sessions_hash_equal():
    """card: protects=two SCRAM sessions that differ only in the protocol-random fields (client and server nonce, salt,
    server signature) hash equal (point 7), while the bytes the client receives are unchanged; fails_when=a random
    field stays in the hash (every boundary on GitHub's default image fails) or the relay is altered; no_claim=that the
    client nonce echo is the amendment's literal text (it names the server part only; the echo is replaced only when it
    equals what the client sent: REPORT-DB)."""
    h1 = run_scram(b'clientnonceAAAAAAAAAAAAA', b'servernonce111111111111111', salt=b'c2FsdDE=', sig=b'c2lnMQ==')
    h2 = run_scram(b'clientnonceBBBBBBBBBBBBB', b'servernonce222222222222222', salt=b'c2FsdDI=', sig=b'c2lnMg==')
    assert h1 == h2


def test_scram_refused_versus_accepted_differ():
    """card: protects=the outcome of authentication stays in the hash: a session whose password is refused hashes
    differently from one where it is accepted, everything random being equal (point 7's must-fail case); fails_when=the
    canonicalisation hides the outcome, so a boundary holds across a refusal; no_claim=other error codes (any
    ErrorResponse is hashed as sent)."""
    ok = run_scram(b'clientnonceAAAAAAAAAAAAA', b'servernonce111111111111111')
    bad = run_scram(b'clientnonceAAAAAAAAAAAAA', b'servernonce111111111111111', refuse=True)
    assert ok != bad


def test_scram_iteration_count_stays_hashed():
    """card: protects=the iteration count is not canonicalised (point 7); fails_when=a changed iteration count hashes
    equal; no_claim=the mechanism list (hashed as sent, type 10)."""
    assert run_scram(b'clientnonceAAAAAAAAAAAAA', b'servernonce111111111111111', iters=4096) != \
        run_scram(b'clientnonceAAAAAAAAAAAAA', b'servernonce111111111111111', iters=8192)


def test_scram_echo_that_is_not_the_clients_nonce_stays_hashed():
    """card: protects=the client-nonce part of the server's first message is replaced only when it is exactly what the
    client sent; a server that echoes something else is hashed as sent (fail-closed); fails_when=any r= prefix is
    replaced; no_claim=none."""
    first, cont, tail = scram_script(b'clientnonceAAAAAAAAAAAAA', b'srv')
    a, b, c = startup_msg(), sasl_initial(b'clientnonceZZZZZZZZZZZZZ'), sasl_response()
    def go(cn):
        up = Upstream([(len(a), first), (len(sasl_initial(cn)), cont), (len(c), tail)]); up.start()
        px = Proxy(up.port, 'postgres')
        talk(px.port, [(a, len(first)), (sasl_initial(cn), len(first) + len(cont)), (c, len(first) + len(cont) + len(tail))])
        return px.mark()[0]['sha256']
    assert go(b'clientnonceAAAAAAAAAAAAA') != go(b'clientnonceZZZZZZZZZZZZZ')


def run_md5(salt, refuse=False):
    a = startup_msg()
    first = msg(b'R', struct.pack('!I', 5) + salt)
    pw = b'p' + struct.pack('!I', 4 + 36) + b'md5' + b'0' * 32 + b'\x00'
    tail = msg(b'E', b'SFATAL\x00C28P01\x00Mpassword authentication failed\x00\x00') if refuse else msg(b'R', struct.pack('!I', 0)) + msg(b'Z', b'I')
    up = Upstream([(len(a), first), (len(pw), tail)]); up.start()
    px = Proxy(up.port, 'postgres')
    assert talk(px.port, [(a, len(first)), (pw, len(first) + len(tail))]) == first + tail
    return px.mark()[0]['sha256']


def test_md5_salt_canonicalised_outcome_kept():
    """card: protects=md5's 4-byte salt (R type 5) is canonicalised, so two equal md5 sessions hash equal, and a refused
    one still hashes differently (point 7); fails_when=the salt stays hashed or the outcome is hidden; no_claim=none."""
    assert run_md5(b'\x01\x02\x03\x04') == run_md5(b'\xaa\xbb\xcc\xdd')
    assert run_md5(b'\x01\x02\x03\x04') != run_md5(b'\x01\x02\x03\x04', refuse=True)
