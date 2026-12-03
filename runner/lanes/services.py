"""The services hook: a private copy of each job service per lane, behind the engine proxy.

Method change M2 (new-brain main-eng-review-block-a-step1-trip-20261203.md section 5; amendment
specs/20261203-method-change-amendment.md, database session), behind the hook interface `runner/lanes/hooks.py`
(claude/m0-lanes f7564d666, unchanged).

job_start (after the setup steps, before any lane): for every service, the copy and the image root.
  - Postgres (D1): `docker exec -u postgres <c> pg_basebackup -U <user> -D <dir> -X stream -c fast`, `docker cp`, the
    image's postgres uid/gid, mode 700. The copy's pg_hba `local` lines take the method the service applies to the job's
    TCP connection (hook interface amendment point 4); the image's own psql is required (point 3).
  - Redis/Valkey (M2, probe P6): `docker exec <c> valkey-cli SAVE` (or redis-cli), `docker cp` of dump.rdb; the
    service's ACL users (requirepass included) are re-applied to the lane server (point 4).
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
fingerprints(lane) -> {key: digest} and byte_hashes(lane, hold) -> {key: [{conn, sha256, bytes}]}: the boundary
  check's two calls, part of the contract from the hook interface amendment (point 1; hooks.py itself follows when M0
  ships it); keys are <kind>-<port>. fingerprints_detail(lane) gives the fingerprints behind the digests.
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
    user: str | None = None         # Postgres: None = from the container's POSTGRES_USER (default postgres)
    password: str | None = None     # Postgres: None = POSTGRES_PASSWORD; Valkey: the password the job uses (REDIS_URL)
    database: str | None = None     # Postgres: None = POSTGRES_DB (default: the user)

    @property
    def key(self):
        """The service key of the hook contract (hook interface amendment point 1): <kind>-<port>."""
        return '%s-%d' % (self.kind, self.port)


def _after(args, names):
    """The server's own arguments from the container's process arguments: what follows the server binary's name
    (an entrypoint wrapper such as `tini -- docker-entrypoint.sh` comes before it); none if the name is absent."""
    for i, a in enumerate(args):
        if os.path.basename(a) in names:
            return args[i + 1:]
    return []


class _OneLane(Exception):
    """A cause that runs the job in one lane (its text is the reason)."""


def _is_ip(a):
    import ipaddress
    try:
        ipaddress.ip_address(a); return True
    except ValueError:
        return False


def _run(args, **k):
    return subprocess.run(args, capture_output=True, text=True, **k)


def _ok(args, what, **k):
    r = _run(args, **k)
    if r.returncode != 0:
        raise RuntimeError('%s: %s' % (what, (r.stderr or r.stdout).strip()[:300]))
    return r.stdout


# Plan D5 (founder Q1 = A, 2026-12-03, next to S4) and the method-change amendment's decision 1: what the proof does not
# cover, shown next to it in the summary. S4's sizes text is v1's (main-eng-review-dbl-v1-20261201.md :812-815).
DECLARED_LIMITS = (
    "Q1: the order of rows a query returns without ORDER BY is not part of the proof",
    "D5: relation sizes after rows were removed (the dead space of removed or rolled-back rows) are not measured: sizes "
    "of tables and of the database (pg_relation_size, pg_table_size, pg_total_relation_size, pg_indexes_size, "
    "pg_database_size, reltuples, relpages) are outside the proof",
    "S4: planner statistics after ANALYZE or autovacuum are counters, outside the proof",
    "relfilenode: a table's storage number (pg_class.relfilenode, pg_relation_filenode, pg_relation_filepath) is "
    "compared only as 'unchanged since job start' or 'new' (amendment decision 1), not by its value",
    "authentication: the values the protocol makes random on every connection (SCRAM client and server nonce, salt "
    "and server signature; the md5 salt) are compared as placeholders of the same length (hook interface amendment "
    "point 7); the outcome of authentication, its error text and the iteration count are compared",
    "pg_hba: a line whose address is a host name, samehost or samenet is not matched; when no other line matches the "
    "job's address, the job runs in one lane (hook interface amendment point 9)",
)


def declared_limits() -> list[str]:
    return list(DECLARED_LIMITS)


class ServicesHook:
    name = 'services'

    def __init__(self, services: list[Service], cache_dir: str, one_lane: str | None = None):
        """one_lane: a reason known before job start (an eligibility "no", register.py): job_start returns it."""
        self.preset_one_lane = one_lane
        self.started = None
        self.services = services
        self.cache = cache_dir
        self.copies = {}        # key -> {'base': dir, 'img': root, 'uid': n, 'gid': n, 'args': [...], 'run_as': ...}
        self.lanes = {}         # lane n -> {key: {...}}
        self.hashes = {}        # (lane n, hold) -> {key: [...]}
        self.not_ready = {}     # lane n -> reason

    # ---- job start
    def job_start(self, job):
        self.started = self._job_start(job)
        return self.started

    def summary(self) -> dict:
        """Order part B: the one-lane reason when there is one, the services, and the declared limits (D5)."""
        return {'hook': self.name, 'one_lane': self.started.one_lane if self.started else self.preset_one_lane,
                'services': [{'key': s.key, 'kind': s.kind, 'container': s.container} for s in self.services],
                'declared_limits': declared_limits()}

    def _job_start(self, job):
        if self.preset_one_lane:
            return H.HookStart(one_lane=self.preset_one_lane)
        work = os.path.join(job.workdir, 'services')
        try:
            os.makedirs(work, exist_ok=True)
            for s in self.services:
                if s.kind not in DATADIR:
                    return H.HookStart(one_lane='service %s: kind %s has no copy (it would be a door)' % (s.key, s.kind))
                self.copies[s.key] = self._copy(s, os.path.join(work, s.key))
        except _OneLane as e:
            return H.HookStart(one_lane=str(e))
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
        info = json.loads(_ok(['docker', 'inspect', s.container], 'docker inspect'))[0]
        args = list(info['Args'] or [])
        cenv = dict(e.split('=', 1) for e in (info['Config'].get('Env') or []) if '=' in e)
        extra = {}
        if s.kind == 'postgres':
            # the service's own credentials, from the container (point 4: the engine authenticates as the service asks)
            s.user = s.user or cenv.get('POSTGRES_USER') or 'postgres'
            s.password = s.password if s.password is not None else cenv.get('POSTGRES_PASSWORD', '')
            s.database = s.database or cenv.get('POSTGRES_DB') or s.user
            psql = self._image_psql(root)
            if not psql:
                raise _OneLane("service %s: the image has no psql of its own (the fingerprint never uses the host's client)" % s.key)
            uid, gid = self._ids(root, 'postgres')
            _ok(['docker', 'exec', '-u', 'postgres', s.container, 'sh', '-c',
                 'rm -rf /tmp/fenvix-base && pg_basebackup -U "$1" -D /tmp/fenvix-base -X stream -c fast', 'sh', s.user],
                'pg_basebackup in %s' % s.container)
            _ok(['docker', 'cp', '-q', s.container + ':/tmp/fenvix-base', os.path.join(d, 'base')], 'docker cp')
            _run(['docker', 'exec', s.container, 'rm', '-rf', '/tmp/fenvix-base'])
            base = os.path.join(d, 'base')
            self._hba_as_service(s, info, base)
            _ok(['chown', '-R', '%d:%d' % (uid, gid), base], 'chown'); os.chmod(base, 0o700)
            args = _after(args, ('postgres',))
            run_as = 'postgres'
            extra = {'psql': psql}
        else:
            user = 'valkey' if self._has_user(root, 'valkey') else 'redis'
            uid, gid = self._ids(root, user)
            cli = 'valkey-cli' if os.path.exists(os.path.join(root, 'usr/local/bin/valkey-cli')) else 'redis-cli'
            # with the job's password when the service asks for one (a setup step's requirepass or ACL)
            call = ['docker', 'exec', '-e', 'REDISCLI_AUTH=' + (s.password or ''), s.container, cli] if s.password else                 ['docker', 'exec', s.container, cli]
            out = _ok(call + ['SAVE'], '%s SAVE in %s' % (cli, s.container))
            if 'NOAUTH' in out or 'WRONGPASS' in out:
                raise _OneLane("service %s asks for a password the engine does not have (the job's REDIS_URL)" % s.key)
            if 'OK' not in out:
                raise RuntimeError('%s SAVE: %s' % (cli, out.strip()))
            ddir = _ok(call + ['CONFIG', 'GET', 'dir'], 'CONFIG GET dir').split()[-1]
            dbf = _ok(call + ['CONFIG', 'GET', 'dbfilename'], 'CONFIG GET dbfilename').split()[-1]
            # the service's users and passwords (requirepass is the default user's): applied to the lane server with
            # ACL SETUSER before the proxy opens, so the lane asks the job for what the service asks (point 4)
            acl = [l for l in _ok(call + ['ACL', 'LIST'], 'ACL LIST').splitlines() if l.startswith('user ')]
            base = os.path.join(d, 'base'); os.makedirs(base)
            _ok(['docker', 'cp', '-q', '%s:%s/%s' % (s.container, ddir, dbf), os.path.join(base, 'dump.rdb')], 'docker cp')
            _ok(['chown', '-R', '%d:%d' % (uid, gid), base], 'chown')
            args = _after(args, ('valkey-server', 'redis-server'))
            run_as = user
            extra = {'acl': acl}
        # the image's own PATH (a Debian Postgres image keeps its server in /usr/lib/postgresql/<major>/bin)
        path = cenv.get('PATH') or '/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin'
        return {'base': base, 'img': root, 'image': image_id, 'uid': uid, 'gid': gid, 'args': args, 'run_as': run_as,
                'path': path, **extra}

    def _image_psql(self, root):
        import glob
        cands = ['usr/local/bin/psql', 'usr/bin/psql'] + sorted(os.path.relpath(x, root) for x in glob.glob(os.path.join(root, 'usr/lib/postgresql/*/bin/psql')))
        for c in cands:
            if os.path.exists(os.path.join(root, c)):
                return '/' + c
        return None

    def _hba_as_service(self, s, info, base):
        """Point 4: the copy's `local` lines take the method of the service's pg_hba line that matches a TCP connection
        from the job's address (the address the service sees for a published port: its network's gateway). A rule that
        cannot be decided (no matching line for the job's database and user, pg_hba.conf outside the data directory)
        runs the job in one lane."""
        import ipaddress
        hba = os.path.join(base, 'pg_hba.conf')
        if not os.path.exists(hba):
            raise _OneLane('service %s: pg_hba.conf is not in the data directory' % s.key)
        nets = (info.get('NetworkSettings') or {}).get('Networks') or {}
        gws = [n.get('Gateway') for n in nets.values() if n.get('Gateway')]
        if not gws:
            raise _OneLane("service %s: no network gateway: the job's address as the service sees it is unknown" % s.key)
        addr = ipaddress.ip_address(gws[0])
        lines = open(hba).read().splitlines()
        method = None
        for l in lines:
            f = l.split('#', 1)[0].split()
            if len(f) < 5 or f[0] not in ('host', 'hostnossl'):
                continue
            if f[1] not in ('all', s.database) or f[2] not in ('all', s.user):
                continue
            a, rest = f[3], f[4:]
            if '/' in a:
                ok = addr in ipaddress.ip_network(a, strict=False)
            elif a == 'all':
                ok = True
            elif len(rest) >= 2 and _is_ip(a):        # address and netmask columns
                ok = addr in ipaddress.ip_network('%s/%s' % (a, rest[0]), strict=False); rest = rest[1:]
            else:
                ok = False                            # host names, samehost, samenet: not decided here
            if ok:
                method = rest[0]
                break
        if not method:
            raise _OneLane("service %s: no pg_hba line matches the job's address %s" % (s.key, addr))
        out = []
        for l in lines:
            f = l.split('#', 1)[0].split()
            if len(f) >= 4 and f[0] == 'local':
                out.append('%s %s %s %s   # fenvix: as the service applies to the job (%s)' % (f[0], f[1], f[2], method, addr))
            else:
                out.append(l)
        open(hba, 'w').write('\n'.join(out) + '\n')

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
        return os.path.join(lane.store, 'services', s.key)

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
        st = {'dir': d, 'mounts': [], 'server': None, 'proxy': None, 'img': os.path.join(d, 'img')}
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
                                         'PATH=' + c['path'], 'LANG=en_US.utf8', *env, *cmd],
                                        stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        st['sock'] = sock; st['sockdir'] = img + sockdir
        self._wait(lambda: self._server_ready(s, st), 'server %s' % s.key, st['server'])
        if s.kind == 'postgres':
            st['jobstart'] = pgfp.jobstart(self._pgconn(s, st))
        else:
            self._apply_acl(s, st)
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
        # the image's own psql, inside the service root (point 3); the socket directory as the chroot sees it
        c = self.copies[s.key]
        return pgfp.Conn('/run/fenvix-svc', s.port, s.user, s.password or '', s.database,
                         psql=['chroot', st['img'], '/usr/bin/env', '-i', 'LANG=C.UTF-8', c['psql']])

    def _server_ready(self, s, st):
        if not os.path.exists(st['sock']):
            return False
        if s.kind == 'postgres':
            try:
                pgfp._q(self._pgconn(s, st), s.database, 'select 1')
                return True
            except pgfp.FingerprintError:
                return False
        try:
            c = valkeyfp.Client(st['sock'], 0, timeout=1.0); r = c.call('PING'); c.close()
            return r == 'PONG'
        except (OSError, valkeyfp.FingerprintError):
            return False

    def _apply_acl(self, s, st):
        """Valkey: the service's users, the default user last (so this connection's own rights hold until the end).
        Sent on the server's private socket before the proxy opens."""
        c = valkeyfp.Client(st['sock'], 0)
        try:
            for l in sorted(self.copies[s.key]['acl'], key=lambda l: l.split()[1] == 'default'):
                f = l.split()
                c.call('ACL', 'SETUSER', f[1], 'reset', *f[2:])
        finally:
            c.close()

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
        """Hook contract (interface amendment point 1): service key -> [{conn, sha256, bytes}] for the interval that
        ended at that hold ('reset' included, point 2); {} for a hold not recorded."""
        return self.hashes.get((lane.n, hold_id), {})

    def fingerprints(self, lane):
        """Hook contract (interface amendment point 1): service key -> canonical fingerprint digest, taken through the
        server's private socket. A fingerprint that cannot be taken raises (the boundary fails closed)."""
        return {k: (pgfp.digest(v) if k.startswith('postgres-') else valkeyfp.digest(v)) for k, v in self.fingerprints_detail(lane).items()}

    def fingerprints_detail(self, lane):
        """The fingerprints behind the digests: Postgres plain and canon per database and the server part (P5 measures
        both forms), Valkey per database."""
        out = {}
        for s in self.services:
            st = self.lanes[lane.n][s.key]
            if s.kind == 'postgres':
                out[s.key] = pgfp.fingerprint(self._pgconn(s, st), st['jobstart'])
            else:
                out[s.key] = valkeyfp.fingerprint(st['sock'], 0, password=s.password)
        return out

    def server_pids(self, lane):
        return {st['server'].pid for st in self.lanes.get(lane.n, {}).values() if st.get('server')}

    def lane_down(self, lane):
        for key, st in self.lanes.get(lane.n, {}).items():
            for p, sig in ((st.get('proxy'), signal.SIGTERM), (st.get('server'), signal.SIGINT if key.startswith('postgres-') else signal.SIGTERM)):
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
