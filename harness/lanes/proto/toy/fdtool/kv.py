# kv.py server PORT | helper PORT DIR : CL-A3's toy services (fx39, fx40; toy/mk.py).
# server: a key-value service on 127.0.0.1:PORT, started in the prelude ("SET k v" -> "OK", "GET k" -> v; k starts as
#   "prelude"). In each lane the prelude starts its own copy, so lane 2 never sees what lane 1 set.
# helper: lane-persistent, started in the prelude. When DIR/connect appears it connects to 127.0.0.1:PORT and keeps the
#   socket, then writes DIR/connected. When DIR/get appears it uses the kept socket and writes the answer to DIR/val:
#   for a key-value peer "GET k"; for a database peer (fx40, PORT is the lane database) Postgres's SSLRequest, whose
#   one-byte answer is written. The file that asks makes no connect. Both exit after 600 s.
import os, socket, sys, threading, time
mode, port = sys.argv[1], int(sys.argv[2])
threading.Timer(600, lambda: os._exit(0)).start()
if mode == 'server':
    data = {'k': 'prelude'}
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(('127.0.0.1', port)); s.listen(16)
    def serve(c):
        f = c.makefile('rwb', buffering=0)
        for line in f:
            p = line.decode().split(' ', 2)
            if p[0] == 'SET': data[p[1]] = p[2].rstrip('\n'); f.write(b'OK\n')
            elif p[0] == 'GET': f.write((data.get(p[1].rstrip('\n'), '') + '\n').encode())
    while True:
        c, _ = s.accept(); threading.Thread(target=serve, args=(c,), daemon=True).start()
else:
    d = sys.argv[3]; kv = mode == 'helper'; sk = None
    while True:
        if sk is None and os.path.exists(d + '/connect'):
            sk = socket.create_connection(('127.0.0.1', port)); open(d + '/connected', 'w').write('ok')
        if sk is not None and os.path.exists(d + '/get'):
            os.unlink(d + '/get')
            if kv: sk.sendall(b'GET k\n'); v = sk.recv(4096).decode().rstrip('\n')
            else: sk.sendall(b'\x00\x00\x00\x08\x04\xd2\x16\x2f'); v = sk.recv(1).decode()
            open(d + '/val.tmp', 'w').write(v); os.rename(d + '/val.tmp', d + '/val')
        time.sleep(0.02)
