# fdsrv.py : the lane-persistent helper of the cross-lane fix fixtures (toy fx20). Started detached by the toy's
# globalSetup (TOYFIX=fx20), in the prelude: it creates /tmp/x and /tmp/tool (a copy of /bin/true), opens both, and
# serves them by SCM_RIGHTS on /tmp/fdsrv.sock ("x" or "tool"), so a test receives an fd it never opened by path.
import os, shutil, socket
open('/tmp/x', 'a').close(); shutil.copy('/bin/true', '/tmp/tool'); os.chmod('/tmp/tool', 0o755)
fds = {'x': os.open('/tmp/x', os.O_RDONLY), 'tool': os.open('/tmp/tool', os.O_RDONLY)}
try: os.unlink('/tmp/fdsrv.sock')
except FileNotFoundError: pass
s = socket.socket(socket.AF_UNIX); s.bind('/tmp/fdsrv.sock'); s.listen(16)
while True:
    c, _ = s.accept(); w = c.recv(16).decode()
    socket.send_fds(c, [b'.'], [fds.get(w, fds['x'])]); c.close()
