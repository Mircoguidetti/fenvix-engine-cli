'use strict';
// SK-2 (code review round 1 of 0b8bca82): the reviewer's skip cases (vitest-skip/skip-cases*.test.js, the commit's own
// fixture among them) and the owner's probes (vitest-skip/skip-probes.test.js) on every Vitest of the matrix. Pass:
// detjs' outcome of every test equals plain Vitest's JSON state, its trace says the same, and detjs exits non-zero
// exactly when plain Vitest does.
//
// The matrix: one npm project per version under DETJS_VITEST_MATRIX (default node/test/.vt), <root>/<version>/
// node_modules/vitest, installed by scripts/vitest-matrix.js (run by `npm test` first) with the exam machine's pins.
// SK2-4: a version that is not installed FAILS (a fixture that does not run is not a fixture).
// r2-cases.test.js (code review round 2) is not in the list: its overlap cases still read `error` where Vitest says
// failed or passed (an engine red, no false green; at 0b8bca821 too), pending the coordinator's decision.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const ROOT = process.env.DETJS_VITEST_MATRIX || path.join(__dirname, '.vt');
const VERSIONS = (process.env.DETJS_VITEST_VERSIONS || '2.1.9,3.2.4,4.0.0,4.1.1,5.1.0').split(',');
const FILES = ['skip-cases.test.js', 'skip-cases-2.test.js', 'skip-probes.test.js', 'r2-probe1-variants.test.js'];

for (const v of VERSIONS) {
  const installed = fs.existsSync(path.join(ROOT, v, 'node_modules', 'vitest', 'package.json'));
  test(`ctx.skip() cases and probes on Vitest ${v}`, { timeout: 1800000 }, () => {
    assert.ok(installed, `Vitest ${v} is not installed under ${ROOT}: run \`node scripts/vitest-matrix.js\` (npm test runs it)`);
    // a fresh `node --test` (NODE_TEST_CONTEXT, set by the runner of this file, would make it a child reporter that runs
    // nothing: the matrix passed vacuously before), and it must have run the files' tests
    const env = { ...process.env, VITEST: v, DETJS_VITEST_MATRIX: ROOT };
    delete env.NODE_TEST_CONTEXT;
    const r = spawnSync(process.execPath, ['--test', '--test-concurrency=1', '--test-reporter=tap', ...FILES],
      { cwd: path.join(__dirname, 'vitest-skip'), encoding: 'utf8', env, timeout: 1700000 });
    const out = `${r.stdout}\n${r.stderr}`;
    const failing = out.split('\n').filter((l) => /^not ok /.test(l));
    assert.equal(r.status, 0, `${failing.join('\n')}\n${out.slice(-4000)}`);
    const num = (k) => Number((new RegExp(`^# ${k} (\\d+)$`, 'm').exec(out) || [])[1]);
    assert.ok(num('pass') > 0 && num('fail') === 0, `no test ran, or one failed:\n${out.slice(-2000)}`);
  });
}
