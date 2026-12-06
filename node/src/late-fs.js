'use strict';
// DX-28 (new-brain main-eng-review-detjs-child-pid-clock-20261205, "The check of 6c8ab43e"): pass 1 of a late-switch
// run (src/late-rerun.js) records, in every test process and worker thread, the paths OUTSIDE the run's directory it
// writes, each the first time: `c` when the path did not exist before the call (pass 1 created it: removed before pass
// 2), `m` when it did (pass 1 modified, moved or deleted something that was there: no pass 2, the run's tree cannot be
// put back). The run's directory itself is snapshotted and restored (DX-22). One JSON line per path, appended to
// DETJS_LATE_FS. Not recorded: node_modules, the runner's and tools' caches (src/parallel.js footprintSkip), /proc,
// /dev, /sys. Writes made by a child process are not recorded (the decision's residual).
const fs = require('node:fs');
const path = require('node:path');

let installed = false;
// DX-30: the scope of detjs' own writes outside the run's directory (its scratch probes): not the tests', not counted
const OWN = { depth: 0 };
function own(fn) {
  OWN.depth++;
  try { return fn(); } finally { OWN.depth--; }
}

function install() {
  const out = process.env.DETJS_LATE_FS;
  const root0 = process.env.DETJS_LATE_ROOT;
  if (installed || !out || !root0) return;
  installed = true;
  const { STATE } = require('./state');
  const root = path.resolve(root0);
  const rootSep = root + path.sep;
  let skip = [];
  try {
    const par = require('./parallel');
    if (typeof par.footprintSkip === 'function' && typeof par.footprintSkipCandidates === 'function') skip = par.footprintSkip(root, par.footprintSkipCandidates()).skip || [];
  } catch { skip = []; }
  const seen = new Set();
  const realLstat = fs.lstatSync;
  const realAppend = fs.appendFileSync;
  const exists = (p) => { try { return Boolean(realLstat(p, { throwIfNoEntry: false })); } catch { return false; } };
  const toAbs = (p) => {
    if (p === undefined || p === null || typeof p === 'number') return null;
    let s = p;
    if (typeof URL !== 'undefined' && s instanceof URL) { try { s = require('node:url').fileURLToPath(s); } catch { return null; } }
    if (Buffer.isBuffer(s)) s = s.toString();
    if (typeof s !== 'string' || !s) return null;
    return path.resolve(s);
  };
  const outside = (abs) => {
    if (abs === root || abs.startsWith(rootSep)) return false;
    if (abs.startsWith('/proc/') || abs.startsWith('/dev/') || abs.startsWith('/sys/')) return false;
    if (abs.includes(`${path.sep}node_modules${path.sep}`) || abs.endsWith(`${path.sep}node_modules`)) return false;
    for (const d of skip) if (abs.startsWith(d)) return false;
    return true;
  };
  /** the first missing ancestor of abs (abs itself when only it is missing), or null when abs exists */
  const firstMissing = (abs) => {
    let missing = null;
    for (let x = abs; ; x = path.dirname(x)) {
      if (exists(x)) return missing;
      missing = x;
      if (path.dirname(x) === x) return missing;
    }
  };
  // mode: 'w' a write, 'rm' a removal (of nothing: no change), 'mk' a mkdir (of an existing path: EEXIST or a no-op,
  // no change; a seeded mkdtemp tries names an earlier run left)
  const note = (p, mode = 'w') => {
    const abs = toAbs(p);
    if (abs === null || !outside(abs) || seen.has(abs)) return;
    let kind;
    let at = abs;
    if (exists(abs)) {
      if (mode === 'mk') return;
      kind = 'm';
    } else if (mode === 'rm') return; // removing what is not there changes nothing
    else { kind = 'c'; at = firstMissing(abs) || abs; }
    seen.add(abs);
    if (at !== abs) { if (seen.has(at)) return; seen.add(at); }
    const line = `${JSON.stringify({ p: at, k: kind })}\n`;
    require('./xproc').unseen(() => { try { realAppend(out, line); } catch { /* the wrapper reads what it got */ } });
  };
  const WRITE_FLAGS = /[wa+]/;
  const wrap = (obj, name, fn) => {
    const real = obj && obj[name];
    if (typeof real !== 'function' || real.__detjsLateFs) return;
    // DX-30: detjs' own writes are dropped only inside an explicit scope (own(), STATE.quiet): never by a stack frame,
    // so a detjs wrapper forwarding a test's write (the parallel footprint, the cache capture) is never the writer
    const w = function (...a) { try { if (STATE.quietDepth === 0 && OWN.depth === 0) fn(a); } catch { /* never break the call */ } return real.apply(this, a); };
    for (const k of Reflect.ownKeys(real)) {
      if (k === 'length' || k === 'name' || k === 'prototype' || k === 'arguments' || k === 'caller') continue;
      try { Object.defineProperty(w, k, Object.getOwnPropertyDescriptor(real, k)); } catch { /* ignore */ }
    }
    Object.defineProperty(w, '__detjsLateFs', { value: true });
    Object.defineProperty(w, 'name', { value: real.name, configurable: true });
    try { obj[name] = w; } catch { /* read-only */ }
  };
  const w0 = (a) => note(a[0]);
  const w1 = (a) => note(a[1]);
  const rm0 = (a) => note(a[0], 'rm');
  const mk0 = (a) => note(a[0], 'mk');
  const open = (a) => {
    const f = a[1];
    if (f === undefined || f === null) return;
    if (typeof f === 'number' ? (f & 3) !== 0 || (f & fs.constants.O_CREAT) : WRITE_FLAGS.test(String(f))) note(a[0]);
  };
  for (const o of [fs, fs.promises]) {
    for (const n of ['writeFile', 'writeFileSync', 'appendFile', 'appendFileSync', 'createWriteStream', 'truncate', 'truncateSync', 'chmod', 'chmodSync', 'utimes', 'utimesSync']) wrap(o, n, w0);
    for (const n of ['unlink', 'unlinkSync', 'rm', 'rmSync', 'rmdir', 'rmdirSync']) wrap(o, n, rm0);
    for (const n of ['mkdir', 'mkdirSync']) wrap(o, n, mk0);
    for (const n of ['copyFile', 'copyFileSync', 'cp', 'cpSync', 'symlink', 'symlinkSync', 'link', 'linkSync']) wrap(o, n, w1);
    for (const n of ['rename', 'renameSync']) wrap(o, n, (a) => { note(a[0], 'rm'); note(a[1]); });
    for (const n of ['open', 'openSync']) wrap(o, n, open);
  }
}

/** {created: [abs], modified: [abs]} of the lines pass 1 wrote. */
function readFs(p) {
  const created = new Set();
  const modified = new Set();
  let text = '';
  try { text = fs.readFileSync(p, 'utf8'); } catch { return { created: [], modified: [] }; }
  for (const l of text.split('\n')) {
    if (!l.trim()) continue;
    try {
      const r = JSON.parse(l);
      if (!r || typeof r.p !== 'string') continue;
      if (r.k === 'm') modified.add(r.p); else created.add(r.p);
    } catch { /* torn line */ }
  }
  // a path one process created and another then wrote is pass 1's creation: not a modification
  for (const c of created) modified.delete(c);
  for (const m of [...modified]) if ([...created].some((c) => m.startsWith(c + path.sep))) modified.delete(m);
  return { created: [...created].sort(), modified: [...modified].sort() };
}

module.exports = { install, readFs, own };
