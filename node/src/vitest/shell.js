'use strict';
// Vitest shell: custom test runner (worker side) and sequencer (main side).
//
// Worker side (runner.mjs -> makeRunner): installs the controls before any
// test file is imported, opens one trace part per test file, orders the
// tests of a file (fixed: declaration order; --det-seed: hierarchical
// shuffle file -> describe -> test) and brackets every test with
// begin/end (reseed, clock reset, network counters, fingerprint).
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const controls = require('../controls');
const concur = require('../concur');
const parallel = require('../parallel');
const xproc = require('../xproc');
const repro = require('../repro');

const { STATE } = controls;
const CACHE = process.env.DETJS_CACHE === '1';
const CAP = CACHE ? require('../cache/capture').CAPTURE : null;

/** Write the cache capture of a finished test file (read by the main process, src/cache/proof.js). */
function writeCapture(file, det, project) {
  const fileId = fileIdOf(file, det.root);
  const label = project ? `${project}|${fileId}` : fileId;
  const r = file.result || {};
  const ok = r.state !== 'fail' && !(r.errors && r.errors.length) && !(file.errors && file.errors.length);
  const dur = ['collectDuration', 'setupDuration', 'prepareDuration', 'environmentLoad'].reduce((a, k) => a + (Number(file[k]) || 0), 0) + (Number(r.duration) || 0);
  // tests that never reached the runner hooks (skipped by a failing hook, filtered) count as skipped
  const ended = new Set(CAP.tests.map((t) => t.id));
  for (const [task, id0] of det.testsOf.get(fileId) || []) {
    const id = det.ids.get(task) || id0;
    if (task.type === 'test' && !ended.has(id) && det.fileOf.get(task) === file) CAP.tests.push({ id, outcome: outcomeOf(task) === 'unknown' ? 'skipped' : outcomeOf(task), duration: 0, fingerprint: '', upto: CAP.log.length });
  }
  const capture = CAP.fileCapture({ fileId, project: project || '', label, ok, duration: dur / 1000 });
  const dir = path.join(process.env.DETJS_DIR, 'cache');
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, `${controls.partName(fileId, project).replace(/\.jsonl$/, '')}-${process.pid}.json`), JSON.stringify(capture));
  CAP.beginFileTests();
}

/** Absolute file of a package export (`exports[sub]`), for ESM-only packages. */
function exportFile(pkgDir, sub) {
  const pkg = JSON.parse(fs.readFileSync(path.join(pkgDir, 'package.json'), 'utf8'));
  let e = pkg.exports && pkg.exports[sub];
  if (!e) return null;
  for (let i = 0; i < 5 && typeof e === 'object'; i++) e = e.import || e.default || e.node || e.require;
  return typeof e === 'string' ? fs.realpathSync(path.join(pkgDir, e)) : null;
}

function vitestDir() {
  const dir = process.env.DETJS_VITEST_DIR;
  if (!dir) throw new Error('detjs: DETJS_VITEST_DIR is not set (run vitest through `detjs vitest`)');
  return dir;
}

/**
 * SK-3 probe 1: Vitest's `getHooks(suite)` (the suite's hook lists, `aroundEach` among them, Vitest >= 4.1), from the
 * module instance the test files register their hooks in: `@vitest/runner` (v1-v4), or the chunk of `vitest`'s own
 * entry that defines it (v5 bundles the runner and exports it under a short name; the function keeps its name). null
 * when not found (before 4.1 there is no `aroundEach`).
 */
// per realm (SK2-3): the worker's global, or each file's vm context in the vm pools, whose runner module imports its own
// copy of Vitest; looked up by the runner module of that realm (runner.mjs, and a composed project runner, cli.js)
const HOOKS = new WeakMap(); // realm -> getHooks | null
async function lookHooks(realm, imp) {
  if (HOOKS.has(realm)) return;
  HOOKS.set(realm, null);
  try { HOOKS.set(realm, await findGetHooks(vitestDir(), imp)); } catch { /* not found: the fallback ends the test */ }
}
async function findGetHooks(dir, imp) {
  const named = (m) => Object.values(m || {}).find((v) => typeof v === 'function' && v.name === 'getHooks') || null;
  try {
    const pkg = path.dirname(require.resolve('@vitest/runner/package.json', { paths: [dir] }));
    const f = named(await imp(pathToFileURL(exportFile(pkg, '.')).href));
    if (f) return f;
  } catch { /* bundled (v5) */ }
  try {
    const main = exportFile(dir, '.');
    const src = fs.readFileSync(main, 'utf8');
    for (const m of src.matchAll(/from\s+['"](\.\/chunks\/[^'"]+\.js)['"]/g)) {
      const f = named(await imp(pathToFileURL(path.join(path.dirname(main), m[1])).href));
      if (f) return f;
    }
  } catch { /* not found */ }
  return null;
}

