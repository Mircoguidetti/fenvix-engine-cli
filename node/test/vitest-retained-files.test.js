'use strict';
// A finished test file's tasks are not kept alive by detjs (rekey exam 2026-12-05, harness/exam/QUEUE-20261204.md).
// The Vitest runner kept every task in strong maps (vitest/shell.js `__det.ids`, `fileOf`, `testsOf`, `collected`):
// through Vitest's hook maps that kept each finished file's beforeAll / beforeEach closures and what they hold. rekey
// runs 444 files in one fork: its worker held 2051 MB after 110 files under detjs (911 MB without), and ran out of its
// 6144 MB heap after 228 files in every engine run (heap snapshot: the retained suites' path was DetRunner.__det.ids).
// Fixture test/fixtures/vitest-retained-files: 30 files in one worker (maxWorkers 1, isolate false), each holding ~18 MB
// only through its beforeAll closure; each test logs the heap after a full GC.
//
// protects: under --det the worker's heap stays flat over the files, as without detjs (it grew 18 MB per file).
// fails_when: a runner map keeps a finished file's tasks (or anything reachable from them) alive.
// no_claim: memory a test's own code keeps (a module-level cache of the app); Vitest's own retention (Vitest 2's
//   singleFork keeps finished files' modules with or without detjs).
// Run: cd node && node --test --test-concurrency=1 test/vitest-retained-files.test.js
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { BIN, TMP } = require('./helpers');

function run(det) {
  const src = path.join(__dirname, 'fixtures', 'vitest-retained-files');
  const dir = path.join(TMP, 'vitest-retained-files');
  fs.rmSync(dir, { recursive: true, force: true });
  fs.cpSync(src, dir, { recursive: true });
  const log = path.join(dir, 'heap.log');
  const env = { ...process.env, HEAP_LOG: log };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS', 'NODE_TEST_CONTEXT', 'DETJS_EPOCH', 'DETJS_CACHE_DIR']) delete env[k];
  const args = det ? [BIN, 'vitest', '--det', '--det-workers=1', 'run'] : [path.join(__dirname, '..', 'node_modules', 'vitest', 'vitest.mjs'), 'run'];
  const r = spawnSync(process.execPath, args, { cwd: dir, env, encoding: 'utf8', timeout: 300000 });
  const heap = fs.existsSync(log) ? fs.readFileSync(log, 'utf8').split('\n').filter(Boolean).map(Number) : [];
  return { r, heap, text: `${(r.stdout || '').slice(-2000)}\n${(r.stderr || '').slice(-2000)}` };
}

test('one worker over 30 files: the heap after GC stays flat under --det, as without detjs', { timeout: 600000 }, () => {
  const plain = run(false);
  assert.equal(plain.r.status, 0, plain.text);
  assert.equal(plain.heap.length, 30, plain.text);
  const det = run(true);
  assert.equal(det.r.status, 0, det.text);
  assert.equal(det.heap.length, 30, det.text);
  const growth = (h) => h[h.length - 1] - h[0];
  // each file holds ~18 MB only through its beforeAll closure: kept, 29 files add ~520 MB
  assert.ok(growth(plain.heap) < 60, `plain: ${plain.heap.join(' ')}`);
  assert.ok(growth(det.heap) < 60, `--det keeps finished files: heap MB ${det.heap.join(' ')} (plain ${plain.heap.join(' ')})`);
});
