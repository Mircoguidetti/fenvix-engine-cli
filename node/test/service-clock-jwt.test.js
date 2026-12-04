'use strict';
// Work order 20261204-backenly-reds, Amendment 1: found on backenly's pgrst-host.spec.ts (6 tests, 401). The test signs
// a JWT with `exp` from the wall clock while no connection to a service is open, and a real PostgREST checks `exp`
// against its own real clock. A job that declares its services (FENVIX_JOB_SERVICES=1) runs on the real clock: the
// token is accepted, as serially. Without the declaration the run is "not proven: undeclared service" (the fetch to
// PostgREST is a stream to a peer that is not a server of this process): never a pass on the virtual clock.
//
// Needs Docker (postgres:16-alpine and the postgrest image); skipped otherwise.
// Run: cd node && node --test test/service-clock-jwt.test.js
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { fixture, crun, show } = require('./runner-helpers');

const BIN_DIR = path.join(path.resolve(__dirname, '..'), 'node_modules', '.bin');
const SECRET = 'a-secret-of-at-least-thirty-two-characters!!';

function docker(...a) { return spawnSync('docker', a, { encoding: 'utf8', timeout: 120000 }); }

function postgrestImage() {
  for (const ref of ['postgrest/postgrest', 'mirror.gcr.io/postgrest/postgrest']) {
    const r = docker('images', '-q', ref);
    const id = (r.stdout || '').trim().split('\n')[0];
    if (id) return id;
  }
  return null;
}

/** Postgres + PostgREST on their own network; the PostgREST URL, or null when Docker or the images are missing. */
function startPostgrest() {
  if (docker('version').status !== 0) return null;
  const img = postgrestImage();
  if (!img) return null;
  const tag = `detjs-jwt-${process.pid}`;
  const stop = () => { docker('rm', '-f', '-v', `${tag}-rest`, `${tag}-pg`); docker('network', 'rm', tag); };
  docker('network', 'create', tag);
  if (docker('run', '-d', '--rm', '--name', `${tag}-pg`, '--network', tag, '-e', 'POSTGRES_PASSWORD=pw', 'postgres:16-alpine').status !== 0) { stop(); return null; }
  for (let i = 0; i < 120 && docker('exec', `${tag}-pg`, 'pg_isready', '-U', 'postgres', '-h', '127.0.0.1').status !== 0; i++) spawnSync('sleep', ['0.5']);
  const r = docker('run', '-d', '--rm', '--name', `${tag}-rest`, '--network', tag, '-p', '127.0.0.1::3000',
    '-e', `PGRST_DB_URI=postgres://postgres:pw@${tag}-pg:5432/postgres`, '-e', 'PGRST_DB_SCHEMAS=public',
    '-e', `PGRST_JWT_SECRET=${SECRET}`, img);
  if (r.status !== 0) { stop(); return null; }
  const port = (docker('port', `${tag}-rest`, '3000/tcp').stdout || '').trim().split('\n')[0].split(':').pop();
  const url = `http://127.0.0.1:${port}/`;
  for (let i = 0; i < 120; i++) {
    const c = spawnSync('curl', ['-s', '-o', '/dev/null', '-w', '%{http_code}', url], { encoding: 'utf8' });
    if (/^[1-5]\d\d$/.test(c.stdout) && c.stdout !== '000') return { url, stop };
    spawnSync('sleep', ['0.5']);
  }
  stop();
  return null;
}

const FILES = {
  'jest.config.js': "module.exports = { testMatch: ['**/t/**/*.test.js'], testEnvironment: 'node' };\n",
  't/jwt.test.js': `const crypto = require('node:crypto');
const b64 = (x) => Buffer.from(typeof x === 'string' ? x : JSON.stringify(x)).toString('base64url');
function sign(claims) {
  const body = b64({ alg: 'HS256', typ: 'JWT' }) + '.' + b64(claims);
  return body + '.' + crypto.createHmac('sha256', process.env.JWT_SECRET).update(body).digest('base64url');
}
test('a token signed now, valid for a minute, is accepted by PostgREST', async () => {
  const token = sign({ role: 'postgres', exp: Math.floor(Date.now() / 1000) + 60 });
  const r = await fetch(process.env.PGRST_URL, { headers: { authorization: 'Bearer ' + token } });
  expect(r.status).toBe(200);
});
`,
};

function outcomes(dir) {
  const rep = JSON.parse(fs.readFileSync(path.join(dir, 'report.json'), 'utf8'));
  const out = {};
  for (const f of rep.testResults) for (const a of f.assertionResults) out[a.title] = a.status;
  return out;
}
const JSON_ARGS = ['--json', '--outputFile=report.json'];
const NAME = 'a token signed now, valid for a minute, is accepted by PostgREST';

function status(r) {
  const m = /detjs: status: failed=(\d+) not_proven=(\d+) passed=(\d+) skipped=(\d+)/.exec(`${r.stdout}\n${r.stderr}`);
  return m ? { failed: +m[1], not_proven: +m[2], passed: +m[3], skipped: +m[4] } : null;
}

test('a JWT signed on the job clock, checked by a real PostgREST: accepted in a service job; undeclared: not proven', { timeout: 900000 }, (t) => {
  const svc = startPostgrest();
  if (!svc) { t.skip('no Docker or no postgrest image'); return; }
  try {
    const dir = fixture('service-clock', 'jwt', FILES);
    const env = { PGRST_URL: svc.url, JWT_SECRET: SECRET };
    spawnSync(path.join(BIN_DIR, 'jest'), JSON_ARGS, { cwd: dir, encoding: 'utf8', env: { ...process.env, ...env, CI: 'true' } });
    assert.deepEqual(outcomes(dir), { [NAME]: 'passed' }, 'serially the token is accepted');
    const r1 = crun('jest', dir, JSON_ARGS, { env: { ...env, FENVIX_JOB_SERVICES: '1' } });
    assert.deepEqual(outcomes(dir), { [NAME]: 'passed' }, `a service job: the token is accepted\n${show(r1)}`);
    assert.deepEqual(status(r1), { failed: 0, not_proven: 0, passed: 1, skipped: 0 }, show(r1));
    const r2 = crun('jest', dir, JSON_ARGS, { env });
    assert.equal(status(r2) && status(r2).passed, 0, `undeclared: never passed\n${show(r2)}`);
    assert.match(r2.stdout + r2.stderr, /not proven: undeclared service/, show(r2));
  } finally {
    svc.stop();
  }
});