/** The test runs inside an `aroundEach` hook (its suite or any parent, as Vitest's getAroundEachHooks walks). */
function hasAroundEach(test, realm) {
  const gh = HOOKS.get(realm) || null;
  if (!gh) return false;
  for (let s = test.suite || test.file; s; s = 'filepath' in s ? null : (s.suite || s.file)) {
    const h = gh(s);
    if (h && h.aroundEach && h.aroundEach.length) return true;
  }
  return false;
}

/** The default runner class of the project's Vitest (v1-v4: vitest/runners, v5: vitest). */
async function loadBaseRunner(imp = (url) => import(url)) {
  const dir = vitestDir();
  const runners = exportFile(dir, './runners');
  if (runners) {
    const m = await imp(pathToFileURL(runners).href);
    if (m.VitestTestRunner) return m.VitestTestRunner;
  }
  const main = exportFile(dir, '.');
  const m = await imp(pathToFileURL(main).href);
  if (m.TestRunner) return m.TestRunner;
  throw new Error(`detjs: cannot find the default test runner of vitest in ${dir}`);
}

/** The id head of a test file: `file`, or `file@@project` in a named Vitest project (src/cache/proof.js testKey). */
function qualified(fileId, project) {
  return project ? `${fileId}@@${project}` : fileId;
}

function fileIdOf(file, root) {
  return path.relative(root, file.filepath).split(path.sep).join('/');
}

/**
 * DX-2: the imports of a module in this worker's Vitest module graph (v1-v3 `moduleCache`, v4+ `evaluatedModules`;
 * builtins are nodes such as `child_process` / `node:child_process`), as a function of a module id, for src/xproc.js.
 */
function vitestImports() {
  const w = globalThis.__vitest_worker__;
  const em = w && (w.evaluatedModules || w.moduleCache);
  const map = em && (em.idToModuleMap || em);
  if (!map || typeof map.get !== 'function') return null;
  // ids are absolute paths (with a query at times); index them without it
  const byPath = new Map();
  try { for (const k of map.keys()) byPath.set(String(k).split('?')[0], k); } catch { return null; }
  return (id) => {
    const k = byPath.get(id) || byPath.get(`node:${id}`);
    const n = k !== undefined ? map.get(k) : null;
    return n && n.imports ? [...n.imports] : [];
  };
}

/** The test belongs to the suite (a describe block or the file). */
function inSuite(test, suite) {
  for (let s = test.suite; s; s = s.suite) if (s === suite) return true;
  return test.file === suite;
}

function outcomeOf(test) {
  const s = test.result && test.result.state;
  return { pass: 'passed', fail: 'failed', skip: 'skipped', todo: 'todo' }[s] || (test.mode === 'todo' ? 'todo' : test.mode === 'skip' ? 'skipped' : 'unknown');
}

/**
 * The worker's command line as Vitest gives it (audit G-2164): detjs' own worker preloads (the cache's early capture,
 * the vm pools' preload) are not shown to test code in process.execArgv.
 */
function hideOwnExecArgv() {
  const own = (f) => typeof f === 'string' && f.startsWith(require('../sites').SHELL_DIR);
  const a = process.execArgv;
  for (let i = a.length - 2; i >= 0; i--) if ((a[i] === '--require' || a[i] === '-r') && own(a[i + 1])) a.splice(i, 2);
  for (let i = a.length - 1; i >= 0; i--) if (/^(?:--require|-r)=/.test(a[i]) && own(a[i].replace(/^[^=]*=/, ''))) a.splice(i, 1);
}

/**
 * detjs' runner class extending `Base` (Vitest's default runner, or the project's own runner composed with it, G-1437).
 * `realm`: the global object test files run in (the worker's, or a vm context's in the vm pools, G-0461).
 */
