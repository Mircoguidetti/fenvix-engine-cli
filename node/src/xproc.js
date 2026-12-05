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

const EDGES = new Map(); // importer -> Set of imported (absolute paths, or CP)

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

/** Turn the open file real (DX-1), naming why. Idempotent. */
function makeReal(why) {
  if (STATE.fileReal) return;
  STATE.fileReal = true;
  STATE.fileRealWhy = why;
  for (const m of MARKS) STATE.notes.push(m);
  // DX-4: the run says which files run real, and why (one line per file)
  STATE.quiet(() => {
    try { process.stderr.write(`detjs: child processes: ${STATE.fileAbs ? short(STATE.fileAbs) : STATE.fileId} runs on the real pid, clock and timers (${why})\n`); } catch { /* ignore */ }
  });
}

/** A new test file is open (src/controls.js openFile): not real, not decided. */
function fileOpened(absFile) {
  STATE.fileReal = false;
  STATE.fileRealWhy = null;
  STATE.fileRealDecided = false;
  STATE.fileAbs = absFile;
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
  }
}

/** C: a test started a child process. */
function childFromTest() {
  if (!STATE.fileReal) makeReal('a test started a child process (second line C)');
}

let installed = false;
/** Node's loaders (every shell): the importer edges. Installed once per process or thread, before test code loads. */
function install() {
  if (installed) return;
  installed = true;
  STATE.onTestStart.push(() => {
    // the shells that do not decide once collected (Jest, mocha, node:test, ...): before the file's first test
    if (!STATE.fileRealDecided && STATE.fileAbs) decide([STATE.fileAbs]);
  });
  // the marks, when the test ends (so a source the engine names more precisely, as uncontrolled.child, comes first and
  // is the reason the verifier gives; the judge's clause 4): every test of a real file carries them, and a test that
  // turned its file real (C) too
  STATE.onTestEnd.push(() => {
    if (STATE.fileReal) for (const m of MARKS) STATE.recordAt('other', 'uncontrolled.level0', '<detjs>', `${m}: ${STATE.fileRealWhy}`);
  });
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

/** Jest's module registry (its own require): the edges of `requireModuleOrMock(from, moduleName)`. */
function hookJestRuntime(Runtime) {
  const P = Runtime && Runtime.prototype;
  if (!P || typeof P.requireModuleOrMock !== 'function' || P.requireModuleOrMock.__detjsXproc) return;
  const real = P.requireModuleOrMock;
  const w = function requireModuleOrMock(from, moduleName) {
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
    return real.call(this, from, moduleName);
  };
  Object.defineProperty(w, '__detjsXproc', { value: true });
  P.requireModuleOrMock = w;
}

module.exports = { install, decide, fileOpened, fileClosed, testFile, childFromTest, hookJestRuntime, pathToChild, addEdge, MARKS, CP };
