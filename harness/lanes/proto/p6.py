"""Probe P6 (block A trip section 7; amendment 20261203, database session): a per-lane Valkey copy and its fingerprint
on the Redis files of rekey shard 1, through the services hook (runner/lanes/services.py).

After the job's setup steps (rekey_setup.sh), the hook copies the job's Postgres (pgsvc) and Valkey (rdsvc) services.
Each Redis file runs in a lane of its own: a fresh network namespace, the hook's private Postgres and Valkey behind the
proxy on 5432 and 6379, the step's own environment, the file through vrun.mjs with no holds (the lane has no overlay
root: the lanes run one after the other on the job's checkout, so no two lanes share it at once). Each file's results
are compared test by test with the 3 serial runs of step 0; the hook's byte hashes (pre and end) and fingerprints at
the end are written per file.

Fixed outcome (trip section 7): a Redis file still different from serial: Redis stays a door (WJ), reported.
Usage: python3 p6.py OUT SERIAL_DIR... (run as root after `rekey_setup.sh all`).
"""
import json, os, subprocess, sys, time

H = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(H)))
sys.path.insert(0, os.path.join(ROOT, 'runner'))
from lanes import services  # noqa: E402

FILES = ['test/analytics-cache.test.ts', 'test/auth-email-recipient-cap.test.ts', 'test/error-contract.test.ts',
         'test/operator-sign-in-failure-events.test.ts', 'test/organization-role-cache-pubsub.test.ts',
         'test/redis-stalled.test.ts', 'test/webhook-endpoint-isolation.test.ts']
W = '/home/runner/work/rekey/rekey'


def jobenv():
    out = subprocess.run(['bash', '-c', '. %s/rekey_env.sh; echo "$JOBENV"' % H], capture_output=True, text=True).stdout.split()
    return out


def load(path):
    res = {}
    for f in json.load(open(path))['testResults']:
        name = f['name'].split('/apps/api/', 1)[-1]
        for t in f['assertionResults']:
            res[(name, ' > '.join(t['ancestorTitles'] + [t['title']]))] = t['status']
    return res


def main():
    out, serial = sys.argv[1], sys.argv[2:]
    os.makedirs(out, exist_ok=True); os.chmod(out, 0o777)
    ser = [load(s + '/results.json') for s in serial]
    H_ = services.H
    hk = services.ServicesHook([services.Service('postgres', 'pgsvc', 5432, 'rekey', 'rekey', 'rekey'),
                                services.Service('valkey', 'rdsvc', 6379)], cache_dir='/lanes/svc-cache')
    job = H_.JobInfo(project=W, workdir=os.path.join(out, 'work'), state_dir=os.path.join(out, 'state'), env={}, order=FILES, lanes=len(FILES))
    t = time.time(); st = hk.job_start(job)
    print('job_start: %.1f s, one_lane=%s, ports=%s' % (time.time() - t, st.one_lane, sorted(st.ports)))
    if st.one_lane:
        sys.exit(1)
    rows = []
    for i, f in enumerate(FILES, 1):
        init = subprocess.Popen(['unshare', '-n', 'sh', '-c', 'ip link set lo up; exec sleep 3600'])
        time.sleep(0.2)
        store = os.path.join(out, 'lane%d' % i); os.makedirs(store, exist_ok=True)
        lane = H_.LaneInfo(n=i, root=os.path.join(store, 'root'), store=store, init_pid=init.pid, uid=1001, gid=1001)
        try:
            t = time.time(); up = hk.lane_up(job, lane); tu = time.time() - t
            pre = hk.hold(lane, 'pre')
            rj = os.path.join(out, 'lane%d.json' % i)
            cmd = ['nsenter', '--net', '-t', str(init.pid), 'setpriv', '--reuid=1001', '--regid=1001', '--init-groups', 'env', '-i',
                   *jobenv(), 'sh', '-c', 'cd %s/apps/api && node %s/vrun.mjs run %s --reporter=default --reporter=json --outputFile.json=%s'
                   % (W, H, f, rj)]
            t = time.time(); r = subprocess.run(cmd, capture_output=True, text=True); tr = time.time() - t
            open(os.path.join(out, 'lane%d.log' % i), 'w').write(r.stdout + r.stderr)
            end = hk.hold(lane, 'f')
            fps = hk.fingerprints(lane)
            res = load(rj) if os.path.exists(rj) else {}
            diffs = []
            for k in sorted(k for k in set().union(*ser) if k[0] == f):
                ref = {s.get(k) for s in ser}
                if len(ref) == 1 and res.get(k) != ser[0][k]:
                    diffs.append((k[1], ser[0][k], res.get(k)))
            rows.append({'file': f, 'lane_up_s': round(tu, 2), 'run_s': round(tr, 1), 'exit': r.returncode, 'tests': sum(1 for k in res if k[0] == f),
                         'differences': diffs, 'pre_hold': [pre.one_lane, pre.fail_closed], 'end_hold': [end.one_lane, end.fail_closed],
                         'byte_hashes_end': hk.byte_hashes(lane, 'f'), 'fingerprints_end': fps, 'proxy_pids': sorted(up.pids)})
            print('%-48s tests %3d differences %d (lane_up %.2f s, run %.1f s, exit %d)' % (f, rows[-1]['tests'], len(diffs), tu, tr, r.returncode))
            for d in diffs:
                print('    DIFF %s | serial %s | lane %s' % d)
        finally:
            hk.lane_down(lane)
            init.kill(); init.wait()
    json.dump(rows, open(os.path.join(out, 'p6.json'), 'w'), indent=1)
    total = sum(len(r['differences']) for r in rows)
    print('P6: %d files, %d tests, %d differences -> %s' % (len(rows), sum(r['tests'] for r in rows), total,
          'Redis copies hold on these files' if total == 0 else 'a Redis file still differs: Redis stays a door (WJ)'))


if __name__ == '__main__':
    main()
