'use strict';
// Review of 0b8bca821: for every case, detjs' --det-outcomes and trace must equal Vitest's own final state (plain
// Vitest, JSON reporter), and detjs must exit non-zero exactly when plain Vitest does. VITEST=<version> picks the
// install under ../vt/<version>.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { run } = require('./harness');

const V = process.env.VITEST || '4.1.1';
const major = Number(V.split('.')[0]);
const T = { timeout: 300000 };

const CASES = {
  'fail-then-skip-in-finally': `
test('fails then skips in finally', ({ skip }) => { try { expect(1).toBe(2); } finally { skip(); } });
test('after', () => {});`,
  'soft-fail-then-skip': `
test('soft fail then skip', ({ skip }) => { expect.soft(1).toBe(2); skip(); });
test('after', () => {});`,
  'retry-fail-then-skip': `
let n = 0;
test('retry: fails once then skips', { retry: 2 }, ({ skip }) => { n++; if (n === 1) expect(1).toBe(2); skip(); });
test('after', () => {});`,
  'retry-fail-then-pass': `
let n = 0;
test('retry: fails once then passes', { retry: 2 }, () => { n++; expect(n).toBe(2); });
let m = 0;
test('retry: always fails', { retry: 2 }, () => { m++; expect(m).toBe(99); });
test('after', () => {});`,
  'skip-in-beforeEach': `
describe('d', () => {
  beforeEach((ctx) => { ctx.skip(); });
  test('skipped by beforeEach', () => { expect(1).toBe(2); });
  test('also skipped', () => {});
});
test('after', () => {});`,
  'skip-false-condition': `
test('skip(false) then pass', ({ skip }) => { skip(false); expect(1).toBe(1); });
test('skip(false) then fail', ({ skip }) => { skip(false); expect(1).toBe(2); });
test('after', () => {});`,
  'skipIf-todo-fails': `
test.skipIf(true)('skipIf true', () => { expect(1).toBe(2); });
test.skipIf(false)('skipIf false then ctx.skip', ({ skip }) => { skip(); });
test.todo('a todo');
test.fails('fails + skip', ({ skip }) => { skip(); });
test.fails('fails + really fails', () => { expect(1).toBe(2); });
test.fails('fails + passes', () => { expect(1).toBe(1); });
test('after', () => {});`,
  'concurrent-skip-and-fail': `
describe.concurrent('c', () => {
  test('c skips after await', async ({ skip }) => { await new Promise((r) => setTimeout(r, 30)); skip(); });
  test('c fails', async () => { await new Promise((r) => setTimeout(r, 10)); expect(1).toBe(2); });
  test('c passes', async () => { await new Promise((r) => setTimeout(r, 20)); });
});
test('after', () => {});`,
  'skip-after-await': `
test('skip after await', async ({ skip }) => { await new Promise((r) => setTimeout(r, 5)); skip(); });
test('fail after', () => { expect(1).toBe(2); });
test('pass after', () => {});`,
  'skip-then-afterEach-fails': `
describe('d', () => {
  afterEach(() => { throw new Error('afterEach broke'); });
  test('skip then afterEach throws', ({ skip }) => { skip(); });
});
test('after', () => {});`,
  'skip-in-afterEach': `
describe('d', () => {
  afterEach((ctx) => { ctx.skip(); });
  test('body fails, afterEach skips', () => { expect(1).toBe(2); });
  test('body passes, afterEach skips', () => {});
});
test('after', () => {});`,
  'skip-in-onTestFinished': `
test('onTestFinished skips', () => { onTestFinished((ctx) => { (ctx.task ? ctx : ctx).skip?.(); }); });
test('after', () => {});`,
  'repeats-skip': `
let r = 0;
test('repeats then skip on 2nd', { repeats: 2 }, ({ skip }) => { r++; if (r === 2) skip(); });
let q = 0;
test('repeats: first repeat fails, rest pass', { repeats: 2 }, () => { q++; if (q === 1) expect(1).toBe(2); });
test('after', () => {});`,
  // the commit's own fixture (node/test/vitest-skip-in-body.test.js), on every version of the matrix (SK-2)
  'commit-0b8bca82-skip-in-body': `
V.afterEach(() => {});
test('skips itself', ({ skip }) => { skip(); expect(1).toBe(2); });
test('skips on a condition', (ctx) => { ctx.skip(true, 'not here'); });
test('runs after', () => { expect(1).toBe(1); });
describe.concurrent('c', () => {
  test('concurrent skip', ({ skip }) => { skip(); });
  test('concurrent pass', () => { expect(2).toBe(2); });
});
test('last skips', ({ skip }) => { skip(); });`,
  'last-test-skips-file-end': `
test('first', () => {});
test('last fails then skip-in-finally', async ({ skip }) => { try { await Promise.reject(new Error('boom')); } finally { skip(); } });`,
};
// aroundEach exists from Vitest 4.1 (4.0.0 has none: both arms would fail to load the file, a vacuous match)
if (major > 4 || (major === 4 && !V.startsWith('4.0.'))) {
  CASES['aroundEach-skip-after-runTest'] = `
describe('d', () => {
  V.aroundEach(async (runTest, ctx) => { await runTest(); ctx.skip(); });
  test('aroundEach skips after the test ran', () => {});
});
test('after', () => {});`;
  CASES['aroundEach-skip-before-runTest'] = `
describe('d', () => {
  V.aroundEach(async (runTest, ctx) => { ctx.skip(); await runTest(); });
  test('aroundEach skips before the test ran', () => {});
});
test('after', () => {});`;
}

for (const [name, body] of Object.entries(CASES)) {
  test(`[vitest ${V}] ${name}`, T, () => {
    const r = run(V, `${name}`, body);
    const info = `\nplain vitest: ${JSON.stringify(r.plain)} exit ${r.plainStatus}\nvitest under detjs: ${JSON.stringify(r.vit)}\n`
      + `det-outcomes: ${JSON.stringify(r.det)}\ntrace: ${JSON.stringify(r.trace)}\ndetjs exit ${r.status}\n${r.out.slice(-1500)}`;
    assert.ok(r.plain && r.det, `missing result${info}`);
    assert.deepEqual(r.det, r.plain, `det-outcomes differ from plain Vitest${info}`);
    assert.deepEqual(r.trace, r.plain, `trace differs from plain Vitest${info}`);
    assert.equal(r.status !== 0, r.plainStatus !== 0, `exit status differs${info}`);
  });
}
