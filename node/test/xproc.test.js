'use strict';
// DX-3 (new-brain main-eng-review-detjs-child-pid-clock-20261205; fixtures from fixtures/detjs-xproc): a test file whose
// code starts a child process runs on the real pid, clock and timers (src/xproc.js), so a plain child that reads what
// the test wrote sees what it sees in a plain run. The fixtures failed at c5807962 (run them with DETJS_BIN=<that
// detjs>), X-proof and X5/X6 excepted (they hold the line on both).
//   X1a / X1b  a lock named by / holding process.pid; the child checks it is its live parent
//   X2         {until: Date.now() + 59000} written before spawnSync; the child checks until > its Date.now()
//   X3         the child's Date.now() against the test's, 5 s window
//   X4         spawn first (async), then write `until`
//   Xhost      os.hostname() and os.cpus().length written by the test equal a plain child's (DX-8)
//   early: at the file's start; late: after XPROC_LATE_S (70) s of real time in the run; without and with --det-cache
//   X-dep      the child is started by a package in node_modules (CommonJS, and an ES module), never named by the test
//   X-dyn      child_process imported inside a test body (second line C: real from the first child on)
//   X-proof    files without children: serial against 4 lanes, every test IDENTICAL (detjs verify)
//   X5 / X6    a real intermittent and a real deterministic red stay red under the engine; nothing retries
// Runners: Vitest (all of the above); Jest, mocha and node:test (X1-X4 early and late without the cache, early with it;
// X-dep CommonJS; X-dyn).
const { test, describe } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const BIN = process.env.DETJS_BIN || path.resolve(__dirname, '..', 'bin', 'detjs.js');
const TMP = path.join(__dirname, '.tmp', 'xproc');
const LATE_S = Number(process.env.XPROC_LATE_S || 70);
const T = { timeout: 900000 };

const CHILD = `'use strict';
const fs = require('node:fs');
const path = require('node:path');
const [mode, ...a] = process.argv.slice(2);
const out = (o) => process.stdout.write(JSON.stringify(o));
function alive(p) { try { process.kill(p, 0); return true; } catch (e) { return e.code === 'EPERM'; } }
if (mode === 'x1') {
  const f = a[0];
  const exists = fs.existsSync(f);
  const pid = exists ? JSON.parse(fs.readFileSync(f, 'utf8')).pid : null;
  out({ exists, pid, ppid: process.ppid, alive: pid !== null && alive(pid), isParent: pid === process.ppid });
} else if (mode === 'x1dir') {
  const d = a[0];
  const n = fs.readdirSync(d).find((x) => /^lock-\\d+\\.json$/.test(x));
  const pid = JSON.parse(fs.readFileSync(path.join(d, n), 'utf8')).pid;
  out({ file: n, pid, ppid: process.ppid, alive: alive(pid), isParent: pid === process.ppid });
} else if (mode === 'x2') {
  const u = JSON.parse(fs.readFileSync(a[0], 'utf8')).until;
  const now = Date.now();
  out({ until: u, now, valid: u > now });
} else if (mode === 'x3') {
  out({ now: Date.now() });
} else if (mode === 'xhost') {
  const w = JSON.parse(fs.readFileSync(a[0], 'utf8'));
  const os = require('node:os');
  out({ sameHost: w.host === os.hostname(), sameCpus: w.cpus === os.cpus().length });
} else if (mode === 'x4') {
  const t0 = Date.now();
  (function poll() {
    if (fs.existsSync(a[0])) {
      const u = JSON.parse(fs.readFileSync(a[0], 'utf8')).until;
      const now = Date.now();
      out({ until: u, now, valid: u > now });
    } else if (Date.now() - t0 < 15000) setTimeout(poll, 20);
    else out({ error: 'no file' });
  })();
}
`;

