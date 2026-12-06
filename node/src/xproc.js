'use strict';
// A test file whose code can start a child process runs with the pid, clock and timer controls off (DX-1 to DX-3,
// new-brain main-eng-review-detjs-child-pid-clock-20261205; plur's 8 engine-only reds, exam 3ecd26e3).
//
// A child process runs outside detjs: it reads the real pid, the real clock and real time. A test that hands it a value
// it made under the controls (a lock named by `process.pid`, `until: Date.now() + 59000`, a start instant) and lets the
// child judge it fails under the engine only (MEASURED: X1-X4 in new-brain fixtures/detjs-xproc). Such a test was never
// IDENTICAL (`uncontrolled.child`, src/children.js), so running it on the real pid and clock loses no proof.
//
// DX-2, the signal, with no cache: a file is flagged when `child_process` is reached from its module graph: the test
// file, its sources and their dependencies, through the importer edges recorded
//   * by the runner's own module graph (Vitest's module runner: `imports`; Jest's runtime: `requireModuleOrMock`),
//   * by Node's CommonJS loader (`Module._load`: parent -> resolved file or builtin),
//   * by Node's ES module loader (`module.registerHooks` resolve: parentURL -> url; not with off-thread loaders),
// so a module loaded by an earlier file of the same process still counts through its recorded edges. The runner's own
// modules (vitest, vite, tinypool, jest, mocha, detjs) are never walked into. The decision is taken before the file's
// first test (Vitest: once collected, before its beforeAll; the other shells: at its first test's start).
// Second line (C): a child started by a test of a file not flagged (a module first imported inside a test body) turns
// the controls real from that point, and the file stays real for its next tests.
//
// While a file is real (STATE.fileReal): `process.pid` is the real one (src/facts.js), every clock read and every timer
// is the real one (src/clock.js `callerIsInfra`, `Date`, the timer entry points). Each of its tests carries the
// `uncontrolled.level0` marks below, so the verifier records why. The other controls stay as they are.
const path = require('node:path');
const url = require('node:url');
const { STATE } = require('./state');

const CP = 'builtin:child_process';
const MARKS = [
  'child process file: process.pid is real (DX-1)',
  'child process file: the wall clock, the monotonic clocks and the timers are real (DX-1)',
  'child process file: file times and inode numbers are real (DX-8)',
  'child process file: os.hostname() is real (DX-8)',
  'child process file: os.cpus() and os.availableParallelism() are real (DX-8)',
];
// detjs' own code (not its tests or their fixtures)
const DETJS_DIRS = [__dirname, path.resolve(__dirname, '..', 'bin')].map((d) => d + path.sep);
// the running shell's own packages (not the test's code): the walk stops there (DX-13: per run, not a global list: under
// Vitest, @playwright/test can launch a browser, a child of the test's own making)
const NM = '[\\\\/]node_modules[\\\\/](?:\\.pnpm[\\\\/][^\\\\/]+[\\\\/]node_modules[\\\\/])?';
const SHELL_PACKAGES = {
  vitest: 'vitest|@vitest[\\\\/][^\\\\/]+|vite|vite-node|tinypool|tinyspy',
  jest: 'jest|jest-[^\\\\/]+|@jest[\\\\/][^\\\\/]+|babel-jest',
  mocha: 'mocha',
  ava: 'ava|@ava[\\\\/][^\\\\/]+',
  tap: 'tap|@tapjs[\\\\/][^\\\\/]+',
  jasmine: 'jasmine|jasmine-core',
  uvu: 'uvu',
  playwright: '@playwright[\\\\/]test|playwright|playwright-core',
};
function runnerPattern(name) {
  const pk = SHELL_PACKAGES[name];
  return pk ? new RegExp(`${NM}(?:${pk})[\\\\/]`) : null;
}
const RUNNER = runnerPattern(process.env.DETJS_RUNNER || '');

