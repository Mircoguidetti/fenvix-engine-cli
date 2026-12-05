'use strict';
// The owner's first probes of code review round 1 of 0b8bca82 (new-brain main-eng-review-skip-fix-code-round-1, SK-3),
// on the Vitest picked by VITEST=<version> (node/test/vitest-skip-matrix.test.js runs every installed version).
//   1. an `aroundEach` teardown after a skip: its events belong to the skipped test, as a passing test's do (they
//      fell outside every test before: onAfterRetryTask ended the test before the teardown), in serial and lanes;
//   2. --bail, a failing `aroundEach` teardown and retry: detjs equals Vitest's JSON (outcomes and exit);
//   3. a project runner whose own onAfterRetryTask throws: the fallback still ends the skipped test from Vitest's
//      final state.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { run, fixture } = require('./harness');

const V = process.env.VITEST || '5.1.0';
const major = Number(V.split('.')[0]);
const hasAroundEach = major > 4 || (major === 4 && !V.startsWith('4.0.'));
const T = { timeout: 300000 };
const BIN = process.env.DETJS_BIN || path.resolve(__dirname, '..', '..', 'bin', 'detjs.js');

function check(r) {
  const info = `\nplain vitest: ${JSON.stringify(r.plain)} exit ${r.plainStatus}\ndet-outcomes: ${JSON.stringify(r.det)}\n`
    + `trace: ${JSON.stringify(r.trace)}\ndetjs exit ${r.status}\n${r.out.slice(-1500)}`;
  assert.ok(r.plain && r.det, `missing result${info}`);
  assert.deepEqual(r.det, r.plain, `det-outcomes differ from plain Vitest${info}`);
  assert.deepEqual(r.trace, r.plain, `trace differs from plain Vitest${info}`);
  assert.equal(r.status !== 0, r.plainStatus !== 0, `exit status differs${info}`);
}

test(`[vitest ${V}] probe 1: an aroundEach teardown after skip() is part of the skipped test, serial and lanes`,
  { ...T, skip: !hasAroundEach && 'no aroundEach before Vitest 4.1' }, () => {
    const body = `import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
describe('d', () => {
  V.aroundEach(async (runTest, ctx) => { await runTest(); globalThis.__m = Math.random(); fs.writeFileSync(path.join(os.tmpdir(), 'detjs-probe1-' + process.pid), 'x'); });
  test('skips', ({ skip }) => { skip(); });
  test('passes', () => {});
});
test('after', () => {});`;
    const dir = fixture(V, 'probe1-aroundEach-teardown', body);
    const seen = [];
    for (const extra of [[], ['--det-workers=2']]) {
      const env = { ...process.env };
      for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS']) delete env[k];
      const r = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det', ...extra], { cwd: dir, encoding: 'utf8', env, timeout: 180000 });
      assert.equal(r.status, 0, `${r.stdout}\n${r.stderr}`);
      const tests = fs.readFileSync(path.join(dir, '.detjs', 'trace.jsonl'), 'utf8').split('\n')
        .filter((l) => l.startsWith('{"type":"test"')).map((l) => JSON.parse(l));
      const ev = Object.fromEntries(tests.map((t) => [t.nodeid.split('::').slice(1).join('::'),
        [t.outcome, t.events.filter((e) => e.o === 'Math.random').length]]));
      seen.push(ev);
    }
    // the skipped test holds its teardown's Math.random read, like the passing one; the same in serial and lanes
    assert.deepEqual(seen[0], { 'd::skips': ['skipped', 1], 'd::passes': ['passed', 1], after: ['passed', 0] });
    assert.deepEqual(seen[1], seen[0]);
  });

test(`[vitest ${V}] probe 2: --bail, a failing aroundEach teardown and retry: detjs equals Vitest`,
  { ...T, skip: !hasAroundEach && 'no aroundEach before Vitest 4.1' }, () => {
    check(run(V, 'probe2-bail-aroundEach-retry', `
describe.concurrent('c', () => {
  V.aroundEach(async (runTest, ctx) => { await runTest(); if (ctx.task.name.startsWith('c retry')) throw new Error('teardown broke'); });
  test('c fails first', async () => { expect(1).toBe(2); });
  test('c retry', { retry: 1 }, async ({ skip }) => { await new Promise((r) => setTimeout(r, 20)); skip(); });
  test('c passes late', async () => { await new Promise((r) => setTimeout(r, 40)); });
});
test('after', () => {});`, { bail: 1 }));
  });

test(`[vitest ${V}] probe 3: a project runner whose onAfterRetryTask throws; a test that skips itself`, T, () => {
  const base = major >= 5 ? `import { TestRunner as Base } from 'vitest';` : `import { VitestTestRunner as Base } from 'vitest/runners';`;
  check(run(V, 'probe3-runner-throws', `
test('skips', ({ skip }) => { skip(); });
test('passes', () => {});
test('fails', () => { expect(1).toBe(2); });`, { runner: './runner.mjs' }, {
    'runner.mjs': `${base}
export default class R extends Base {
  async onAfterRetryTask() { throw new Error('project runner onAfterRetryTask broke'); }
}
`,
  }));
});

// SK2-8 / SK2-9 (code review round 2, amendment): two non-concurrent tests that overlap (sibling suites under
// describe.concurrent, each test { concurrent: false }; the order fixed by promises) get their own records, the
// outcomes Vitest gives, and the mark uncontrolled.overlap: never IDENTICAL in detjs verify; a plain test stays stable.
test(`[vitest ${V}] probe 4: overlapping non-concurrent tests: Vitest's outcomes, never IDENTICAL`, T, () => {
  const body = `
let ra; let rb; const pa = new Promise((r) => { ra = r; }); const pb = new Promise((r) => { rb = r; });
describe.concurrent('outer', () => {
  describe('s1', () => {
    V.afterEach(async () => { await pb; });
    test('a', { concurrent: false }, () => { ra(); });
  });
  describe('s2', () => {
    V.beforeAll(async () => { await pa; });
    test('b', { concurrent: false }, () => { rb(); });
  });
});
test('c plain', () => { expect(1).toBe(1); });`;
  const r = run(V, 'probe4-overlap', body);
  check(r);
  const env = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS']) delete env[k];
  for (const n of ['1', '2']) {
    const x = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det', '--det-epoch=2026-12-05T00:00:00Z', `--det-trace=t${n}.jsonl`], { cwd: r.dir, encoding: 'utf8', env, timeout: 180000 });
    assert.equal(x.status, 0, `${x.stdout}\n${x.stderr}`);
  }
  const v = spawnSync(process.execPath, [BIN, 'verify', 't1.jsonl', 't2.jsonl', '--json'], { cwd: r.dir, encoding: 'utf8', env, timeout: 180000 });
  const by = Object.fromEntries(JSON.parse(v.stdout).tests.map((t) => [t.nodeid.split('::').pop(), t.status]));
  assert.deepEqual(by, { a: 'not-proven', b: 'not-proven', 'c plain': 'stable' }, v.stdout.slice(0, 3000));
});
