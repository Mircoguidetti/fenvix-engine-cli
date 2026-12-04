'use strict';
// Work order 20261204-backenly-reds, Amendment 1: the undeclared-service guard (src/svcguard.js). In a job without
// FENVIX_JOB_SERVICES, a run that talks to an outside service ends "not proven: undeclared service" and never reports
// a test passed; a red stays red.
//
//   prisma-f3b  only Prisma's library engine talks to Postgres (no socket of it is a handle): BUG=1 is red serially;
//               the engine must not call it passed (gate item 3; F3b of new-brain fixtures/clock-rule over Prisma)
//   psql        a child process (psql) reads the database's clock (gate item 4, the I4 probe)
//   no trip     children with pipes, a fork with IPC and a server of this process: the run is proven as usual
//
// Needs Docker (postgres:16-alpine), psql, and Linux; skipped otherwise.
// Run: cd node && node --test test/service-guard.test.js
const { test } = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { fixture, crun, show } = require('./runner-helpers');

const BIN_DIR = path.join(path.resolve(__dirname, '..'), 'node_modules', '.bin');

function docker(...a) { return spawnSync('docker', a, { encoding: 'utf8', timeout: 120000 }); }

function startPostgres() {
  if (process.platform !== 'linux' || docker('version').status !== 0) return null;
  const name = `detjs-service-guard-${process.pid}`;
  if (docker('run', '-d', '--rm', '--name', name, '-e', 'POSTGRES_PASSWORD=pw', '-p', '127.0.0.1::5432', 'postgres:16-alpine').status !== 0) return null;
  const stop = () => docker('rm', '-f', '-v', name);
  const port = (docker('port', name, '5432/tcp').stdout || '').trim().split('\n')[0].split(':').pop();
  for (let i = 0; i < 120; i++) {
    if (docker('exec', name, 'pg_isready', '-U', 'postgres', '-h', '127.0.0.1').status === 0) {
      return { url: `postgres://postgres:pw@127.0.0.1:${port}/postgres`, port, stop };
    }
    spawnSync('sleep', ['0.5']);
  }
  stop();
  return null;
}

function status(r) {
  const m = /detjs: status: failed=(\d+) not_proven=(\d+) passed=(\d+) skipped=(\d+)/.exec(`${r.stdout}\n${r.stderr}`);
  return m ? { failed: +m[1], not_proven: +m[2], passed: +m[3], skipped: +m[4] } : null;
}
const JEST = { 'jest.config.js': "module.exports = { testMatch: ['**/t/**/*.test.js'], testEnvironment: 'node' };\n" };

