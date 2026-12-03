"""elig_table.py : the eligibility table (hook interface amendment section 10) on rekey, plur and capir, live.

For each job: its services started as its workflow declares them (image, env, ports: `docker run`, as GitHub's runner
does), the databases its test step's URLs name and the service does not create itself created (standing in for the
job's earlier setup steps; rekey's own setup steps are replayed by rekey_setup.sh instead), the GitHub variables of the
job, the test step's environment, then runner/lanes/eligible.py `eligible()` (runner vitest, 2 lanes). Prints one row
per job. Each job's containers are removed before the next.
"""
import json, os, subprocess, sys, time
from urllib.parse import urlsplit

H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, '..', '..', '..', 'runner'))
from lanes import eligible as E  # noqa: E402

JOBS = [
    # repo, checkout, workflow, job, test step name (None: the step env given), project dir for the runner
    ('rekey-dev/rekey', '/home/runner/work/rekey/rekey', 'ci.yml', 'api-test',
     {'TEST_DATABASE_URL': 'postgresql://rekey:rekey@localhost:5432/rekey_test?schema=public', 'REDIS_URL': 'redis://localhost:6379'}),
    ('plur-ai/plur', '/srv/s1/plur', 'ci.yml', 'test', 'pnpm test'),
    ('getyak/capir', '/srv/s1/capir', 'ci.yml', 'web', 'Verify staged password recovery in real Next and Chromium'),
    ('getyak/capir', '/srv/s1/capir', 'ci.yml', 'backend', 'Verify capir authorization and test provisioning with PostgreSQL'),
]


def sh(*a, check=False):
    return subprocess.run(a, capture_output=True, text=True, check=check)


def step_env(doc, job, step):
    if isinstance(step, dict):
        return step
    for st in doc['jobs'][job].get('steps', []):
        if isinstance(st, dict) and (st.get('name') == step or str(st.get('run', '')).strip() == step):
            return {k: str(v) for k, v in (st.get('env') or {}).items()}
    raise KeyError(step)


def main():
    rows = []
    for repo, ws, wf, job, step in JOBS:
        doc = E.yaml_load(open(os.path.join(ws, '.github/workflows', wf)).read())
        j = doc['jobs'][job]
        env = {'GITHUB_WORKFLOW_REF': '%s/.github/workflows/%s@refs/heads/main' % (repo, wf), 'GITHUB_REPOSITORY': repo,
               'GITHUB_WORKSPACE': ws, 'GITHUB_JOB': job, **step_env(doc, job, step)}
        names = []
        for c in sh('docker', 'ps', '-aq').stdout.split():
            sh('docker', 'rm', '-f', c)
        made = []
        if repo == 'rekey-dev/rekey':
            r = sh('bash', os.path.join(H, 'rekey_setup.sh'), 'svc'); r2 = sh('bash', os.path.join(H, 'rekey_setup.sh'), 'db')
            names = ['pgsvc', 'rdsvc']
        else:
            for name, s in j['services'].items():
                cn = 'fxtab-' + name
                args = ['docker', 'run', '-d', '--name', cn]
                for k, v in (s.get('env') or {}).items():
                    args += ['-e', '%s=%s' % (k, v)]
                for p in s.get('ports') or []:
                    args += ['-p', str(p)]
                sh(*args, s['image'], check=True); names.append(cn)
                senv = s.get('env') or {}
                for _ in range(300):
                    if sh('docker', 'exec', cn, 'pg_isready', '-q', '-U', senv.get('POSTGRES_USER', 'postgres')).returncode == 0:
                        break
                    time.sleep(0.2)
                time.sleep(2)
                for v in env.values():
                    if v.startswith('postgres'):
                        db = urlsplit(v).path.lstrip('/')
                        if db and db != senv.get('POSTGRES_DB'):
                            if sh('docker', 'exec', cn, 'psql', '-U', senv.get('POSTGRES_USER', 'postgres'), '-qAtc',
                                  "select 1 from pg_database where datname='%s'" % db).stdout.strip() != '1':
                                sh('docker', 'exec', cn, 'psql', '-U', senv.get('POSTGRES_USER', 'postgres'), '-qc', 'create database "%s"' % db)
                                made.append(db)
        svcs, why2 = E.read_workflow(env)
        e = E.eligible(env, 'vitest', 2, ws)
        images = {k: (v.get('image') if isinstance(v, dict) else v) for k, v in j['services'].items()}
        matrix = (j.get('strategy') or {}).get('matrix') if isinstance(j.get('strategy'), dict) else None
        rows.append({'repo': repo, 'job': job, 'services': images, 'matrix': matrix, 'step_env_dbs': sorted({urlsplit(v).path.lstrip('/') for v in env.values() if v.startswith('postgres')}),
                     'created_as_setup': made, 'eligible': e.ok, 'reason': e.reason or 'yes',
                     'services_found': [(s.kind, s.port) for s in e.services]})
        print('%-16s %-9s %-55s -> %s' % (repo, job, json.dumps(images), 'ELIGIBLE' if e.ok else 'no: ' + e.reason), flush=True)
        for n in names:
            sh('docker', 'rm', '-f', n)
    json.dump(rows, open(os.path.join(H, 'step1', 'eligibility-table.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
