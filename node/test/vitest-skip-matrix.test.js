'use strict';
// SK-2 (code review round 1 of 0b8bca82): the reviewer's skip cases (vitest-skip/skip-cases*.test.js, the commit's own
// fixture among them) and the owner's probes (vitest-skip/skip-probes.test.js) on every Vitest of the matrix. Pass:
// detjs' outcome of every test equals plain Vitest's JSON state, its trace says the same, and detjs exits non-zero
// exactly when plain Vitest does.
//
// The matrix: one npm project per version under DETJS_VITEST_MATRIX (default node/test/.vt), <root>/<version>/
// node_modules/vitest, e.g. `npm install --legacy-peer-deps vitest@3.2.4` (5.x also `vite@7`). A version that is not
// installed is skipped and named as such.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const ROOT = process.env.DETJS_VITEST_MATRIX || path.join(__dirname, '.vt');
const VERSIONS = (process.env.DETJS_VITEST_VERSIONS || '2.1.9,3.2.4,4.0.0,4.1.1,5.1.0').split(',');
const FILES = ['skip-cases.test.js', 'skip-cases-2.test.js', 'skip-probes.test.js'];

for (const v of VERSIONS) {
  const installed = fs.existsSync(path.join(ROOT, v, 'node_modules', 'vitest', 'package.json'));
  test(`ctx.skip() cases and probes on Vitest ${v}`, { timeout: 1800000, skip: !installed && `Vitest ${v} not installed under ${ROOT}` }, () => {
    const r = spawnSync(process.execPath, ['--test', '--test-concurrency=1', ...FILES],
      { cwd: path.join(__dirname, 'vitest-skip'), encoding: 'utf8', env: { ...process.env, VITEST: v, DETJS_VITEST_MATRIX: ROOT }, timeout: 1700000 });
    const out = `${r.stdout}\n${r.stderr}`;
    const failing = out.split('\n').filter((l) => /^not ok /.test(l));
    assert.equal(r.status, 0, `${failing.join('\n')}\n${out.slice(-4000)}`);
  });
}