/**
 * detjs' own file reads and resolutions (the static scan, the late lists): quiet, and the cache capture is told to look
 * away (as src/parallel.js ownEnv), so they are never inputs of the running test (a tsconfig alias the scan cannot
 * resolve made the file uncacheable: runner-tap/ava "loader: tsx with tsconfig paths")
 */
function unseen(fn) {
  let cap = null;
  try {
    const capFile = require.resolve('./cache/capture');
    cap = require.cache[capFile] ? require.cache[capFile].exports.CAPTURE : null;
  } catch { cap = null; }
  if (cap) cap.busy++;
  try { return STATE.quiet(fn); } finally { if (cap) cap.busy--; }
}

const EDGES = new Map(); // importer -> Set of imported (absolute paths, or CP)
// DX-18: the modules known to reach child_process through the recorded edges (grows only: edges are never removed),
// and the reverse edges that carry a new member up to its importers
const REACH = new Set();
const RE = new Map(); // imported -> Set of importers

// DX-15 / DX-21: the files a run already found to switch late (src/late-rerun.js: the previous pass, and the det
// cache): each is real from its open, before any of its code runs. {abs: why}
let PRE = null;
function pre() {
  if (PRE === null) {
    PRE = {};
    // DX-23: by file (an environment string over 128 KiB starts no process: E2BIG)
    try {
      const f = process.env.DETJS_XPROC_REAL_FILE;
      if (f) PRE = unseen(() => JSON.parse(require('node:fs').readFileSync(f, 'utf8'))) || {};
    } catch { PRE = {}; }
    if (typeof PRE !== 'object' || Array.isArray(PRE)) PRE = {};
  }
  return PRE;
}

function norm(x) {
  if (x === undefined || x === null) return null;
  let s = String(x);
  if (s === 'child_process' || s === 'node:child_process') return CP;
  if (s.startsWith('file:')) {
    try { s = url.fileURLToPath(s.split('?')[0]); } catch { return null; }
  } else {
    s = s.split('?')[0];
  }
  return s;
}

function addEdge(from, to) {
  const f = norm(from);
  const t = norm(to);
  if (!f || !t || f === t) return;
  let s = EDGES.get(f);
  if (!s) EDGES.set(f, (s = new Set()));
  s.add(t);
  let r = RE.get(t);
  if (!r) RE.set(t, (r = new Set()));
  r.add(f);
  if ((t === CP || REACH.has(t)) && !isRunner(f) && !REACH.has(f)) {
    // f and its importers (not through the runner's own modules, as pathToChild) now reach child_process
    const stack = [f];
    REACH.add(f);
    while (stack.length) {
      for (const up of RE.get(stack.pop()) || []) {
        if (REACH.has(up) || isRunner(up)) continue;
        REACH.add(up);
        stack.push(up);
      }
    }
  }
  // DX-18: an edge to child_process recorded while the open file loads (decided neither from its graph nor from an
  // earlier pass), when the file's own graph reaches it (walked as DX-2 walks it: the shell's own packages stop it --
  // tap's process-on-spawn, loaded by tap while every file loads, is not the file's): the file turns real now; what
  // its load read before is mixed, so the switch is late (DX-15)
  if (!STATE.fileRealDecided && STATE.fileAbs && (t === CP || REACH.has(t)) && !isRunner(f)) {
    const p = pathToChild([STATE.fileAbs]);
    if (p) {
      STATE.fileRealDecided = true;
      makeReal(`child_process reached while the file loads: ${p.map(short).join(' -> ')}`);
    }
  }
}

function isRunner(p) {
  return p !== CP && ((RUNNER !== null && RUNNER.test(p)) || DETJS_DIRS.some((d) => p.startsWith(d)));
}

/**
 * The import path from one of `roots` to child_process, or null. `more(id)`: the runner graph's imports of `id`
 * (ids normalised like the edges).
 */
