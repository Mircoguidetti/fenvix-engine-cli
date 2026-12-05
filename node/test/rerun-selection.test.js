'use strict';
// The one-lane re-run of hazard files keeps the user's test selection (coordinator 2026-12-05, rule 10).
//
// protects: a parallel run whose files meet as a cross-worker hazard re-runs them in one lane
//   (src/parallel-rerun.js); that re-run must run, and report, only the tests the user selected: --det-order (it was
//   dropped with the user's file name: the re-run ran every test of the hazard files into the merged trace) and the
//   runners' own name filters, Vitest / Jest `-t`, Jest `--testNamePattern`, node:test `--test-name-pattern` (kept as
//   they are). A test the filter excluded must appear in neither the trace nor the outcomes, and must not have run.
// fails_when: the re-run drops a selection (a filtered-out test runs or is reported).
// Run: cd node && node --test --test-concurrency=1 test/rerun-selection.test.js
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { fixture } = require('./runner-helpers');
const { BIN } = require('./helpers');

function cleanEnv() {
  const env = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS', 'NODE_TEST_CONTEXT', 'DETJS_SEED', 'DETJS_CACHE_DIR', 'FENVIX_JOB_SERVICES']) delete env[k];
  return env;
}

// two files that both write ./ran (a cross-worker hazard in lanes); each has a test the filter keeps and one it drops
const body = (file, imp) => `${imp}
const fs = require('node:fs');
test('${file} keep', () => { fs.appendFileSync('ran', '${file}-keep\\n'); });
test('${file} drop', () => { fs.appendFileSync('ran', '${file}-drop\\n'); });
`;
const RUNNERS = {
  vitest: { files: (f) => ({ [`t/${f}.test.js`]: body(f, "import { test } from 'vitest';\nimport { createRequire } from 'node:module';\nconst require = createRequire(import.meta.url);") }),
    extra: { 'vitest.config.mjs': "export default { test: { include: ['t/**/*.test.js'] } };\n" },
    args: [['run', '-t', 'keep']], lanes: '--det-workers=2' },
  jest: { files: (f) => ({ [`t/${f}.test.js`]: body(f, '') }),
    extra: { 'jest.config.js': "module.exports = { testMatch: ['**/t/**/*.test.js'], testEnvironment: 'node' };\n" },
    args: [['-t', 'keep'], ['--testNamePattern=keep']], lanes: '--det-workers=2' },
  'node-test': { files: (f) => ({ [`t/${f}.test.js`]: body(f, "const { test } = require('node:test');") }),
    extra: {}, args: [['--test-name-pattern=keep']], lanes: '--det-workers=2' },
};

for (const [runner, R] of Object.entries(RUNNERS)) {
  for (const sel of R.args) {
    test(`${runner} ${sel.filter((x) => x !== 'run').join(' ')}: the hazard re-run reports and runs only the selected tests`, { timeout: 300000 }, () => {
      const dir = fixture('rerun-selection', `${runner}-${sel.join('').replace(/\W/g, '')}`, { ...R.extra, ...R.files('a'), ...R.files('b') });
      const r = spawnSync(process.execPath, [BIN, runner, '--det', R.lanes, '--det-outcomes=o.json', ...sel],
        { cwd: dir, env: cleanEnv(), encoding: 'utf8', timeout: 240000 });
      const out = `${r.stdout}\n${r.stderr}`;
      assert.match(out, /one-lane re-run is what is reported for/, `a hazard re-run happened\n${out.slice(-3000)}`);
      const ranLog = fs.readFileSync(path.join(dir, 'ran'), 'utf8').split('\n').filter(Boolean);
      assert.deepEqual(ranLog.filter((x) => x.endsWith('-drop')), [], `a filtered-out test ran\n${ranLog.join(' ')}\n${out.slice(-2000)}`);
      const o = JSON.parse(fs.readFileSync(path.join(dir, 'o.json'), 'utf8'));
      const reported = Object.keys(o.outcomes).filter((id) => /drop/.test(id) && o.outcomes[id] !== 'skipped');
      assert.deepEqual(reported, [], `a filtered-out test is reported\n${JSON.stringify(o.outcomes)}`);
      const trace = fs.readFileSync(path.join(dir, '.detjs', 'trace.jsonl'), 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l));
      const traced = trace.filter((e) => e.type === 'test' && /drop/.test(e.nodeid) && e.outcome !== 'skipped').map((e) => e.nodeid);
      assert.deepEqual(traced, [], `a filtered-out test is in the trace\n${out.slice(-2000)}`);
    });
  }
}

test('vitest --det-order: the hazard re-run runs and reports only the listed tests', { timeout: 300000 }, () => {
  const R = RUNNERS.vitest;
  const dir = fixture('rerun-selection', 'vitest-order', { ...R.extra, ...R.files('a'), ...R.files('b'), 'order.txt': 't/b.test.js::b keep\nt/a.test.js::a keep\n' });
  const r = spawnSync(process.execPath, [BIN, 'vitest', '--det', R.lanes, '--det-order=order.txt', '--det-outcomes=o.json', 'run'],
    { cwd: dir, env: cleanEnv(), encoding: 'utf8', timeout: 240000 });
  const out = `${r.stdout}\n${r.stderr}`;
  assert.match(out, /one-lane re-run is what is reported for/, `a hazard re-run happened\n${out.slice(-3000)}`);
  const ranLog = fs.readFileSync(path.join(dir, 'ran'), 'utf8').split('\n').filter(Boolean);
  assert.deepEqual(ranLog.filter((x) => x.endsWith('-drop')), [], `a test the order excludes ran\n${ranLog.join(' ')}`);
  const trace = fs.readFileSync(path.join(dir, '.detjs', 'trace.jsonl'), 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l));
  assert.deepEqual(trace.filter((e) => e.type === 'test').map((e) => e.nodeid), ['t/b.test.js::b keep', 't/a.test.js::a keep'], out.slice(-2000));
});
