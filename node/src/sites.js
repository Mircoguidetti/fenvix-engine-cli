'use strict';
// Call-site resolution: the first stack frame that is neither Node internals
// nor detjs itself. Events whose first such frame belongs to the test runner
// (vitest, jest, tinypool, ...) are infrastructure and are not recorded, like
// the pytest/detpy frames in the Python shell.
const path = require('node:path');
const PHASES = require('./phases').C; // P2 Phase B counters (written only with DETJS_PHASES=1)

const SHELL_DIR = path.resolve(__dirname) + path.sep; // node/src/
const INFRA = /[\\/]node_modules[\\/](?:\.pnpm[\\/][^\\/]+[\\/]node_modules[\\/])?(?:vitest|@vitest|vite|vite-node|tinypool|playwright|playwright-core|@playwright|tinyspy|jest-[a-z0-9-]+|@jest|jest|expect|babel-jest|ts-jest|@swc|source-map-support|pretty-format|mocha|tap|@tapjs|tap-parser|tap-yaml|tcompare|async-hook-domain|ava|@ava|emittery|p-map|currently-unhandled|jasmine|jasmine-core|@jasminejs|uvu|sade|kleur)[\\/]/;
const RUNNER_INTERNAL = /^(?:node:)?internal\/test_runner\//;
const DEPS = /^(.*[\\/]node_modules[\\/])((?:@[^\\/]+[\\/])?[^\\/]+)[\\/](.*)$/;

let root = process.cwd();

function setRoot(r) {
  root = path.resolve(r);
}

/** Machine-independent form of a path. */
function normPath(p) {
  if (p === undefined || p === null) return '<none>';
  let s = typeof p === 'string' ? p : Buffer.isBuffer(p) ? p.toString('utf8') : p && typeof p === 'object' && typeof p.href === 'string' && p.protocol === 'file:' ? require('node:url').fileURLToPath(p.href) : String(p);
  if (!path.isAbsolute(s)) s = path.resolve(s);
  const m = DEPS.exec(s);
  if (m) return `<deps>/${m[2].replace(/\\/g, '/')}/${m[3].replace(/\\/g, '/')}`;
  const rel = path.relative(root, s);
  if (!rel.startsWith('..') && !path.isAbsolute(rel)) return rel.replace(/\\/g, '/') || '.';
  const tmp = require('node:os').tmpdir();
  if (s.startsWith(tmp + path.sep)) return '<tmp>/' + path.relative(tmp, s).split(path.sep).slice(1).join('/');
  return '<abs>/' + path.basename(s);
}

// The Error constructor of the test realm (set by the shells): Vitest and Jest
// install source-map support on it, so its formatted stack gives the original
// .ts/.tsx file and line, which the shared event vocabulary requires.
let realmError = null;

function setRealmError(E) {
  realmError = typeof E === 'function' ? E : null;
}

const FRAME = /^\s*at (?:.*? \()?(.+?):(\d+):\d+\)?$/;

/** Source-mapped site for a stack, from the realm's formatted stack (slow path). */
function resolveFormatted() {
  PHASES.site_formatted++;
  const E = realmError || Error;
  const prevLimit = E.stackTraceLimit;
  E.stackTraceLimit = 30;
  let stack;
  try {
    stack = new E().stack;
  } finally {
    E.stackTraceLimit = prevLimit;
  }
  if (typeof stack !== 'string') return '<unknown>';
  const lines = stack.split('\n');
  for (let i = 1; i < lines.length; i++) {
    const m = FRAME.exec(lines[i]);
    if (!m) continue;
    let f = m[1];
    if (f.startsWith('file://')) {
      try { f = require('node:url').fileURLToPath(f); } catch { /* keep */ }
    }
    const q = f.indexOf('?');
    if (q >= 0) f = f.slice(0, q);
    if (RUNNER_INTERNAL.test(f)) return null; // node:test's own machinery (durations, timeouts)
    if (!f || f.startsWith('node:') || f.startsWith('internal/') || f.startsWith(SHELL_DIR) || f === 'native' || !f.includes('/')) continue;
    if (INFRA.test(f)) return null;
    return `${normPath(f)}:${m[2]}`;
  }
  return '<node>';
}

