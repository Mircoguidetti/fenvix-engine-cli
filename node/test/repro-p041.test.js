'use strict';
// The options a repro driver needs (row F-02 for Node; src/repro.js): --det-order, --det-outcomes, --det-collect,
// and the `fenvix repro` line of a failing --det run.
const { test, describe } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { project, RUNNERS, BIN } = require('./helpers');

const T = { timeout: 300000 };

function det(runner, dir, args) {
  const env = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS']) delete env[k];
  const r = spawnSync(process.execPath, [BIN, runner, ...(runner === 'vitest' ? ['run'] : []), '--det', ...args],
    { cwd: dir, encoding: 'utf8', env, timeout: 120000 });
  return { status: r.status, out: `${r.stdout}\n${r.stderr}` };
}

function outcomes(dir, file = 'o.json') {
  return JSON.parse(fs.readFileSync(path.join(dir, file), 'utf8'));
}

/** The value test `suffix` drew from Math.random in the last run (its trace event): what a seed decides. */
function drawOf(dir, suffix) {
  const tests = fs.readFileSync(path.join(dir, '.detjs', 'trace.jsonl'), 'utf8').split('\n')
    .filter((l) => l.startsWith('{"type":"test"')).map((l) => JSON.parse(l));
  const t = tests.find((x) => x.nodeid.endsWith(suffix));
  const e = t && t.events.find((x) => x.o === 'Math.random');
  assert.ok(e, `no Math.random event of ${suffix}`);
  return e.v;
}

function writeOrder(dir, ids) {
  fs.writeFileSync(path.join(dir, 'order.txt'), ids.map((i) => `${i}\n`).join(''));
  return 'order.txt';
}

// A state file outside the test realms: tests of different files share it, as polluter and victim do.
const BODY_A = `
const MARK = path.join(__dirname, '..', 'ran');
function mark(n) { fs.appendFileSync(MARK, n + '\\n'); }
beforeAll(() => mark('beforeAll-a'));
test('a1', () => { mark('a1'); });
describe('g', () => {
  test('a2', () => { mark('a2'); });
  test('a3', () => { mark('a3'); expect(1).toBe(2); });
});
test('a4', () => { mark('a4'); });
`;
const BODY_B = `
const MARK = path.join(__dirname, '..', 'ran');
function mark(n) { fs.appendFileSync(MARK, n + '\\n'); }
test('b1', () => { mark('b1'); });
test('b2', () => { mark('b2'); });
`;

function ids(runner) {
  const ext = runner === 'vitest' ? '.test.mjs' : '.test.js';
  const a = `tests/a${ext}`;
  const b = `tests/b${ext}`;
  return { a, b, a1: `${a}::a1`, a2: `${a}::g::a2`, a3: `${a}::g::a3`, a4: `${a}::a4`, b1: `${b}::b1`, b2: `${b}::b2` };
}

function ran(dir) {
  const f = path.join(dir, 'ran');
  const out = fs.existsSync(f) ? fs.readFileSync(f, 'utf8').split('\n').filter(Boolean) : [];
  fs.rmSync(f, { force: true });
  return out;
}

