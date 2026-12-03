"""The Redis/Valkey fingerprint of a lane's private server (method change M2; amendment 20261203; probe P6).

Keys, types, DUMP payloads and whether a TTL is set (not its remaining time), per logical database. Runs against the
job image valkey/valkey:8.1-alpine through dockerd.
"""
import os
import shutil
import subprocess
import sys
import time
import uuid

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'runner'))

IMAGE = 'valkey/valkey:8.1-alpine'


def _docker_ok():
    return bool(shutil.which('docker')) and subprocess.run(['docker', 'image', 'inspect', IMAGE], capture_output=True).returncode == 0


needs = pytest.mark.skipif(not _docker_ok(), reason='needs dockerd and the image valkey/valkey:8.1-alpine')


class Server:
    def __init__(self):
        self.name = 'fxvk-' + uuid.uuid4().hex[:8]
        subprocess.run(['docker', 'run', '-d', '--name', self.name, '-p', '127.0.0.1::6379', IMAGE], check=True, capture_output=True)
        self.port = int(subprocess.run(['docker', 'port', self.name, '6379/tcp'], capture_output=True, text=True,
                                       check=True).stdout.split(':')[-1])
        from lanes import valkeyfp
        for _ in range(200):
            try:
                valkeyfp.Client('127.0.0.1', self.port).call('PING'); break
            except OSError:
                time.sleep(0.05)

    def cmd(self, *a):
        from lanes import valkeyfp
        c = valkeyfp.Client('127.0.0.1', self.port)
        try:
            return c.call(*a)
        finally:
            c.close()

    def fp(self):
        from lanes import valkeyfp
        return valkeyfp.fingerprint('127.0.0.1', self.port)

    def rm(self):
        subprocess.run(['docker', 'rm', '-f', self.name], capture_output=True)


@pytest.fixture
def two():
    a, b = Server(), Server()
    yield a, b
    a.rm(); b.rm()


@needs
def test_same_content_same_fingerprint(two):
    """card: protects=two servers holding the same keys, types, values and TTL-ness fingerprint equal, whatever the
    TTL's remaining time and the server's own state (uptime, run id, stats); fails_when=a per-server or time-varying
    value enters the fingerprint, so every boundary on a Redis job fails; no_claim=equality across server versions."""
    a, b = two
    for s in (a, b):
        s.cmd('SET', 'k', 'v'); s.cmd('HSET', 'h', 'f', '1'); s.cmd('RPUSH', 'l', 'x', 'y'); s.cmd('SADD', 's', 'm')
        s.cmd('ZADD', 'z', '1', 'm')
    a.cmd('SET', 'ttl', '1', 'EX', '100')
    time.sleep(1.1)
    b.cmd('SET', 'ttl', '1', 'EX', '500')
    assert a.fp() == b.fp()


@needs
def test_value_type_ttl_and_db_each_change_it(two):
    """card: protects=a different value, a different type for the same key, a TTL set against none, and the same key
    in another logical database each change the fingerprint; fails_when=any of these is invisible, so a boundary holds
    on a different Redis state; no_claim=Pub/Sub, scripts and server configuration (not part of the fingerprint)."""
    a, b = two
    base = a.fp()
    assert base == b.fp()
    a.cmd('SET', 'k', 'v1'); b.cmd('SET', 'k', 'v2')
    assert a.fp() != b.fp()
    b.cmd('SET', 'k', 'v1'); assert a.fp() == b.fp()
    a.cmd('SET', 'k2', 'x'); b.cmd('RPUSH', 'k2', 'x')
    assert a.fp() != b.fp()
    b.cmd('DEL', 'k2'); b.cmd('SET', 'k2', 'x'); assert a.fp() == b.fp()
    b.cmd('EXPIRE', 'k2', '1000')
    assert a.fp() != b.fp()
    b.cmd('PERSIST', 'k2'); assert a.fp() == b.fp()
    from lanes import valkeyfp
    c = valkeyfp.Client('127.0.0.1', b.port, db=3); c.call('SET', 'k', 'v1'); c.close()
    assert a.fp() != b.fp()


@needs
def test_many_keys_are_all_seen(two):
    """card: protects=the key walk (SCAN) covers every key, past one SCAN page; fails_when=only the first page is
    hashed; no_claim=keys that expire during the walk (a key gone between SCAN and DUMP is hashed as gone)."""
    a, b = two
    for s in (a, b):
        c = __import__('lanes.valkeyfp', fromlist=['x']).Client('127.0.0.1', s.port)
        for i in range(2500):
            c.call('SET', 'key%d' % i, str(i))
        c.close()
    assert a.fp() == b.fp()
    b.cmd('SET', 'key2499', 'changed')
    assert a.fp() != b.fp()


def test_unreachable_raises():
    """card: protects=a fingerprint that cannot be taken raises (fail-closed); fails_when=an unreachable server gives
    an empty fingerprint that could compare equal to an empty one; no_claim=a server that hangs mid-reply (socket
    timeout)."""
    from lanes import valkeyfp
    with pytest.raises(valkeyfp.FingerprintError):
        valkeyfp.fingerprint('127.0.0.1', 1)