const structured = (_e, cs) => cs;

// P2 D7 = B (founder decision 2026-11-28): the source line of a frame of a module that Vite's module runner evaluated
// (Vitest), from that module's own source map in the runner's graph (Vitest's worker state `evaluatedModules`, the map
// Vite's own stack interceptor uses), not through whatever Error.prepareStackTrace the project installed: a setup file
// that loads ts-node replaces Vite's interceptor with @cspotcode/source-map-support, which has no map for such a module
// unless an earlier formatting happened to warm its cache (alakajam; node/test/p2-c6-site-map.test.js).
// Returns { file, line } (absolute file, 1-based line) or undefined when the frame is not such a module's.
const VITE_MAPS = new WeakMap(); // Vite DecodedMap -> node:module SourceMap
const PCT = /(?:%[0-9a-f]{2})+/gi;
// Per module file, the last code (with its inline source map) a node of the runner's graph carried: Vitest's mocker gives
// a mocked module's node the mock's meta (no code, no map) on the same node vi.importActual evaluated the actual code on,
// so when the mock's fetch comes last the node no longer carries the map of the code that runs (codex-multi-auth;
// node/test/p2-c6-vite-map.test.js). Kept from the moment the runner sets the node's meta (watchViteModules).
const MAP_MARK = 'sourceMappingURL=data:application/json';
const VITE_CODE = new Map(); // file -> { code, sm: node:module SourceMap | null | undefined (not parsed yet) }
const WATCHED = new WeakSet(); // EvaluatedModules graphs and their nodes already watched
function keepCode(node, meta) {
  if (meta && typeof meta.code === 'string' && meta.code.includes(MAP_MARK)) {
    const f = node.file || meta.file || node.id;
    if (typeof f === 'string' && f) VITE_CODE.set(f, { code: meta.code, sm: undefined });
  }
}
function watchNode(node) {
  if (!node || typeof node !== 'object' || WATCHED.has(node)) return;
  WATCHED.add(node);
  let meta = node.meta;
  keepCode(node, meta);
  try {
    Object.defineProperty(node, 'meta', {
      configurable: true, enumerable: true,
      get() { return meta; },
      set(v) { meta = v; keepCode(node, v); },
    });
  } catch { /* a frozen node: its current code is kept */ }
}
/** Watch the module graph of Vitest's worker state (called once per worker, before test files are imported). */
function watchViteModules() {
  const st = globalThis.__vitest_worker__;
  const em = st && st.evaluatedModules;
  const m = em && em.idToModuleMap;
  if (!m || typeof m.set !== 'function' || WATCHED.has(em)) return;
  WATCHED.add(em);
  for (const n of m.values()) watchNode(n);
  const set = m.set;
  m.set = function setWatched(k, v) { watchNode(v); return set.call(this, k, v); };
}
/** The source map of the last code with one that a node of `file` carried (keepCode), parsed once. */
function keptMap(file) {
  const k = VITE_CODE.get(file);
  if (!k) return null;
  if (k.sm === undefined) {
    k.sm = null;
    const i = k.code.lastIndexOf(MAP_MARK);
    const m = /^sourceMappingURL=data:application\/json[^,]*base64,([A-Za-z0-9+/=]+)/.exec(k.code.slice(i));
    if (m) { try { k.sm = new (require('node:module').SourceMap)(JSON.parse(Buffer.from(m[1], 'base64').toString('utf8'))); } catch { k.sm = null; } }
  }
  return k.sm;
}
function viteSource(cs) {
  const st = globalThis.__vitest_worker__;
  const em = st && st.evaluatedModules;
  if (!em || typeof em.getModuleSourceMapById !== 'function') return undefined;
  const name = cs.getFileName && cs.getFileName();
  if (!name) return undefined;
  // Vite's decodeSourceURL: only percent-encoded whitespace is decoded
  const id = name.replace(PCT, (m) => { try { const d = decodeURIComponent(m); return /^\s+$/.test(d) ? d : m; } catch { return m; } });
  let dm = null;
  try { dm = em.getModuleSourceMapById(id); } catch { dm = null; }
  let sm = null;
  let base = id;
  if (dm && dm.map) {
    sm = VITE_MAPS.get(dm);
    if (!sm) {
      try { sm = new (require('node:module').SourceMap)(dm.map); } catch { return undefined; }
      VITE_MAPS.set(dm, sm);
    }
    base = dm.url || id;
  } else {
    // the node no longer carries a map (a mocked module's node): the map of the code it carried when it was evaluated
    sm = keptMap(id);
    if (!sm) return undefined;
  }
  const line = cs.getLineNumber(); const col = cs.getColumnNumber();
  if (!line || !col) return undefined;
  let e;
  try { e = sm.findEntry(line - 1, col - 1); } catch { return undefined; }
  if (!e || typeof e.originalLine !== 'number' || !e.originalSource) return undefined;
  // findEntry gives the nearest entry at or before the position, also on an earlier generated line; Vite's lookup
  // gives none when the line has no entry at or before the column: the decision is then resolveFormatted's (D12 R1)
  if (e.generatedLine !== line - 1 || e.generatedColumn > col - 1) return undefined;
  let src = e.originalSource;
  if (src.startsWith('file://')) { try { src = require('node:url').fileURLToPath(src); } catch { return undefined; } }
  if (!path.isAbsolute(src)) src = path.resolve(path.dirname(base), src);
  return { file: src, line: e.originalLine + 1 };
}

