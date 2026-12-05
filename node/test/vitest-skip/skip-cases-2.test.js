'use strict';
// Review of 0b8bca821, more cases: concurrent tests with retries, sequence.concurrent, a fixture that skips.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { run } = require('./harness');

const V = process.env.VITEST || '4.1.1';
const T = { timeout: 300000 };
const CASES = {
  'concurrent-retry': [`
let a = 0; let b = 0; let c = 0;
describe.concurrent('c', () => {
  test('c retry fail then skip', { retry: 2 }, async ({ skip }) => { a++; await new Promise((r) => setTimeout(r, 5)); if (a === 1) expect(1).toBe(2); skip(); });
  test('c retry fail then pass', { retry: 2 }, async () => { b++; await new Promise((r) => setTimeout(r, 7)); expect(b).toBe(2); });
  test('c retry always fails', { retry: 1 }, async () => { c++; await new Promise((r) => setTimeout(r, 3)); expect(c).toBe(99); });
});
test('after', () => {});`],
  'sequence-concurrent': [`
test('s skip', async ({ skip }) => { await new Promise((r) => setTimeout(r, 10)); skip(); });
test('s fail', async () => { await new Promise((r) => setTimeout(r, 5)); throw new Error('x'); });
test('s pass', () => {});`, { sequence: { concurrent: true } }],
  'fixture-skips': [`
const t2 = test.extend({ db: async ({ skip }, use) => { skip(); await use(1); } });
t2('uses a fixture that skips', ({ db }) => { expect(db).toBe(2); });
test('after', () => {});`],
  'skip-in-nested-retry-repeats': [`
let k = 0;
test('repeats 1 retry 1: fails, then skip on retry', { repeats: 1, retry: 1 }, ({ skip }) => { k++; if (k === 1) throw new Error('first'); skip(); });
test('after', () => {});`],
};
for (const [name, [body, cfg]] of Object.entries(CASES)) {
  test(`[vitest ${V}] ${name}`, T, () => {
    const r = run(V, `${name}`, body, cfg);
    const info = `\nplain vitest: ${JSON.stringify(r.plain)} exit ${r.plainStatus}\nvitest under detjs: ${JSON.stringify(r.vit)}\n`
      + `det-outcomes: ${JSON.stringify(r.det)}\ntrace: ${JSON.stringify(r.trace)}\ndetjs exit ${r.status}\n${r.out.slice(-1500)}`;
    assert.ok(r.plain && r.det, `missing result${info}`);
    assert.deepEqual(r.det, r.plain, `det-outcomes differ from plain Vitest${info}`);
    assert.deepEqual(r.trace, r.plain, `trace differs from plain Vitest${info}`);
    assert.equal(r.status !== 0, r.plainStatus !== 0, `exit status differs${info}`);
  });
}