// the probes, as functions of a child_process module and the child script's path (shared by every runner)
const PROBES = `
const tmp = (p) => fs.mkdtempSync(path.join(os.tmpdir(), p));
const childSync = (cp, child, args) => { const r = cp.spawnSync(process.execPath, [child, ...args], { encoding: 'utf8' }); return JSON.parse(r.stdout || '{}'); };
function x1a(cp, child) { const d = tmp('x1a-'); const f = path.join(d, 'lock-' + process.pid + '.json'); fs.writeFileSync(f, JSON.stringify({ pid: process.pid })); return childSync(cp, child, ['x1', f]); }
function x1b(cp, child) { const d = tmp('x1b-'); fs.writeFileSync(path.join(d, 'lock-' + process.pid + '.json'), JSON.stringify({ pid: process.pid })); return childSync(cp, child, ['x1dir', d]); }
function x2(cp, child) { const d = tmp('x2-'); const f = path.join(d, 'claim.json'); fs.writeFileSync(f, JSON.stringify({ until: Date.now() + 59000 })); return childSync(cp, child, ['x2', f]); }
function x3(cp, child) { const o = childSync(cp, child, ['x3']); return { diffMs: Date.now() - o.now }; }
function xhost(cp, child) { const d = tmp('xh-'); const f = path.join(d, 'host.json'); fs.writeFileSync(f, JSON.stringify({ host: os.hostname(), cpus: os.cpus().length })); return childSync(cp, child, ['xhost', f]); }
async function x4(cp, child) {
  const d = tmp('x4-'); const f = path.join(d, 'claim.json');
  const c = cp.spawn(process.execPath, [child, 'x4', f], { stdio: ['ignore', 'pipe', 'inherit'] });
  let buf = ''; c.stdout.on('data', (b) => { buf += b; });
  const done = new Promise((res) => c.on('close', res));
  fs.writeFileSync(f + '.tmp', JSON.stringify({ until: Date.now() + 59000 })); fs.renameSync(f + '.tmp', f);
  await done; return JSON.parse(buf || '{}');
}
`;
const CHECKS = {
  'X1a': 'const o = x1a(cp, CHILD); assert.equal(o.exists, true); assert.equal(o.alive, true); assert.equal(o.isParent, true);',
  'X1b': 'const o = x1b(cp, CHILD); assert.equal(o.alive, true); assert.equal(o.isParent, true);',
  'X2': 'assert.equal(x2(cp, CHILD).valid, true);',
  'X3': 'assert.ok(Math.abs(x3(cp, CHILD).diffMs) < 5000);',
  'X4': 'assert.equal((await x4(cp, CHILD)).valid, true);',
  // DX-8: the host name and the CPU count the test writes are the ones a plain child reads (plur's lock and claim files)
  'Xhost': 'const o = xhost(cp, CHILD); assert.equal(o.sameHost, true); assert.equal(o.sameCpus, true);',
};

