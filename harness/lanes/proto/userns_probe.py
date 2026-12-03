"""Hook interface amendment point 8: the services hook's whole cycle run by the job user inside a user namespace.

Run by userns_probe.sh as `fenvix` (no root) inside `unshare --map-root-user --map-users=1:<subuid>:65536
--map-groups=1:<subgid>:65536 --mount --pid --fork`: in-namespace root is fenvix (uid 1002) and in-namespace uid n >= 1 is
the host's <subuid> + n - 1, the mapping rootless Docker uses, so the image's uid 70 is the same host uid in the service
container and in the lane. Steps: job_start (copy, image root), a lane (a network namespace held by a sleeping process),
lane_up, a job query through the proxy, a Valkey read, hold, fingerprints, lane_down. Each step prints OK or the exact
error; the first failing step stops the cycle (the order: "a piece that cannot run there: name it exactly").
"""
import os, subprocess, sys, time, traceback

sys.path.insert(0, os.environ['FENVIX_RUNNER'])
from lanes import services  # noqa: E402

H = services.H
print('identity: uid=%d gid=%d (in the namespace); /proc/self/uid_map: %s' % (os.getuid(), os.getgid(),
      ' | '.join(l.split() and ' '.join(l.split()) for l in open('/proc/self/uid_map'))))
work = os.environ['PROBE_DIR']
hk = services.ServicesHook([services.Service('postgres', 'rlpg', 55432), services.Service('valkey', 'rlvk', 56379)],
                           cache_dir=os.path.join(work, 'cache'))
job = H.JobInfo(project=work, workdir=os.path.join(work, 'work'), state_dir=os.path.join(work, 'state'), env={}, order=['a'], lanes=1)
lane_init = None


def step(name, fn):
    t = time.time()
    try:
        r = fn()
        print('STEP %-34s OK   %6.0f ms  %s' % (name, (time.time() - t) * 1000, '' if r is None else str(r)[:240]))
        return r
    except Exception as e:  # noqa: BLE001  the probe names every failure
        print('STEP %-34s FAIL %6.0f ms  %s: %s' % (name, (time.time() - t) * 1000, type(e).__name__, str(e)[:600]))
        traceback.print_exc(limit=3)
        finish(1)


def finish(code):
    try:
        if lane_init:
            hk.lane_down(lane); lane_init.kill()
    except Exception as e:  # noqa: BLE001
        print('cleanup error:', e)
    print('RESULT: %s' % ('the whole cycle ran as the job user' if code == 0 else 'stopped at the step above'))
    sys.exit(code)


st = step('job_start (copy, image root)', lambda: hk.job_start(job))
if st.one_lane:
    print('STEP job_start one_lane: %s' % st.one_lane); finish(1)
lane_init = subprocess.Popen(['unshare', '-n', 'sh', '-c', 'ip link set lo up; exec sleep 600'])
time.sleep(0.3)
store = os.path.join(work, 'lane1'); os.makedirs(store, exist_ok=True)
lane = H.LaneInfo(n=1, root=os.path.join(store, 'root'), store=store, init_pid=lane_init.pid, uid=1001, gid=1001)
up = step('lane_up (overlays, server, proxy)', lambda: hk.lane_up(job, lane))
if 1 in hk.not_ready:
    print('STEP lane_up not ready: %s' % hk.not_ready[1])
    import glob
    for f in sorted(glob.glob(os.path.join(store, 'services', '*', '*.log'))):
        print('---- %s (last lines)' % f); print(''.join(open(f).readlines()[-12:]))
    finish(1)
step('hold pre', lambda: hk.hold(lane, 'pre'))
q = lambda sql: subprocess.run(['nsenter', '--net', '-t', str(lane_init.pid), 'psql', 'postgresql://app:pw@127.0.0.1:55432/appdb',
                                '-qAtX', '-v', 'ON_ERROR_STOP=1', '-c', sql], capture_output=True, text=True, check=True).stdout.strip()
step('job query through the proxy', lambda: q('select v from t order by id'))
step('job write in the lane', lambda: q("insert into t (v) values ('lane') returning id"))
code = ("import sys; sys.path.insert(0, %r); from lanes import valkeyfp; c = valkeyfp.Client('127.0.0.1', 56379); print(c.call('GET', 'setup'))"
        % os.environ['FENVIX_RUNNER'])
step('job Valkey read through the proxy', lambda: subprocess.run(['nsenter', '--net', '-t', str(lane_init.pid), sys.executable, '-c', code],
                                                                    capture_output=True, text=True, check=True).stdout.strip())
step('hold reset (byte hashes)', lambda: (hk.hold(lane, 'reset'), hk.byte_hashes(lane, 'reset'))[1])
step('fingerprints', lambda: hk.fingerprints(lane))
step('server and copy owners (host view of uid 70)', lambda: open('/proc/%d/status' % next(iter(hk.server_pids(lane)))).read().split('Uid:')[1].split('\n')[0].strip())
step('lane_down', lambda: hk.lane_down(lane))
lane_init.kill(); lane_init = None
finish(0)
