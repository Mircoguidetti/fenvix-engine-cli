"""Eligibility E1-E10 for the lanes' services (runner/lanes/eligible.py), ported from DB lanes v1 (`ce63ef998`
runner/dblanes.py `eligible` :825, `read_workflow` :420, `find_address` :502), plan D3; E2 as the method change M2
reads it (Postgres and Redis/Valkey services both get a private copy per lane). Any "no": the job runs in one lane.

The workflow reader and the address rules run without Docker; E4-E9 run against real service containers
(postgres:16-alpine, valkey/valkey:8.1-alpine) through dockerd, as on a GitHub runner. Fixtures are v1's
(tests/fixtures/dblanes/workflows at ce63ef998) with the image postgres:16-alpine.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'runner'))
FIX = ROOT / 'tests' / 'fixtures' / 'lanes'
PG, VK = 'postgres:16-alpine', 'valkey/valkey:8.1-alpine'


def _docker_ok():
    return bool(shutil.which('docker')) and all(subprocess.run(['docker', 'image', 'inspect', i], capture_output=True).returncode == 0 for i in (PG, VK))


needs = pytest.mark.skipif(not _docker_ok(), reason='needs dockerd and the job images')


def workflow(tmp, name, port=5432, rport=6379):
    """A checkout holding .github/workflows/<name> with @PORT@/@RPORT@ filled, and the GitHub variables that name it."""
    ws = tmp / 'ws'; (ws / '.github' / 'workflows').mkdir(parents=True, exist_ok=True)
    text = (FIX / 'workflows' / name).read_text().replace('@PORT@', str(port)).replace('@RPORT@', str(rport))
    (ws / '.github' / 'workflows' / name).write_text(text)
    return {'GITHUB_WORKFLOW_REF': 'acme/app/.github/workflows/%s@refs/heads/main' % name, 'GITHUB_REPOSITORY': 'acme/app',
            'GITHUB_WORKSPACE': str(ws), 'GITHUB_JOB': 'test'}


def project(tmp, vitest='2.1.9'):
    """A project directory where Node resolves vitest/package.json to the given version (E10)."""
    p = tmp / 'proj'; d = p / 'node_modules' / 'vitest'; d.mkdir(parents=True, exist_ok=True)
    (d / 'package.json').write_text(json.dumps({'name': 'vitest', 'version': vitest, 'main': 'index.js'}))
    (d / 'index.js').write_text('')
    (p / 'package.json').write_text('{"name": "p"}')
    return str(p)


# ---- E2 / E3 without Docker

def test_e2_reads_postgres_and_redis_services(tmp_path):
    """card: protects=E2 as M2 reads it: a job whose services are one Postgres and any Redis/Valkey is read, with each
    service's kind and ports; fails_when=a Redis service still makes the job ineligible (M2 gives it a copy), or a port
    is misread; no_claim=service images with an expression (${{ }}) in them (read as no)."""
    from lanes import eligible as E
    svcs, why = E.read_workflow(workflow(tmp_path, 'pg_redis.yml', 15432, 16379))
    assert why == '' and [(s.kind, s.host_ports, s.container_ports) for s in svcs] == [('postgres', [15432], [5432]), ('valkey', [16379], [6379])]


@pytest.mark.parametrize('wf,word', [('none.yml', 'no services'), ('matrix.yml', 'matrix'), ('pg_mysql.yml', 'neither'),
                                     ('two_pg.yml', 'Postgres services'), ('pg_comment_item.yml', 'unreadable')])
def test_e2_no(tmp_path, wf, word):
    """card: protects=E2's "no" cases: no services, a matrix-expanded job, a service kind with no copy (it would stay a
    door), two Postgres services (v1's S1), and an unreadable workflow (a "- # comment" sequence item, read fail-closed,
    never a crash; code review 1 B3); fails_when=any of them reads as yes; no_claim=every YAML feature."""
    from lanes import eligible as E
    svcs, why = E.read_workflow(workflow(tmp_path, wf))
    assert svcs is None and why.startswith('E2') and word in why, why


def test_e2_reusable_and_composite(tmp_path):
    """card: protects=E2: a reusable workflow of another repository and a step inside a composite action read as no;
    fails_when=either reads as yes; no_claim=none."""
    from lanes import eligible as E
    env = workflow(tmp_path, 'pg_only.yml')
    env['GITHUB_WORKFLOW_REF'] = 'other/repo/.github/workflows/x.yml@main'
    assert 'reusable' in E.read_workflow(env)[1]
    env = workflow(tmp_path, 'pg_only.yml'); env['GITHUB_ACTION_PATH'] = '/x'
    assert 'composite' in E.read_workflow(env)[1]


def test_e3_address_rules(tmp_path):
    """card: protects=E3 (v1's rules, unchanged): a Postgres URL or PGHOST/PGPORT pointing at the service and naming one
    database; a URL pointing elsewhere, two databases, or no database is no; fails_when=the job's database is misread
    or a stray address is accepted; no_claim=URLs with several hosts (read as no)."""
    from lanes import eligible as E
    env = workflow(tmp_path, 'pg_only.yml', 15432)
    pg = E.read_workflow(env)[0][0]
    ok, why = E.find_address({**env, 'DATABASE_URL': 'postgres://app:pw@localhost:15432/appdb'}, pg)
    assert why == '' and (ok.host, ok.port, ok.user, ok.password, ok.db) == ('localhost', 15432, 'app', 'pw', 'appdb')
    assert 'not at the service' in E.find_address({**env, 'DATABASE_URL': 'postgres://app:pw@db.example.com:5432/appdb'}, pg)[1]
    assert '2 databases' in E.find_address({**env, 'DATABASE_URL': 'postgres://a:b@localhost:15432/one',
                                             'TEST_DATABASE_URL': 'postgres://a:b@localhost:15432/two'}, pg)[1]
    assert 'names no database' in E.find_address({**env, 'DATABASE_URL': 'postgres://a:b@localhost:15432'}, pg)[1]
    assert 'no variable' in E.find_address(env, pg)[1]


def test_redis_password_from_the_job(tmp_path):
    """card: protects=the password the job uses for a Redis/Valkey service is read from its redis:// URL, for the hook's
    copy (hook interface amendment point 4); fails_when=a password-protected service is copied without it (the copy
    would fail or be taken unauthenticated); no_claim=passwords given any other way (then the copy runs in one lane)."""
    from lanes import eligible as E
    env = workflow(tmp_path, 'pg_redis.yml', 15432, 16379)
    vk = E.read_workflow(env)[0][1]
    assert E.redis_password({**env, 'REDIS_URL': 'redis://:s3cret@localhost:16379'}, vk) == 's3cret'
    assert E.redis_password({**env, 'REDIS_URL': 'redis://localhost:16379'}, vk) is None


# ---- E1, E10 without Docker

def test_e1_runner_and_lanes(tmp_path):
    """card: protects=E1: Vitest, Jest or node:test with more than one lane; fails_when=pytest or one lane reads as yes;
    no_claim=none."""
    from lanes import eligible as E
    env = workflow(tmp_path, 'pg_only.yml')
    assert 'E1' in E.eligible(env, 'pytest', 2, project(tmp_path)).reason
    assert 'E1' in E.eligible(env, 'vitest', 1, project(tmp_path)).reason


@pytest.mark.parametrize('ver,ok', [('3.2.7', False), ('2.1.9', False), ('4.1.12', True)])
def test_e10_vitest_version(tmp_path, ver, ok):
    """card: protects=E10 as v1 states it (main-eng-review-dbl-v1 :542-547): Vitest below 4, or a version that cannot
    be read, is not eligible; fails_when=Vitest 2 or 3 passes E10; no_claim=whether E10 still serves the new method
    (REPORT-DB open item: it guarded v1's worker-stop signal)."""
    from lanes import eligible as E
    r = E.check_e10(project(tmp_path, ver))
    assert (r == '') == ok, r
    if not ok:
        assert r.startswith('E10: Vitest %s' % ver)


def test_e10_unreadable_version(tmp_path):
    from lanes import eligible as E
    p = tmp_path / 'empty'; p.mkdir()
    assert E.check_e10(str(p)).startswith('E10')


# ---- E4-E9 against real services

class Services:
    def __init__(self, tmp, env_extra=(), pg_args=(), wf='pg_only.yml'):
        self.id = uuid.uuid4().hex[:6]
        self.pg = 'fxel-pg-' + self.id
        subprocess.run(['docker', 'run', '-d', '--name', self.pg, '-e', 'POSTGRES_USER=postgres', '-e', 'POSTGRES_PASSWORD=postgres',
                        '-e', 'POSTGRES_DB=appdb', *env_extra, '-p', '127.0.0.1::5432', PG, *pg_args], check=True, capture_output=True)
        self.port = int(subprocess.run(['docker', 'port', self.pg, '5432/tcp'], capture_output=True, text=True).stdout.split(':')[-1])
        for _ in range(300):
            if subprocess.run(['psql', 'postgres://postgres:postgres@127.0.0.1:%d/appdb' % self.port, '-qAtXc', 'select 1'],
                              capture_output=True).returncode == 0:
                break
            time.sleep(0.1)
        self.sql("create role app login password 'app_pw'")
        self.env = workflow(tmp, wf, self.port)
        self.env['DATABASE_URL'] = 'postgres://postgres:postgres@localhost:%d/appdb' % self.port

    def sql(self, s, db='appdb'):
        r = subprocess.run(['psql', 'postgres://postgres:postgres@127.0.0.1:%d/%s' % (self.port, db), '-qAtX', '-v', 'ON_ERROR_STOP=1', '-c', s],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr

    def rm(self):
        subprocess.run(['docker', 'rm', '-f', self.pg], capture_output=True)


@pytest.fixture
def svc(tmp_path):
    s = Services(tmp_path)
    yield s
    s.rm()


@needs
def test_eligible_control(svc, tmp_path):
    """card: protects=a job with one Postgres service, a superuser URL, server 16, default settings and Vitest 4 is
    eligible, and the result names the service container for the hook; fails_when=the control is refused (every job
    would run in one lane); no_claim=jobs that run in a container (E7 no)."""
    from lanes import eligible as E
    e = E.eligible(svc.env, 'vitest', 2, project(tmp_path, '4.1.12'))
    assert e.ok, e.reason
    # the hook's port is the one the job connects to (the published host port; 5432 on GitHub with '5432:5432')
    assert [(s.kind, s.port) for s in e.services] == [('postgres', svc.port)]
    name = subprocess.run(['docker', 'inspect', '-f', '{{.Name}}', e.services[0].container], capture_output=True, text=True).stdout.strip()
    assert name == '/' + svc.pg


@needs
def test_e4_non_superuser(svc, tmp_path):
    """card: protects=E4: credentials without rolsuper are not eligible; fails_when=a non-superuser URL gets lanes;
    no_claim=none."""
    from lanes import eligible as E
    svc.env['DATABASE_URL'] = 'postgres://app:app_pw@localhost:%d/appdb' % svc.port
    e = E.eligible(svc.env, 'vitest', 2, project(tmp_path, '4.1.12'))
    assert not e.ok and 'E4' in e.reason, e.reason


@needs
def test_e8_track_counts_in_a_settings_row(svc, tmp_path):
    """card: protects=E8: a pg_db_role_setting row naming track_counts is not eligible, and the control passes after
    RESET; fails_when=it gets lanes; no_claim=whether E8 still serves the new method (REPORT-DB open item)."""
    from lanes import eligible as E
    svc.sql('alter database appdb set track_counts = off')
    e = E.eligible(svc.env, 'vitest', 2, project(tmp_path, '4.1.12'))
    assert not e.ok and 'E8' in e.reason, e.reason
    svc.sql('alter database appdb reset track_counts')
    assert E.eligible(svc.env, 'vitest', 2, project(tmp_path, '4.1.12')).ok


@needs
def test_e9_role_setting(svc, tmp_path):
    """card: protects=E9: ALTER ROLE ... SET log_statement in a settings row is not eligible (P20); fails_when=it gets
    lanes; no_claim=whether E9 still serves the new method (REPORT-DB open item)."""
    from lanes import eligible as E
    svc.sql("alter role app set log_statement = 'none'")
    e = E.eligible(svc.env, 'vitest', 2, project(tmp_path, '4.1.12'))
    assert not e.ok and 'E9' in e.reason, e.reason


@needs
def test_e9_log_min_messages_fatal(tmp_path):
    """card: protects=E9: a server started with log_min_messages=fatal is not eligible (rv4); fails_when=it gets lanes;
    no_claim=none."""
    from lanes import eligible as E
    s = Services(tmp_path, pg_args=('-c', 'log_min_messages=fatal'))
    try:
        e = E.eligible(s.env, 'vitest', 2, project(tmp_path, '4.1.12'))
        assert not e.ok and 'E9' in e.reason, e.reason
    finally:
        s.rm()


@needs
def test_e7_container_job(svc, tmp_path):
    """card: protects=E7: a job that runs in a container (`container:`) is not eligible (v1: the discovery needs the job
    network's name); fails_when=it gets lanes; no_claim=none."""
    from lanes import eligible as E
    env = workflow(tmp_path, 'pg_container.yml', svc.port)
    env['DATABASE_URL'] = 'postgres://postgres:postgres@postgres:5432/appdb'   # a container job reaches the service by name
    e = E.eligible(env, 'vitest', 2, project(tmp_path, '4.1.12'))
    assert not e.ok and 'E7' in e.reason, e.reason


@needs
def test_e7_no_container_publishes_the_port(svc, tmp_path):
    """card: protects=E7: the service container is found by its published port and image, exactly one; none found is
    no; fails_when=lanes start without knowing the service's container; no_claim=none."""
    from lanes import eligible as E
    env = workflow(tmp_path, 'pg_only.yml', 1)
    env['DATABASE_URL'] = 'postgres://postgres:postgres@localhost:1/appdb'
    e = E.eligible(env, 'vitest', 2, project(tmp_path, '4.1.12'))
    assert not e.ok and 'E7' in e.reason, e.reason


@pytest.mark.parametrize('num,ok', [(160004, True), (169999, True), (150010, False), (170000, False)])
def test_e5_server_major(num, ok):
    """card: protects=E5: only server major 16 is eligible (read with SHOW server_version_num); fails_when=15 or 17
    gets lanes (Unitae runs 17); no_claim=the live read (the control test reads 16 from the real service)."""
    from lanes import eligible as E
    assert (E.check_e5(num) == '') == ok
