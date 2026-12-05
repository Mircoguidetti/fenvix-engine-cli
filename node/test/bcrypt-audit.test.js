'use strict';
// Block J, Amendment 2 of the J card: bcrypt 6.0.0 is audited (salt drawn in JavaScript through crypto.randomBytes,
// which the engine seeds per test; the native part draws no entropy, MEASURED with strace between markers). Checked:
//   * bcrypt 6.0.0 under jest: two runs at one seed give the same hash and verify IDENTICAL; another seed gives
//     another hash; the trace carries the 16-byte entropy event at bcrypt.js;
//   * bcrypt 5.1.1 (a real other version, its own binary): NOT PROVEN, reason native.
const { test, describe } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { BIN, TMP, readTrace } = require('./helpers');

const T = { timeout: 900000 };

function project(version) {
  const dir = path.join(TMP, `j-bcrypt-${version}`);
  if (!fs.existsSync(path.join(dir, 'node_modules', 'bcrypt', 'package.json'))) {
    fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(path.join(dir, 'package.json'), JSON.stringify({ name: `jb-${version.replace(/\./g, '-')}`, private: true }));
    const i = spawnSync('npm', ['install', '--no-audit', '--no-fund', '--legacy-peer-deps', `bcrypt@${version}`], { cwd: dir, encoding: 'utf8', timeout: 600000 });
    assert.equal(i.status, 0, i.stderr);
  }
  assert.equal(JSON.parse(fs.readFileSync(path.join(dir, 'node_modules', 'bcrypt', 'package.json'), 'utf8')).version, version);
  fs.mkdirSync(path.join(dir, 'tests'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'jest.config.js'), "module.exports = { testMatch: ['**/tests/**/*.test.js'], testEnvironment: 'node' };\n");
  fs.writeFileSync(path.join(dir, 'tests', 'b.test.js'), `const bcrypt = require('bcrypt');
const fs = require('node:fs');
test('hash with rounds draws its salt from crypto.randomBytes', async () => {
  const h = await bcrypt.hash('pw', 4);
  fs.writeFileSync('out.txt', h + '\\n');
  expect(await bcrypt.compare('pw', h)).toBe(true);
});
`);
  return dir;
}

function run(dir, args, out) {
  const env = { ...process.env };
  for (const k of ['CI', 'DETJS', 'NODE_OPTIONS', 'NODE_TEST_CONTEXT', 'DETJS_SEED']) delete env[k];
  const r = spawnSync(process.execPath, [BIN, 'jest', `--cacheDirectory=${path.join(dir, '.jc')}`, '--det', '--det-epoch=fixed', '--det-workers=1', ...args], { cwd: dir, encoding: 'utf8', env, timeout: 600000 });
  assert.equal(r.status, 0, r.stdout + r.stderr);
  fs.copyFileSync(path.join(dir, '.detjs', 'trace.jsonl'), path.join(dir, out));
  return fs.readFileSync(path.join(dir, 'out.txt'), 'utf8').trim();
}
const verify = (dir, a, b) => spawnSync(process.execPath, [BIN, 'verify', path.join(dir, a), path.join(dir, b)], { encoding: 'utf8' }).stdout;

describe('bcrypt: audited at 6.0.0 only (J card, Amendment 2)', () => {
  test('bcrypt 6.0.0: same seed same hash, IDENTICAL; another seed another hash; the 16-byte entropy event', T, () => {
    const dir = project('6.0.0');
    const a = run(dir, [], 'a.jsonl');
    const b = run(dir, [], 'b.jsonl');
    const c = run(dir, ['--det-seed=1'], 'c.jsonl');
    assert.equal(a, b);
    assert.notEqual(a, c);
    const v = verify(dir, 'a.jsonl', 'b.jsonl');
    assert.match(v, /^verdict: IDENTICAL/m, v);
    const t = readTrace(path.join(dir, 'a.jsonl')).tests[0];
    assert.match(JSON.stringify(t), /"s":"entropy","o":"crypto.randomBytes","at":"<deps>\/bcrypt\/bcrypt.js:\d+","v":"16:/, JSON.stringify(t).slice(0, 2000));
  });

  test('bcrypt 5.1.1: NOT PROVEN (a different binary nobody measured)', T, () => {
    const dir = project('5.1.1');
    run(dir, [], 'a.jsonl');
    run(dir, [], 'b.jsonl');
    const v = verify(dir, 'a.jsonl', 'b.jsonl');
    assert.match(v, /^verdict: NOT PROVEN/m, v);
    assert.match(v, /reasons: native=1/, v);
  });
});
