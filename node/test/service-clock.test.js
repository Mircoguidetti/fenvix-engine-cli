'use strict';
// Work order 20261204-backenly-reds, step 2 (H1 clock, H3 timers): a Jest project against a real Postgres, through
// `pg` and Prisma's library engine (a connection native code keeps: no socket of it is an active handle, and the engine
// is loaded with the Jest realm's own process.dlopen).
//
//   H1 (the order's rule, the default)  a test that reads the wall clock while an exchange is pending on a connection
//       that existed when its file started (here: opened by the test environment, before the file) reads the real
//       one; the read is recorded and the test is not reusable. A file with no service keeps the virtual day and is
//       reused with proof.
//   H3  a Prisma query in flight counts as pending I/O: a longer virtual timer does not fire before it.
//   left red by the order's H1 (input of the clock /plan-eng-review): a Date read before or after the query, on a
//       connection the file opened. The CANDIDATE rule (--det-service-clock=open: real time whenever a service
//       connection is open) turns them green; it is not the default.
//   A test that is red serially stays red under the engine, with either rule.
//
// Needs Docker (a postgres:16-alpine container) or DETJS_TEST_PG=<postgres url>; skipped otherwise.
// Run: cd node && node --test test/service-clock.test.js
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { fixture, crun, show } = require('./runner-helpers');

const NODE_DIR = path.resolve(__dirname, '..');
const BIN_DIR = path.join(NODE_DIR, 'node_modules', '.bin');

function docker(...a) { return spawnSync('docker', a, { encoding: 'utf8', timeout: 120000 }); }

/** A Postgres URL: DETJS_TEST_PG, or a throwaway container (removed by `stop`); null when neither is available. */
function startPostgres() {
  if (process.env.DETJS_TEST_PG) return { url: process.env.DETJS_TEST_PG, stop() {} };
  if (docker('version').status !== 0) return null;
  const name = `detjs-service-clock-${process.pid}`;
  const r = docker('run', '-d', '--rm', '--name', name, '-e', 'POSTGRES_PASSWORD=pw', '-p', '127.0.0.1::5432', 'postgres:16-alpine');
  if (r.status !== 0) return null;
  const stop = () => docker('rm', '-f', '-v', name);
  const port = (docker('port', name, '5432/tcp').stdout || '').trim().split('\n')[0].split(':').pop();
  for (let i = 0; i < 120; i++) {
    if (docker('exec', name, 'pg_isready', '-U', 'postgres', '-h', '127.0.0.1').status === 0) {
      return { url: `postgres://postgres:pw@127.0.0.1:${port}/postgres`, stop };
    }
    spawnSync('sleep', ['0.5']);
  }
  stop();
  return null;
}

const SCHEMA = `generator client {
  provider = "prisma-client-js"
  output   = "../client"
}
datasource db {
  provider = "postgresql"
  url      = env("H1_PG")
}
model Stamp {
  id Int      @id @default(autoincrement())
  at DateTime @default(now())
}
`;

const FILES = {
  'jest.config.js': "module.exports = { testMatch: ['**/t/**/*.test.js'], testEnvironment: 'node' };\n",
  'prisma/schema.prisma': SCHEMA,
  // a test environment that opens a connection before the test file starts
  'env/pg-env.js': `const { TestEnvironment } = require('jest-environment-node');
const { Client } = require('pg');
module.exports = class PgEnv extends TestEnvironment {
  async setup() {
    await super.setup();
    this.client = new Client({ connectionString: process.env.H1_PG });
    await this.client.connect();
    await this.client.query('select 1');
    const c = this.client;
    this.global.db = { query: (q) => c.query(q) };
  }
  async teardown() { await this.client.end(); await super.teardown(); }
};
`,
  't/early.test.js': `/** @jest-environment ./env/pg-env.js */
test('pg H1: a clock read while the query is pending agrees with the database', async () => {
  const p = db.query('select now() as t');
  const during = Date.now();
  const { rows } = await p;
  expect(Math.abs(rows[0].t.getTime() - during)).toBeLessThan(5000);
});
test('pg stays red (pending): the test clock is an hour ahead of the database', async () => {
  const p = db.query('select now() as t');
  const during = Date.now();
  const { rows } = await p;
  expect(during).toBeGreaterThan(rows[0].t.getTime() + 3600e3);
});
`,
  // a connection the file opens itself
  't/pg.test.js': `const { Pool } = require('pg');
const pool = new Pool({ connectionString: process.env.H1_PG });
beforeAll(() => pool.query('select 1'));
afterAll(() => pool.end());
test('candidate pg: a row stamped by the database is recent by the test clock read after the query', async () => {
  const { rows } = await pool.query('select now() as t');
  expect(Math.abs(rows[0].t.getTime() - Date.now())).toBeLessThan(5000);
});
test('pg stays red: the test clock is an hour ahead of the database', async () => {
  const { rows } = await pool.query('select now() as t');
  expect(Date.now()).toBeGreaterThan(rows[0].t.getTime() + 3600e3);
});
`,
  // a connection native code keeps (Prisma's library engine)
  't/prisma.test.js': `const { PrismaClient } = require('../client');
const prisma = new PrismaClient();
beforeAll(() => prisma.$connect());
afterAll(() => prisma.$disconnect());
test('candidate prisma: a row stamped by the database is recent by the test clock', async () => {
  const before = Date.now();
  const [{ t }] = await prisma.$queryRaw\`select now() as t\`;
  const after = Date.now();
  expect(t.getTime()).toBeGreaterThanOrEqual(before - 5000);
  expect(t.getTime()).toBeLessThanOrEqual(after + 5000);
});
test('prisma H3: a slow query wins a race against a longer timer', async () => {
  const r = await Promise.race([
    prisma.$queryRaw\`select 1 as ok from pg_sleep(0.5)\`.then(() => 'query'),
    new Promise((res) => setTimeout(() => res('timer'), 3000)),
  ]);
  expect(r).toBe('query');
});
test('prisma stays red: the test clock is an hour ahead of the database', async () => {
  const [{ t }] = await prisma.$queryRaw\`select now() as t\`;
  expect(Date.now()).toBeGreaterThan(t.getTime() + 3600e3);
});
`,
  // no service
  't/alone.test.js': `const fs = require('node:fs');
test('no service: the clock stays virtual', () => {
  fs.writeFileSync('alone-now.txt', String(Date.now()));
  expect(Date.now()).toBeGreaterThan(0);
});
`,
};