// one runner's test syntax: header, test(name, asyncBody), file extension, how a file is named
const RUNNERS = {
  vitest: {
    ext: '.test.mjs', esm: true,
    head: "import { test } from 'vitest'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';",
    cp: "import * as cp from 'node:child_process';",
    child: "const CHILD = path.resolve(import.meta.dirname, '..', 'child.cjs');",
    t: (name, body, timeout) => `test(${JSON.stringify(name)}, async () => { ${body} }${timeout ? `, ${timeout}` : ''});`,
    setup: (dir) => fs.writeFileSync(path.join(dir, 'vitest.config.mjs'), "export default { test: { include: ['tests/**/*.test.mjs'], testTimeout: 20000 } };\n"),
    cmd: (dir, extra) => [BIN, 'vitest', 'run', '--det', ...extra, '--reporter=json', '--outputFile=res.json'],
  },
  jest: {
    ext: '.test.js', esm: false,
    head: "const assert = require('node:assert/strict'); const fs = require('node:fs'); const path = require('node:path'); const os = require('node:os');",
    cp: "const cp = require('node:child_process');",
    child: "const CHILD = path.resolve(__dirname, '..', 'child.cjs');",
    t: (name, body, timeout) => `test(${JSON.stringify(name)}, async () => { ${body} }${timeout ? `, ${timeout}` : ''});`,
    setup: (dir) => fs.writeFileSync(path.join(dir, 'jest.config.js'), "module.exports = { testMatch: ['**/tests/**/*.test.js'], testEnvironment: 'node', testTimeout: 20000 };\n"),
    cmd: (dir, extra) => [BIN, 'jest', '--det', ...extra, '--ci', '--json', '--outputFile=res.json', `--cacheDirectory=${path.join(dir, '.jest-cache')}`],
  },
  mocha: {
    ext: '.test.js', esm: false,
    head: "const assert = require('node:assert/strict'); const fs = require('node:fs'); const path = require('node:path'); const os = require('node:os');",
    cp: "const cp = require('node:child_process');",
    child: "const CHILD = path.resolve(__dirname, '..', 'child.cjs');",
    t: (name, body, timeout) => `it(${JSON.stringify(name)}, async function () { ${timeout ? `this.timeout(${timeout});` : 'this.timeout(20000);'} ${body} });`,
    setup: () => {},
    cmd: (dir, extra) => [BIN, 'mocha', '--det', ...extra, '--reporter', 'json', '--reporter-option', 'output=res.json', 'tests/*.test.js'],
  },
  'node-test': {
    ext: '.test.js', esm: false,
    head: "const { test } = require('node:test'); const assert = require('node:assert/strict'); const fs = require('node:fs'); const path = require('node:path'); const os = require('node:os');",
    cp: "const cp = require('node:child_process');",
    child: "const CHILD = path.resolve(__dirname, '..', 'child.cjs');",
    t: (name, body, timeout) => `test(${JSON.stringify(name)}, { timeout: ${timeout || 20000} }, async () => { ${body} });`,
    setup: () => {},
    cmd: (dir, extra) => [BIN, 'node-test', '--det', ...extra, '--test-reporter=tap', '--test-reporter-destination=res.tap', 'tests/*.test.js'],
  },
};

function write(file, text) { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, text); }

function project(runner, name, files) {
  const R = RUNNERS[runner];
  const dir = path.join(TMP, runner, name);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(path.join(dir, 'tests'), { recursive: true });
  write(path.join(dir, 'package.json'), JSON.stringify({ name: `xproc-${name}`, private: true }));
  write(path.join(dir, 'child.cjs'), CHILD);
  R.setup(dir);
  for (const [f, text] of Object.entries(files)) write(path.join(dir, f), text);
  return dir;
}

/** a test file of the probes: `which` = list of probe names; `late`: a real sleep first */
function probeFile(runner, which, { late = false } = {}) {
  const R = RUNNERS[runner];
  const tests = [];
  if (late) tests.push(R.t('sleeper', `cp.spawnSync('sleep', [String(${LATE_S})]);`, (LATE_S + 60) * 1000));
  for (const w of which) tests.push(R.t(`${w} ${late ? 'late' : 'early'}`, CHECKS[w]));
  return [R.head, R.cp, R.child, PROBES, ...tests].join('\n');
}

function env() {
  const e = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS']) delete e[k];
  return e;
}

