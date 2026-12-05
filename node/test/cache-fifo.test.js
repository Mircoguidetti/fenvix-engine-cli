'use strict';
// The cache capture never reads a FIFO, socket or device (scan-b PZ1, 2026-12-05, claude/scan-b
// harness/lanes/REPORT-SCAN-rekey.md "PZ1 detjs in the lane"): a test's fs.openSync(fifo, 'r') was recorded as an
// input by hashing the file first (capture.js dep('f') -> native.fileDigest), which opened the FIFO, took the
// writer's data, and left the real openSync waiting forever for a writer that had gone. Both lanes hung.
//
// protects: (must pass) a test that opens a FIFO for reading, written once by a process outside the run, gets the
//   data intact and the run ends; (must fail on reuse) the same test, run twice with --det-cache, is not served from
//   the cache the second time: what it read is not a file's content.
// fails_when: the capture (or native.fileDigest) opens or reads a non-regular file; such a read is keyed as an input
//   and reused.
// no_claim: a FIFO opened for writing only (no read is recorded). Linux (mkfifo).
// Run: cd node && node --test --test-concurrency=1 test/cache-fifo.test.js
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawn, spawnSync } = require('node:child_process');
const { fixture, show } = require('./runner-helpers');
const { BIN } = require('./helpers');

const linux = process.platform === 'linux' && spawnSync('mkfifo', ['--version']).status === 0;

function cleanEnv() {
  const env = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS', 'NODE_TEST_CONTEXT', 'DETJS_SEED', 'DETJS_CACHE_DIR', 'FENVIX_JOB_SERVICES']) delete env[k];
  return env;
}

/** One detjs run with a writer outside it that writes `line` into the FIFO once; ends within 90 s or is killed. */
async function runWithWriter(dir, line) {
  const fifo = path.join(dir, 'rack');
  fs.rmSync(fifo, { force: true });
  assert.equal(spawnSync('mkfifo', [fifo]).status, 0);
  // the writer blocks in open() until the test opens the FIFO for reading, writes one line, and exits
  const writer = spawn('sh', ['-c', `printf '${line}' > "$0"`, fifo], { stdio: 'ignore' });
  const r = await new Promise((res) => {
    // its own process group: a hung run is killed whole (the worker holds stdout open)
    const c = spawn(process.execPath, [BIN, 'vitest', '--det', `--det-cache=${path.join(dir, '.cache')}`, 'run'], { cwd: dir, env: cleanEnv(), detached: true });
    let o = '', e = '';
    c.stdout.on('data', (d) => { o += d; }); c.stderr.on('data', (d) => { e += d; });
    let hung = false;
    const t = setTimeout(() => { hung = true; try { process.kill(-c.pid, 'SIGKILL'); } catch { /* gone */ } }, 90000);
    c.on('close', (status, sig) => { clearTimeout(t); res({ status, sig: hung ? 'SIGKILL' : sig, stdout: o, stderr: e }); });
  });
  writer.kill();
  let summary = null;
  try { summary = JSON.parse(fs.readFileSync(path.join(dir, '.detjs', 'cache-summary.json'), 'utf8')); } catch { /* none */ }
  return { ...r, summary };
}

test('a test that reads a FIFO gets the data, ends, and is not reused from the cache', { skip: !linux, timeout: 300000 }, async () => {
  const dir = fixture('cache-fifo', 'rack', {
    'vitest.config.mjs': "export default { test: { include: ['t/**/*.test.js'], globals: true } };\n",
    't/rack.test.js': `const fs = require('node:fs');
const path = require('node:path');
test('reads the ack the harness wrote', () => {
  const fd = fs.openSync(path.join(__dirname, '..', 'rack'), 'r');
  const b = Buffer.alloc(64);
  const n = fs.readSync(fd, b, 0, 64, null);
  fs.closeSync(fd);
  expect(b.subarray(0, n).toString()).toBe(process.env.EXPECT_LINE || 'ok F0');
});
`,
  });
  const r1 = await runWithWriter(dir, 'ok F0');
  assert.equal(r1.sig, null, `run 1 hung (killed after 90 s)\n${show(r1)}`);
  assert.equal(r1.status, 0, `run 1 passes with the data intact\n${show(r1)}`);
  assert.match(r1.stdout + r1.stderr, /status: failed=0 not_proven=0 passed=1/, show(r1));
  const r2 = await runWithWriter(dir, 'ok F0');
  assert.equal(r2.sig, null, `run 2 hung\n${show(r2)}`);
  assert.equal(r2.status, 0, show(r2));
  const reused = (r2.summary && r2.summary.reused_files_list) || [];
  assert.equal(reused.length, 0, `run 2 must not reuse the test that read a FIFO\n${show(r2)}`);
  const why = JSON.stringify((r2.summary && r2.summary.not_cached_detail) || {});
  assert.match(why, /not a regular file/, `the reason is recorded\n${show(r2)}`);
});
