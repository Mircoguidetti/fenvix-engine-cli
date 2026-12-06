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
  mocha: (det, out, extra = []) => [...(det ? [BIN, 'mocha'] : [path.join(NM, 'mocha', 'bin', 'mocha.js')]), ...det, ...extra, '--reporter', 'json', '--reporter-option', `output=${out}`, 'tests/*.test.js'],
  'node-test': (det, out) => [...(det ? [BIN, 'node-test'] : ['--test']), ...det, '--test-reporter=tap', `--test-reporter-destination=${out}`, 'tests/*.test.js'],
};

/** {outcomes: {title: passed|failed}, status, out} of one run (det: detjs args, or [] for plain) */
function run(runner, dir, det, { extra = [], envx = {} } = {}) {
  const out = path.join(dir, `res-${det.length ? 'det' : 'plain'}.${runner === 'node-test' ? 'tap' : 'json'}`);
  fs.rmSync(out, { force: true });
  const r = spawnSync(process.execPath, CMD[runner](det, out, extra), { cwd: dir, encoding: 'utf8', env: { ...env(), ...envx }, timeout: 600000 });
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
  // a file reused from the det cache does not run, so the runner's own report lacks it: its outcomes are the trace's
  if (det.length) {
    try {
      for (const l of fs.readFileSync(path.join(dir, '.detjs', 'trace.jsonl'), 'utf8').split('\n')) {
        if (!l.startsWith('{"type":"test"')) continue;
        const t = JSON.parse(l);
        const [file, ...names] = String(t.nodeid).split('::');
        const key = runner === 'mocha' ? names.join(' ') : runner === 'node-test' ? names[names.length - 1] : `${path.basename(file)}::${names.join(' ')}`;
        if (!(key in outcomes)) outcomes[key] = t.outcome === 'passed' ? 'passed' : t.outcome;
      }
    } catch { /* no trace */ }
  }
  return { outcomes, status: r.status, out: `${r.stdout}\n${r.stderr}` };
}