for (const runner of RUNNERS.filter((r) => r === 'vitest' || r === 'jest')) {
  describe(`repro options (${runner})`, () => {
    test('--det-outcomes: order, outcomes, fingerprints and exceptions of the run, the same ids as the trace', T, () => {
      const dir = project(runner, 'p041-outcomes', { a: BODY_A, b: BODY_B });
      const I = ids(runner);
      const r = det(runner, dir, ['--det-outcomes=o.json']);
      assert.equal(r.status, 1, r.out);
      const o = outcomes(dir);
      assert.deepEqual(o.order, [I.a1, I.a2, I.a3, I.a4, I.b1, I.b2]);
      assert.equal(o.outcomes[I.a3], 'failed');
      assert.equal(o.outcomes[I.a1], 'passed');
      assert.deepEqual(Object.keys(o.fingerprints).sort(), [...o.order].sort());
      assert.equal(o.exceptions[I.a3][1], 'call');
      assert.match(o.exceptions[I.a3][2], /2/);
      const line = fs.readFileSync(path.join(dir, I.a), 'utf8').split('\n').findIndex((l) => l.includes('expect(1).toBe(2)')) + 1;
      assert.equal(o.exceptions[I.a3][3], `${I.a}:${line}`);
      assert.equal(o.seed, 0);
      assert.deepEqual(o.order_missing, []);
      const trace = fs.readFileSync(path.join(dir, '.detjs', 'trace.jsonl'), 'utf8').split('\n').filter((l) => l.startsWith('{"type":"test"')).map((l) => JSON.parse(l));
      assert.deepEqual(trace.map((t) => t.nodeid), o.order);
      for (const t of trace) assert.equal(o.fingerprints[t.nodeid], t.fingerprint);
      ran(dir);
    });

    test('a failing test ends the --det run with the command that turns it into a defect', T, () => {
      const dir = project(runner, 'p041-hint', { a: BODY_A, b: BODY_B });
      const I = ids(runner);
      let r = det(runner, dir, []);
      assert.match(r.out, /1 test\(s\) failed under --det \(seed 0, fixed order\)/);
      assert.ok(r.out.includes(`    fenvix repro ${I.a3} --runner=${runner}\n`), r.out);
      r = det(runner, dir, ['--det-seed=7']);
      assert.ok(r.out.includes(`    fenvix repro ${I.a3} --runner=${runner} --seed=7\n`), r.out);
      assert.match(r.out, new RegExp(`the same run again: detjs ${runner}${runner === 'vitest' ? ' run' : ''} --det --det-seed=7`));
      ran(dir);
    });

    test('--det-collect: the order of a run with the same seed, without running a test body or a hook', T, () => {
      const dir = project(runner, 'p041-collect', { a: BODY_A, b: BODY_B });
      for (const seed of [null, 3, 11]) {
        const s = seed === null ? [] : [`--det-seed=${seed}`];
        det(runner, dir, [...s, '--det-outcomes=full.json']);
        ran(dir);
        const r = det(runner, dir, [...s, '--det-collect', '--det-outcomes=col.json']);
        assert.equal(r.status, 0, r.out);
        assert.deepEqual(ran(dir), [], 'a test body or hook ran during collection');
        const col = outcomes(dir, 'col.json');
        assert.equal(col.collect, true);
        assert.deepEqual(col.order, outcomes(dir, 'full.json').order, `seed ${seed}`);
        assert.ok(Object.values(col.outcomes).every((x) => x === 'collected'));
      }
    });

    test('--det-order: exactly the listed tests, in the listed order (files by first listed test), across describe blocks', T, () => {
      const dir = project(runner, 'p041-order', { a: BODY_A, b: BODY_B });
      const I = ids(runner);
      const order = [I.b2, I.a4, I.a2, I.a3];
      const r = det(runner, dir, [`--det-order=${writeOrder(dir, [...order, `${I.a}::nope`])}`, '--det-outcomes=o.json']);
      const o = outcomes(dir);
      assert.deepEqual(o.order, order, r.out);
      // every pass ran exactly the listed tests, in the listed order: the first run and, when a and b meet as a
      // cross-worker hazard in lanes (both write ./ran), the one-lane re-run of the hazard files, which keeps the
      // selection (before: it ran a1 and b1 too, which the order excludes; coordinator 2026-12-05)
      // (a pass in lanes runs a and b at the same time, so their lines interleave: there each file's own order holds)
      const pass = ['b2', 'beforeAll-a', 'a4', 'a2', 'a3'];
      const log = ran(dir);
      assert.ok(log.length === pass.length || log.length === 2 * pass.length, JSON.stringify(log));
      assert.deepEqual(log.slice(-pass.length), pass, JSON.stringify(log));
      if (log.length > pass.length) {
        const first = log.slice(0, pass.length);
        assert.deepEqual(first.slice().sort(), pass.slice().sort(), JSON.stringify(log));
        assert.deepEqual(first.filter((x) => !x.startsWith('b')), pass.filter((x) => !x.startsWith('b')), JSON.stringify(log));
      }
      assert.deepEqual(o.order_missing, [`${I.a}::nope`]);
      assert.equal(o.order_regrouped, false);
      assert.equal(o.outcomes[I.a3], 'failed');
      assert.equal(o.outcomes[I.b2], 'passed');
      // the same test, the same events: its fingerprint does not depend on which other tests ran
      det(runner, dir, ['--det-outcomes=full.json']);
      ran(dir);
      assert.equal(o.fingerprints[I.a3], outcomes(dir, 'full.json').fingerprints[I.a3]);
    });

    test('--det-order that interleaves files is run grouped by file and says so', T, () => {
      const dir = project(runner, 'p041-regroup', { a: BODY_A, b: BODY_B });
      const I = ids(runner);
      const r = det(runner, dir, [`--det-order=${writeOrder(dir, [I.a1, I.b1, I.a4])}`, '--det-outcomes=o.json']);
      const o = outcomes(dir);
      assert.deepEqual(o.order, [I.a1, I.a4, I.b1]);
      assert.equal(o.order_regrouped, true);
      assert.match(r.out, /--det-order interleaves test files or describe blocks/);
      ran(dir);
    });

    test('--det-order with a seed: the listed order wins over the shuffle, the seed still seeds Math.random', T, () => {
      const dir = project(runner, 'p041-seed', { a: "test('r1', () => { Math.random(); });\ntest('r2', () => {});" });
      const ext = runner === 'vitest' ? '.test.mjs' : '.test.js';
      const order = [`tests/a${ext}::r2`, `tests/a${ext}::r1`];
      det(runner, dir, ['--det-seed=4', `--det-order=${writeOrder(dir, order)}`, '--det-outcomes=o.json']);
      assert.deepEqual(outcomes(dir).order, order);
      det(runner, dir, ['--det-seed=4', '--det-outcomes=full.json']);
      const v4 = drawOf(dir, '::r1');
      det(runner, dir, ['--det-seed=4', `--det-order=${writeOrder(dir, [order[1]])}`, '--det-outcomes=o.json']);
      assert.equal(drawOf(dir, '::r1'), v4, 'r1 alone drew a different value under the same seed');
      det(runner, dir, ['--det-seed=5', `--det-order=${writeOrder(dir, [order[1]])}`, '--det-outcomes=o.json']);
      assert.notEqual(drawOf(dir, '::r1'), v4);
    });

    test('a listed test whose file fails to load is an error with the load error, not a missing test', T, () => {
      const dir = project(runner, 'p041-load', { a: "test('a1', () => {});", c: "throw new Error('module level failure');\ntest('c1', () => {});" });
      const ext = runner === 'vitest' ? '.test.mjs' : '.test.js';
      const id = `tests/c${ext}::c1`;
      const r = det(runner, dir, [`--det-order=${writeOrder(dir, [`tests/a${ext}::a1`, id])}`, '--det-outcomes=o.json']);
      const o = outcomes(dir);
      assert.equal(o.outcomes[id], 'error', r.out);
      assert.match(o.exceptions[id][2], /module level failure/);
      assert.equal(o.exceptions[id][1], 'collect');
      assert.deepEqual(o.order_missing, []);
    });

    test('--det-order-seed: the order of that seed, the generator values of --det-seed (G-1459)', T, () => {
      const body = "test('r1', () => { Math.random(); });";
      const dir = project(runner, 'p041-orderseed', { a: BODY_A, b: BODY_B, c: body });
      det(runner, dir, ['--det-seed=4', '--det-outcomes=s4.json']);
      const v4 = drawOf(dir, '::r1');
      const r = det(runner, dir, ['--det-seed=4', '--det-order-seed=9', '--det-outcomes=s4o9.json']);
      const v4o9 = drawOf(dir, '::r1');
      const header = JSON.parse(fs.readFileSync(path.join(dir, '.detjs', 'trace.jsonl'), 'utf8').split('\n', 1)[0]).meta;
      det(runner, dir, ['--det-seed=9', '--det-collect', '--det-outcomes=c9.json']);
      ran(dir);
      assert.deepEqual(outcomes(dir, 's4o9.json').order, outcomes(dir, 'c9.json').order, 'the order follows --det-order-seed');
      assert.notDeepEqual(outcomes(dir, 's4o9.json').order, outcomes(dir, 's4.json').order);
      assert.equal(v4o9, v4, 'Math.random follows --det-seed, not the order');
      assert.match(r.out, /order shuffled with seed 9 \(--det-order-seed; generators: seed 4\)/);
      const cmd = `detjs ${runner}${runner === 'vitest' ? ' run' : ''} --det --det-seed=4 --det-order-seed=9 tests/a.test`;
      assert.ok(r.out.includes(`rerun the failing file with the same seeds and order: ${cmd}`), r.out);
      assert.equal(header.order_seed, 9);
      assert.equal(header.seed, 4);
    });

    test('the failing run prints the command that reruns the failing file with the same seed (G-0447, G-1460)', T, () => {
      const dir = project(runner, 'p041-rerun', { a: BODY_A, b: BODY_B });
      const I = ids(runner);
      const r = det(runner, dir, ['--det-seed=7', '--det-outcomes=full.json']);
      const prefix = '  rerun the failing file with the same seeds and order: detjs ';
      const line = `${prefix}${runner}${runner === 'vitest' ? ' run' : ''} --det --det-seed=7 ${I.a}`;
      assert.ok(r.out.includes(`${line}\n`), r.out);
      ran(dir);
      // pasted as printed: the same failure with the same fingerprint
      const env = { ...process.env };
      for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS']) delete env[k];
      const words = line.slice(prefix.length).split(' ');
      spawnSync(process.execPath, [BIN, ...words, '--det-outcomes=re.json'], { cwd: dir, encoding: 'utf8', env, timeout: 120000 });
      ran(dir);
      assert.equal(outcomes(dir, 're.json').outcomes[I.a3], 'failed');
      assert.equal(outcomes(dir, 're.json').fingerprints[I.a3], outcomes(dir, 'full.json').fingerprints[I.a3]);
    });

    test('--det-order names a missing file: a clear error', T, () => {
      const dir = project(runner, 'p041-nofile', { a: "test('a1', () => {});" });
      const r = det(runner, dir, ['--det-order=missing.txt']);
      assert.notEqual(r.status, 0);
      assert.match(r.out, /--det-order: no such file missing\.txt/);
    });
  });
}

describe('repro lines of the other Node shells (G-1460)', () => {
  test('mocha: a failing --det run prints the command that reruns the failing file with the same seed', T, () => {
    const { fixture } = require('./runner-helpers');
    const dir = fixture('p041', 'mocha-rerun', {
      'test/a.spec.js': "const assert = require('node:assert');\ndescribe('s', () => { it('ok', () => {}); it('bad', () => { assert.strictEqual(1, 2); }); });\n",
    });
    const env = { ...process.env };
    for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS']) delete env[k];
    const r = spawnSync(process.execPath, [BIN, 'mocha', '--det', '--det-seed=5', 'test/a.spec.js'], { cwd: dir, encoding: 'utf8', env, timeout: 120000 });
    const out = `${r.stdout}\n${r.stderr}`;
    assert.notEqual(r.status, 0, out);
    assert.match(out, /1 test\(s\) failed under --det \(seed 5, shuffled\)\./);
    assert.ok(out.includes('  rerun the failing file with the same seeds and order: detjs mocha --det --det-seed=5 test/a.spec.js\n'), out);
    assert.ok(!out.includes('fenvix repro'), 'mocha has no repro adapter: no fenvix repro line');
  });
});
