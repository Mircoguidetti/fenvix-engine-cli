'use strict';
// Database lanes v1 (runner/dblanes.py; eng review dbl-v1 in new-brain): the engine seams R3, R4 and R10's channel.
//   T9  (R4): two lanes on one Postgres port pair as `shared-service` without R2, and do not after R2 (the runner's
//       service key); the trace records the key as meta.parallel.lane_services.
//   T11 (R10 channel): every file's boundary measurement reaches meta.parallel.db, and the measuring psql child is not
//       an event of any test.
// A stand-in `psql` (a Node script) answers the measurement: the Postgres side of R10 has its own tests
// (tests/test_dblanes.py T12, T13); here only the channel is under test.
const { test, describe, before, after } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const net = require('node:net');
const { spawnSync } = require('node:child_process');
const { BIN, TMP, readTrace } = require('./helpers');

const T = { timeout: 600000 };
const BASE = path.join(TMP, 'dblanes');
fs.mkdirSync(BASE, { recursive: true });
const EXT = { vitest: '.test.mjs', jest: '.test.js' };

// -- T9 unit ---------------------------------------------------------------------------------------------------------
describe('T9 R4: the service key does not pair after R2', () => {
  const { hazards } = require('../src/parallel');
  const fp = (o) => ({ footprint: { w: [], r: [], l: [], listen: [], connect: [], ...o } });
  const markers = new Map([['a.test.js', fp({ connect: ['5432'] })], ['b.test.js', fp({ connect: ['5432'] })]]);
  const laneOf = new Map([['a.test.js', 0], ['b.test.js', 1]]);
  test('without R2: shared-service; with the runner key: none; another key still pairs', () => {
    // protects=R4; fails_when=two lanes on one Postgres port report shared-service after R2, or none without R2;
    // no_claim=other hazard kinds
    assert.deepEqual(hazards(markers, laneOf).map((h) => `${h.kind} ${h.what}`), ['shared-service 5432']);
    assert.deepEqual(hazards(markers, laneOf, [], ['5432']), []);
    const m2 = new Map([['a.test.js', fp({ connect: ['5432', '6379'] })], ['b.test.js', fp({ connect: ['5432', '6379'] })]]);
    assert.deepEqual(hazards(m2, laneOf, [], ['5432']).map((h) => `${h.kind} ${h.what}`), ['shared-service 6379']);
    const m3 = new Map([['a.test.js', fp({ w: ['x.txt'], connect: ['5432'] })], ['b.test.js', fp({ r: ['x.txt'], connect: ['5432'] })]]);
    assert.deepEqual(hazards(m3, laneOf, [], ['5432']).map((h) => h.kind), ['read-write']);
  });
});

// -- T9 / T11 integration ----------------------------------------------------------------------------------------------
const FAKE_PSQL = `#!/usr/bin/env node
// stand-in psql for the R10 channel test: logs each call, answers statement 1 and the whole measurement
const fs = require('node:fs');
const a = process.argv.slice(2);
const db = a[a.indexOf('-d') + 1];
fs.appendFileSync(process.env.FAKE_PSQL_LOG, JSON.stringify({ db, c: a.includes('-c'), pw: process.env.PGPASSWORD || null }) + '\\n');
if (a.includes('-c')) { process.stdout.write('ACT 0\\n'); process.exit(0); }
process.stdout.write('ACT 0\\nRESET -\\nC public.t 1 1\\nF public.t 100\\nCAT ' + db + '\\nLO x\\n');
`;

function cleanEnv(extra = {}) {
  const env = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS', 'NODE_TEST_CONTEXT', 'DETJS_SEED', 'DETJS_CACHE_DIR', 'JEST_WORKER_ID', 'VITEST_POOL_ID', 'VITEST_WORKER_ID',
    'DETJS_FOOTPRINT_SKIP_DIRS', 'DETJS_CACHE_SKIP_DIRS', 'DETJS_HAZARD_RERUN', 'DETJS_HAZARD_RECURSIVE', 'DETJS_HAZARD_SHARED_SERVICE', 'DETJS_DB_LANES', 'DATABASE_URL']) delete env[k];
  return { ...env, ...extra };
}

let server;
let port;
before(async () => {
  server = net.createServer((s) => s.end());
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  port = server.address().port;
});
after(() => server && server.close());

function project(runner) {
  const dir = path.join(BASE, runner);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(path.join(dir, 'tests'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'package.json'), JSON.stringify({ name: `dblanes-${runner}`, private: true }));
  if (runner === 'vitest') fs.writeFileSync(path.join(dir, 'vitest.config.mjs'), "export default { test: { include: ['tests/**/*.test.mjs'] } };\n");
  else fs.writeFileSync(path.join(dir, 'jest.config.js'), "module.exports = { testMatch: ['**/tests/**/*.test.js'], testEnvironment: 'node' };\n");
  const head = runner === 'vitest' ? "import { test, expect } from 'vitest'; import net from 'node:net'; import fs from 'node:fs';" : "const net = require('node:net'); const fs = require('node:fs');";
  // each file connects to the "service" (a loopback listener on the Postgres port) and records the address it sees
  const body = (n) => `${head}
test('${n} sees its lane database', async () => {
  await new Promise((res, rej) => { const s = net.connect(Number(process.env.SVC_PORT), '127.0.0.1', () => { s.end(); res(); }); s.on('error', rej); });
  fs.writeFileSync(process.env.SEEN_DIR + '/${n}', String(process.env.DATABASE_URL));
  expect(1).toBe(1);
});
`;
  for (const n of ['x', 'y']) fs.writeFileSync(path.join(dir, 'tests', `${n}${EXT[runner]}`), body(n));
  fs.writeFileSync(path.join(dir, 'plan.json'), JSON.stringify({ lanes: [[`tests/x${EXT[runner]}`], [`tests/y${EXT[runner]}`]] }));
  fs.writeFileSync(path.join(dir, 'psql'), FAKE_PSQL, { mode: 0o755 });
  fs.mkdirSync(path.join(dir, 'seen'));
  return dir;
}

