'use strict';
// P3 option 4 (founder D1 = A, 2026-11-28, experiment build claude/p3-exp-pins): the design A pins (host name, CPU
// count; src/volatile.js) are applied to the Node child processes test code starts, not only to the test process.
//
// protects: a value the test and its child compare agrees under --det as in the plain run (codex-multi-auth
//   lib/storage/file-lock.ts names a lock's owner `<sha256(hostname)>.<pid>.<uuid>` and reclaims a dead owner only
//   when the host hash is its own: 9 flips; ironcurtain src/docker/resource-limits.ts sizes a workload from
//   os.cpus().length: 1 flip). Children started by fork, by spawnSync with the inherited environment and by
//   execFileSync with an explicit environment holding NODE_OPTIONS of its own (kept) are covered.
// fails_when: a Node child the test starts sees the machine's host name or CPU count while the test sees the pins.
// no_claim: a non-Node child (a shell `hostname`, `nproc`) still sees the machine; a child gets only these pins, no
//   other control; children the runner itself starts (its workers) are not changed.
// Run: cd node && node --test --test-concurrency=1 test/p3-child-pins.test.js
const { test } = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { BIN } = require('./helpers');
const { fixture } = require('./runner-helpers');

const T = { timeout: 600000 };
const CONFIG = { 'vitest.config.mjs': "export default { test: { include: ['tests/**/*.test.mjs'] } };\n" };
const CHILD = "const os = require('node:os'); const v = { host: os.hostname(), cpus: os.cpus().length, par: os.availableParallelism ? os.availableParallelism() : null, heap: process.execArgv.join(' ') + ' ' + (process.env.NODE_OPTIONS || '') }; if (process.send) { process.send(v); } else { process.stdout.write(JSON.stringify(v)); }\n";
const FILE = `import { test, expect } from 'vitest';
import { fork, spawnSync, execFileSync } from 'node:child_process';
import os from 'node:os';
import path from 'node:path';
const child = path.join(import.meta.dirname, 'child.cjs');
const own = () => ({ host: os.hostname(), cpus: os.cpus().length, par: os.availableParallelism ? os.availableParallelism() : null });
const pick = (v) => ({ host: v.host, cpus: v.cpus, par: v.par });
test('a forked child sees the host name and CPU count the test sees', async () => {
  const c = fork(child);
  const v = await new Promise((r) => c.once('message', r));
  await new Promise((r) => c.once('exit', r));
  expect(pick(v)).toEqual(own());
});
test('a spawnSync child with the inherited environment sees them too', () => {
  const r = spawnSync(process.execPath, [child], { encoding: 'utf8' });
  expect(pick(JSON.parse(r.stdout))).toEqual(own());
});
test('an execFileSync child with its own NODE_OPTIONS keeps them and sees the pins', () => {
  const out = execFileSync(process.execPath, [child], { encoding: 'utf8', env: { ...process.env, NODE_OPTIONS: '--max-old-space-size=200' } });
  const v = JSON.parse(out);
  expect(pick(v)).toEqual(own());
  expect(v.heap).toContain('--max-old-space-size=200');
});
`;

function env() {
  const e = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS', 'NODE_TEST_CONTEXT', 'DETJS_EPOCH', 'DETJS_CACHE_DIR']) delete e[k];
  return e;
}

test('Node children the test starts see the pinned host name and CPU count under --det', T, () => {
  const dir = fixture('p3-pins', 'children', { ...CONFIG, 'tests/child.cjs': CHILD, 'tests/pins.test.mjs': FILE });
  const plain = spawnSync(process.execPath, [path.join(__dirname, '..', 'node_modules', 'vitest', 'vitest.mjs'), 'run'], { cwd: dir, encoding: 'utf8', env: env(), timeout: 240000 });
  assert.equal(plain.status, 0, `the plain run passes\n${plain.stdout}\n${plain.stderr}`);
  const r = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det', '--det-workers=1'], { cwd: dir, encoding: 'utf8', env: env(), timeout: 240000 });
  assert.equal(r.status, 0, `the --det run passes like the plain run\n${(r.stdout || '').slice(-3000)}\n${(r.stderr || '').slice(-2000)}`);
});
