"""The engine proxy per lane and per service (method change M2, block A trip section 5; amendment 20261203).

A byte-transparent TCP relay between the lane's job and the lane's private copy of one service. It runs outside the
job's tree, in the lane's network namespace, listening on the service's job port, so the socket table at a hold shows
the proxy as the port's only owner (R9-2, unchanged). For each connection and each hold interval it hashes the bytes
the service sent to the job:
  - protocol 'postgres': the server stream is parsed into messages and BackendKeyData ('K': the backend pid and
    secret, which differ between any two serial runs) is left out of the hash; everything else is hashed as sent,
    including the one-byte answer to an SSLRequest or GSSENCRequest. The relay itself is unchanged: 'K' is forwarded.
  - protocol 'raw' (Redis/Valkey): every byte is hashed.
`mark()` closes the current interval and returns, for every connection that sent bytes in it, in accept order:
{"conn": n, "sha256": hex, "bytes": n}. A live connection keeps its number across intervals.

An UPSTREAM_HOST that starts with '/' is a unix socket path (UPSTREAM_PORT is then ignored): the lane servers listen
only on a unix socket in the hook's own directory, so the proxy is the only way in.

CLI: python3 svcproxy.py LISTEN_HOST LISTEN_PORT UPSTREAM_HOST UPSTREAM_PORT PROTOCOL CONTROL_SOCKET
The control socket takes one line per request: "mark" answers the interval as JSON; "ping" answers "ok".
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import struct
import sys

NEGOTIATE = (80877103, 80877104)   # SSLRequest, GSSENCRequest: answered by one byte, then the startup message follows


class _Conn:
    __slots__ = ('no', 'h', 'n')

    def __init__(self, no):
        self.no = no; self.h = hashlib.sha256(); self.n = 0

    def add(self, b):
        if b:
            self.h.update(b); self.n += len(b)


class _PgServerStream:
    """The server-to-client side of one Postgres connection: frames messages, hashes all but BackendKeyData."""

    def __init__(self, conn):
        self.conn = conn; self.buf = b''; self.pending_one_byte = 0

    def feed(self, data):
        self.buf += data
        while True:
            if self.pending_one_byte:
                if not self.buf:
                    return
                self.conn.add(self.buf[:1]); self.buf = self.buf[1:]; self.pending_one_byte -= 1
                continue
            if len(self.buf) < 5:
                return
            n = struct.unpack('!I', self.buf[1:5])[0]
            if len(self.buf) < 1 + n:
                return
            m, self.buf = self.buf[:1 + n], self.buf[1 + n:]
            if m[:1] != b'K':
                self.conn.add(m)


class ServiceProxy:
    def __init__(self, listen_host, listen_port, upstream_host, upstream_port, protocol):
        if protocol not in ('postgres', 'raw'):
            raise ValueError('protocol must be postgres or raw: %r' % protocol)
        self.lh, self.lp, self.uh, self.up, self.protocol = listen_host, listen_port, upstream_host, upstream_port, protocol
        self.conns: list[_Conn] = []
        self.seq = 0
        self.server = None
        self.port = None

    async def start(self):
        self.server = await asyncio.start_server(self._handle, self.lh, self.lp)
        self.port = self.server.sockets[0].getsockname()[1]
        return self

    def mark(self):
        out = [{'conn': c.no, 'sha256': c.h.hexdigest(), 'bytes': c.n} for c in self.conns if c.n]
        for c in self.conns:
            c.h = hashlib.sha256(); c.n = 0
        return out

    async def _handle(self, cr, cw):
        self.seq += 1
        conn = _Conn(self.seq); self.conns.append(conn)
        try:
            if self.uh.startswith('/'):     # the lane server's unix socket (it listens on no TCP port)
                ur, uw = await asyncio.open_unix_connection(self.uh)
            else:
                ur, uw = await asyncio.open_connection(self.uh, self.up)
        except OSError:
            cw.close()
            return
        if self.protocol == 'postgres':
            s2c = _PgServerStream(conn)
            first = [True]

            def c2s(d):
                if first[0] and len(d) >= 8 and struct.unpack('!I', d[:4])[0] == 8 and struct.unpack('!I', d[4:8])[0] in NEGOTIATE:
                    s2c.pending_one_byte += 1     # the startup message comes after the answer: still "first" for no one
                else:
                    first[0] = False
            on_server = s2c.feed
        else:
            c2s = None
            on_server = conn.add
        await asyncio.gather(_pipe(cr, uw, c2s), _pipe(ur, cw, on_server))


async def _pipe(reader, writer, on_data):
    try:
        while True:
            d = await reader.read(65536)
            if not d:
                break
            if on_data:
                on_data(d)
            writer.write(d)
            await writer.drain()
    except (ConnectionError, asyncio.CancelledError):
        pass
    finally:
        try:
            if writer.can_write_eof():
                writer.write_eof()
        except (OSError, RuntimeError):
            pass
        try:
            writer.close()
        except Exception:
            pass


async def _main(argv):
    lh, lp, uh, up, protocol, ctl = argv[0], int(argv[1]), argv[2], int(argv[3]), argv[4], argv[5]
    px = await ServiceProxy(lh, lp, uh, up, protocol).start()

    async def control(r, w):
        line = (await r.readline()).decode().strip()
        w.write(((json.dumps(px.mark()) if line == 'mark' else 'ok') + '\n').encode())
        await w.drain(); w.close()
    try:
        os.unlink(ctl)
    except FileNotFoundError:
        pass
    await asyncio.start_unix_server(control, ctl)
    await asyncio.Event().wait()


def mark(control_socket, timeout=5.0):
    """The engine's side of the control socket: close the interval and return its per-connection hashes."""
    import socket
    s = socket.socket(socket.AF_UNIX); s.settimeout(timeout); s.connect(control_socket); s.sendall(b'mark\n')
    return json.loads(s.makefile().readline())


if __name__ == '__main__':
    asyncio.run(_main(sys.argv[1:]))