const RED = ['pg stays red', 'prisma stays red'];
const CANDIDATE = 'candidate ';

/** name -> passed | failed, from the Jest JSON report of the run (report.json in the project). */
function outcomes(dir) {
  const rep = JSON.parse(fs.readFileSync(path.join(dir, 'report.json'), 'utf8'));
  const out = {};
  for (const f of rep.testResults) for (const a of f.assertionResults) out[a.title] = a.status;
  return out;
}
const JSON_ARGS = ['--json', '--outputFile=report.json'];

test('H1/H3: the rules of the order, and the candidate rule only on request', { timeout: 900000 }, (t) => {
  const pg = startPostgres();
  if (!pg) { t.skip('no Docker and no DETJS_TEST_PG'); return; }
  try {
    const dir = fixture('service-clock', 'h1', FILES);
    const env = { H1_PG: pg.url };
    const gen = spawnSync(path.join(BIN_DIR, 'prisma'), ['generate', '--schema', 'prisma/schema.prisma'], { cwd: dir, encoding: 'utf8', env: { ...process.env, ...env } });
    assert.equal(gen.status, 0, gen.stderr);
    const jest = path.join(BIN_DIR, 'jest');

    // serially: everything passes but the tests that are red by construction
    spawnSync(jest, JSON_ARGS, { cwd: dir, encoding: 'utf8', env: { ...process.env, ...env, CI: 'true' } });
    const so = outcomes(dir);
    assert.equal(Object.keys(so).length, 8, 'serial: 8 tests');
    for (const [n, o] of Object.entries(so)) assert.equal(o, RED.some((x) => n.startsWith(x)) ? 'failed' : 'passed', `serial: ${n}`);

    // under the engine, the order's rules (the default; with the cache: the clock restarts at the virtual day): the
    // serial outcomes, but the two cases left to the clock review
    const r1 = crun('jest', dir, JSON_ARGS, { env });
    const want = Object.fromEntries(Object.entries(so).map(([n, o]) => [n, n.startsWith(CANDIDATE) ? 'failed' : o]));
    assert.deepEqual(outcomes(dir), want, show(r1));
    // the file with no service read the virtual day (UTC midnight)
    const alone = Number(fs.readFileSync(path.join(dir, 'alone-now.txt'), 'utf8'));
    assert.equal(alone % 86400000, 0, `the test with no service read ${new Date(alone).toISOString()}, not the virtual day`);
    // the pending read is recorded: the test is not reusable for the real clock
    const nc = (r1.summary && r1.summary.not_cached_detail) || {};
    assert.match(String(nc['t/early.test.js::pg H1: a clock read while the query is pending agrees with the database']), /talked to a real service|network connection/, JSON.stringify(nc));

    // a second run reuses the file with no service, and only it (a reused file does not run: not in Jest's report)
    const r2 = crun('jest', dir, JSON_ARGS, { env });
    const reused = ((r2.summary && r2.summary.reused_files_list) || []).map((f) => f.split('@@')[0]);
    assert.deepEqual(reused, ['t/alone.test.js'], show(r2));
    assert.deepEqual(outcomes(dir), Object.fromEntries(Object.entries(want).filter(([n]) => !n.startsWith('no service'))), show(r2));

    // the CANDIDATE rule, on request: the serial outcomes, red tests still red
    // (a fresh cache: the clock restarts at the virtual day, as fenvix-run runs it, and nothing is reused)
    fs.rmSync(path.join(dir, '.cache'), { recursive: true, force: true });
    const r3 = crun('jest', dir, JSON_ARGS, { env, det: ['--det', '--det-service-clock=open'] });
    assert.deepEqual(outcomes(dir), so, show(r3));
  } finally {
    pg.stop();
  }
});
