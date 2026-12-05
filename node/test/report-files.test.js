'use strict';
// The runner's report files under detjs hold the whole main run, as the runner alone writes them (2026-12-05).
//
// protects: (1) node:test --test-reporter=tap --test-reporter-destination=<file> in parallel lanes: every lane's
//   driver opened the same file and the last to write won (2 of 5 tests on the runner-node fixture; plain `node
//   --test` 5 of 5). Each lane now records its events and detjs writes the file once, through the same reporter:
//   same test names, results, numbering, plan and totals as plain node, 3 runs in a row.
//   (2) a parallel run with a cross-worker hazard re-runs the hazard files in one lane (src/parallel-rerun.js): that
//   pass gave the runner the user's report file again and the file ended with the re-run's tests only (2 of 7 with
//   Vitest's json reporter). The re-run writes its reports in its work directory; the user's file keeps the first
//   run's report of every file.
// fails_when: a lane or the re-run writes the job's report file; the merged file differs from plain node's in its
//   tests, their results or the totals.
// no_claim: byte equality (durations, stack frames of node's internals differ); reporters that write the file
//   through their own options (mocha's --reporter-options).
// Run: cd node && node --test --test-concurrency=1 test/report-files.test.js
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { fixture, show } = require('./runner-helpers');
const { BIN } = require('./helpers');

function cleanEnv(extra = {}) {
  const env = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS', 'NODE_TEST_CONTEXT', 'DETJS_SEED', 'DETJS_CACHE_DIR', 'FENVIX_JOB_SERVICES']) delete env[k];
  return { ...env, ...extra };
}

const NT = {
  'a.test.js': "const { test } = require('node:test');\nconst assert = require('node:assert');\ntest('a one', () => assert.equal(1, 1));\ntest('a two', () => assert.equal(2, 2));\n",
  'b.test.js': "const { test } = require('node:test');\nconst assert = require('node:assert');\ntest('b fails', () => assert.strictEqual('failed', 'ok'));\n",
  'c.test.js': "const { test, describe } = require('node:test');\nconst assert = require('node:assert');\ndescribe('c suite', () => {\n  test('c one', () => assert.ok(true));\n  test('c two', () => assert.ok(true));\n});\n",
};

/** The structure of a TAP file: subtest names, ok/not ok lines, plans and the totals, without durations. */
function structure(tap) {
  return tap.split('\n').filter((l) => /^\s*(# Subtest|(not )?ok \d+|1\.\.\d+)|^# (tests|suites|pass|fail|cancelled|skipped|todo) /.test(l))
    .map((l) => l.replace(/^(\s*(?:not )?ok \d+ - .*?) # .*$/, '$1'));
}

test('node:test: the reporter destination holds the whole run in lanes, as plain node writes it', { timeout: 600000 }, () => {
  const dir = fixture('report-files', 'node-test', NT);
  const plain = spawnSync(process.execPath, ['--test', '--test-reporter=tap', '--test-reporter-destination=plain.tap'], { cwd: dir, env: cleanEnv(), encoding: 'utf8' });
  assert.equal(plain.status, 1, plain.stdout + plain.stderr);
  const want = structure(fs.readFileSync(path.join(dir, 'plain.tap'), 'utf8'));
  assert.ok(want.includes('# tests 5') && want.includes('# fail 1'), want.join('\n'));
  for (let i = 0; i < 3; i++) {
    fs.rmSync(path.join(dir, 'det.tap'), { force: true });
    const r = spawnSync(process.execPath, [BIN, 'node-test', '--det', '--det-workers=3', '--test-reporter=tap', '--test-reporter-destination=det.tap'],
      { cwd: dir, env: cleanEnv(), encoding: 'utf8', timeout: 240000 });
    const out = `${r.stdout}\n${r.stderr}`;
    assert.match(out, /lane 3\/3/, `the run used lanes\n${out.slice(-2000)}`);
    const got = structure(fs.readFileSync(path.join(dir, 'det.tap'), 'utf8'));
    assert.deepEqual(got, want, `run ${i + 1}\n${out.slice(-2000)}`);
  }
});

test('a hazard re-run does not overwrite the runner report file (Vitest json)', { timeout: 600000 }, () => {
  const t = (n, extra = '') => `import { test, expect } from 'vitest';\nimport fs from 'node:fs';\n${extra}test('${n}', () => { expect(1).toBe(1); });\n`;
  const dir = fixture('report-files', 'vitest-hazard', {
    'vitest.config.mjs': "export default { test: { include: ['t/**/*.test.js'] } };\n",
    't/hz1.test.js': t('hz one', "fs.writeFileSync('shared.txt', 'one');\n"),
    't/hz2.test.js': t('hz two', "fs.writeFileSync('shared.txt', 'two');\n"),
    't/p1.test.js': t('p one'), 't/p2.test.js': t('p two'), 't/p3.test.js': t('p three'),
  });
  const r = spawnSync(process.execPath, [BIN, 'vitest', '--det', '--det-workers=3', 'run', '--reporter=default', '--reporter=json', '--outputFile.json=det.json'],
    { cwd: dir, env: cleanEnv(), encoding: 'utf8', timeout: 240000 });
  const out = `${r.stdout}\n${r.stderr}`;
  assert.match(out, /one-lane re-run is what is reported for/, `a hazard re-run happened\n${out.slice(-3000)}`);
  const rep = JSON.parse(fs.readFileSync(path.join(dir, 'det.json'), 'utf8'));
  assert.equal(rep.numTotalTests, 5, `the job's report keeps every file of the run\n${out.slice(-2000)}`);
  assert.match(out, /report file\(s\) hold the first run's report/, out.slice(-2000));
});