/** The site of a frame of a Vite-evaluated module (viteSource), with resolveFormatted's checks; undefined: not one. */
function viteSite(cs) {
  const m = viteSource(cs);
  if (!m) return undefined;
  const f = m.file;
  if (RUNNER_INTERNAL.test(f)) return null;
  // a mapped path that resolveFormatted would skip: leave the decision to it
  if (f.startsWith('node:') || f.startsWith('internal/') || f.startsWith(SHELL_DIR) || !f.includes('/')) return undefined;
  if (INFRA.test(f)) return null;
  return `${normPath(f)}:${m.line}`;
}

// Jest words a "module not found" error by listing the siblings of the missing file with `glob` (jest-resolve's
// findSiblingsWithFileExtension): a package's optional `require` (ws -> bufferutil) then makes glob stat files in the
// test window. That is the runner's own work (the cache capture already says so), not the test's.
const GLOB_DEPS = /[\\/]node_modules[\\/](?:\.pnpm[\\/][^\\/]+[\\/]node_modules[\\/])?(?:glob|minimatch|path-scurry)[\\/]/;
function runnerLookup() {
  const E = Error;
  const prevPrepare = E.prepareStackTrace;
  const prevLimit = E.stackTraceLimit;
  E.prepareStackTrace = structured;
  E.stackTraceLimit = 40;
  const holder = {};
  PHASES.stack_captures++;
  try {
    E.captureStackTrace(holder, runnerLookup);
    return Array.isArray(holder.stack) && holder.stack.some((cs) => (cs.getFunctionName && cs.getFunctionName()) === 'findSiblingsWithFileExtension');
  } catch {
    return false;
  } finally {
    E.prepareStackTrace = prevPrepare;
    E.stackTraceLimit = prevLimit;
  }
}
const CACHE = new Map(); // raw "file:line:column" of the first relevant frame -> site (or null)
const CACHE_MAX = 200000;

function rawFile(cs) {
  let f = cs.getFileName() || '';
  if (f.startsWith('file://')) {
    try { f = require('node:url').fileURLToPath(f); } catch { /* keep */ }
  }
  const q = f.indexOf('?');
  return q >= 0 ? f.slice(0, q) : f;
}

/**
 * Site of the caller of the patched API: `path:line` relative to the root,
 * source mapped when the realm maps stacks (Vitest, Jest), or null when the
 * event comes from runner infrastructure. One structured stack capture per
 * call; the source-mapped formatting runs once per distinct raw position.
 */
function resolve() {
  // undefined = no decision within the captured frames; null = infrastructure.
  PHASES.resolve_calls++;
  let site = resolveDepth(8);
  if (site === undefined) { PHASES.stack_deep++; site = resolveDepth(30); }
  return site === undefined ? '<node>' : site;
}

