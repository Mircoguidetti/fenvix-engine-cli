'use strict';
// From the code review round 2 of c11c1d5d (new-brain fixtures/skip-fix-code-review-2), unchanged.
// Round 2 review of c11c1d5d: new cases. Same check as round 1: --det-outcomes and trace equal plain Vitest's JSON
// state, and detjs exits non-zero exactly when plain Vitest does. VITEST=<version>; CASE=<regexp> filters.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { run } = require('./harness');

const V = process.env.VITEST || '4.1.1';
const T = { timeout: 300000 };
const sleep = 'const sleep = (ms) => new Promise((r) => setTimeout(r, ms));';
const CASES = {
  // two sibling suites run in parallel (describe.concurrent): their tests are sequential (test.sequential), so the
  // shell brackets them as serial tests. 'a' passes its body, then its afterEach fails 60 ms later; meanwhile 'b' begins.
  'overlap-sequential-afterEach-fails': [`${sleep}
describe.concurrent('outer', () => {
  describe('s1', () => {
    afterEach(async () => { await sleep(60); throw new Error('teardown broke'); });
    test.sequential('a passes body, afterEach fails', () => {});
  });
  describe('s2', () => {
    V.beforeAll(async () => { await sleep(20); });
    test.sequential('b passes', async () => { await sleep(100); });
  });
});`],
  // the same, the second suite's test is concurrent
  'overlap-sequential-vs-concurrent': [`${sleep}
describe.concurrent('outer', () => {
  describe('s1', () => {
    afterEach(async () => { await sleep(60); throw new Error('teardown broke'); });
    test.sequential('a passes body, afterEach fails', () => {});
  });
  describe('s2', () => {
    V.beforeAll(async () => { await sleep(20); });
    test('c passes', async () => { await sleep(100); });
  });
});`],
  // b fails while a passes: does a's end write b's record?
  'overlap-sequential-b-fails': [`${sleep}
describe.concurrent('outer', () => {
  describe('s1', () => {
    afterEach(async () => { await sleep(60); });
    test.sequential('a passes', () => {});
  });
  describe('s2', () => {
    V.beforeAll(async () => { await sleep(20); });
    test.sequential('b fails', async () => { await sleep(100); throw new Error('b broke'); });
  });
});`],

  // the same, ordered by promises instead of timers (no dependence on detjs' time controls): 'a' passes its body;
  // s2's beforeAll waits for that; 'b' begins; 'a''s afterEach waits for 'b' to begin, then fails
  'gated-overlap-afterEach-fails': [`
let aPassed; const pa = new Promise((r) => { aPassed = r; });
let bBegan; const pb = new Promise((r) => { bBegan = r; });
describe.concurrent('outer', () => {
  describe('s1', () => {
    afterEach(async () => { await pb; throw new Error('teardown broke'); });
    test.sequential('a passes body, afterEach fails', () => { aPassed(); });
  });
  describe('s2', () => {
    V.beforeAll(async () => { await pa; });
    test.sequential('b passes', async () => { bBegan(); await new Promise((r) => setImmediate(r)); });
  });
});`],
  'gated-overlap-vs-concurrent': [`
let aPassed; const pa = new Promise((r) => { aPassed = r; });
let bBegan; const pb = new Promise((r) => { bBegan = r; });
describe.concurrent('outer', () => {
  describe('s1', () => {
    afterEach(async () => { await pb; throw new Error('teardown broke'); });
    test.sequential('a passes body, afterEach fails', () => { aPassed(); });
  });
  describe('s2', () => {
    V.beforeAll(async () => { await pa; });
    test('c passes', async () => { bBegan(); await new Promise((r) => setImmediate(r)); });
  });
});`],

  // the gated case with { concurrent: false } in place of test.sequential (Vitest 5 has no test.sequential)
  'gated-overlap-optfalse': [`
let aPassed; const pa = new Promise((r) => { aPassed = r; });
let bBegan; const pb = new Promise((r) => { bBegan = r; });
describe.concurrent('outer', () => {
  describe('s1', () => {
    afterEach(async () => { await pb; throw new Error('teardown broke'); });
    test('a passes body, afterEach fails', { concurrent: false }, () => { aPassed(); });
  });
  describe('s2', () => {
    V.beforeAll(async () => { await pa; });
    test('b passes', { concurrent: false }, async () => { bBegan(); await new Promise((r) => setImmediate(r)); });
  });
});`],

  // sequence.concurrent: true (config): top-level describes run in parallel; a test marked { sequential: true }
  'gated-overlap-sequence-concurrent': [`
let aPassed; const pa = new Promise((r) => { aPassed = r; });
let bBegan; const pb = new Promise((r) => { bBegan = r; });
describe('s1', () => {
  afterEach(async () => { await pb; throw new Error('teardown broke'); });
  test('a passes body, afterEach fails', { sequential: true }, () => { aPassed(); });
});
describe('s2', () => {
  V.beforeAll(async () => { await pa; });
  test('b passes', { sequential: true }, async () => { bBegan(); await new Promise((r) => setImmediate(r)); });
});`, { sequence: { concurrent: true } }],

  // sequence.concurrent: true with test.sequential (Vitest 2-4; the { sequential: true } option form stays concurrent)
  'gated-overlap-seqconc-chain': [`
let aPassed; const pa = new Promise((r) => { aPassed = r; });
let bBegan; const pb = new Promise((r) => { bBegan = r; });
describe('s1', () => {
  afterEach(async () => { await pb; throw new Error('teardown broke'); });
  test.sequential('a passes body, afterEach fails', () => { aPassed(); });
});
describe('s2', () => {
  V.beforeAll(async () => { await pa; });
  test.sequential('b passes', async () => { bBegan(); await new Promise((r) => setImmediate(r)); });
});`, { sequence: { concurrent: true } }],

  // a passes and ends while b runs; b fails after a has ended: a's onAfterRunTask ends the bracket that is open (b's)
  'gated-overlap-b-fails-late': [`
let aPassed; const pa = new Promise((r) => { aPassed = r; });
let bBegan; const pb = new Promise((r) => { bBegan = r; });
let aDone; const pd = new Promise((r) => { aDone = r; });
describe.concurrent('outer', () => {
  describe('s1', () => {
    afterEach(async () => { await pb; setTimeout(aDone, 30); });
    test('a passes', { concurrent: false }, () => { aPassed(); });
  });
  describe('s2', () => {
    V.beforeAll(async () => { await pa; });
    test('b fails late', { concurrent: false }, async () => { bBegan(); await pd; await new Promise((r) => setTimeout(r, 30)); throw new Error('b broke'); });
  });
});`],
};
const re = process.env.CASE ? new RegExp(process.env.CASE) : null;
// Vitest 5 has no test.sequential: those cases fail to collect in both arms there (a vacuous match before the harness
// required a plain result), so they run on 2-4 only (gated here when copied into node/test)
const NEEDS_SEQUENTIAL = (b) => /test\.sequential\(/.test(b);
for (const [name, [body, cfg]] of Object.entries(CASES)) {
  if (re && !re.test(name)) continue;
  test(`[vitest ${V}] ${name}`, { ...T, skip: Number(V.split('.')[0]) >= 5 && NEEDS_SEQUENTIAL(body) && 'no test.sequential in Vitest 5' }, () => {
    const r = run(V, `r2-${name}`, body, cfg);
    const info = `\nplain vitest: ${JSON.stringify(r.plain)} exit ${r.plainStatus}\nvitest under detjs: ${JSON.stringify(r.vit)}\n`
      + `det-outcomes: ${JSON.stringify(r.det)}\ntrace: ${JSON.stringify(r.trace)}\ndetjs exit ${r.status}\n${r.out.slice(-1500)}`;
    assert.ok(r.plain && r.det, `missing result${info}`);
    assert.deepEqual(r.det, r.plain, `det-outcomes differ from plain Vitest${info}`);
    assert.deepEqual(r.trace, r.plain, `trace differs from plain Vitest${info}`);
    assert.equal(r.status !== 0, r.plainStatus !== 0, `exit status differs${info}`);
  });
}
