"""The services hook: a private copy of each job service per lane, behind the engine proxy.

Method change M2 (new-brain main-eng-review-block-a-step1-trip-20261203.md section 5; amendment
specs/20261203-method-change-amendment.md, database session), behind the hook interface `runner/lanes/hooks.py`
(claude/m0-lanes f7564d666, unchanged).

job_start (after the setup steps, before any lane): for every service, the copy and the image root.
  - Postgres (D1): `docker exec -u postgres <c> pg_basebackup -U <user> -D <dir> -X stream -c fast`, `docker cp`, the
    image's postgres uid/gid, mode 700.
  - Redis/Valkey (M2, probe P6): `docker exec <c> valkey-cli SAVE` (or redis-cli), `docker cp` of dump.rdb.
  - The image's root filesystem: `docker create` + `docker export`, once per image id, cached.
  - Any failure: HookStart.one_lane with the reason (the job runs in one lane). ports = the services' job ports.
lane_up: per service, in this (the engine's) mount namespace and under the lane store, never inside the lane root: an
  overlay of the image root and one of the copy; the image's own server, as the image's user, in the lane's network
  namespace (`nsenter --net -t <init_pid>`, never --mount), listening on NO TCP port: only on a unix socket in its
  private directory. Then the engine proxy (svcproxy.py) in the lane's network namespace on 127.0.0.1:<job port>,
  relaying to that socket. LaneUp.pids = the proxies (the only owners of the hook ports); LaneUp.paths = the services'
  directories. A server or proxy not ready within 10 s: the pre hold returns one_lane (fail-closed).
hold: closes each proxy's hash interval and records, per service and per connection, the hash of the bytes the
  service sent to the job since the previous hold (Postgres BackendKeyData left out). No fingerprint per hold (M2
  drops D2's per-hold machinery).
fingerprints(lane): the services' fingerprints now (Postgres plain and canon, pgfp.py; Valkey, valkeyfp.py), for the
  boundary check; byte_hashes(lane, hold): what hold recorded. These two are additions next to the contract, which is
  unchanged.
verdicts: empty (D2's cross-lane writer rule is dropped).
lane_down: stops the servers and proxies, unmounts, removes the service directories.

Needs root on the host: mount (overlay, proc, tmpfs, bind), chroot, nsenter, chown to the image's uid, and starting
the server as root before it drops to the image's user. A rootless Docker daemon is not exercised here.
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(_HERE))
import importlib.util as _ilu  # noqa: E402

_spec = _ilu.spec_from_file_location('lanes_hooks', os.path.join(_HERE, 'hooks.py'))
if 'lanes_hooks' in sys.modules:
    H = sys.modules['lanes_hooks']
else:
    H = _ilu.module_from_spec(_spec); sys.modules['lanes_hooks'] = H; _spec.loader.exec_module(H)

from lanes import pgfp, svcproxy, valkeyfp  # noqa: E402

READY_S = 10.0
DATADIR = {'postgres': '/var/lib/postgresql/data', 'valkey': '/data'}
OS_USER = {'postgres': 'postgres', 'valkey': None}   # valkey: the image's valkey or redis user, found in the image


@dataclass
class Service:
    kind: str               # 'postgres' or 'valkey' (Redis images too)
    container: str          # the job's service container
    port: int               # the job's port for it
    user: str | None = None         # Postgres: the service's superuser (POSTGRES_USER)
    password: str | None = None
    database: str | None = None     # Postgres: the job's database (POSTGRES_DB)

    @property
    def key(self):
        return '%s:%d' % (self.kind, self.port)


def _after(args, names):
    """The server's own arguments from the container's process arguments: what follows the server binary's name
    (an entrypoint wrapper such as `tini -- docker-entrypoint.sh` comes before it); none if the name is absent."""
    for i, a in enumerate(args):
        if os.path.basename(a) in names:
            return args[i + 1:]
    return []


def _run(args, **k):
    return subprocess.run(args, capture_output=True, text=True, **k)


def _ok(args, what, **k):
    r = _run(args, **k)
    if r.returncode != 0:
        raise RuntimeError('%s: %s' % (what, (r.stderr or r.stdout).strip()[:300]))
    return r.stdout


class ServicesHook:
    name = 'services'

    def __init__(self, services: list[Service], cache_dir: str):
        self.services = services
        self.cache = cache_dir
        self.copies = {}        # key -> {'base': dir, 'img': root, 'uid': n, 'gid': n, 'args': [...], 'run_as': ...}
        self.lanes = {}         # lane n -> {key: {...}}
        self.hashes = {}        # (lane n, hold) -> {key: [...]}
        self.not_ready = {}     # lane n -> reason

    # ---- job start
    def job_start(self, job):
        work = os.path.join(job.workdir, 'services')
        try:
            os.makedirs(work, exist_ok=True)
            for s in self.services:
                if s.kind not in DATADIR:
                    return H.HookStart(one_lane='service %s: kind %s has no copy (it would be a door)' % (s.key, s.kind))
                self.copies[s.key] = self._copy(s, os.path.join(work, s.key.replace(':', '-')))
        except (RuntimeError, OSError, ValueError) as e:
            return H.HookStart(one_lane='service copy failed: %s' % e)
        return H.HookStart(ports={s.port for s in self.services})

    def _image(self, container):
        image_id = _ok(['docker', 'inspect', '-f', '{{.Image}}', container], 'docker inspect %s' % container).strip()
        root = os.path.join(self.cache, 'img-' + image_id.replace(':', '-')[:40])
        if not os.path.isdir(os.path.join(root, 'usr')):
            tmp = root + '.part'; shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
            cid = _ok(['docker', 'create', image_id], 'docker create').strip()
            try:
                ex = subprocess.Popen(['docker', 'export', cid], stdout=subprocess.PIPE)
                tar = subprocess.run(['tar', '-C', tmp, '-xpf', '-', '--numeric-owner'], stdin=ex.stdout, capture_output=True)
                ex.wait()
                if ex.returncode or tar.returncode:
                    raise RuntimeError('docker export %s: %s' % (image_id, tar.stderr.decode(errors='replace')[:300]))
            finally:
                _run(['docker', 'rm', cid])
            shutil.rmtree(root, ignore_errors=True); os.rename(tmp, root)
        return image_id, root

    def _copy(self, s, d):
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        image_id, root = self._image(s.container)
        info = json.loads(_ok(['docker', 'inspect', s.container], 'docker inspect')) [0]
        args = list(info['Args'] or [])
        if s.kind == 'postgres':
            uid, gid = self._ids(root, 'postgres')
            _ok(['docker', 'exec', '-u', 'postgres', s.container, 'sh', '-c',
                 'rm -rf /tmp/fenvix-base && pg_basebackup -U "$1" -D /tmp/fenvix-base -X stream -c fast', 'sh', s.user],
                'pg_basebackup in %s' % s.container)
            _ok(['docker', 'cp', '-q', s.container + ':/tmp/fenvix-base', os.path.join(d, 'base')], 'docker cp')
            _run(['docker', 'exec', s.container, 'rm', '-rf', '/tmp/fenvix-base'])
            base = os.path.join(d, 'base')
            _ok(['chown', '-R', '%d:%d' % (uid, gid), base], 'chown'); os.chmod(base, 0o700)
            args = _after(args, ('postgres',))
            run_as = 'postgres'
        else:
            user = 'valkey' if self._has_user(root, 'valkey') else 'redis'
            uid, gid = self._ids(root, user)
            cli = 'valkey-cli' if os.path.exists(os.path.join(root, 'usr/local/bin/valkey-cli')) else 'redis-cli'
            out = _ok(['docker', 'exec', s.container, cli, 'SAVE'], '%s SAVE in %s' % (cli, s.container))
            if 'OK' not in out:
                raise RuntimeError('%s SAVE: %s' % (cli, out.strip()))
            ddir = _ok(['docker', 'exec', s.container, cli, 'CONFIG', 'GET', 'dir'], 'CONFIG GET dir').split()[-1]
            dbf = _ok(['docker', 'exec', s.container, cli, 'CONFIG', 'GET', 'dbfilename'], 'CONFIG GET dbfilename').split()[-1]
            base = os.path.join(d, 'base'); os.makedirs(base)
            _ok(['docker', 'cp', '-q', '%s:%s/%s' % (s.container, ddir, dbf), os.path.join(base, 'dump.rdb')], 'docker cp')
            _ok(['chown', '-R', '%d:%d' % (uid, gid), base], 'chown')
            args = _after(args, ('valkey-server', 'redis-server'))
            run_as = user
        return {'base': base, 'img': root, 'image': image_id, 'uid': uid, 'gid': gid, 'args': args, 'run_as': run_as}

    def _has_user(self, root, name):
        try:
            return any(l.split(':')[0] == name for l in open(os.path.join(root, 'etc/passwd')))
        except OSError:
            return False

    def _ids(self, root, name):
        for l in open(os.path.join(root, 'etc/passwd')):
            f = l.split(':')
            if f[0] == name:
                return int(f[2]), int(f[3])
        raise RuntimeError('no user %s in the image' % name)

    # ---- lanes
    def _dir(self, lane, s):
        return os.path.join(lane.store, 'services', s.key.replace(':', '-'))

    def lane_up(self, job, lane):
        self.lanes[lane.n] = {}
        pids, paths = set(), set()
        try:
            for s in self.services:
                st = self._lane_service(lane, s)
                self.lanes[lane.n][s.key] = st
                pids.add(st['proxy'].pid); paths.add(st['dir'])
        except (RuntimeError, OSError) as e:
            self.not_ready[lane.n] = 'service not ready in lane %d: %s' % (lane.n, e)
        return H.LaneUp(pids=pids, paths=paths)

    def _lane_service(self, lane, s):
        c = self.copies[s.key]
        d = self._dir(lane, s)
        st = {'dir': d, 'mounts': [], 'server': None, 'proxy': None}
        self.lanes[lane.n][s.key] = st
        for x in ('iu', 'iw', 'du', 'dw', 'img'):
            os.makedirs(os.path.join(d, x), exist_ok=True)
        os.chown(os.path.join(d, 'du'), c['uid'], c['gid'])
        os.chmod(os.path.join(d, 'du'), 0o700 if s.kind == 'postgres' else 0o755)
        img = os.path.join(d, 'img')

        def mount(*a):
            _ok(['mount', *a], 'mount %s' % ' '.join(a)); st['mounts'].append(a[-1])
        mount('-t', 'overlay', 'fxsvc', '-o', 'lowerdir=%s,upperdir=%s/iu,workdir=%s/iw' % (c['img'], d, d), img)
        data = img + DATADIR[s.kind]
        os.makedirs(data, exist_ok=True)
        mount('-t', 'overlay', 'fxsvcdata', '-o', 'lowerdir=%s,upperdir=%s/du,workdir=%s/dw' % (c['base'], d, d), data)
        mount('-t', 'proc', 'proc', img + '/proc')
        mount('-t', 'tmpfs', '-o', 'mode=755', 'fxsvcdev', img + '/dev')
        for dev in ('null', 'zero', 'random', 'urandom'):
            open(img + '/dev/' + dev, 'w').close(); mount('--bind', '/dev/' + dev, img + '/dev/' + dev)
        os.makedirs(img + '/dev/shm'); mount('-t', 'tmpfs', '-o', 'mode=1777', 'fxsvcshm', img + '/dev/shm')
        sockdir = '/run/fenvix-svc'
        os.makedirs(img + sockdir, exist_ok=True); os.chown(img + sockdir, c['uid'], c['gid']); os.chmod(img + sockdir, 0o755)
        drop = self._drop(c)
        if s.kind == 'postgres':
            cmd = [*drop, 'postgres', '-D', DATADIR['postgres'], *c['args'], '-c', "listen_addresses=", '-p', str(s.port),
                   '-k', sockdir]
            env = ['PGDATA=' + DATADIR['postgres']]
            sock = img + sockdir + '/.s.PGSQL.%d' % s.port
        else:
            server = 'valkey-server' if os.path.exists(c['img'] + '/usr/local/bin/valkey-server') else 'redis-server'
            cmd = [*drop, server, *c['args'], '--port', '0', '--unixsocket', sockdir + '/server.sock', '--unixsocketperm', '777',
                   '--dir', DATADIR['valkey'], '--dbfilename', 'dump.rdb']
            env = []
            sock = img + sockdir + '/server.sock'
        log = open(os.path.join(d, 'server.log'), 'w')
        st['server'] = subprocess.Popen(['nsenter', '--net', '-t', str(lane.init_pid), 'chroot', img, '/usr/bin/env', '-i',
                                         'PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin', 'LANG=en_US.utf8', *env, *cmd],
                                        stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        st['sock'] = sock; st['sockdir'] = img + sockdir
        self._wait(lambda: self._server_ready(s, st), 'server %s' % s.key, st['server'])
        if s.kind == 'postgres':
            st['jobstart'] = pgfp.jobstart(self._pgconn(s, st))
        ctl = os.path.join(d, 'proxy.ctl')
        st['ctl'] = ctl
        st['proxy'] = subprocess.Popen(['nsenter', '--net', '-t', str(lane.init_pid), sys.executable, os.path.join(_HERE, 'svcproxy.py'),
                                        '127.0.0.1', str(s.port), sock, '0', 'postgres' if s.kind == 'postgres' else 'raw', ctl],
                                       stdout=open(os.path.join(d, 'proxy.log'), 'w'), stderr=subprocess.STDOUT, start_new_session=True)
        self._wait(lambda: self._proxy_ready(lane, s, st), 'proxy %s' % s.key, st['proxy'])
        return st

    def _drop(self, c):
        root = c['img']
        for tool in ('usr/local/bin/su-exec', 'usr/local/bin/gosu', 'sbin/su-exec', 'usr/sbin/gosu'):
            if os.path.exists(os.path.join(root, tool)):
                return ['/' + tool, c['run_as']]
        return ['setpriv', '--reuid=%d' % c['uid'], '--regid=%d' % c['gid'], '--clear-groups', '--']

    def _wait(self, ready, what, proc):
        t = time.time()
        while time.time() - t < READY_S:
            if proc.poll() is not None:
                raise RuntimeError('%s exited with %s' % (what, proc.returncode))
            if ready():
                return
            time.sleep(0.02)
        raise RuntimeError('%s not ready in %.0f s' % (what, READY_S))

    def _pgconn(self, s, st):
        return pgfp.Conn(st['sockdir'], s.port, s.user, s.password or '', s.database)

    def _server_ready(self, s, st):
        if not os.path.exists(st['sock']):
            return False
        if s.kind == 'postgres':
            return _run(['pg_isready', '-q', '-h', st['sockdir'], '-p', str(s.port), '-U', s.user, '-d', s.database]).returncode == 0
        try:
            c = valkeyfp.Client(st['sock'], 0, timeout=1.0); r = c.call('PING'); c.close()
            return r == 'PONG'
        except (OSError, valkeyfp.FingerprintError):
            return False

    def _proxy_ready(self, lane, s, st):
        if not os.path.exists(st['ctl']):
            return False
        r = _run(['nsenter', '--net', '-t', str(lane.init_pid), 'ss', '-tlnH', 'sport', '= :%d' % s.port])
        return r.returncode == 0 and bool(r.stdout.strip())

    def hold(self, lane, hold_id):
        if lane.n in self.not_ready:
            return H.HookHold(one_lane=self.not_ready[lane.n]) if hold_id == 'pre' else H.HookHold(fail_closed=self.not_ready[lane.n])
        rec = {}
        try:
            for s in self.services:
                st = self.lanes[lane.n][s.key]
                if st['server'].poll() is not None:
                    return H.HookHold(one_lane='service %s in lane %d stopped (exit %s)' % (s.key, lane.n, st['server'].returncode))
                rec[s.key] = svcproxy.mark(st['ctl'])
        except (OSError, ValueError, KeyError) as e:
            return H.HookHold(fail_closed='service byte hashes unreadable: %s' % e)
        self.hashes[(lane.n, hold_id)] = rec
        with open(os.path.join(lane.store, 'services', 'hashes.jsonl'), 'a') as f:
            f.write(json.dumps({'hold': hold_id, 'services': rec}) + '\n')
        return H.HookHold()

    def byte_hashes(self, lane, hold_id):
        return self.hashes.get((lane.n, hold_id))

    def fingerprints(self, lane):
        out = {}
        for s in self.services:
            st = self.lanes[lane.n][s.key]
            if s.kind == 'postgres':
                out[s.key] = pgfp.fingerprint(self._pgconn(s, st), st['jobstart'])
            else:
                out[s.key] = valkeyfp.fingerprint(st['sock'], 0)
        return out

    def server_pids(self, lane):
        return {st['server'].pid for st in self.lanes.get(lane.n, {}).values() if st.get('server')}

    def lane_down(self, lane):
        for key, st in self.lanes.get(lane.n, {}).items():
            for p, sig in ((st.get('proxy'), signal.SIGTERM), (st.get('server'), signal.SIGINT if key.startswith('postgres') else signal.SIGTERM)):
                if p and p.poll() is None:
                    p.send_signal(sig)
                    try:
                        p.wait(10)
                    except subprocess.TimeoutExpired:
                        p.kill(); p.wait()
            for m in reversed(st.get('mounts', [])):
                _run(['umount', '-l', m])
            shutil.rmtree(st['dir'], ignore_errors=True)
        self.lanes.pop(lane.n, None)

    def verdicts(self, phase):
        return H.HookVerdicts()