function makeRunner(Base, realm = globalThis) {
  return class DetRunner extends Base {
    constructor(config) {
      super(config);
      const c = controls.cfg();
      // ids and fileOf are keyed by Vitest's task objects: weak, and testsOf / collected lose a file's entries once its
      // results are written (onAfterRunFiles). Strong maps kept every finished file's tasks alive, and through Vitest's
      // hook maps the closures of their beforeAll / beforeEach and what those hold (an app per file): a single fork
      // grew about twice as fast as without detjs and ran out of heap (rekey, exam 2026-12-05: 6 GB after 228 of 444
      // files; heap snapshots: the retained suites' path was DetRunner.__det.ids)
      this.__det = { active: c.active, ids: new WeakMap(), ctx: new WeakMap(), fileOf: new WeakMap(), testsOf: new Map(), root: process.env.DETJS_ROOT || config.root, opened: null, open: new Set(), realm, overlapped: new WeakSet() };
      if (c.active) {
        controls.installProcess();
        controls.installRealm(realm, { sameRealm: realm === globalThis });
        // the runner's module graph: each module's code with its source map, kept before a mock can replace it (D7)
        require('../sites').watchViteModules();
        // Vitest 5's vm pools: their own copies of Node's modules' named exports, re-synced after the controls
        const req = realm !== globalThis && realm.__vitest_required__;
        if (req && typeof req.syncBuiltinESMExports === 'function') { try { req.syncBuiltinESMExports(); } catch { /* the preload covers it */ } }
        hideOwnExecArgv();
        if (CAP) CAP.install({ role: 'worker', root: this.__det.root });
        // parallel lanes: the paths and ports each file touches (cross-worker hazards, src/parallel.js)
        if (Number(process.env.DETJS_WORKERS || 1) > 1) parallel.installFootprint(this.__det.root);
      }
    }

    __open(filepath, project) {
      const fileId = path.relative(this.__det.root, filepath).split(path.sep).join('/');
      if (this.__det.opened === fileId) return;
      if (this.__det.opened !== null) this.__neverStarted(this.__det.opened);
      this.__det.opened = fileId;
      // a lane runs one file at a time, in plan order (waits for the lane's previous file); pool id = lane
      parallel.enter(project ? `${project}|${fileId}` : fileId, { runner: 'vitest' });
      controls.openFile(fileId, project);
      if (CAP) CAP.setCtx('f', project ? `${project}|${fileId}` : fileId);
    }

    /** Failed module fetches and the mocker's `__mocks__` lookups of this file's module runner (cache capture). */
    __hookModules() {
      if (!CAP) return;
      const mr = this.moduleRunner;
      const root = (this.config && this.config.root) || this.__det.root;
      CAP.hookModuleRunner(mr, [root]);
      CAP.hookVitestMocker((mr && mr.mocker) || globalThis.__vitest_mocker__);
    }

    async onBeforeCollect(paths) {
      if (this.__det.active) this.__hookModules();
      if (this.__det.active && paths && paths.length) {
        const p = typeof paths[0] === 'string' ? paths[0] : paths[0].filepath;
        this.__open(p, this.config.name);
      }
      if (super.onBeforeCollect) await super.onBeforeCollect(paths);
    }

    async onCollected(files) {
      if (super.onCollected) await super.onCollected(files);
      if (!this.__det.active) return;
      const c = controls.cfg();
      // DX-2: the open file, once collected and before its beforeAll and first test: does its module graph reach
      // child_process (src/xproc.js)? Vitest's own graph gives the edges of the modules it ran (test file, sources,
      // the builtins and externalized packages they import); Node's loaders give those of the externalized packages.
      for (const file of files) {
        if (fileIdOf(file, this.__det.root) !== this.__det.opened) continue;
        const setup = ((this.config && this.config.setupFiles) || []).map((s) => path.resolve(this.config.root || this.__det.root, s));
        STATE.quiet(() => xproc.decide([file.filepath, ...setup], vitestImports()));
      }
      for (const file of files) {
        const fileId = fileIdOf(file, this.__det.root);
        const label = this.config.name ? `${this.config.name}|${fileId}` : fileId;
        // a test of a named project carries the project (`file@@project::test`, the cache's form): the same file run
        // by two projects (a workspace with node and jsdom) is two tests in the trace, compared each on its own
        const base = qualified(fileId, this.config.name);
        // ids in declaration order (duplicates numbered before any shuffle)
        const flat = [];
        const walk = (suite, prefix) => {
          for (const t of suite.tasks || []) {
            const id = `${prefix}::${t.name}`;
            if (t.type === 'suite') { this.__det.ids.set(t, id); walk(t, id); } else { flat.push([t, id]); this.__det.fileOf.set(t, file); }
          }
        };
        this.__det.ids.set(file, base);
        walk(file, base);
        const unique = controls.uniqueIds(flat.map(([, id]) => id));
        flat.forEach(([t], i) => this.__det.ids.set(t, unique[i]));
        // the file's tests and ids, for B5 (__neverStarted) without a walk over every file this worker collected
        this.__det.testsOf.set(fileId, flat.map(([t], i) => [t, unique[i], file]));
        if (c.controls.has('order') && c.shuffle && file.tasks) {
          const keyOf = (t) => (t === file ? label : `${label}${this.__det.ids.get(t).slice(base.length)}`);
          const shuffled = controls.shuffleTree(file.tasks, c.orderSeed, label, keyOf, (t) => (t.type === 'suite' ? t.tasks : null));
          file.tasks.splice(0, file.tasks.length, ...shuffled);
        }
        reproCollected(file, this.__det);
      }
    }

    async onBeforeRunSuite(suite) {
      if (this.__det.active) this.__hookModules();
      if (this.__det.active && suite.type !== 'test' && suite.file === suite) this.__open(suite.filepath, this.config.name);
      if (super.onBeforeRunSuite) await super.onBeforeRunSuite(suite);
    }

    async onBeforeRunTask(test) {
      let overlap = null;
      if (this.__det.active && test.type === 'test') {
        // SK-1 / SK2-1: a test left open by Vitest's pending return (skip) ends when another begins, as skipped
        this.__closeOpen((t) => t !== test && !t.concurrent && t.result && t.result.state === 'skip', true);
        // SK2-8: another non-concurrent test is still open with any other state (two non-concurrent tests that overlap:
        // sibling suites under describe.concurrent or sequence.concurrent). This one begins in its own context, as a
        // concurrent test does; the open one keeps the serial record until its own end (SK2-2) or its suite's end
        // (SK2-1). Both are marked uncontrolled.overlap (never IDENTICAL): they lose proof, never a correct outcome.
        if (!test.concurrent) {
          for (const t of this.__det.open) {
            if (t !== test && !this.__det.ctx.get(t)) { overlap = t; break; }
          }
        }
      }
      if (overlap) { this.__det.overlapped.add(overlap); this.__det.overlapped.add(test); }
      // a concurrent test (test.concurrent, describe.concurrent, sequence.concurrent), or an overlapping one (SK2-8): its
      // own Level 0 context, entered before the first await so that the hooks, the test and everything they start run
      // in it (src/concur.js)
      if (this.__det.active && (test.concurrent || overlap) && test.type === 'test' && !this.__det.ctx.has(test)) {
        const cid = this.__det.ids.get(test) || `${test.file ? qualified(fileIdOf(test.file, this.__det.root), this.config.name) : '?'}::${test.name}`;
        this.__det.ctx.set(test, concur.begin(cid, () => { STATE.initConcurrent(cid); if (CAP) CAP.setCtx('t'); }));
        this.__det.open.add(test);
      }
      if (super.onBeforeRunTask) await super.onBeforeRunTask(test);
      if (!this.__det.active) return;
      const id = this.__det.ids.get(test) || `${test.file ? qualified(fileIdOf(test.file, this.__det.root), this.config.name) : '?'}::${test.name}`;
      const ctx = this.__det.ctx.get(test);
      if (ctx) {
        if (test.mode !== 'run' && test.mode !== 'queued') this.__endConcurrent(test, ctx, test.mode === 'todo' ? 'todo' : 'skipped');
        else if (test.result && test.result.state === 'fail') this.__endConcurrent(test, ctx, 'failed');
        return;
      }
      if (STATE.testId === id) return; // retry/repeat of the running test
      STATE.beginTest(id);
      this.__det.open.add(test);
      if (CAP) CAP.setCtx('t');
      if (test.mode !== 'run' && test.mode !== 'queued') this.__end(test, id, test.mode === 'todo' ? 'todo' : 'skipped');
      else if (test.result && test.result.state === 'fail') this.__end(test, id, 'failed');
    }

    __end(test, id, outcome) {
      this.__det.open.delete(test);
      // SK2-8: a test that overlapped another non-concurrent test: its record says so (never IDENTICAL)
      if (this.__det.overlapped.has(test)) STATE.recordAt('other', 'uncontrolled.overlap', '<detjs>', 'two non-concurrent tests ran at the same time (SK2-8)');
      const fp = STATE.endTest(outcome);
      if (CAP) {
        CAP.testEnd(id, outcome, ((test.result && test.result.duration) || 0) / 1000, fp);
        CAP.setCtx('f');
      }
    }

    /** A concurrent test ends: in its context, its events written in one piece (src/state.js deferred mode). */
    __endConcurrent(test, ctx, outcome) {
      this.__det.open.delete(test);
      if (ctx.done) return;
      concur.within(ctx, () => this.__end(test, ctx.id, outcome));
      concur.finish(ctx);
    }

    /**
     * SK-1 (code review round 1 of 0b8bca82, D1 and D2): the tests this shell began and has not ended. Vitest's
     * pending return (`ctx.skip()` in the body, a hook, a fixture or `aroundEach`) skips `onAfterRunTask` on every
     * version, and `onAfterRetryTask` exists only from 4.0 and is not reached from `aroundEach`. Such a test is ended
     * here, when another test begins, in `onAfterRunSuite` (its suite's end) and in `onAfterRunFiles`, with the outcome
     * read from Vitest's own final `test.result`: skip -> skipped, fail -> failed, pass -> passed; no result or any
     * other state -> interrupted (as before). A missing result is never read as skipped. A test already ended (by
     * onAfterRunTask or onAfterRetryTask) is no longer in the set, and a concurrent test's context ends once (ctx.done).
     */
    __closeOpen(which, atBegin = false) {
      for (const t of [...this.__det.open]) {
        if (!which(t)) continue;
        const st = t.result && t.result.state;
        // SK2-1: when another test begins, only `skip` is final (Vitest's pending return); a `pass` or `fail` there can
        // still change (two non-concurrent tests that overlap: its afterEach is pending), so it is not read: the test's
        // record ends `interrupted`, as before c11c1d5d (the next test's record replaces it). Its suite's end and the
        // files' end read pass, fail and skip as final.
        const outcome = (atBegin ? { skip: 'skipped' } : { skip: 'skipped', fail: 'failed', pass: 'passed' })[st] || 'interrupted';
        const ctx = this.__det.ctx.get(t);
        if (ctx) { this.__endConcurrent(t, ctx, outcome); continue; }
        // the serial record, in the serial state (SK2-8: an overlapping test's context may be the current one)
        concur.serial(() => {
          if (STATE.testId !== null && STATE.testId === (this.__det.ids.get(t) || STATE.testId)) this.__end(t, STATE.testId, outcome);
          else this.__det.open.delete(t);
        });
      }
    }

    /**
     * SK2-2: the open serial record is this test's own (it is open, and the record is its id), never another test's
     * that began meanwhile (two non-concurrent tests that overlap: P1 of code review round 2).
     */
    __ownRecord(test) {
      if (STATE.testId === null || !this.__det.open.has(test)) return false;
      const id = this.__det.ids.get(test);
      return id === undefined || STATE.testId === id;
    }

    async onAfterRunSuite(suite) {
      if (this.__det.active) this.__closeOpen((t) => inSuite(t, suite));
      if (super.onAfterRunSuite) return super.onAfterRunSuite(suite);
      return undefined;
    }

    /**
     * A test that skips itself from its body (`ctx.skip()`, a PendingError): @vitest/runner's runTest returns on that
     * path before `onAfterRunTask` ("skipped with new PendingError"), so the test ends here, skipped, after its
     * afterEach hooks. Without it the test stayed open and was closed as `interrupted` (an error; plur 2026-12-05).
     */
    async onAfterRetryTask(test, info) {
      if (super.onAfterRetryTask) await super.onAfterRetryTask(test, info);
      if (!this.__det.active || !test.result || !(test.result.pending || test.result.state === 'skip')) return;
      // SK-3 probe 1: under `aroundEach` its teardown still runs after this hook (and its events belong to the test,
      // as on the pass path, where onAfterRunTask comes after it): the fallback (__closeOpen) ends the test instead
      if (hasAroundEach(test, this.__det.realm)) return;
      const ctx = this.__det.ctx.get(test);
      if (ctx) this.__endConcurrent(test, ctx, 'skipped');
      else concur.serial(() => { if (this.__ownRecord(test)) this.__end(test, STATE.testId, 'skipped'); });
    }

    onAfterRunTask(test) {
      const ctx = this.__det.active ? this.__det.ctx.get(test) : undefined;
      if (ctx) this.__endConcurrent(test, ctx, outcomeOf(test));
      else if (this.__det.active) {
        // the serial record, in the serial state (SK2-8: this flow may carry an overlapping test's context)
        concur.serial(() => {
          if (this.__ownRecord(test)) this.__end(test, STATE.testId, outcomeOf(test));
          else this.__det.open.delete(test); // its record was already ended
        });
      }
      if (super.onAfterRunTask) return super.onAfterRunTask(test);
      return undefined;
    }

    /**
     * B5 (spec "Engine P0: no false green"): the tests of the open file that never reached onBeforeRunTask (a
     * failing beforeAll, a filter) are written as `skipped` before its part closes, cache on or off.
     */
    __neverStarted(fileId) {
      // only tests still in the run: --det-order removes the others from the file's tree (reproCollected), and
      // Vitest does not report them; a collection-only run (--det-collect) records nothing more
      if (process.env.DETJS_COLLECT === '1') return;
      const ids = [];
      const sets = new Map();
      for (const [task, id0, f] of this.__det.testsOf.get(fileId) || []) {
        if (task.type !== 'test') continue;
        const id = this.__det.ids.get(task) || id0;
        if (!sets.has(f)) { const c = this.__det.collected && this.__det.collected.get(f); sets.set(f, c ? new Set(c) : null); }
        const inRun = sets.get(f);
        if (inRun && !inRun.has(repro.wf(id))) continue;
        ids.push(id);
      }
      try { controls.recordNeverStarted(ids); } catch (e) { process.stderr.write(`detjs: never-started tests of ${fileId} not recorded: ${e && e.message}\n`); }
    }

    async onAfterRunFiles(files) {
      if (this.__det.active) this.__closeOpen(() => true);
      if (this.__det.active) {
        if (this.__det.opened !== null) this.__neverStarted(this.__det.opened);
        controls.closeFile();
        this.__det.opened = null;
        for (const f of files || []) {
          const fileId = fileIdOf(f, this.__det.root);
          parallel.leave(this.config.name ? `${this.config.name}|${fileId}` : fileId);
        }
        for (const f of files || []) reproSide(f, this.__det, this.config.name);
        if (CAP && process.env.DETJS_DIR) {
          for (const f of files || []) {
            try { writeCapture(f, this.__det, this.config.name); } catch (e) { process.stderr.write(`detjs cache: capture of ${f.filepath} not written: ${e && e.stack}\n`); }
          }
        }
        // the files' results are written: their task lists are not needed any more
        for (const f of files || []) {
          this.__det.testsOf.delete(fileIdOf(f, this.__det.root));
          if (this.__det.collected) this.__det.collected.delete(f);
        }
      }
      if (super.onAfterRunFiles) await super.onAfterRunFiles(files);
    }
  };
}

