'use strict';
// Block J (Amendment 3 of the J card): a lazily defined global must not be reported as state carried between files.
// Node 20 defines some globals (TextDecoder) with `defineLazyProperties`: an accessor whose first read redefines the
// property as data holding the value it returned. On Node 20.20.2 (CI run 47512033857) every Jest file of a lane
// showed `CARRIED STATE globalThis.TextDecoder` and was never cached. Reproduced here on any Node: the project's test environment module
// (loaded in the worker's own context, before the first file's baseline) defines a global exactly that way:
//   * a file that only READS it (materializes it): no carried state;
//   * the comparison itself: every change other than "accessor -> the value its getter returns" stays a change
//     (must-fail side; a replaced global is restored between files by the engine's isolation control).
// The process global is reached with vm.runInThisContext (a test's own globalThis is Jest's context; it is
// jest-environment-node that reads the process's TextDecoder). Files a and b share a worker (a fixed plan); the check
// runs with the cache, as in node/test/parallel-p041.test.js "state a file leaves in its worker process".
const { test, describe } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { BIN, TMP } = require('./helpers');

const T = { timeout: 600000 };
const ENV = `'use strict';
const { TestEnvironment } = require('jest-environment-node');
// the shape of node's lib/internal/util.js defineLazyProperties
// once per process: Jest evaluates the environment module again for every file
let cached;
if (!Object.getOwnPropertyDescriptor(globalThis, 'JLazy')) Object.defineProperty(globalThis, 'JLazy', {
  __proto__: null, configurable: true, enumerable: false,
  get() { if (cached === undefined) { cached = class JLazy {}; Object.defineProperty(globalThis, 'JLazy', { __proto__: null, writable: true, configurable: true, enumerable: false, value: cached }); } return cached; },
  set(v) { Object.defineProperty(globalThis, 'JLazy', { __proto__: null, writable: true, configurable: true, enumerable: false, value: v }); },
});
module.exports = TestEnvironment;
`;

function project(name, aBody) {
  const dir = path.join(TMP, 'lazy-global', name);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(path.join(dir, 'tests'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'package.json'), '{"name":"lazy","private":true}');
  fs.writeFileSync(path.join(dir, 'jest.config.js'), "module.exports = { testMatch: ['**/tests/**/*.test.js'], testEnvironment: '<rootDir>/env.cjs' };\n");
  fs.writeFileSync(path.join(dir, 'env.cjs'), ENV);
  fs.writeFileSync(path.join(dir, 'tests', 'a.test.js'), `test('a', () => { ${aBody} });\n`);
  fs.writeFileSync(path.join(dir, 'tests', 'b.test.js'), "test('b', () => { expect(1).toBe(1); });\n");
  fs.writeFileSync(path.join(dir, 'tests', 'c.test.js'), "test('c', () => { expect(1).toBe(1); });\n");
  // a and b in one worker (b runs after a in it), c in the other
  fs.writeFileSync(path.join(dir, 'plan.json'), JSON.stringify({ lanes: [['tests/a.test.js', 'tests/b.test.js'], ['tests/c.test.js']] }));
  return dir;
}

function run(dir) {
  const env = { ...process.env };
  for (const k of ['CI', 'DETJS', 'NODE_OPTIONS', 'NODE_TEST_CONTEXT', 'DETJS_SEED']) delete env[k];
  const r = spawnSync(process.execPath, [BIN, 'jest', `--cacheDirectory=${path.join(dir, '.jc')}`, '--det', '--det-epoch=fixed', '--det-plan=plan.json', `--det-cache=${path.join(dir, '.cache')}`], { cwd: dir, encoding: 'utf8', env, timeout: 300000 });
  return { status: r.status, out: (r.stdout || '') + (r.stderr || '') };
}

describe('carried state: a lazily defined global', () => {
  test('materializing it (a read) is not carried state', T, () => {
    const r = run(project('read', 'expect(typeof require("node:vm").runInThisContext("JLazy")).toBe("function");'));
    assert.equal(r.status, 0, r.out);
    assert.doesNotMatch(r.out, /CARRIED STATE[^\n]*JLazy/, r.out);
  });
  // The must-fail side is checked on the comparison itself: a replaced GLOBAL never reaches the next file (the
  // engine's isolation control restores the process global between files, MEASURED: file b saw the original value),
  // so it cannot be shown end to end; the comparison must still call every other change a change.
  test('the comparison: accessor -> its own value is the same; any other change is a change (must-fail side)', () => {
    const { sameShared } = require('../src/parallel');
    const X = class X {};
    const Y = class Y {};
    const getX = function get() { return X; };
    const getY = function get() { return Y; };
    const snap = (v, acc) => { const m = new Map([['globalThis.K', v]]); m.acc = new Set(acc ? ['globalThis.K'] : []); return m; };
    assert.equal(sameShared(snap(getX, true), snap(X, false), 'globalThis.K'), true, 'materialized: same');
    assert.equal(sameShared(snap(getX, true), snap(Y, false), 'globalThis.K'), false, 'accessor -> another value: changed');
    assert.equal(sameShared(snap(getX, true), snap(getY, true), 'globalThis.K'), false, 'getter replaced: changed');
    assert.equal(sameShared(snap(X, false), snap(Y, false), 'globalThis.K'), false, 'value replaced: changed');
    assert.equal(sameShared(snap(X, false), snap(getX, true), 'globalThis.K'), false, 'data -> accessor: changed');
    assert.equal(sameShared(snap(getX, true), new Map(), 'globalThis.K'), false, 'removed: changed');
  });
});