/** undefined when no decision within `depth` frames. */
function resolveDepth(depth) {
  // Raw positions through the host Error (its prepareStackTrace hook is honoured
  // whatever realm the frames belong to); source mapping on cache misses only.
  const E = Error;
  const prevPrepare = E.prepareStackTrace;
  const prevLimit = E.stackTraceLimit;
  E.prepareStackTrace = structured;
  E.stackTraceLimit = depth;
  const holder = {};
  PHASES.stack_captures++;
  try {
    E.captureStackTrace(holder, resolveDepth);
    // eslint-disable-next-line no-unused-expressions
    holder.stack;
  } finally {
    E.prepareStackTrace = prevPrepare;
    E.stackTraceLimit = prevLimit;
  }
  const frames = holder.stack;
  if (!Array.isArray(frames)) return resolveFormatted();
  for (const cs of frames) {
    const f = rawFile(cs);
    if (RUNNER_INTERNAL.test(f)) return null; // node:test's own machinery (durations, timeouts)
    if (!f || f.startsWith('node:') || f.startsWith('internal/') || f.startsWith(SHELL_DIR) || !f.includes('/')) continue;
    if (INFRA.test(f)) return null;
    if (GLOB_DEPS.test(f) && runnerLookup()) return null;
    const key = `${f}:${cs.getLineNumber()}:${cs.getColumnNumber()}`;
    let site = CACHE.get(key);
    if (site === undefined) {
      site = viteSite(cs);
      if (site === undefined) site = resolveFormatted();
      if (CACHE.size < CACHE_MAX) CACHE.set(key, site);
    }
    return site;
  }
  return frames.length < depth ? '<node>' : undefined;
}

/**
 * Whether the call was made for the runner: walking out from the caller past Node, detjs and installed libraries,
 * a runner frame (INFRA) comes before any project frame. A library working for the runner (source-map parsing a
 * map while Jest formats a stack) is then the runner's; a library a test calls is the test's.
 */
function runnerInitiated() {
  // a shallow capture first; a library's recursion (source-map's quick-sort) can fill it with library frames before
  // the runner's: then the whole stack decides (dom-testing-library: such draws were taken as the test's)
  const r = runnerInitiatedAt(40);
  return r === null ? runnerInitiatedAt(Infinity) === true : r;
}

/** true / false as decided by the first `limit` frames; null when they hold only library and Node frames. */
function runnerInitiatedAt(limit) {
  const E = Error;
  const prevPrepare = E.prepareStackTrace;
  const prevLimit = E.stackTraceLimit;
  E.prepareStackTrace = structured;
  E.stackTraceLimit = limit;
  const holder = {};
  PHASES.stack_runner++;
  try {
    E.captureStackTrace(holder, runnerInitiated);
    // eslint-disable-next-line no-unused-expressions
    holder.stack;
  } finally {
    E.prepareStackTrace = prevPrepare;
    E.stackTraceLimit = prevLimit;
  }
  // inside an Error.prepareStackTrace hook (source-map-support formatting a stack for Jest) V8 does not call the hook
  // again: the nested capture is the default text, read line by line
  const st = holder.stack;
  const files = Array.isArray(st) ? st.map(rawFile)
    : typeof st === 'string' ? st.split('\n').slice(1).map((l) => { const m = FRAME.exec(l); return m ? rawFile({ getFileName: () => m[1] }) : (/^\s*at (?:.*? \()?(node:[^)]*|native|<anonymous>)\)?$/.test(l) ? 'node:' : ''); })
      : null;
  if (!files) return false;
  for (const f of files) {
    if (RUNNER_INTERNAL.test(f)) return true;
    if (!f || f.startsWith('node:') || f.startsWith('internal/') || f.startsWith(SHELL_DIR) || !f.includes('/')) continue;
    if (INFRA.test(f)) return true;
    if (f.includes(`${path.sep}node_modules${path.sep}`)) continue;
    return false;
  }
  return files.length >= limit ? null : false;
}

module.exports = { resolve, watchViteModules, normPath, setRoot, setRealmError, SHELL_DIR, INFRA, runnerInitiated };