function pathToChild(roots, more) {
  const prev = new Map();
  const stack = [];
  for (const r of roots) {
    const n = norm(r);
    if (n && !prev.has(n)) { prev.set(n, null); stack.push(n); }
  }
  while (stack.length) {
    const n = stack.pop();
    if (n === CP) {
      const out = [];
      for (let x = n; x !== null; x = prev.get(x)) out.push(x === CP ? 'child_process' : x);
      return out.reverse();
    }
    if (isRunner(n)) continue;
    const kids = [...(EDGES.get(n) || [])];
    if (more) for (const k of more(n) || []) kids.push(norm(k));
    for (const k of kids) {
      if (!k || prev.has(k)) continue;
      prev.set(k, n);
      stack.push(k);
    }
  }
  return null;
}

/**
 * Turn the open file real (DX-1), naming why. Idempotent. `early`: decided before any of the file's code ran (an
 * earlier pass or the det cache found it); any other switch is late: code of the file may have read the virtual
 * values already, so the job runs again with the file real from its open (DX-15, DX-21: src/late-rerun.js).
 */
function makeReal(why, early = false) {
  if (STATE.fileReal) return;
  if (!early) recordLate(why);
  STATE.fileReal = true;
  STATE.fileRealWhy = why;
  for (const m of MARKS) STATE.notes.push(m);
  // DX-4: the run says which files run real, and why (one line per file)
  if (early && !STATE.fileAbs) return; // a worker thread of a real file: its file's line says it
  STATE.quiet(() => {
    try { process.stderr.write(`detjs: child processes: ${STATE.fileAbs ? short(STATE.fileAbs) : STATE.fileId} runs on the real pid, clock and timers (${why})\n`); } catch { /* ignore */ }
  });
}

/**
 * DX-15: a late switch of a test file goes to the late-switch wrapper's list (one JSON line per switch). `key`: the
 * file, or ROOT for code that runs with no spec file open (mocha's root hooks, `<mocha>`; DX-25): pass 2 then runs
 * every file real. A worker thread's pseudo-file is not recorded: the file that started it is (DX-19).
 */
const ROOT = '<root>';
function recordLate(why, key = STATE.fileAbs) {
  const out = process.env.DETJS_LATE_FILE;
  if (!out || !key) return;
  const line = `${JSON.stringify({ file: key, why })}\n`;
  unseen(() => { try { require('node:fs').appendFileSync(out, line); } catch { /* the wrapper reads what it got */ } });
}

/** A file an earlier pass found late: real from its open (DX-15). Returns whether it was. */
function preDecided(absFile) {
  if (!absFile) return false;
  const P = pre();
  const why = P[absFile] !== undefined ? P[absFile] : P[ROOT];
  if (why !== undefined) {
    STATE.fileRealDecided = true;
    makeReal(`late switch, re-run real: ${why}`, true);
    return true;
  }
  // DX-24: a file whose static imports (read from disk, before any of its code runs) reach child_process is real
  // from its open: such a switch is never late
  const p = unseen(() => staticPath(absFile));
  if (p) {
    STATE.fileRealDecided = true;
    makeReal(`child_process statically imported: ${p.map(short).join(' -> ')}`, true);
    return true;
  }
  return false;
}

// ---- DX-24: the static import graph, read from disk --------------------------------------------------------------
// Literal `import ... from 'x'`, `import 'x'`, `export ... from 'x'` and `require('x')`; relative files and package
// entries are followed, the running shell's own packages and detjs are not (DX-13). A dynamic `import()` is not
// read: it is the late switch's (DX-15). Per process: {file -> [deps] (CP for child_process)}.
const SCAN = new Map();
const SCAN_MAX = 2 * 1024 * 1024;
const IMPORT_RE = /(?:^|[^.\w$])(?:import|export)\s*(?:[\w$*{}\s,]+?\s*from\s*)?['"]([^'"\n]+)['"]/g;
const REQUIRE_RE = /(?:^|[^.\w$])require\s*\(\s*['"]([^'"\n]+)['"]\s*\)/g;
const EXTS = ['', '.js', '.mjs', '.cjs', '.ts', '.mts', '.cts', '.jsx', '.tsx', '/index.js', '/index.mjs', '/index.cjs', '/index.ts', '/index.tsx'];
const CODE = /\.(?:[cm]?[jt]sx?)$/;

