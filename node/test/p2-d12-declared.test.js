'use strict';
// P2 D12 (founder decisions 2026-11-28, from the /review of the P2 branch, harness/p2/REVIEW-P2.md):
// - D1 R2: the project's not-shared declaration is read when the plan is made, kept in the plan (and its inputs digest),
//   and collect() uses the plan's copy: a test that writes package.json during the run cannot remove its own hazards.
// - D1 R3: an entry that is a test file of the run, or an existing path that is not a directory, is refused.
// - D2 = A (R4): the declaration hides only pairs among files that touch the declared directory directly; writes under
//   it, and the directory's own key, stay paired against files in other lanes that list or write a parent directory
//   (recursively, or a plain listing of the directory's parent).
// collect() runs here on lane markers written by hand (the record leave() writes), in two lanes.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const parallel = require('../src/parallel');

let n = 0;
function project(notShared, files = {}) {
  const root = path.join(__dirname, '.tmp', `p2-d12-${process.pid}-${n++}`);
  fs.rmSync(root, { recursive: true, force: true });
  fs.mkdirSync(path.join(root, 'tests'), { recursive: true });
  for (const [f, body] of Object.entries(files)) {
    fs.mkdirSync(path.dirname(path.join(root, f)), { recursive: true });
    fs.writeFileSync(path.join(root, f), body);
  }
  fs.writeFileSync(path.join(root, 'package.json'), JSON.stringify(notShared ? { detjs: { notShared } } : {}));
  return root;
}

const A = 'tests/a.test.mjs';
const B = 'tests/b.test.mjs';
const FP = (o) => ({ r: [], w: [], l: [], wr: [], lr: [], listen: [], connect: [], pub: [], ...o });

/** collect() over two files in two lanes with the given footprints; `before(root)` runs after the plan is made. */
function run(root, fa, fb, before = null) {
  const plan = parallel.makePlan(root, [A, B], 2);
  const lanes = plan.lanes.map((l) => [...l]);
  // whatever the plan placed, the two files are in different lanes
  assert.equal(lanes.filter((l) => l.length).length, 2, JSON.stringify(lanes));
  if (before) before(root);
  const dir = path.join(root, '.detjs', 'run');
  fs.mkdirSync(path.join(dir, 'lanes'), { recursive: true });
  [[A, fa], [B, fb]].forEach(([label, footprint], i) => {
    fs.writeFileSync(path.join(dir, 'lanes', `${i}.json`), JSON.stringify({ label, lane: null, pid: 1000 + i, thread: 0, start: 0, end: 1, waited: 0, preds: [], note: null, footprint }));
  });
  const res = parallel.collect(root, dir, [A, B], plan, { shared: false, write: false });
  return { plan, meta: res.meta, hz: res.meta.hazards };
}

test('the declaration is the one read when the plan was made (D12 R2)', () => {
  // protects= a test writing package.json during the run cannot declare away its own hazards; fails_when= collect()
  // reads package.json again after the run
  const root = project(null);
  const { plan, meta, hz } = run(root, FP({ w: ['logs/app.log'] }), FP({ r: ['logs/app.log'] }), (r) => {
    fs.writeFileSync(path.join(r, 'package.json'), JSON.stringify({ detjs: { notShared: ['logs'] } }));
  });
  assert.equal(hz.length, 1, JSON.stringify(hz));
  assert.equal(hz[0].what, 'logs/app.log');
  assert.deepEqual(plan.declared.dirs, []);
  assert.ok(!meta.declared_not_shared, JSON.stringify(meta.declared_not_shared));
});

test('the plan carries the declaration and its inputs digest depends on it (D12 R2)', () => {
  // protects= two runs with different declarations do not have the same plan inputs; fails_when= the declaration is
  // not part of the plan or of its inputs digest
  const p0 = parallel.makePlan(project(null), [A, B], 2);
  const p1 = parallel.makePlan(project(['logs']), [A, B], 2);
  assert.deepEqual(p1.declared.dirs, ['logs']);
  assert.match(p1.declared.source, /package\.json/);
  assert.notEqual(p0.inputs_digest, p1.inputs_digest);
  assert.deepEqual(p0.lanes, p1.lanes);
  // a plan with nothing declared keeps the inputs digest it had before D12 (the declaration is left out of the inputs)
  assert.equal(p0.declared.dirs.length + p0.declared.refused.length, 0);
});

test('an entry that is a test file, or an existing file, is refused (D12 R3)', () => {
  // protects= only directories that hold no test file can be declared; fails_when= a test file or a plain file is
  // accepted as a declared directory
  const root = project([A, 'data/db.sqlite', 'logs'], { 'data/db.sqlite': 'x' });
  const d = parallel.declaredNotShared(root, [A, `proj|${B}`]);
  assert.deepEqual(d.dirs, ['logs']);
  assert.deepEqual(d.refused.map((x) => x.dir), [A, 'data/db.sqlite']);
  assert.match(d.refused[0].reason, /test file/);
  assert.match(d.refused[1].reason, /not a directory/);
});

test('files that touch the declared directory directly are not paired (D12 D2)', () => {
  // protects= the declaration still does what D10 asked; fails_when= a read-write, write-write or recursive write
  // inside the declared directory is still a hazard
  const root = project(['logs']);
  for (const [fa, fb] of [
    [FP({ w: ['logs/app.log'] }), FP({ r: ['logs/app.log'] })],
    [FP({ w: ['logs/app.log'] }), FP({ w: ['logs/app.log'] })],
    [FP({ wr: ['logs/old'] }), FP({ r: ['logs/old/x.log'] })],
    [FP({ w: ['logs/app.log'] }), FP({ l: ['logs'] })],
    [FP({ w: ['logs/a/x.log'] }), FP({ lr: ['logs'] })],
  ]) {
    const { hz } = run(root, fa, fb);
    assert.deepEqual(hz, [], JSON.stringify({ fa, fb, hz }));
  }
});

test('a write under the declared directory stays paired with a parent lister or writer in another lane (D12 D2)', () => {
  // protects= a file that lists or writes a parent directory sees what the other lane wrote inside the declared one;
  // fails_when= the declaration also hides those pairs
  const root = project(['logs']);
  for (const [fa, fb, kind] of [
    [FP({ w: ['logs/app.log'] }), FP({ lr: ['.'] }), 'recursive-read'],
    [FP({ w: ['logs'] }), FP({ l: ['.'] }), 'list-write'],
    [FP({ wr: ['logs/old'] }), FP({ lr: ['.'] }), 'recursive-write'],
    [FP({ wr: ['logs'] }), FP({ l: ['.'] }), 'recursive-write'],
    [FP({ r: ['logs/app.log'] }), FP({ wr: ['.'] }), 'recursive-write'],
  ]) {
    const { hz } = run(root, fa, fb);
    assert.equal(hz.length, 1, JSON.stringify({ fa, fb, hz }));
    assert.equal(hz[0].kind, kind, JSON.stringify(hz));
  }
});
