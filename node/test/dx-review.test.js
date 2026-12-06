'use strict';
// DX code review round 1 (new-brain fixtures/dx-code-review, decisions DX-15..DX-19): the reviewer's fixtures
// (test/fixtures/dx-cr/<name>), each run plain and under detjs (--det-cache, as fenvix-run passes it), twice. Pass:
// detjs gives every test plain's outcome and the same exit (zero / non-zero). Extra claims per fixture:
//   m-fg    a flagged file's real values never leak into the next file's hooks: b passes 6/6 (its hook reads the
//           virtual clock, as its test does), and two runs of it verify stable (no real value in it)
//   v-c     a switch inside a running test (second line C): the file is re-run real from its start (DX-15) and its
//           record names the late switch
//   v-fg    a flagged file's tests are never stable between serial and 4 lanes (never IDENTICAL)
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const BIN = process.env.DETJS_BIN || path.resolve(__dirname, '..', 'bin', 'detjs.js');
const SRC = path.join(__dirname, 'fixtures', 'dx-cr');
const TMP = path.join(__dirname, '.tmp', 'dx-cr');
const NM = path.resolve(__dirname, '..', 'node_modules');
const T = { timeout: 900000 };

function env() {
  const e = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS', 'NODE_TEST_CONTEXT']) delete e[k];
  return e;
}

function runnerOf(dir) {
  if (fs.existsSync(path.join(dir, 'vitest.config.mjs'))) return 'vitest';
  if (fs.existsSync(path.join(dir, 'jest.config.js'))) return 'jest';
  return path.basename(dir).includes('nodetest') ? 'node-test' : 'mocha';
}

function copy(name) {
  const dir = path.join(TMP, name);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.cpSync(path.join(SRC, name), dir, { recursive: true });
  const deps = path.join(dir, '_deps');
  if (fs.existsSync(deps)) {
    for (const d of fs.readdirSync(deps)) fs.cpSync(path.join(deps, d), path.join(dir, 'node_modules', d), { recursive: true });
  }
  return dir;
}

const CMD = {
  vitest: (det, out) => [...(det ? [BIN, 'vitest', 'run'] : [path.join(NM, 'vitest', 'vitest.mjs'), 'run']), ...det, '--reporter=json', `--outputFile=${out}`],
  jest: (det, out) => [...(det ? [BIN, 'jest'] : [path.join(NM, 'jest', 'bin', 'jest.js')]), ...det, '--ci', '--json', `--outputFile=${out}`],
  mocha: (det, out) => [...(det ? [BIN, 'mocha'] : [path.join(NM, 'mocha', 'bin', 'mocha.js')]), ...det, '--reporter', 'json', '--reporter-option', `output=${out}`, 'tests/*.test.js'],
  'node-test': (det, out) => [...(det ? [BIN, 'node-test'] : ['--test']), ...det, '--test-reporter=tap', `--test-reporter-destination=${out}`, 'tests/*.test.js'],
};

