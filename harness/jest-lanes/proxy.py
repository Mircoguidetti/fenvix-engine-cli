# Copied from claude/m0-lanes harness/lanes/proto/proxy.py for block J (J-4). One change (Amendment 1, C1): each
# connection also records the one-byte answers to its SSLRequest/GSSENCRequest ('N', 'S', 'G'), returned by "mark" as a
# fifth field, so an 'S' (TLS: random bytes) is named, not only hashed.
#
# Block J, J-9 (Amendment 5, C4): with PROXY_C2S=1 each connection also records the ordered list of statement texts
# the JOB sends (the client side), parameters left out: a simple Query's text, and at every Bind the text of the
# prepared statement it names (the unnamed one = the last unnamed Parse), so a statement prepared once and executed
# many times counts at every execution. "mark" then returns two more fields per connection: the sha256 of those texts
# (joined by NUL) and their number. Without PROXY_C2S the output is as before.
#
# proxy.py LISTEN_PORT UPSTREAM_PORT CONTROL_SOCKET : the engine proxy of one lane's Postgres (trip section 5, M2), a
# prototype stand-in for the database session's piece. Byte-transparent TCP relay on 127.0.0.1:LISTEN_PORT to
# 127.0.0.1:UPSTREAM_PORT, outside the job's tree. It hashes, per connection and per hold interval, the bytes the server
# sent to the job, minus Postgres BackendKeyData ('K': backend pid and secret, which differ between any two serial
# runs). The SSLRequest/GSSENCRequest answer (one byte) is hashed as it is.
# Control (a unix socket, one line per request): "mark" closes the current interval and answers it as JSON
# [[conn_no, sha256_hex, bytes, diag_sha256_hex], ...] for every connection that sent bytes in it, in accept order;
# "ping" answers ok. sha256_hex is the method's hash (minus BackendKeyData; the SCRAM/md5 random fields canonicalised,
# canon() below, hook interface amendment section 7). diag_sha256_hex also leaves out the
# SCRAM exchange ('R' messages of type 10, 11, 12: the server nonce and signature are random per connection): a
# DIAGNOSTIC for the Step 1 report, not the method (removing them would be an exemption nobody has decided).
import asyncio, hashlib, json, os, re, struct, sys

LP, UP, CTL = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
C2S = os.environ.get('PROXY_C2S') == '1'
conns = []          # [no, hasher, nbytes] of the current interval, per connection
seq = 0

def canon(msg):
    """Hook interface amendment section 7: in the authentication exchange only, the values the protocol makes random on
    every connection are replaced by a fixed placeholder of the same length: AuthenticationSASLContinue (R 11) the nonce
    and the salt (r=, s=; the iteration count i= stays), AuthenticationSASLFinal (R 12) the server signature (v=),
    AuthenticationMD5Password (R 5) the 4-byte salt. The message types, the mechanism list (R 10), AuthenticationOk, any
    ErrorResponse and every byte after authentication stay as sent."""
    if msg[:1] != b'R' or len(msg) < 9: return msg
    k = struct.unpack('!I', msg[5:9])[0]
    if k == 5 and len(msg) == 13: return msg[:9] + b'\0\0\0\0'
    if k in (11, 12):
        body = re.sub(rb'(^|,)(r|s|v)=([^,]*)', lambda m: m.group(1) + m.group(2) + b'=' + b'x' * len(m.group(3)), msg[9:])
        return msg[:9] + body
    return msg

class Server2Client:
    """Parses the server's stream into messages, drops 'K', feeds the rest to the connection's current hasher."""
    def __init__(self, rec):
        self.rec = rec; self.buf = b''; self.pending_neg = 0
    def feed(self, data):
        self.buf += data
        while True:
            if self.pending_neg:
                if not self.buf: return
                self.rec[4] += self.buf[:1].decode('latin-1'); self.hash(self.buf[:1]); self.rec[3].update(self.buf[:1]); self.buf = self.buf[1:]; self.pending_neg -= 1; continue
            if len(self.buf) < 5: return
            t = self.buf[:1]; n = struct.unpack('!I', self.buf[1:5])[0]
            if len(self.buf) < 1 + n: return
            msg, self.buf = self.buf[:1 + n], self.buf[1 + n:]
            if t != b'K':
                self.hash(canon(msg))
                if not (t == b'R' and len(msg) >= 9 and struct.unpack('!I', msg[5:9])[0] in (10, 11, 12)): self.rec[3].update(msg)
    def hash(self, b, diag=True):
        self.rec[1].update(b); self.rec[2] += len(b)