function det(runner, dir, withDb) {
  const cfgPath = path.join(dir, 'dblanes-config.json');
  fs.writeFileSync(cfgPath, JSON.stringify({
    version: 1, run: 'abc', service_key: String(port), psql: path.join(dir, 'psql'),
    admin: { host: '127.0.0.1', port, user: 'postgres', password: 'secret-pw' },
    lanes: [0, 1].map((k) => ({ db: `fenvix_lane_abc_${k + 1}`, env: { DATABASE_URL: `postgres://u:p@127.0.0.1:${port}/fenvix_lane_abc_${k + 1}` } })),
    act_sql: 'SELECT 1', measure_sql: 'SELECT 1;',
  }), { mode: 0o600 });
  const runnerArgs = runner === 'vitest' ? ['run'] : [];
  const r = spawnSync(process.execPath, [BIN, runner, ...runnerArgs, '--det', '--det-epoch=fixed', '--det-plan=plan.json'], {
    cwd: dir, encoding: 'utf8', timeout: 300000,
    env: cleanEnv({ SVC_PORT: String(port), SEEN_DIR: path.join(dir, 'seen'), FAKE_PSQL_LOG: path.join(dir, 'psql.log'), DATABASE_URL: `postgres://u:p@127.0.0.1:${port}/appdb`,
      DETJS_HAZARD_RERUN: '1', ...(withDb ? { DETJS_DB_LANES: cfgPath } : {}) }),
  });
  let trace = null;
  try { trace = readTrace(path.join(dir, '.detjs', 'trace.jsonl')); } catch { /* none */ }
  return { r, trace, show: `status=${r.status}\nstdout=${(r.stdout || '').slice(-2000)}\nstderr=${(r.stderr || '').slice(-3000)}` };
}

for (const runner of ['vitest', 'jest']) {
  describe(`T9/T11 integration (${runner})`, () => {
    test('without database lanes: the shared Postgres port pairs the two lanes (trunk behaviour)', T, () => {
      const dir = project(runner);
      const { trace, show } = det(runner, dir, false);
      assert.ok(trace, show);
      const p = trace.header.meta.parallel;
      assert.equal(p.workers, 2, show);
      assert.deepEqual(p.hazards.map((h) => `${h.kind} ${h.what}`), [`shared-service ${port}`], show);
      assert.equal(p.db, undefined);
      assert.equal(p.lane_services, undefined);
    });

    test('with database lanes: no pair, lane_services recorded, a measurement per file, lane addresses (R3), no psql event', T, () => {
      // protects=R4 + R10 channel (+ R3 for this runner); fails_when=a boundary measurement is missing from
      // meta.parallel.db, or the psql child appears as a test event; no_claim=the measurement's content (T12)
      const dir = project(runner);
      const { trace, show } = det(runner, dir, true);
      assert.ok(trace, show);
      const p = trace.header.meta.parallel;
      assert.equal(p.workers, 2, show);
      assert.deepEqual(p.hazards, [], show);
      assert.deepEqual(p.lane_services, [String(port)]);
      const files = [`tests/x${EXT[runner]}`, `tests/y${EXT[runner]}`];
      assert.deepEqual(p.db.order, files);
      files.forEach((f, k) => {
        const d = p.db.files[f];
        assert.ok(d, `no measurement for ${f}: ${JSON.stringify(p.db)}`);
        assert.equal(d.lane, k);
        assert.equal(d.db, `fenvix_lane_abc_${k + 1}`);
        assert.match(d.m, new RegExp(`^ACT 0\\nRESET -\\nC public.t 1 1\\nF public.t 100\\nCAT fenvix_lane_abc_${k + 1}\\nLO x\\n$`));
        assert.equal(typeof d.at, 'number');
        assert.ok(d.end >= d.at);
        assert.equal(d.connect_service, true);
      });
      // R3: each lane's test saw its own lane database in DATABASE_URL
      assert.match(fs.readFileSync(path.join(dir, 'seen', 'x'), 'utf8'), /\/fenvix_lane_abc_1$/);
      assert.match(fs.readFileSync(path.join(dir, 'seen', 'y'), 'utf8'), /\/fenvix_lane_abc_2$/);
      // the measuring child: the admin password reached psql only through PGPASSWORD, and no test recorded a child
      const calls = fs.readFileSync(path.join(dir, 'psql.log'), 'utf8').trim().split('\n').map((l) => JSON.parse(l));
      assert.ok(calls.length >= 4 && calls.every((c) => c.pw === 'secret-pw'), JSON.stringify(calls));
      for (const t of trace.tests) assert.ok(!JSON.stringify(t).includes('uncontrolled.child'), JSON.stringify(t).slice(0, 2000));
      assert.ok(trace.tests.length === 2 && trace.tests.every((t) => t.outcome === 'passed'), show);
      // the configuration reached the run directory, not the test processes' environment
      assert.ok(!JSON.stringify(trace.header.meta).includes('secret-pw'));
    });
  });
}
