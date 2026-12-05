'use strict';
// Block J, J-1: Jest 30's native module resolver (@unrs/resolver) is audited by measurement at ONE version, 1.13.0
// (docs/NATIVE-AUDITS.md). Checked here, on real installs:
//   * jest 30.5.2 + unrs 1.13.0 (node/node_modules) at --det-workers=4: two runs, `fenvix verify` says IDENTICAL,
//     every test covered, nothing NOT PROVEN; and the default lane count is no longer refused;
//   * jest 30.5.2 + unrs 1.11.1 (installed pinned into its own directory, overrides): the same suite is NOT PROVEN,
//     and the reason names the binding -- a different version is a different binary nobody measured; in lanes AND
//     in band (where the resolver is loaded before the sensor starts).
const { test, describe } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { BIN, TMP, readTrace } = require('./helpers');

const T = { timeout: 900000 };
const DEPS = process.env.DETJS_J1_DEPS || path.join(TMP, 'j1-deps');
const NODE_DIR = path.resolve(__dirname, '..');

function cleanEnv() {
  const env = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS', 'NODE_TEST_CONTEXT', 'DETJS_SEED', 'DETJS_CACHE_DIR', 'JEST_WORKER_ID']) delete env[k];
  return env;
}

/** A jest project under `base` with 8 isolated files of 3 tests each. */
function project(base, name) {
  const dir = path.join(base, name);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(path.join(dir, 'tests'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'package.json'), JSON.stringify({ name: `j1-${name}`, private: true }));
  fs.writeFileSync(path.join(dir, 'jest.config.js'), `module.exports = ${JSON.stringify({ testMatch: ['**/tests/**/*.test.js'], testEnvironment: 'node' })};\n`);
  for (let i = 1; i <= 8; i++) {
    fs.writeFileSync(path.join(dir, 'tests', `f${i}.test.js`), `const path = require('node:path');
// a relative require and a package require: both go through the native resolver in the worker
const helper = require('./helper');
describe('file ${i}', () => {
  test('clock and random ${i}', () => { expect(typeof Math.random()).toBe('number'); expect(Date.now()).toBeGreaterThan(0); });
  test('resolver ${i}', () => { expect(helper.twice(${i})).toBe(${2 * i}); expect(path.basename(__filename)).toBe('f${i}.test.js'); });
  test('timer ${i}', async () => { await new Promise((r) => setTimeout(r, 50)); expect(1).toBe(1); });
});
`);
  }
  fs.writeFileSync(path.join(dir, 'tests', 'helper.js'), 'module.exports = { twice: (x) => 2 * x };\n');
  return dir;
}

function det(dir, args, out) {
  fs.rmSync(path.join(dir, '.detjs', 'trace.jsonl'), { force: true });
  const r = spawnSync(process.execPath, [BIN, 'jest', `--cacheDirectory=${path.join(dir, '.jest-cache')}`, '--det', '--det-epoch=fixed', ...args],
    { cwd: dir, encoding: 'utf8', env: cleanEnv(), timeout: 600000 });
  if (out) fs.copyFileSync(path.join(dir, '.detjs', 'trace.jsonl'), path.join(dir, out));
  return r;
}

const verify = (a, b) => spawnSync(process.execPath, [BIN, 'verify', a, b], { encoding: 'utf8' });
const show = (r) => `status=${r.status}\nstdout=${(r.stdout || '').slice(-3000)}\nstderr=${(r.stderr || '').slice(-3000)}`;

