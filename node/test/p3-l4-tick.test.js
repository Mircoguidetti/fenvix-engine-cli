'use strict';
// P3 L4, option 1 (founder D1 = A, 2026-11-28, experiment build claude/p3-exp-tick): the virtual clock's tick is
// fixed by default (--det-tick-adapt default 0).
//
// protects: a loop of more than 1000 clock reads in a test (a rate window, a token bucket, a budget of failed attempts:
//   drydock api/api-key-auth.test.ts, codex-multi-auth test/property/rotation.property.test.ts, ironcurtain
//   llm-metrics tests) sees time move as in the plain run, a few microseconds per read, so a 60 s window does not run
//   out after a thousand reads.
// fails_when: the tick doubles after 1000 consecutive reads with no other event (up to 1 s per read): the 1001st to
//   1200th reads jump the virtual clock past the window and the count of attempts inside it falls below 1200.
// no_claim: a busy-wait on Date.now() (while (Date.now() < deadline)) now needs deadline / tick reads to end instead of
//   about 1000 + log2 of the remainder; --det-tick-adapt=1000 restores the adaptive tick.
// Run: cd node && node --test --test-concurrency=1 test/p3-l4-tick.test.js
const { test } = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { BIN } = require('./helpers');
const { fixture } = require('./runner-helpers');

const T = { timeout: 600000 };
const CONFIG = { 'vitest.config.mjs': "export default { test: { include: ['tests/**/*.test.mjs'] } };\n" };
const WINDOW = `import { test, expect } from 'vitest';
const WINDOW_MS = 60_000;
test('1200 attempts recorded inside a 60 s window stay inside it', () => {
  const seen = [];
  for (let i = 0; i < 1200; i += 1) {
    const now = Date.now();
    seen.push(now);
    while (seen.length && seen[0] <= now - WINDOW_MS) seen.shift();
  }
  expect(seen.length).toBe(1200);
});
`;

function env() {
  const e = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS', 'NODE_TEST_CONTEXT', 'DETJS_EPOCH', 'DETJS_CACHE_DIR']) delete e[k];
  return e;
}

test('a loop of 1200 clock reads stays inside a 60 s window under --det (fixed tick by default)', T, () => {
  const dir = fixture('p3-l4', 'tick-window', { ...CONFIG, 'tests/window.test.mjs': WINDOW });
  const plain = spawnSync(process.execPath, [path.join(__dirname, '..', 'node_modules', 'vitest', 'vitest.mjs'), 'run'], { cwd: dir, encoding: 'utf8', env: env(), timeout: 240000 });
  assert.equal(plain.status, 0, `the plain run passes\n${plain.stdout}\n${plain.stderr}`);
  const r = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det', '--det-workers=1'], { cwd: dir, encoding: 'utf8', env: env(), timeout: 240000 });
  assert.equal(r.status, 0, `the --det run passes like the plain run\n${(r.stdout || '').slice(-3000)}\n${(r.stderr || '').slice(-2000)}`);
  const back = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det', '--det-workers=1', '--det-tick-adapt=1000'], { cwd: dir, encoding: 'utf8', env: env(), timeout: 240000 });
  assert.notEqual(back.status, 0, `--det-tick-adapt=1000 restores the adaptive tick (the window runs out)\n${(back.stdout || '').slice(-2000)}`);
});