test('undeclared service: Prisma only, a psql child; no trip on local children and servers', { timeout: 900000 }, (t) => {
  const pg = startPostgres();
  if (!pg) { t.skip('no Docker or not Linux'); return; }
  const hasPsql = spawnSync('psql', ['--version']).status === 0;
  try {
    // ---- prisma-f3b
    const dir = fixture('service-guard', 'prisma-f3b', {
      ...JEST,
      'prisma/schema.prisma': `generator client {\n  provider = "prisma-client-js"\n  output   = "../client"\n}\ndatasource db {\n  provider = "postgresql"\n  url      = env("H1_PG")\n}\nmodel Stamp {\n  id Int @id @default(autoincrement())\n}\n`,
      // the app: markIdle() must stamp last_seen two hours back; BUG=1 stamps it now
      't/idle.test.js': `const { PrismaClient } = require('../client');
const prisma = new PrismaClient();
const T = 'seen_' + process.pid;
beforeAll(() => prisma.$executeRawUnsafe('create table ' + T + ' (id int, last_seen timestamptz)'));
afterAll(async () => { await prisma.$executeRawUnsafe('drop table ' + T); await prisma.$disconnect(); });
const markIdle = (id) => prisma.$executeRawUnsafe('insert into ' + T + ' values ($1, $2)', id,
  new Date(Date.now() - (process.env.BUG === '1' ? 0 : 2 * 3600 * 1000)));
test('an idle row is found by the service idle query', async () => {
  await markIdle(1);
  const [{ n }] = await prisma.$queryRawUnsafe("select count(*)::int as n from " + T + " where last_seen < now() - interval '1 hour'");
  expect(n).toBe(1);
});
`,
    });
    const env = { H1_PG: pg.url };
    const gen = spawnSync(path.join(BIN_DIR, 'prisma'), ['generate', '--schema', 'prisma/schema.prisma'], { cwd: dir, encoding: 'utf8', env: { ...process.env, ...env } });
    assert.equal(gen.status, 0, gen.stderr);
    const serial = spawnSync(path.join(BIN_DIR, 'jest'), ['--ci'], { cwd: dir, encoding: 'utf8', env: { ...process.env, ...env, BUG: '1', CI: 'true' } });
    assert.notEqual(serial.status, 0, 'BUG=1 is red serially');
    const r = crun('jest', dir, ['--ci'], { env: { ...env, BUG: '1' } });
    assert.equal(status(r) && status(r).passed, 0, `never passed\n${show(r)}`);
    assert.notEqual(r.status, 0, show(r));
    assert.match(r.stdout + r.stderr, /not proven: undeclared service.*native service client: prisma library engine/, show(r));

    // ---- psql (the I4 probe)
    if (hasPsql) {
      const d2 = fixture('service-guard', 'psql', {
        ...JEST,
        't/psql.test.js': `const { execSync } = require('node:child_process');
test('the database clock agrees with the test clock', () => {
  const db = Date.parse(execSync('psql -tAc "select now()"', { encoding: 'utf8' }).trim());
  expect(Math.abs(db - Date.now())).toBeLessThan(60000);
});
`,
      });
      const penv = { PGHOST: '127.0.0.1', PGPORT: pg.port, PGUSER: 'postgres', PGPASSWORD: 'pw', PGDATABASE: 'postgres' };
      for (let i = 0; i < 3; i++) {
        const p = crun('jest', d2, ['--ci'], { env: penv, cache: false });
        assert.equal(status(p) && status(p).passed, 0, `psql run ${i}: never passed\n${show(p)}`);
        assert.match(p.stdout + p.stderr, /not proven: undeclared service.*descendant \d+ \(psql\) tcp/, `psql run ${i}\n${show(p)}`);
      }
    } else {
      t.diagnostic('psql not installed: the I4 probe is not run');
    }

    // ---- no trip
    const d3 = fixture('service-guard', 'no-trip', {
      ...JEST,
      'kid.js': "process.on('message', (m) => { process.send(m + 1); });\n",
      't/kids.test.js': `const { execSync, spawn, fork } = require('node:child_process');
const http = require('node:http');
const path = require('node:path');
test('children with pipes, a fork with IPC, and a server of this process', async () => {
  expect(execSync('node -e "console.log(1)"', { encoding: 'utf8' }).trim()).toBe('1');
  const k = fork(path.join(__dirname, '..', 'kid.js'));
  const got = await new Promise((r) => { k.once('message', r); k.send(1); });
  k.kill();
  expect(got).toBe(2);
  const c = spawn('cat', [], { stdio: ['pipe', 'pipe', 'pipe', 'pipe'] });
  const out = await new Promise((r) => { let s = ''; c.stdout.on('data', (d) => { s += d; }); c.on('close', () => r(s)); c.stdin.end('hi'); });
  expect(out).toBe('hi');
  const srv = http.createServer((q, s) => s.end('ok')).listen(0);
  await new Promise((r) => srv.once('listening', r));
  const body = await (await fetch('http://127.0.0.1:' + srv.address().port + '/')).text();
  srv.close();
  expect(body).toBe('ok');
});
`,
    });
    for (let i = 0; i < 3; i++) {
      const n = crun('jest', d3, ['--ci'], { cache: false });
      assert.deepEqual(status(n), { failed: 0, not_proven: 0, passed: 1, skipped: 0 }, `no-trip run ${i}\n${show(n)}`);
      assert.doesNotMatch(n.stdout + n.stderr, /undeclared service/, show(n));
    }
  } finally {
    pg.stop();
  }
});