describe('jest 30 native resolver: audited at 1.13.0 only (J-1)', () => {
  test('jest 30.5.2 + unrs 1.13.0 at --det-workers=4 verifies IDENTICAL', T, () => {
    const v = JSON.parse(fs.readFileSync(path.join(NODE_DIR, 'node_modules', '@unrs', `resolver-binding-${process.platform}-${process.arch}-gnu`, 'package.json'), 'utf8')).version;
    assert.equal(v, '1.13.0', 'node/node_modules carries the audited unrs');
    assert.equal(JSON.parse(fs.readFileSync(path.join(NODE_DIR, 'node_modules', 'jest', 'package.json'), 'utf8')).version, '30.5.2');
    const dir = project(path.join(TMP, 'j1'), 'audited');
    const a = det(dir, ['--det-workers=4'], 'a.jsonl');
    assert.equal(a.status, 0, show(a));
    const b = det(dir, ['--det-workers=4'], 'b.jsonl');
    assert.equal(b.status, 0, show(b));
    const tr = readTrace(path.join(dir, 'a.jsonl'));
    assert.ok(tr.header.meta.parallel && tr.header.meta.parallel.plan, 'ran in lanes');
    assert.equal(tr.header.meta.parallel.plan.workers, 4);
    assert.equal(tr.tests.length, 24);
    assert.equal(JSON.stringify(tr.header.meta.not_proven_outside_tests || []).includes('native'), false, JSON.stringify(tr.header.meta.not_proven_outside_tests));
    const r = verify(path.join(dir, 'a.jsonl'), path.join(dir, 'b.jsonl'));
    assert.equal(r.status, 0, show(r));
    assert.match(r.stdout, /^verdict: IDENTICAL/m, show(r));
    assert.doesNotMatch(r.stdout, /NOT PROVEN/, show(r));
    // the default lane count is no longer refused for Jest 30
    const d = det(dir, []);
    assert.equal(d.status, 0, show(d));
    assert.doesNotMatch(d.stderr, /parallel refused/, show(d));
  });

  test('jest 30.5.2 + an unaudited unrs (1.11.1) is NOT PROVEN', T, () => {
    const deps = path.join(DEPS, 'unrs-1.11.1');
    const bind = path.join(deps, 'node_modules', '@unrs', `resolver-binding-${process.platform}-${process.arch}-gnu`, 'package.json');
    if (!fs.existsSync(bind)) {
      fs.mkdirSync(deps, { recursive: true });
      fs.writeFileSync(path.join(deps, 'package.json'), JSON.stringify({ name: 'j1-unrs-1-11-1', private: true, overrides: { 'unrs-resolver': '1.11.1' } }));
      const i = spawnSync('npm', ['install', '--no-audit', '--no-fund', '--legacy-peer-deps', 'jest@30.5.2'], { cwd: deps, encoding: 'utf8', timeout: 600000 });
      assert.equal(i.status, 0, `npm install failed: ${i.stderr}`);
    }
    assert.equal(JSON.parse(fs.readFileSync(bind, 'utf8')).version, '1.11.1');
    const dir = project(deps, 'unaudited');
    const a = det(dir, ['--det-workers=4'], 'a.jsonl');
    const b = det(dir, ['--det-workers=4'], 'b.jsonl');
    const tr = readTrace(path.join(dir, 'a.jsonl'));
    assert.equal(tr.tests.length, 24, show(a));
    assert.match(JSON.stringify(tr.header.meta.not_proven_outside_tests || []) + JSON.stringify(tr.tests.map((t) => t.unaccounted || [])),
      /resolver-binding-[^"]*resolver\.[^"]*\.node/, 'the reason names the unaudited binding');
    const r = verify(path.join(dir, 'a.jsonl'), path.join(dir, 'b.jsonl'));
    assert.match(r.stdout, /NOT PROVEN/, show(r));
    assert.doesNotMatch(r.stdout, /^verdict: IDENTICAL/m, show(r));
    void b;
    // in band too: there Jest loads the resolver in the main process BEFORE the sensor starts, and escaping by
    // timing is not a reason (it came out IDENTICAL until the sensor learnt to judge the addons already loaded)
    det(dir, ['--det-workers=1'], 's1.jsonl');
    det(dir, ['--det-workers=1'], 's2.jsonl');
    const s = verify(path.join(dir, 's1.jsonl'), path.join(dir, 's2.jsonl'));
    assert.match(s.stdout, /^verdict: NOT PROVEN/m, show(s));
    assert.match(s.stdout, /reasons: native=24/, show(s));
  });
});