// --det-order / --det-collect / --det-outcomes (src/repro.js): the file's tree reduced and ordered to the plan, the
// ids it will run, and (collection only) nothing run at all.
function reproCollected(file, det) {
  const p = repro.plan();
  const idOf = (t) => (t.type === 'suite' ? null : det.ids.get(t) || null);
  const kidsOf = (t) => (t.type === 'suite' ? t.tasks || [] : null);
  if (p && file.tasks && repro.filterTree(file.tasks, idOf, kidsOf, p) === 0) file.mode = 'skip';
  det.collected = det.collected || new Map();
  det.collected.set(file, file.mode === 'skip' && p ? [] : repro.flatIds(file.tasks || [], idOf, kidsOf));
  if (process.env.DETJS_COLLECT === '1') file.mode = 'skip';
}

function reproSide(file, det, project) {
  const c = controls.cfg();
  const fileId = fileIdOf(file, det.root);
  const states = {};
  const exceptions = {};
  const walk = (suite, inherited) => {
    const err = suite.result && suite.result.errors && suite.result.errors.length && suite !== file ? suite.result.errors[0] : inherited;
    for (const t of suite.tasks || []) {
      if (t.type === 'suite') { walk(t, err); continue; }
      const id = det.ids.get(t);
      if (!id) continue;
      let o = outcomeOf(t);
      const own = t.result && t.result.errors && t.result.errors[0];
      if (own) exceptions[id] = repro.exceptionOf(own, 'call', det.root);
      else if (err && o !== 'passed') { exceptions[id] = repro.exceptionOf(err, 'setup', det.root); o = 'error'; }
      states[id] = o;
    }
  };
  const fileErr = file.result && file.result.errors && file.result.errors.length ? file.result.errors[0] : null;
  walk(file, fileErr);
  repro.writeSide(c.dir, controls.partName(fileId, project), {
    file: fileId, project: project || '', collected: (det.collected && det.collected.get(file)) || [],
    states, exceptions, file_error: fileErr ? repro.exceptionOf(fileErr, 'collect', det.root) : null,
  });
}

module.exports = { makeRunner, loadBaseRunner, lookHooks, exportFile, fileIdOf };
