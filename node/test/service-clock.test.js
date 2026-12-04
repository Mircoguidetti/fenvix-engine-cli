'use strict';
// Work order 20261204-backenly-reds, step 2 (H1 clock, H3 timers): a Jest project against a real Postgres, through
// `pg` (a TCP connection the test file opens) and Prisma's library engine (a connection native code keeps: no socket of
// it is an active handle, and the engine is loaded with the Jest realm's own process.dlopen).
//
//   H1  while the test talks to a real service, the wall clock is the real one (the database stamps rows with its real
//       now()); the read is recorded and the test is not reusable. A test file with no service keeps the virtual day
//       and is reused with proof.
//   H3  a Prisma query in flight counts as pending I/O: a longer virtual timer does not fire before it.
//   A test that is red serially stays red under the engine.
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
  // a connection the file opens (pg)
  't/pg.test.js': `const { Pool } = require('pg');
const pool = new Pool({ connectionString: process.env.H1_PG });
beforeAll(() => pool.query('select 1'));
afterAll(() => pool.end());
test('pg H1: a row stamped by the database is recent by the test clock', async () => {
  const before = Date.now();
  const { rows } = await pool.query('select now() as t');
  const after = Date.now();
  expect(rows[0].t.getTime()).toBeGreaterThanOrEqual(before - 5000);
  expect(rows[0].t.getTime()).toBeLessThanOrEqual(after + 5000);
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
test('prisma H1: a row stamped by the database is recent by the test clock', async () => {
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

/** name -> passed | failed, from the Jest JSON report of the run (report.json in the project). */
function outcomes(dir) {
  const rep = JSON.parse(fs.readFileSync(path.join(dir, 'report.json'), 'utf8'));
  const out = {};
  for (const f of rep.testResults) for (const a of f.assertionResults) out[a.title] = a.status;
  return out;
}
const JSON_ARGS = ['--json', '--outputFile=report.json'];

test('H1/H3: a test that talks to a real service reads the real wall clock; a Prisma query in flight is pending I/O', { timeout: 900000 }, (t) => {
  const pg = startPostgres();
  if (!pg) { t.skip('no Docker and no DETJS_TEST_PG'); return; }
  try {
    const dir = fixture('service-clock', 'h1', FILES);
    const env = { H1_PG: pg.url };
    const gen = spawnSync(path.join(BIN_DIR, 'prisma'), ['generate', '--schema', 'prisma/schema.prisma'], { cwd: dir, encoding: 'utf8', env: { ...process.env, ...env } });
    assert.equal(gen.status, 0, gen.stderr);
    const jest = path.join(BIN_DIR, 'jest');

    // serially: everything passes but the two tests that are red by construction
    const s = spawnSync(jest, JSON_ARGS, { cwd: dir, encoding: 'utf8', env: { ...process.env, ...env, CI: 'true' } });
    const so = outcomes(dir);
    assert.equal(Object.keys(so).length, 6, `serial: 6 tests\n${s.stderr}`);
    for (const [n, o] of Object.entries(so)) assert.equal(o, RED.some((x) => n.startsWith(x)) ? 'failed' : 'passed', `serial: ${n}\n${s.stderr}`);

    // under the engine (with the cache: the clock restarts at the virtual day): the same outcomes
    const r1 = crun('jest', dir, JSON_ARGS, { env });
    const eo = outcomes(dir);
    assert.deepEqual(eo, so, `engine outcomes differ from serial\n${show(r1)}`);
    // the file with no service read the virtual day (UTC midnight)
    const alone = Number(fs.readFileSync(path.join(dir, 'alone-now.txt'), 'utf8'));
    assert.equal(alone % 86400000, 0, `the test with no service read ${new Date(alone).toISOString()}, not the virtual day`);
    // the service tests are not reusable, for the real clock (or the network connection the file opened)
    const nc = (r1.summary && r1.summary.not_cached_detail) || {};
    for (const k of ['t/prisma.test.js::prisma H1: a row stamped by the database is recent by the test clock',
      't/pg.test.js::pg H1: a row stamped by the database is recent by the test clock']) {
      assert.match(String(nc[k]), /talked to a real service|network connection/, `${k}\n${JSON.stringify(nc)}`);
    }

    // a second run reuses the file with no service, and only it
    const r2 = crun('jest', dir, JSON_ARGS, { env });
    const reused = ((r2.summary && r2.summary.reused_files_list) || []).map((f) => f.split('@@')[0]);
    assert.deepEqual(reused, ['t/alone.test.js'], show(r2));
    // (the reused file does not run, so it is not in Jest's report)
    assert.deepEqual(outcomes(dir), Object.fromEntries(Object.entries(so).filter(([n]) => !n.startsWith('no service'))), show(r2));
  } finally {
    pg.stop();
  }
});
