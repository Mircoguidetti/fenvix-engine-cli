'use strict';
// Round 2 review of c11c1d5d: SK-3 probe 1 (an aroundEach teardown after skip() belongs to the skipped test, as a
// passing test's does) where the shell's getHooks lookup does not reach the test files' runner instance:
//   A. a project runner (config.runner, composed with detjs' runner, G-1437): makeRunner without loadBaseRunner;
//   B. pool vmThreads, two files: getHooks is cached from the first file's vm context only.
// Uses the commit's own harness (node/test/vitest-skip/harness.js). VITEST=<version> (4.1+).
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
// from the code review round 2 of c11c1d5d (new-brain fixtures/skip-fix-code-review-2), paths adapted
const { fixture } = require('./harness');
const BIN = process.env.DETJS_BIN || path.resolve(__dirname, '..', '..', 'bin', 'detjs.js');

const V = process.env.VITEST || '5.1.0';
const major = Number(V.split('.')[0]);
// the file's stated domain is Vitest 4.1+ (aroundEach): earlier versions skip (gated here when copied into node/test)
const T = { timeout: 300000, skip: !(major > 4 || (major === 4 && !V.startsWith('4.0.'))) && 'no aroundEach before Vitest 4.1' };
const body = (tag) => `import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
describe('d', () => {
  V.aroundEach(async (runTest, ctx) => { await runTest(); globalThis.__m = Math.random(); });
  test('skips${tag}', ({ skip }) => { skip(); });
  test('passes${tag}', () => {});
});
test('after${tag}', () => {});`;

function traceOf(dir) {
  const env = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS']) delete env[k];
  const r = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det'], { cwd: dir, encoding: 'utf8', env, timeout: 180000 });
  const tests = fs.readFileSync(path.join(dir, '.detjs', 'trace.jsonl'), 'utf8').split('\n')
    .filter((l) => l.startsWith('{"type":"test"')).map((l) => JSON.parse(l));
  return { status: r.status, out: `${r.stdout}\n${r.stderr}`, ev: Object.fromEntries(tests.map((t) => [t.nodeid,
    [t.outcome, t.events.filter((e) => e.o === 'Math.random').length]])) };
}

test(`[vitest ${V}] probe 1 under a project runner (composed)`, T, () => {
  const base = major >= 5 ? `import { TestRunner as Base } from 'vitest';` : `import { VitestTestRunner as Base } from 'vitest/runners';`;
  const dir = fixture(V, 'r2-probe1-project-runner', body(''), { runner: './runner.mjs' },
    { 'runner.mjs': `${base}\nexport default class R extends Base {}\n` });
  const r = traceOf(dir);
  assert.equal(r.status, 0, r.out);
  assert.deepEqual(r.ev, { 'tests/a.test.mjs::d::skips': ['skipped', 1], 'tests/a.test.mjs::d::passes': ['passed', 1], 'tests/a.test.mjs::after': ['passed', 0] }, 'actual ' + JSON.stringify(r.ev));
});

test(`[vitest ${V}] probe 1 in pool vmThreads, two files`, T, () => {
  const dir = fixture(V, 'r2-probe1-vmthreads', body(''), { pool: 'vmThreads' },
    { 'tests/b.test.mjs': `import { test, describe } from 'vitest';\nimport * as V from 'vitest';\n${body('')}\n` });
  const r = traceOf(dir);
  assert.equal(r.status, 0, r.out);
  const want = {};
  for (const f of ['a', 'b']) Object.assign(want, { [`tests/${f}.test.mjs::d::skips`]: ['skipped', 1], [`tests/${f}.test.mjs::d::passes`]: ['passed', 1], [`tests/${f}.test.mjs::after`]: ['passed', 0] });
  assert.deepEqual(r.ev, want, 'actual ' + JSON.stringify(r.ev));
});
