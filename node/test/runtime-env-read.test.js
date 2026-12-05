'use strict';
// Block J (Amendment 3 of the J card): an environment read made by Node's own code is not a test's event.
// On Node 20 the runtime reads NODE_V8_COVERAGE at every module compile and FORCE_COLOR when it first formats an
// error, so the read lands in whichever test first compiles a module in that process: serial and lanes then differ
// (MEASURED, Node 20.20.2, CI run 47514029906, `env.get FORCE_COLOR=unset` in one run of a test only). Such a read
// is noted as a read outside any test (the header lists it, the verifier counts it as read by every test).
// Reproduced on any Node: child_process.spawnSync reads NODE_V8_COVERAGE in node:child_process.
//   * Node's read: not in the test's events, listed in meta.env_read_outside_tests;
//   * the project's own read in the same test: still the test's event (must-stay side).
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { BIN, TMP, readTrace } = require('./helpers');

test("Node's own environment read is outside the test; the project's read stays the test's", { timeout: 300000 }, () => {
  const dir = path.join(TMP, 'runtime-env-read');
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(path.join(dir, 'tests'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'package.json'), '{"name":"rtenv","private":true}');
  fs.writeFileSync(path.join(dir, 'jest.config.js'), "module.exports = { testMatch: ['**/tests/**/*.test.js'], testEnvironment: 'node' };\n");
  fs.writeFileSync(path.join(dir, 'tests', 'a.test.js'),
    "test('spawn', () => { require('node:child_process').spawnSync(process.execPath, ['-e', '1'], { env: { PATH: '' } }); expect(process.env.J_OWN_VAR).toBeUndefined(); });\n");
  const env = { ...process.env };
  for (const k of ['CI', 'DETJS', 'NODE_OPTIONS', 'NODE_TEST_CONTEXT', 'DETJS_SEED', 'NODE_V8_COVERAGE']) delete env[k];
  const r = spawnSync(process.execPath, [BIN, 'jest', `--cacheDirectory=${path.join(dir, '.jc')}`, '--det', '--det-epoch=fixed', '--det-workers=1'], { cwd: dir, encoding: 'utf8', env, timeout: 300000 });
  assert.equal(r.status, 0, r.stdout + r.stderr);
  const tr = readTrace(path.join(dir, '.detjs', 'trace.jsonl'));
  const ev = tr.tests[0].events.filter((e) => String(e.o).startsWith('env.')).map((e) => `${e.o} ${e.v}`);
  assert.ok(!ev.includes('env.get NODE_V8_COVERAGE=unset'), `Node's read is not the test's event: ${JSON.stringify(ev)}`);
  assert.ok(ev.includes('env.get J_OWN_VAR=unset'), `the project's read stays the test's event: ${JSON.stringify(ev)}`);
  assert.ok((tr.header.meta.env_read_outside_tests || []).includes('NODE_V8_COVERAGE'), JSON.stringify(tr.header.meta.env_read_outside_tests));
});