async def pipe(reader, writer, on_data=None):
    try:
        while True:
            d = await reader.read(65536)
            if not d: break
            if on_data: on_data(d)
            writer.write(d); await writer.drain()
    except (ConnectionError, asyncio.CancelledError):
        pass
    finally:
        try: writer.close()
        except Exception: pass

async def handle(cr, cw):
    global seq
    seq += 1; rec = [seq, hashlib.sha256(), 0, hashlib.sha256(), '', hashlib.sha256(), 0]; conns.append(rec)
    try: ur, uw = await asyncio.open_connection('127.0.0.1', UP)
    except OSError:
        cw.close(); return
    s2c = Server2Client(rec)
    first = [True]
    cs = {'buf': b'', 'startup': True, 'stmts': {}}
    def stmt(text):
        rec[5].update(text + b'\0'); rec[6] += 1
    def c2s_messages(d):
        # the frontend stream after the startup packet: type byte + int32 length (length includes itself)
        cs['buf'] += d
        b = cs['buf']
        while True:
            if cs['startup']:
                if len(b) < 4: break
                n = struct.unpack('!I', b[:4])[0]
                if len(b) < n: break
                code = struct.unpack('!I', b[4:8])[0] if n >= 8 else 0
                b = b[n:]
                if code not in (80877103, 80877104): cs['startup'] = False   # SSL/GSS request: the real startup follows
                continue
            if len(b) < 5: break
            t = b[:1]; n = struct.unpack('!I', b[1:5])[0]
            if len(b) < 1 + n: break
            body, b = b[5:1 + n], b[1 + n:]
            if t == b'Q':
                stmt(body.split(b'\0', 1)[0])
            elif t == b'P':
                name, rest = body.split(b'\0', 1)
                cs['stmts'][name] = rest.split(b'\0', 1)[0]
            elif t == b'B':
                portal, rest = body.split(b'\0', 1)
                name = rest.split(b'\0', 1)[0]
                stmt(cs['stmts'].get(name, b'<unknown prepared statement>'))
        cs['buf'] = b
    def c2s(d):   # an SSLRequest (80877103) or GSSENCRequest (80877104) as the first message: one-byte answer follows
        if first[0] and len(d) >= 8 and struct.unpack('!I', d[:4])[0] == 8 and struct.unpack('!I', d[4:8])[0] in (80877103, 80877104):
            s2c.pending_neg += 1          # the client sends its startup message after the answer: it is not first
        else:
            first[0] = False
        if C2S:
            try: c2s_messages(d)
            except Exception: rec[6] = -1   # unparseable: the count says so, and C4 fails for the file
    await asyncio.gather(pipe(cr, uw, c2s), pipe(ur, cw, s2c.feed))

async def control(r, w):
    global conns
    line = (await r.readline()).decode().strip()
    if line == 'mark':
        if C2S:
            out = [[c[0], c[1].hexdigest(), c[2], c[3].hexdigest(), c[4], c[5].hexdigest(), c[6]] for c in conns if c[2] or c[6]]
        else:
            out = [[c[0], c[1].hexdigest(), c[2], c[3].hexdigest(), c[4]] for c in conns if c[2]]
        for c in conns: c[1] = hashlib.sha256(); c[2] = 0; c[3] = hashlib.sha256(); c[5] = hashlib.sha256(); c[6] = 0 if c[6] != -1 else -1   # live connections keep their number, a new interval starts
        w.write((json.dumps(out) + '\n').encode())
    else:
        w.write(b'ok\n')
    await w.drain(); w.close()

async def main():
    try: os.unlink(CTL)
    except FileNotFoundError: pass
    await asyncio.start_server(handle, '127.0.0.1', LP)
    await asyncio.start_unix_server(control, CTL)
    await asyncio.Event().wait()

asyncio.run(main())