// every run starts from a fresh copy of the fixture, as a CI job starts from a fresh checkout (round 2 D1, D2); the det
// cache is kept between the runs, outside the copy
function equalToPlain(name, { runs = 2, cache = true, extra = [], gen = null } = {}) {
  const fresh = () => { const d = copy(name); if (gen) gen(d); return d; };
  let dir = fresh();
  const runner = runnerOf(dir);
  const plain = run(runner, dir, [], { extra });
  assert.ok(Object.keys(plain.outcomes).length > 0, `plain ran no test\n${plain.out.slice(-2000)}`);
  const cacheDir = path.join(TMP, `${name}.cache`);
  fs.rmSync(cacheDir, { recursive: true, force: true });
  const dets = [];
  for (let i = 0; i < runs; i++) {
    dir = fresh();
    const d = run(runner, dir, ['--det', ...(cache ? [`--det-cache=${cacheDir}`] : [])], { extra });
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

test('late-p2: a file that switches late in pass 2 only: no pass 3, its tests NOT PROVEN, exit 1 (DX-21, DX-26)', T, () => {
  const dir = copy('late-p2');
  const tr = path.join(dir, 't.jsonl');
  const r = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det', `--det-trace=${tr}`], { cwd: dir, encoding: 'utf8', env: env(), timeout: 300000 });
  const out = `${r.stdout}\n${r.stderr}`;
  assert.equal(r.status, 1, out.slice(-3000)); // DX-26: exit 1, NOT PROVEN marks
  assert.match(out, /late switch in pass 2, no pass 3: the tests of tests\/second\.test\.mjs .*are NOT PROVEN/, out.slice(-3000));
  // the record: pass 2's header names the late file, pass 1's exit and its kept trace
  const head = JSON.parse(fs.readFileSync(tr, 'utf8').split('\n')[0]);
  const late = head.meta && head.meta.late_switch;
  assert.ok(late && late.files.some((f) => f.file === 'tests/late.test.mjs'), JSON.stringify(head.meta));
  assert.ok(late.pass1_trace && fs.existsSync(path.join(dir, late.pass1_trace)), JSON.stringify(late));
  assert.equal(head.meta.status.not_proven, 1, JSON.stringify(head.meta.status));
  assert.deepEqual(late.not_proven, ['tests/second.test.mjs']);
});

// ---- code review round 2 of DX (new-brain fixtures/dx-code-review-2, DX-22..DX-26) ----
// D1 (a test red on a fresh checkout), D2 (a test that trips over what pass 1 wrote): pass 2 starts from pass 1's tree
for (const name of ['p1-first', 'p14-exists']) {
  test(`${name}: pass 2 runs on the tree pass 1 started from (DX-22)`, T, () => {
    const { dets } = equalToPlain(name);
    assert.match(dets[0].out, /late switch: pass 2 taken/, dets[0].out.slice(-3000));
  });
}

test('DX-22 guard: a test outside the late files red in pass 1 keeps the run red', T, () => {
  // the restore is defeated (the marker is in node_modules, which neither the restore nor DX-28 puts back): pass 2
  // sees pass 1's marker and passes; the guard holds the red
  const gen = (d) => fs.writeFileSync(path.join(d, 'tests', 'first.test.mjs'), [
    "import { test, expect } from 'vitest'; import fs from 'node:fs'; import path from 'node:path';",
    "const MARK = path.join(import.meta.dirname, '..', 'node_modules', '.guard-ran');",
    "test('red once: the marker in node_modules', () => { const had = fs.existsSync(MARK); fs.mkdirSync(path.dirname(MARK), { recursive: true }); fs.writeFileSync(MARK, '1'); expect(had).toBe(true); });",
  ].join('\n'));
  const dir = copy('p1-first');
  gen(dir);
  const r = run('vitest', dir, ['--det']);
  assert.match(r.out, /pass 2 taken/, r.out.slice(-3000));
  assert.match(r.out, /outside the late files failed in pass 1, under unmixed controls; their red holds/, r.out.slice(-3000));
  assert.equal(r.status, 1, r.out.slice(-3000));
});

test('DX-22: a service job gets no pass 2: pass 1 is taken, the late files NOT PROVEN, exit 1', T, () => {
  const dir = copy('svc-late');
  const tr = path.join(dir, 't.jsonl');
  const r = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det', `--det-trace=${tr}`], { cwd: dir, encoding: 'utf8', env: { ...env(), FENVIX_JOB_SERVICES: '1' }, timeout: 300000 });
  const out = `${r.stdout}\n${r.stderr}`;
  assert.doesNotMatch(out, /pass 2 taken/, out.slice(-3000));
  assert.match(out, /late switch on a service job: no pass 2/, out.slice(-3000));
  assert.equal(r.status, 1, out.slice(-3000));
  const head = JSON.parse(fs.readFileSync(tr, 'utf8').split('\n')[0]);
  assert.equal(head.meta.status.not_proven, 1, JSON.stringify(head.meta.status));
  assert.equal(head.meta.status.passed, 1, JSON.stringify(head.meta.status));
});

// D3: 900 late files: the lists travel as files (DX-23); the second run opens them real from the cache (the require is
// not a literal: a literal one is decided before load, DX-24)
test('p9-many: 900 late files: pass 2 starts, and the next run with the cache starts too (DX-23)', T, () => {
  const gen = (d) => {
    fs.mkdirSync(path.join(d, 'tests'), { recursive: true });
    for (let i = 1; i <= 900; i++) {
      const n = String(i).padStart(3, '0');
      fs.writeFileSync(path.join(d, 'tests', `t${n}.test.js`), `it('spawns a helper ${n}', () => { const cp = require(['node:child', 'process'].join('_')); if (cp.spawnSync('true').status !== 0) throw new Error('spawn'); });\n`);
    }
  };
  const { dets } = equalToPlain('p9-many', { gen });
  assert.match(dets[0].out, /pass 2 taken/, dets[0].out.slice(-3000));
  assert.doesNotMatch(dets[1].out, /pass 2 taken/, dets[1].out.slice(-3000));
  for (const d of dets) assert.equal(d.status, 0, d.out.slice(-3000));
});

// DX-24: a static import is never late: no pass 2 on a cold run
test('p10-static, p10m: a static import of child_process is decided before load: no pass 2, cold (DX-24)', T, () => {
  for (const name of ['p10-static', 'p10m']) {
    const { dets } = equalToPlain(name, { cache: false, runs: 1 });
    assert.doesNotMatch(dets[0].out, /pass 2 taken|late switch/, dets[0].out.slice(-3000));
    assert.match(dets[0].out, /statically imported/, dets[0].out.slice(-3000));
  }
});

// D4: a child or a worker started from a hook switches the file (DX-25); a root hook switches every file
test('p12-lazyhook: a beforeAll that lazily imports child_process and spawns (DX-25)', T, () => { equalToPlain('p12-lazyhook'); });
test('p11-wt-hook: a beforeAll that starts a spawning worker (DX-25)', T, () => { equalToPlain('p11-wt-hook'); });
test('p7-roothook: a mocha root hook plugin that spawns: pass 2 runs every file real (DX-25)', T, () => {
  const { dets } = equalToPlain('p7-roothook', { extra: ['--require', './hooks.js'] });
  assert.match(dets[0].out, /late switch, re-run real: every file/, dets[0].out.slice(-3000));
});

// DX-26: a signal to the wrapper reaches the running pass, and the work directory goes
test('p13-sig: SIGTERM to detjs stops the running pass and cleans its work directory (DX-26)', T, async () => {
  const dir = copy('p13-sig');
  const { spawn } = require('node:child_process');
  const c = spawn(process.execPath, [BIN, 'vitest', 'run', '--det'], { cwd: dir, env: env(), stdio: 'ignore' });
  await new Promise((r) => setTimeout(r, 2500));
  c.kill('SIGTERM');
  const [code, sig] = await new Promise((r) => c.once('exit', (a, b) => r([a, b])));
  await new Promise((r) => setTimeout(r, 4000));
  assert.ok(sig === 'SIGTERM' || code !== 0, `exit ${code} ${sig}`);
  assert.ok(!fs.existsSync(path.join(dir, 'finished')), 'the pass went on after the signal');
  const left = fs.existsSync(path.join(dir, '.detjs')) ? fs.readdirSync(path.join(dir, '.detjs')).filter((n) => n.startsWith('late-')) : [];
  assert.deepEqual(left, []);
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

// ---- the checks of 6c8ab43e and 5b78658a (new-brain fixtures/dx-check-*, DX-28, DX-30) ----
// Writes outside the run's directory, at 1, 2 and 4 lanes (DX-30: the footprint wrapper of a parallel run is never
// taken as the writer). Each run starts from a fresh copy and a fresh outside state (`<copy>-outside[...]`), and
// asserts plain's exit and the expected pass-2 line.
const OUTSIDE = {
  // created outside (a directory under an existing one): removed before pass 2, equal to plain
  'x-out': { setup: (o) => { fs.mkdirSync(o, { recursive: true }); }, plain: 0, det: 0, pass2: true },
  // created outside by the late file itself, then by a non-late one: removed before pass 2, equal to plain
  'x-fg-late': { setup: (o) => { fs.mkdirSync(o, { recursive: true }); }, plain: 0, det: 0, pass2: true },
  'x-fg-nonlate': { setup: (o) => { fs.mkdirSync(o, { recursive: true }); }, plain: 0, det: 0, pass2: true },
  // a pre-existing file outside appended to: no pass 2, the path named, the late file's test NOT PROVEN, exit 1
  'x-mod': { setup: (o) => { fs.mkdirSync(o, { recursive: true }); fs.writeFileSync(path.join(o, 'existing.log'), 'before\n'); }, plain: 0, det: 1, pass2: false, named: /existing\.log/ },
  'x-out-mod': { setup: (o) => { fs.writeFileSync(`${o}.log`, 'before\n'); }, plain: 0, det: 1, pass2: false, named: /x-out-mod-outside\.log/ },
};
for (const [name, x] of Object.entries(OUTSIDE)) {
  test(`${name}: writes outside the run's directory, at 1, 2 and 4 lanes (DX-28, DX-30)`, T, () => {
    const fresh = () => {
      const dir = copy(name);
      const o = `${dir}-outside`;
      fs.rmSync(o, { recursive: true, force: true });
      fs.rmSync(`${o}.log`, { force: true });
      x.setup(o);
      return dir;
    };
    const plain = run('vitest', fresh(), []);
    assert.equal(plain.status, x.plain, `plain\n${plain.out.slice(-2000)}`);
    for (const w of ['1', '2', '4']) {
      const dir = fresh();
      const tr = path.join(dir, 't.jsonl');
      const r = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det', `--det-workers=${w}`, `--det-trace=${tr}`], { cwd: dir, encoding: 'utf8', env: env(), timeout: 300000 });
      const out = `${r.stdout}\n${r.stderr}`;
      const info = `${w} lane(s)\n${out.slice(-3000)}`;
      assert.equal(r.status, x.det, info);
      if (x.pass2) {
        assert.match(out, /late switch: pass 2 taken/, info);
      } else {
        assert.doesNotMatch(out, /pass 2 taken/, info);
        assert.match(out, /no pass 2: pass 1 modified or deleted 1 path\(s\) outside the run's directory that existed before it/, info);
        assert.match(out, x.named, info);
        const head = JSON.parse(fs.readFileSync(tr, 'utf8').split('\n')[0]);
        assert.equal(head.meta.status.not_proven, 1, `${JSON.stringify(head.meta.status)}\n${info}`);
      }
    }
  });
}