function isFile(p) { try { return require('node:fs').statSync(p).isFile(); } catch { return false; } }

function resolveStatic(spec, fromFile) {
  const M = require('node:module');
  if (spec === 'child_process' || spec === 'node:child_process') return CP;
  if (spec.startsWith('node:') || (M.isBuiltin && M.isBuiltin(spec))) return null;
  if (spec.startsWith('.') || path.isAbsolute(spec)) {
    const base = path.resolve(path.dirname(fromFile), spec);
    // TypeScript sources import './x.js' for './x.ts'
    const tries = [base, ...EXTS.slice(1).map((e) => base + e)];
    if (/\.[cm]?js$/.test(base)) tries.push(base.replace(/\.([cm]?)js$/, '.$1ts'), base.replace(/\.js$/, '.tsx'));
    for (const t of tries) if (isFile(t)) return t;
    return null;
  }
  try { return M.createRequire(fromFile).resolve(spec); } catch { /* ESM-only exports, or not installed */ }
  // a package whose `exports` has no require condition: its import/default entry
  const m = /^((?:@[^/]+\/)?[^/]+)(\/.*)?$/.exec(spec);
  if (!m) return null;
  for (let d = path.dirname(fromFile); ; d = path.dirname(d)) {
    const pj = path.join(d, 'node_modules', m[1], 'package.json');
    if (isFile(pj)) {
      try {
        const j = JSON.parse(require('node:fs').readFileSync(pj, 'utf8'));
        const sub = m[2] ? `.${m[2]}` : '.';
        let e = j.exports && typeof j.exports === 'object' && !Array.isArray(j.exports) ? (sub in j.exports ? j.exports[sub] : (sub === '.' && !Object.keys(j.exports).some((k) => k.startsWith('.')) ? j.exports : undefined)) : (sub === '.' ? j.exports : undefined);
        for (let i = 0; i < 4 && e && typeof e === 'object'; i++) e = e.import || e.node || e.default || e.require || Object.values(e)[0];
        const entry = typeof e === 'string' ? e : (sub === '.' ? (j.module || j.main || 'index.js') : sub);
        return resolveStatic(`./${entry.replace(/^\.\//, '')}`, pj);
      } catch { return null; }
    }
    if (path.dirname(d) === d) return null;
  }
}

function depsOf(file) {
  let d = SCAN.get(file);
  if (d) return d;
  d = [];
  SCAN.set(file, d);
  if (!CODE.test(file)) return d;
  let text = '';
  try {
    const fs = require('node:fs');
    if (fs.statSync(file).size > SCAN_MAX) return d;
    text = fs.readFileSync(file, 'utf8');
  } catch { return d; }
  const specs = new Set();
  for (const re of [IMPORT_RE, REQUIRE_RE]) {
    re.lastIndex = 0;
    let m;
    while ((m = re.exec(text)) !== null) specs.add(m[1]);
  }
  for (const sp of specs) {
    const r = resolveStatic(sp, file);
    if (r) d.push(r);
  }
  return d;
}

/** The static import path from `file` to child_process, or null. */
function staticPath(file) {
  if (process.env.DETJS_XPROC_SCAN === '0') return null;
  const prev = new Map([[file, null]]);
  const stack = [file];
  while (stack.length) {
    const n = stack.pop();
    if (n === CP) {
      const out = [];
      for (let x = n; x !== null; x = prev.get(x)) out.push(x === CP ? 'child_process' : x);
      return out.reverse();
    }
    if (isRunner(n)) continue;
    for (const k of depsOf(n)) {
      if (prev.has(k)) continue;
      prev.set(k, n);
      stack.push(k);
    }
  }
  return null;
}