/** {outcomes: {title: passed|failed}, status, out} of one run (det: detjs args, or [] for plain) */
function run(runner, dir, det) {
  const out = path.join(dir, `res-${det.length ? 'det' : 'plain'}.${runner === 'node-test' ? 'tap' : 'json'}`);
  fs.rmSync(out, { force: true });
  const r = spawnSync(process.execPath, CMD[runner](det, out), { cwd: dir, encoding: 'utf8', env: env(), timeout: 600000 });
  const outcomes = {};
  try {
    if (runner === 'node-test') {
      for (const l of fs.readFileSync(out, 'utf8').split('\n')) {
        const m = /^\s*(not ok|ok) \d+ - (.*?)(?: # .*)?$/.exec(l);
        if (m && !/\.test\.js$/.test(m[2]) && !/^tests/.test(m[2])) outcomes[m[2]] = m[1] === 'ok' ? 'passed' : 'failed';
      }
    } else if (runner === 'mocha') {
      const j = JSON.parse(fs.readFileSync(out, 'utf8'));
      for (const t of j.passes || []) outcomes[t.fullTitle] = 'passed';
      for (const t of j.failures || []) outcomes[t.fullTitle] = 'failed';
    } else {
      const j = JSON.parse(fs.readFileSync(out, 'utf8'));
      for (const f of j.testResults || []) for (const a of f.assertionResults || []) outcomes[`${path.basename(f.name)}::${a.fullName || a.title}`] = a.status === 'passed' ? 'passed' : a.status;
    }
  } catch { /* no results */ }
  return { outcomes, status: r.status, out: `${r.stdout}\n${r.stderr}` };
}

function equalToPlain(name, { runs = 2, cache = true } = {}) {
  const dir = copy(name);
  const runner = runnerOf(dir);
  const plain = run(runner, dir, []);
  assert.ok(Object.keys(plain.outcomes).length > 0, `plain ran no test\n${plain.out.slice(-2000)}`);
  const dets = [];
  for (let i = 0; i < runs; i++) {
    const d = run(runner, dir, ['--det', ...(cache ? [`--det-cache=${path.join(dir, '.cache')}`] : [])]);
    dets.push(d);
    const info = `\nplain ${JSON.stringify(plain.outcomes)} exit ${plain.status}\ndetjs ${JSON.stringify(d.outcomes)} exit ${d.status}\n${d.out.slice(-3000)}`;
    assert.deepEqual(d.outcomes, plain.outcomes, `run ${i + 1}: outcomes differ${info}`);
    assert.equal(d.status !== 0, plain.status !== 0, `run ${i + 1}: exit differs${info}`);
  }
  return { dir, runner, plain, dets };
}

// D1 (Vitest module level), D2 (hooks: Jest, mocha, node:test), D5 (getBuiltinModule, jest.requireActual, a worker
// that spawns), the controls (v-hook, v-noiso), D3 (m-leak), D4 and the lazy import (v-c, v-tla: through DX-15)
for (const name of ['v1', 'h-jest', 'h-mocha', 'h-nodetest', 'v-gbm', 'j-ra', 'v-wt', 'v-hook', 'v-noiso', 'm-leak', 'v-tla']) {
  test(`${name}: detjs gives plain's outcomes and exit`, T, () => { equalToPlain(name); });
}

test('v-c: a switch inside a running test: the file is re-run real from its start, and the record says so (DX-15)', T, () => {
  const { dets } = equalToPlain('v-c');
  for (const d of dets) assert.match(d.out, /late switch, re-run real/, d.out.slice(-3000));
  // DX-21: the first run takes pass 2 whole; the det cache keeps the late file, so the second opens it real (no pass 2)
  assert.match(dets[0].out, /late switch: pass 2 taken/, dets[0].out.slice(-3000));
  assert.doesNotMatch(dets[1].out, /pass 2 taken/, dets[1].out.slice(-3000));
});

test('late-red: a late switch plus a red teardown: pass 2 is taken whole and the run stays red (DX-21)', T, () => {
  // (no det cache: a file reused from it is not in the runner's own JSON report, which this harness reads)
  const { dets } = equalToPlain('late-red', { runs: 1, cache: false });
  assert.match(dets[0].out, /late switch: pass 2 taken/, dets[0].out.slice(-3000));
  assert.notEqual(dets[0].status, 0);
});

test('late-p2: a file that switches late in pass 2 only: no pass 3, its tests NOT PROVEN, exit 2 (DX-21)', T, () => {
  const dir = copy('late-p2');
  const tr = path.join(dir, 't.jsonl');
  const r = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det', `--det-trace=${tr}`], { cwd: dir, encoding: 'utf8', env: env(), timeout: 300000 });
  const out = `${r.stdout}\n${r.stderr}`;
  assert.equal(r.status, 2, out.slice(-3000));
  assert.match(out, /late switch in pass 2, no pass 3: the tests of tests\/second\.test\.mjs are NOT PROVEN/, out.slice(-3000));
  // the record: pass 2's header names the late file, pass 1's exit and its kept trace
  const head = JSON.parse(fs.readFileSync(tr, 'utf8').split('\n')[0]);
  const late = head.meta && head.meta.late_switch;
  assert.ok(late && late.files.some((f) => f.file === 'tests/late.test.mjs'), JSON.stringify(head.meta));
  assert.ok(late.pass1_trace && fs.existsSync(path.join(dir, late.pass1_trace)), JSON.stringify(late));
});

test('m-fg: a flagged file never leaks its real values into the next file (D3): b 6/6, verified stable', T, () => {
  const dir = copy('m-fg');
  const traces = [];
  for (let i = 1; i <= 6; i++) {
    const tr = path.join(dir, `s${i}.jsonl`);
    const r = spawnSync(process.execPath, [BIN, 'mocha', '--det', '--det-epoch=2026-12-05T00:00:00Z', `--det-trace=${tr}`, 'tests/*.test.js'], { cwd: dir, encoding: 'utf8', env: env(), timeout: 300000 });
    assert.equal(r.status, 0, `run ${i}\n${r.stdout}\n${r.stderr}`);
    traces.push(tr);
  }
  const v = spawnSync(process.execPath, [BIN, 'verify', traces[0], traces[1], '--json'], { cwd: dir, encoding: 'utf8', env: env() });
  const b = JSON.parse(v.stdout).tests.find((t) => /b: an even millisecond/.test(t.nodeid));
  assert.equal(b && b.status, 'stable', v.stdout.slice(0, 2000));
});

test('v-fg: a flagged file\'s tests are never stable between serial and 4 lanes', T, () => {
  const dir = copy('v-fg');
  const tr = [];
  for (const w of ['1', '4']) {
    const p = path.join(dir, `w${w}.jsonl`);
    // a flagged test reads the real clock (its even-millisecond check passes or fails by chance): only the trace counts
    const r = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det', '--det-epoch=2026-12-05T00:00:00Z', `--det-workers=${w}`, `--det-trace=${p}`], { cwd: dir, encoding: 'utf8', env: env(), timeout: 300000 });
    assert.ok(fs.existsSync(p), `${r.stdout}\n${r.stderr}`);
    tr.push(p);
  }
  const v = JSON.parse(spawnSync(process.execPath, [BIN, 'verify', ...tr, '--json'], { cwd: dir, encoding: 'utf8', env: env() }).stdout);
  const flagged = new Set(fs.readFileSync(tr[0], 'utf8').split('\n').filter((l) => l.startsWith('{"type":"test"')).map((l) => JSON.parse(l))
    .filter((t) => (t.events || []).some((e) => e.o === 'uncontrolled.level0' && /child process file/.test(String(e.v)))).map((t) => t.nodeid));
  assert.ok(flagged.size > 0, 'some file is flagged');
  for (const t of v.tests) if (flagged.has(t.nodeid)) assert.notEqual(t.status, 'stable', JSON.stringify(t));
});