/** {test name: passed|failed|...}, the flagged files (the run's `detjs: child processes:` lines), exit status, output */
function run(runner, dir, extra = []) {
  fs.rmSync(path.join(dir, 'res.json'), { force: true });
  fs.rmSync(path.join(dir, 'res.tap'), { force: true });
  const r = spawnSync(process.execPath, RUNNERS[runner].cmd(dir, extra), { cwd: dir, encoding: 'utf8', env: env(), timeout: 800000 });
  const out = `${r.stdout}\n${r.stderr}`;
  const res = {};
  try {
    if (runner === 'node-test') {
      for (const l of fs.readFileSync(path.join(dir, 'res.tap'), 'utf8').split('\n')) {
        const m = /^\s*(not ok|ok) \d+ - (.*?)(?: # .*)?$/.exec(l);
        if (m && !/\.test\.js$/.test(m[2]) && !/^tests/.test(m[2])) res[m[2]] = m[1] === 'ok' ? 'passed' : 'failed';
      }
    } else if (runner === 'mocha') {
      const j = JSON.parse(fs.readFileSync(path.join(dir, 'res.json'), 'utf8'));
      for (const t of j.passes || []) res[t.title] = 'passed';
      for (const t of j.failures || []) res[t.title] = 'failed';
    } else {
      const j = JSON.parse(fs.readFileSync(path.join(dir, 'res.json'), 'utf8'));
      for (const f of j.testResults || []) for (const a of f.assertionResults || []) res[a.title] = a.status;
    }
  } catch { /* no results */ }
  // DX-4: one line per file the run makes real (several when a file runs again: a hazard re-run, another lane); a
  // node:test file process's stderr lands in the TAP report as `# ` comments
  let tap = '';
  try { tap = fs.readFileSync(path.join(dir, 'res.tap'), 'utf8').split('\n').map((l) => l.replace(/^\s*# /, '')).join('\n'); } catch { /* none */ }
  const lines = [...new Set(`${out}\n${tap}`.split('\n').filter((l) => l.startsWith('detjs: child processes: ')))];
  const flagged = [...new Set(lines.map((l) => l.slice('detjs: child processes: '.length).split(' runs on ')[0]))];
  flagged.why = lines;
  return { status: r.status, res, flagged, out };
}

function allPassed(r, names) {
  const info = `\nresults ${JSON.stringify(r.res)}\nflagged ${JSON.stringify(r.flagged.why)}\nexit ${r.status}\n${r.out.slice(-3000)}`;
  for (const n of names) assert.equal(r.res[n], 'passed', `${n}${info}`);
  assert.equal(r.status, 0, `exit${info}`);
}

const ALL = ['X1a', 'X1b', 'X2', 'X3', 'X4', 'Xhost'];
const SELECT = (process.env.XPROC_RUNNERS || 'vitest,jest,mocha,node-test').split(',');

for (const runner of Object.keys(RUNNERS).filter((r) => SELECT.includes(r))) {
  const R = RUNNERS[runner];
  describe(`child processes see what a plain run gives them (${runner})`, () => {
    for (const cache of [false, true]) {
      const lateToo = !cache || runner === 'vitest';
      test(`X1-X4 early${lateToo ? ' and late' : ''}${cache ? ', --det-cache' : ''}`, T, () => {
        const files = { [`tests/early${R.ext}`]: probeFile(runner, ALL) };
        if (lateToo) files[`tests/late${R.ext}`] = probeFile(runner, ALL.filter((x) => x !== 'X1b'), { late: true });
        const dir = project(runner, `x14-${cache ? 'cache' : 'nocache'}`, files);
        const r = run(runner, dir, cache ? [`--det-cache=${path.join(dir, '.cache')}`] : []);
        allPassed(r, [...ALL.map((x) => `${x} early`), ...(lateToo ? ALL.filter((x) => x !== 'X1b').map((x) => `${x} late`) : [])]);
        assert.equal(r.flagged.length, lateToo ? 2 : 1, (r.flagged.why || []).join('\n'));
      });
    }

    test('X-dep: the child is started by a package in node_modules (CommonJS), never named by the test', T, () => {
      const dep = "'use strict'; const cp = require('child_process'); module.exports = { cp };";
      const use = R.esm ? "import { cp } from 'spawner';" : "const { cp } = require('spawner');";
      const body = [R.head, use, R.child, PROBES, R.t('X-dep X1a', CHECKS.X1a), R.t('X-dep X2', CHECKS.X2)].join('\n');
      const dir = project(runner, 'xdep', {
        [`tests/dep${R.ext}`]: body,
        'node_modules/spawner/package.json': JSON.stringify({ name: 'spawner', version: '1.0.0', main: 'index.js' }),
        'node_modules/spawner/index.js': dep,
      });
      const r = run(runner, dir, [`--det-cache=${path.join(dir, '.cache')}`]);
      allPassed(r, ['X-dep X1a', 'X-dep X2']);
      assert.equal(r.flagged.length, 1, (r.flagged.why || []).join('\n'));
      assert.match(r.flagged.why.join('\n'), /spawner/);
    });

    if (R.esm) {
      test('X-dep: the child is started by an ES module package in node_modules', T, () => {
        const body = [R.head, "import { cp } from 'spawner-esm';", R.child, PROBES, R.t('X-dep-esm X1a', CHECKS.X1a), R.t('X-dep-esm X2', CHECKS.X2)].join('\n');
        const dir = project(runner, 'xdep-esm', {
          [`tests/dep${R.ext}`]: body,
          'node_modules/spawner-esm/package.json': JSON.stringify({ name: 'spawner-esm', version: '1.0.0', type: 'module', exports: './index.js' }),
          'node_modules/spawner-esm/index.js': "import * as cp from 'node:child_process'; export { cp };",
        });
        const r = run(runner, dir, [`--det-cache=${path.join(dir, '.cache')}`]);
        allPassed(r, ['X-dep-esm X1a', 'X-dep-esm X2']);
        assert.equal(r.flagged.length, 1, (r.flagged.why || []).join('\n'));
        assert.match(r.flagged.why.join('\n'), /spawner-esm/);
      });
    }

    test('X-dyn: child_process imported in a test body; real from its first child (C), and for the next tests', T, () => {
      // in a body: a dynamic import (ES modules), a require (CommonJS files: Jest runs no import() without VM modules).
      // DX-27: the require is not a literal: a literal one is decided before load by the static scan (DX-24, below)
      const dyn = R.esm ? "const cp = await import('node:child_process');" : "const cp = require(['node:child', 'process'].join('_'));";
      const body = [R.head, R.child, PROBES,
        R.t('X-dyn spawn then clock', `${dyn} cp.spawnSync(process.execPath, ['-e', '1']); ${CHECKS.X2}`),
        R.t('X-dyn next test pid', `${dyn} ${CHECKS.X1a}`)].join('\n');
      const dir = project(runner, 'xdyn', { [`tests/dyn${R.ext}`]: body });
      const r = run(runner, dir, [`--det-cache=${path.join(dir, '.cache')}`]);
      allPassed(r, ['X-dyn spawn then clock', 'X-dyn next test pid']);
      assert.equal(r.flagged.length, 1, (r.flagged.why || []).join('\n'));
      assert.match(r.flagged.why.join('\n'), /second line C/);
    });

    if (!R.esm) {
      test('X-dyn-literal: a literal require of child_process in a test body is decided before load by the scan (DX-24, DX-27)', T, () => {
        const dyn = "const cp = require('node:child_process');";
        const body = [R.head, R.child, PROBES,
          R.t('X-dyn-literal spawn then clock', `${dyn} cp.spawnSync(process.execPath, ['-e', '1']); ${CHECKS.X2}`),
          R.t('X-dyn-literal next test pid', `${dyn} ${CHECKS.X1a}`)].join('\n');
        const dir = project(runner, 'xdynlit', { [`tests/dyn${R.ext}`]: body });
        const r = run(runner, dir, [`--det-cache=${path.join(dir, '.cache')}`]);
        allPassed(r, ['X-dyn-literal spawn then clock', 'X-dyn-literal next test pid']);
        assert.equal(r.flagged.length, 1, (r.flagged.why || []).join('\n'));
        assert.match(r.flagged.why.join('\n'), /statically imported/);
        assert.doesNotMatch(r.out, /late switch/, r.out.slice(-2000));
      });
    }
  });
}

// DX-13: the walk stops only at the packages of the shell running the file. Under Vitest, a test that starts its child
// through @playwright/test (it can launch a browser) or through another shell's package (ava) is flagged.
if (SELECT.includes('vitest')) {
  describe('the runner exclusion is per run (vitest)', () => {
    for (const [name, pkg] of [['X-pw', '@playwright/test'], ['X-cross', 'ava']]) {
      test(`${name}: a child started through ${pkg} under Vitest is flagged`, T, () => {
        const R = RUNNERS.vitest;
        const body = [R.head, `import { cp } from '${pkg}';`, R.child, PROBES, R.t(`${name} X1a`, CHECKS.X1a), R.t(`${name} X2`, CHECKS.X2)].join('\n');
        const dir = project('vitest', name.toLowerCase(), {
          [`tests/p${R.ext}`]: body,
          [`node_modules/${pkg}/package.json`]: JSON.stringify({ name: pkg, version: '1.0.0', main: 'index.js' }),
          [`node_modules/${pkg}/index.js`]: "'use strict'; const cp = require('child_process'); module.exports = { cp };",
        });
        const r = run('vitest', dir, [`--det-cache=${path.join(dir, '.cache')}`]);
        allPassed(r, [`${name} X1a`, `${name} X2`]);
        assert.equal(r.flagged.length, 1, (r.flagged.why || []).join('\n'));
      });
    }
  });

  describe('what does not change (vitest)', () => {
    test('X-proof: files without children stay IDENTICAL, serial against 4 lanes', T, () => {
      const files = {};
      for (const f of ['a', 'b', 'c', 'd']) {
        files[`tests/${f}.test.mjs`] = `import { test, expect } from 'vitest';
test('${f} logs pid', () => { console.log('[app] pid', process.pid); expect(typeof process.pid).toBe('number'); });
import fs from 'node:fs'; test('${f} stamps time', () => { const t = Date.now(); fs.writeSync(2, '[app] ${f} at ' + new Date(t).toISOString() + '\\n'); expect(t).toBeGreaterThan(0); });
test('${f} pure', () => { expect(1 + 1).toBe(2); });`;
      }
      const dir = project('vitest', 'xproof', files);
      const X = ['--det-epoch=2026-12-05T00:00:00Z'];
      const e = env();
      let all = '';
      for (const [w, tr] of [['1', 's.jsonl'], ['4', 'p.jsonl']]) {
        const r = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det', ...X, `--det-workers=${w}`, `--det-trace=${tr}`], { cwd: dir, encoding: 'utf8', env: e, timeout: 300000 });
        assert.equal(r.status, 0, `${r.stdout}\n${r.stderr}`);
        all += `${r.stdout}\n${r.stderr}`;
      }
      const v = spawnSync(process.execPath, [BIN, 'verify', 's.jsonl', 'p.jsonl', '--json'], { cwd: dir, encoding: 'utf8', env: env(), timeout: 300000 });
      const j = JSON.parse(v.stdout);
      // 12 of 12 IDENTICAL (the verifier's summary), every test stable with one fingerprint
      assert.equal(j.summary.tests, 12, v.stdout);
      assert.equal(j.summary.identical, 12, JSON.stringify(j.summary));
      for (const t of j.tests) assert.equal(t.status, 'stable', `${t.nodeid}: ${t.status}`);
      assert.ok(!/detjs: child processes: /.test(all), 'a file without children was flagged');
    });

    test('X5 / X6: a real intermittent red and a real deterministic red stay red; nothing retries', T, () => {
      const dir = project('vitest', 'x5', { 'tests/x5.test.mjs': `import { test, expect } from 'vitest';
import { spawnSync } from 'node:child_process';
test('X5 flaky child', () => { const r = spawnSync(process.execPath, ['-e', 'process.exit(Math.random() < 0.5 ? 1 : 0)']); expect(r.status).toBe(0); });
test('X6 broken child', () => { const r = spawnSync(process.execPath, ['-e', 'process.exit(3)']); expect(r.status).toBe(0); });` });
      const x5 = [];
      for (let i = 0; i < 10; i++) {
        const r = run('vitest', dir, ['--det-outcomes=o.json']);
        assert.equal(r.res['X6 broken child'], 'failed', r.out.slice(-2000));
        assert.notEqual(r.status, 0);
        x5.push(r.res['X5 flaky child']);
        // one result per test: no re-run
        const tr = fs.readFileSync(path.join(dir, '.detjs', 'trace.jsonl'), 'utf8').split('\n').filter((l) => l.startsWith('{"type":"test"'));
        assert.equal(tr.length, 2);
      }
      // the child's own Math.random is real: about half red, as in a plain run (10 runs all the same: p = 2/1024)
      assert.ok(x5.includes('failed') && x5.includes('passed'), JSON.stringify(x5));
    });
  });
}