/** Real from the start, before any code of the open unit runs (a worker thread of a real file, DX-19). */
function startReal(why) {
  STATE.fileRealDecided = true;
  makeReal(why, true);
}

/** A new test file is open (src/controls.js openFile): not real, not decided. */
function fileOpened(absFile) {
  STATE.fileReal = false;
  STATE.fileRealWhy = null;
  STATE.fileRealDecided = false;
  STATE.fileAbs = absFile;
  preDecided(absFile);
}

function fileClosed() {
  STATE.fileReal = false;
  STATE.fileRealWhy = null;
  STATE.fileRealDecided = true;
  STATE.fileAbs = null;
}

/** DX-2: decide the open file from its graph (roots: the test file and the runner's setup files). */
function decide(roots, more) {
  if (STATE.fileRealDecided) return STATE.fileReal;
  STATE.fileRealDecided = true;
  const p = pathToChild(roots, more);
  if (p) makeReal(`child_process reached from the test file: ${p.map(short).join(' -> ')}`);
  return Boolean(p);
}

function short(p) {
  const root = process.env.DETJS_ROOT || process.cwd();
  return p.startsWith(root + path.sep) ? path.relative(root, p) : p;
}

/**
 * The shells whose open "file" is a unit of several test files (mocha's single process, `<mocha>`): the test about to
 * begin belongs to `abs`. Each source file is decided once, from its own graph, and keeps its state (C included).
 */
const BY_FILE = new Map(); // abs -> why (real) | null (not real), for a pseudo-unit shell
function testFile(abs) {
  if (!abs || abs === STATE.fileAbs) return;
  if (STATE.fileAbs && STATE.fileRealDecided) BY_FILE.set(STATE.fileAbs, STATE.fileReal ? STATE.fileRealWhy : null);
  STATE.fileAbs = abs;
  if (BY_FILE.has(abs)) {
    const why = BY_FILE.get(abs);
    STATE.fileRealDecided = true;
    STATE.fileReal = why !== null;
    STATE.fileRealWhy = why;
  } else {
    STATE.fileReal = false;
    STATE.fileRealWhy = null;
    STATE.fileRealDecided = false;
    preDecided(abs);
  }
}

/** mocha: no spec file's code runs now (the root suite's hooks): its state is kept, the controls are not real. */
function leaveFile() {
  if (STATE.fileAbs && STATE.fileRealDecided) BY_FILE.set(STATE.fileAbs, STATE.fileReal ? STATE.fileRealWhy : null);
  STATE.fileAbs = null;
  STATE.fileReal = false;
  STATE.fileRealWhy = null;
  STATE.fileRealDecided = true;
  // DX-25: root hooks that switched late in pass 1 run real in pass 2
  const why = pre()[ROOT];
  if (why !== undefined) makeReal(`late switch, re-run real: ${why}`, true);
}

/** DX-17: decide the open file now, if it is not yet (before its hooks: Jest run_start, node:test hooks, mocha suite). */
function decideOpen() {
  if (!STATE.fileRealDecided && STATE.fileAbs) STATE.quiet(() => decide([STATE.fileAbs]));
}

/** C: a test started a child process. */
function childFromTest() {
  if (!STATE.fileReal) makeReal('a test started a child process (second line C)');
}

/**
 * DX-25: a child process or worker thread starts. In a test, or in a hook or module code of an open spec file: the
 * file turns real (C; late). With no spec file open (mocha's root hooks, `<mocha>`): the root key, so pass 2 runs
 * every file real. In a worker thread a test started: its starting file's late switch. From the runner's or
 * detjs' own code outside a test: nothing.
 */
