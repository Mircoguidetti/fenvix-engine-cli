'use strict';
// P3 L4, option 3 (founder D1 = A, 2026-11-28, experiment build claude/p3-exp-wall): the virtual wall clock runs on
// through a test file instead of restarting at the epoch for every test.
//
// protects: state an earlier test of the same file left keyed on Date.now() (a cooldown, a reset time, a ledger
//   entry: codex-multi-auth test/runtime-rotation-proxy.test.ts, test/codex-bin-wrapper.test.ts) is in the past for the
//   next test, as in the plain run: the wall clock never goes backwards between two tests of one file.
// fails_when: every test's Date.now() starts again at the epoch, so the second test sees a time before the one the
//   first test left (and a cooldown the first test set until "now + 1 s" is still running).
// no_claim: a test's Date values now depend on the tests before it in its file (they stay deterministic for a given
//   file and order); a new test file still starts at the epoch; performance.now / process.hrtime are unchanged.
// Run: cd node && node --test --test-concurrency=1 test/p3-l4-wall.test.js
const { test } = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { BIN } = require('./helpers');
const { fixture } = require('./runner-helpers');

const T = { timeout: 600000 };
const CONFIG = { 'vitest.config.mjs': "export default { test: { include: ['tests/**/*.test.mjs'] } };\n" };
const FILE = `import { test, expect } from 'vitest';
let left = 0;
let cooldownUntil = 0;
test('the first test leaves a timestamp and a 1 s cooldown', async () => {
  await new Promise((r) => setTimeout(r, 2000));
  left = Date.now();
  cooldownUntil = left + 1000;
});
test('the next test of the file does not go back in time', async () => {
  await new Promise((r) => setTimeout(r, 1500));
  expect(Date.now()).toBeGreaterThanOrEqual(left);
  expect(Date.now()).toBeGreaterThan(cooldownUntil);
});
`;

function env() {
  const e = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS', 'NODE_TEST_CONTEXT', 'DETJS_EPOCH', 'DETJS_CACHE_DIR']) delete e[k];
  return e;
}

test('the wall clock does not restart at the epoch between two tests of one file under --det', T, () => {
  const dir = fixture('p3-l4', 'wall-file', { ...CONFIG, 'tests/wall.test.mjs': FILE });
  const plain = spawnSync(process.execPath, [path.join(__dirname, '..', 'node_modules', 'vitest', 'vitest.mjs'), 'run'], { cwd: dir, encoding: 'utf8', env: env(), timeout: 240000 });
  assert.equal(plain.status, 0, `the plain run passes\n${plain.stdout}\n${plain.stderr}`);
  const r = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det', '--det-workers=1'], { cwd: dir, encoding: 'utf8', env: env(), timeout: 240000 });
  assert.equal(r.status, 0, `the --det run passes like the plain run\n${(r.stdout || '').slice(-3000)}\n${(r.stderr || '').slice(-2000)}`);
});
