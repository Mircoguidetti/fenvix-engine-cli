"""hookd.py SOCKET CONTAINER PORT : the real services hook (runner/lanes/services.py) for the probe lane builder, in
place of r2's DBSIM stand-in (order step 1 item 7: "r2/run_lane.sh with DBSIM replaced by your lane_up, and
N/fp-<hold>.txt written by your fingerprint").

Runs on the host as the engine would (outside every lane, its own mount namespace = the engine's): job_start once on
the job's Postgres service, then one line per request on SOCKET:
  up <lane> <host pid of a process in the lane's network namespace> <lane store>  -> lane_up, answers JSON
  hold <lane> <hold id> <fp file>  -> hold, then the Postgres fingerprint digest written to <fp file> as "pg <digest>"
  down <lane>  -> lane_down;   quit -> exits
The lane servers and proxies are children of this daemon: outside the lane's pid namespace and the job's tree.
"""
import json, os, socket, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'runner'))
from lanes import services  # noqa: E402

H = services.H
sock, container, port = sys.argv[1], sys.argv[2], int(sys.argv[3])
hk = services.ServicesHook([services.Service('postgres', container, port)], cache_dir='/lanes/svc-cache')
job = H.JobInfo(project='/', workdir='/lanes/hookd', state_dir='/lanes/hookd/state', env={}, order=[], lanes=2)
st = hk.job_start(job)
print('job_start', st, flush=True)
lanes = {}
try: os.unlink(sock)
except FileNotFoundError: pass
srv = socket.socket(socket.AF_UNIX); srv.bind(sock); srv.listen(8)
while True:
    c, _ = srv.accept()
    line = c.makefile().readline().split()
    out = {}
    try:
        if line[0] == 'up':
            n, pid, store = int(line[1]), int(line[2]), line[3]
            lanes[n] = H.LaneInfo(n=n, root=store + '/root', store=store, init_pid=pid, uid=1001, gid=1001)
            up = hk.lane_up(job, lanes[n])
            out = {'pids': sorted(up.pids), 'paths': sorted(up.paths), 'not_ready': hk.not_ready.get(n), 'one_lane': st.one_lane}
        elif line[0] == 'hold':
            n, hid, fpf = int(line[1]), line[2], line[3]
            r = hk.hold(lanes[n], hid)
            fps = hk.fingerprints(lanes[n])
            with open(fpf, 'w') as f:
                f.write(''.join('%s %s\n' % kv for kv in sorted(fps.items())))
            out = {'leak': r.leak, 'fail_closed': r.fail_closed, 'one_lane': r.one_lane, 'bytes': hk.byte_hashes(lanes[n], hid)}
        elif line[0] == 'down':
            hk.lane_down(lanes[int(line[1])]); out = {'down': True}
        elif line[0] == 'quit':
            c.sendall(b'{}\n'); c.close(); break
    except Exception as e:  # noqa: BLE001  reported to the lane script, which records it
        out = {'error': '%s: %s' % (type(e).__name__, e)}
    c.sendall((json.dumps(out) + '\n').encode()); c.close()