function childStarted(inTest) {
  if (STATE.fileReal) return;
  if (!inTest) {
    const f = callerFile();
    if (!f || isRunner(f)) return;
  }
  if (STATE.fileAbs) { makeReal(inTest ? 'a test started a child process (second line C)' : 'a hook or module code started a child process (second line C)'); return; }
  if (!STATE.fileId) return;
  // a worker thread a test started: the late switch is its starting file's (or the root key's), and the worker runs
  // real from here; pass 2 opens that file real, and the worker with it (DETJS_WORKER_REAL)
  const worker = String(STATE.fileId).startsWith('<worker>');
  if (worker && !process.env.DETJS_WORKER_FILE) return;
  const why = worker ? 'a worker thread the file started started a child process' : 'code outside any spec file (a root hook) started a child process';
  recordLate(why, worker ? process.env.DETJS_WORKER_FILE : ROOT);
  STATE.fileReal = true;
  STATE.fileRealWhy = why;
  for (const m of MARKS) STATE.notes.push(m);
}

let installed = false;
/** Node's loaders (every shell): the importer edges. Installed once per process or thread, before test code loads. */
function install() {
  if (installed) return;
  installed = true;
  STATE.onTestStart.push(() => {
    // the shells that do not decide once collected (Jest, mocha, node:test, ...): before the file's first test
    decideOpen();
  });
  // the marks, when the test ends (so a source the engine names more precisely, as uncontrolled.child, comes first and
  // is the reason the verifier gives; the judge's clause 4): every test of a real file carries them, and a test that
  // turned its file real (C) too
  STATE.onTestEnd.push(() => {
    if (STATE.fileReal) for (const m of MARKS) STATE.recordAt('other', 'uncontrolled.level0', '<detjs>', `${m}: ${STATE.fileRealWhy}`);
  });
  // DX-19: `process.getBuiltinModule('node:child_process')` loads no module: the edge is the caller's file
  const realGbm = process.getBuiltinModule;
  if (typeof realGbm === 'function' && !realGbm.__detjsXproc) {
    const g = function getBuiltinModule(id) {
      try {
        const s = String(id);
        if (s === 'child_process' || s === 'node:child_process') { const f = callerFile(); if (f) addEdge(f, CP); }
      } catch { /* never break a load */ }
      return realGbm.call(this, id);
    };
    Object.defineProperty(g, '__detjsXproc', { value: true });
    try { process.getBuiltinModule = g; } catch { /* read-only */ }
  }
  // DX-28: pass 1 of a late-switch run records its writes outside the run's directory (src/late-fs.js)
  try { require('./late-fs').install(); } catch { /* the wrapper then finds none */ }
  const M = require('node:module');
  const realLoad = M._load;
  if (typeof realLoad === 'function' && !realLoad.__detjsXproc) {
    const resolved = new Map();
    const load = function _load(request, parent, ...rest) {
      const r = realLoad.call(this, request, parent, ...rest);
      try {
        const from = parent && parent.filename;
        if (from) {
          const req = String(request);
          if (req === 'child_process' || req === 'node:child_process') addEdge(from, CP);
          else if (!(M.isBuiltin && M.isBuiltin(req))) {
            const k = `${path.dirname(from)}\0${req}`;
            let f = resolved.get(k);
            if (f === undefined) {
              try { f = M._resolveFilename(req, parent, false); } catch { f = null; }
              resolved.set(k, f);
            }
            if (f) addEdge(from, f);
          }
        }
      } catch { /* never break a require */ }
      return r;
    };
    Object.defineProperty(load, '__detjsXproc', { value: true });
    M._load = load;
  }
  // ES modules loaded natively (Vitest's externalized dependencies, mocha's and node:test's ESM files): an in-thread
  // resolve hook, as the cache capture's (src/cache/capture.js installLoaderHooks); not with an off-thread loader
  // (Node refuses to mix them), and dropped when one is registered later
  const opts = `${(process.execArgv || []).join(' ')} ${process.env.NODE_OPTIONS || ''}`;
  const offThread = /(?:^|\s)--(?:experimental-)?loader(?:=|\s+)\S+/.test(opts) || process.env.DETJS_CAPTURE_LOADER === 'register';
  if (typeof M.registerHooks === 'function' && !offThread) {
    try {
      const h = M.registerHooks({
        resolve(spec, context, next) {
          const r = next(spec, context);
          try {
            if (context && context.parentURL) addEdge(context.parentURL, (spec === 'child_process' || spec === 'node:child_process') ? CP : r && r.url);
          } catch { /* ignore */ }
          return r;
        },
      });
      if (typeof M.register === 'function' && !M.register.__detjsXproc) {
        const realRegister = M.register;
        const reg = function register(...a) {
          try { if (h && typeof h.deregister === 'function') h.deregister(); } catch { /* ignore */ }
          return realRegister.apply(this, a);
        };
        for (const k of Reflect.ownKeys(realRegister)) {
          if (['length', 'name', 'prototype', 'arguments', 'caller'].includes(k)) continue;
          try { Object.defineProperty(reg, k, Object.getOwnPropertyDescriptor(realRegister, k)); } catch { /* ignore */ }
        }
        Object.defineProperty(reg, '__detjsXproc', { value: true });
        try { M.register = reg; } catch { /* read-only */ }
      }
    } catch { /* hooks unavailable: the CommonJS edges and the runner graph remain */ }
  }
}

