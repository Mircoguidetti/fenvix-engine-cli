'use strict';
// Two false reds of the engine on drydock (exam 2026-12-05, harness/exam/QUEUE-20261204.md), fixed in src/sched.js and
// src/clock.js. Fixture: test/fixtures/timers-runner-rpc.
//
// protects: (1) a dynamic import() inside a hook or a test, while a long timer of the test is pending, completes before
//   virtual time reaches that timer: Vitest fetches the module from its main process over an RPC call (birpc, over the
//   fork's IPC channel or the thread's message port), which the virtual timer driver counts as pending I/O until its
//   answer arrives (before: nothing was pending, virtual time jumped to the 30 s timer, "Hook timed out in 10000ms").
//   (2) code that reads the clock a few thousand times between other events sees milliseconds pass, not minutes: the
//   adaptive tick doubles once every `adaptAfter` reads of a streak (before: on every read past the first 1000, so
//   1200 awaited calls with a few reads each passed a 60 s window). A busy wait on the clock still ends.
// fails_when: a runner RPC request in flight is not counted as pending (forks or threads pool); a response does not
//   release it; or the adaptive tick grows faster than once per `adaptAfter` reads; or it no longer grows at all (the
//   busy wait then needs 3e6 reads per test).
// no_claim: an RPC of a runner that does not use birpc's message shape (`t: 'q'` with an id, answered by `t: 's'`
//   with the same id) is not seen. The pools are run with --det-workers=1.
// Run: cd node && node --test --test-concurrency=1 test/timers-runner-rpc.test.js
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { BIN, TMP } = require('./helpers');

function fixture() {
  const src = path.join(__dirname, 'fixtures', 'timers-runner-rpc');
  const dir = path.join(TMP, 'timers-runner-rpc');
  fs.rmSync(dir, { recursive: true, force: true });
  fs.cpSync(src, dir, { recursive: true });
  const env = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS', 'NODE_TEST_CONTEXT', 'DETJS_EPOCH', 'DETJS_CACHE_DIR']) delete env[k];
  return { dir, env };
}

function det(pool) {
  const { dir, env } = fixture();
  const out = path.join(dir, 'outcomes.json');
  const r = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det', '--det-workers=1', `--pool=${pool}`, `--det-outcomes=${out}`],
    { cwd: dir, encoding: 'utf8', env, timeout: 240000 });
  const text = `${(r.stdout || '').slice(-3000)}\n${(r.stderr || '').slice(-2000)}`;
  const outcomes = fs.existsSync(out) ? JSON.parse(fs.readFileSync(out, 'utf8')).outcomes : {};
  return { r, text, outcomes };
}

test('the fixture passes in the plain run', { timeout: 300000 }, () => {
  const { dir, env } = fixture();
  const plain = spawnSync(process.execPath, [path.join(__dirname, '..', 'node_modules', 'vitest', 'vitest.mjs'), 'run'],
    { cwd: dir, encoding: 'utf8', env });
  assert.equal(plain.status, 0, `${plain.stdout}\n${plain.stderr}`);
});

for (const pool of ['forks', 'threads']) {
  test(`--pool=${pool}: import() with a long timer pending, and many clock reads, pass under --det as in the plain run`, { timeout: 300000 }, () => {
    const { r, text, outcomes } = det(pool);
    assert.equal(r.status, 0, `the --det run passes\n${text}`);
    const ids = Object.keys(outcomes);
    assert.equal(ids.length, 5, `5 tests recorded: ${JSON.stringify(outcomes)}`);
    for (const id of ids) assert.equal(outcomes[id], 'passed', `${id}\n${text}`);
  });
}
