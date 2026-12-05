'use strict';
// A Vitest test that skips itself from its body (`({ skip }) => { if (!cond) skip() }`, `ctx.skip(cond)`): Vitest
// reads it as skipped, but its skip path returns before `onAfterRunTask` (@vitest/runner runTest: "skipped with new
// PendingError"), so detjs left the test open and the next test or the file end closed it as `interrupted`, an error
// in --det-outcomes. plur 2026-12-05: 21 tests that call skip() on a case-sensitive filesystem read as failed.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { project, RUNNERS, BIN } = require('./helpers');

const T = { timeout: 300000 };

const BODY = `
import { afterEach as ae } from 'vitest';
ae(() => {});
test('skips itself', ({ skip }) => { fs.statSync(os.tmpdir()); skip(); expect(1).toBe(2); });
test('skips on a condition', (ctx) => { ctx.skip(true, 'not here'); });
test('runs after', () => { expect(1).toBe(1); });
describe.concurrent('c', () => {
  test('concurrent skip', ({ skip }) => { skip(); });
  test('concurrent pass', () => { expect(2).toBe(2); });
});
test('last skips', ({ skip }) => { skip(); });
`;

test('a test that skips itself from its body is skipped in --det-outcomes and the trace, not interrupted',
  { ...T, skip: !RUNNERS.includes('vitest') && 'vitest not installed' }, () => {
    const dir = project('vitest', 'skip-in-body', { a: BODY });
    const env = { ...process.env };
    for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS']) delete env[k];
    const r = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det', '--det-outcomes=o.json'],
      { cwd: dir, encoding: 'utf8', env, timeout: 120000 });
    const out = `${r.stdout}\n${r.stderr}`;
    assert.equal(r.status, 0, out);
    const o = JSON.parse(fs.readFileSync(path.join(dir, 'o.json'), 'utf8')).outcomes;
    const a = 'tests/a.test.mjs';
    assert.deepEqual(o, {
      [`${a}::skips itself`]: 'skipped',
      [`${a}::skips on a condition`]: 'skipped',
      [`${a}::runs after`]: 'passed',
      [`${a}::c::concurrent skip`]: 'skipped',
      [`${a}::c::concurrent pass`]: 'passed',
      [`${a}::last skips`]: 'skipped',
    });
    const trace = fs.readFileSync(path.join(dir, '.detjs', 'trace.jsonl'), 'utf8').split('\n')
      .filter((l) => l.startsWith('{"type":"test"')).map((l) => JSON.parse(l));
    assert.deepEqual(Object.fromEntries(trace.map((t) => [t.nodeid, t.outcome])), {
      [`${a}::skips itself`]: 'skipped',
      [`${a}::skips on a condition`]: 'skipped',
      [`${a}::runs after`]: 'passed',
      [`${a}::c::concurrent skip`]: 'skipped',
      [`${a}::c::concurrent pass`]: 'passed',
      [`${a}::last skips`]: 'skipped',
    });
  });