/** The first file on the stack that is not detjs' own (absolute path), or null. */
function callerFile() {
  const prep = Error.prepareStackTrace;
  const lim = Error.stackTraceLimit;
  let sites = [];
  try {
    Error.stackTraceLimit = 30;
    Error.prepareStackTrace = (_e, cs) => cs;
    const e = {};
    Error.captureStackTrace(e, callerFile);
    sites = e.stack || [];
  } finally {
    Error.prepareStackTrace = prep;
    Error.stackTraceLimit = lim;
  }
  for (const cs of sites) {
    let f = null;
    try { f = cs.getFileName(); } catch { /* none */ }
    if (!f || f.startsWith('node:')) continue;
    const n = norm(f);
    if (n && path.isAbsolute(n) && !DETJS_DIRS.some((d) => n.startsWith(d))) return n;
  }
  return null;
}

/**
 * Jest's module registry (its own require): the edges of `requireModuleOrMock(from, moduleName)`, and of
 * `requireActual(from, moduleName)` (`jest.requireActual`, DX-19).
 */
function hookJestRuntime(Runtime) {
  const P = Runtime && Runtime.prototype;
  if (!P) return;
  for (const name of ['requireModuleOrMock', 'requireActual']) hookJestRequire(P, name);
}

function hookJestRequire(P, name) {
  if (typeof P[name] !== 'function' || P[name].__detjsXproc) return;
  const real = P[name];
  const w = function jestRequire(from, moduleName, ...rest) {
    try {
      const m = String(moduleName);
      if (m === 'child_process' || m === 'node:child_process') addEdge(from, CP);
      else if (!require('node:module').isBuiltin(m)) {
        // Jest 30: this._resolution.resolveCjs; Jest <= 29: this._resolver.resolveModule
        try {
          const r = this._resolution && typeof this._resolution.resolveCjs === 'function' ? this._resolution.resolveCjs(from, m)
            : this._resolver && typeof this._resolver.resolveModule === 'function' ? this._resolver.resolveModule(from, m) : null;
          if (r) addEdge(from, r);
        } catch { /* a mock or a virtual module */ }
      }
    } catch { /* never break a require */ }
    return real.call(this, from, moduleName, ...rest);
  };
  Object.defineProperty(w, '__detjsXproc', { value: true });
  P[name] = w;
}

module.exports = { unseen, install, decide, decideOpen, startReal, childStarted, staticPath, ROOT, fileOpened, fileClosed, testFile, leaveFile, childFromTest, hookJestRuntime, pathToChild, addEdge, MARKS, CP };
