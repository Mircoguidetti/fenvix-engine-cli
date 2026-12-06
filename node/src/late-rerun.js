'use strict';
// DX-15 / DX-21..DX-26 (new-brain main-eng-review-detjs-child-pid-clock-20261205, code review rounds 1 and 2 of DX): a
// test file whose controls turn real after any of its code ran virtual (a late switch, src/xproc.js makeReal) ran
// under mixed controls: values it read before the switch are virtual, values after it real. Such a pass proves nothing
// about the file, and its exit code cannot be split by file. So, on a late switch, the WHOLE job runs again once, from
// the workspace pass 1 started from, with every late file real from its open (before any of its code runs), and that
// second pass is taken whole: its records, its report files and its exit code.
//   * Triggered by the switch, never by an outcome: pass 2 is taken red or green (not a retry until green, X5).
//   * DX-22: the job's tree is snapshotted before pass 1 and restored exactly before pass 2 (a test that depends on
//     what an earlier run left must not turn green, nor one that trips over it red). A test outside the late files
//     that failed in pass 1 ran under unmixed controls: its red holds (the final exit is at least 1, named).
//   * DX-22: a service job (FENVIX_JOB_SERVICES >= 1: its services keep pass 1's state) gets no pass 2: pass 1 is
//     taken and the late files' tests are NOT PROVEN. Likewise when the tree could not be snapshotted or restored.
//   * Bounded: one pass 2 per job. A file that switches late in pass 2 too leaves its tests NOT PROVEN (exit 1,
//     marked in the trace header). There is no pass 3.
//   * The late files go to the det cache (`<dir>/xproc-late.json`, a local --det-cache only; entries whose file is
//     gone are dropped): the next run opens them real from its start, with no pass 2.
//   * The record: the final trace header carries `late_switch` (the files, their reasons, pass 1's exit code and
//     where its trace was kept); pass 1's trace and outcomes stay beside the user's as `<name>.late-pass1<ext>`.
//   * DX-23: the lists travel as files (an environment string over 128 KiB starts no process); a pass that cannot
//     be started ends the run with exit 1 and says why. DX-26: SIGTERM and SIGINT reach the running pass.
// The wrapper sits outside the hazard wrapper (src/parallel-rerun.js): each pass is a whole detjs run, with its own
// hazard re-run when it has one. Every process of a pass (workers, threads, the hazard re-run) appends its late
// switches to one file (DETJS_LATE_FILE).
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');

const BIN = path.join(__dirname, '..', 'bin', 'detjs.js');
const RUNNERS = new Set(['vitest', 'jest', 'playwright', 'node-test', 'mocha', 'bun-test', 'deno-test', 'tap', 'ava', 'jasmine', 'uvu']);
const CACHE_NAME = 'xproc-late.json';
const ROOT_KEY = '<root>';
const PASSED = new Set(['passed', 'skipped', 'todo']);

/** Whether this command is wrapped: a `--det` run of a runner, not already a pass of this wrapper or of the hazard one. */
function shouldWrap(cmd, argv, env = process.env) {
  if (!RUNNERS.has(cmd)) return false;
  if (env.DETJS_LATE_PASS) return false;
  if (env.DETJS_HAZARD_RERUN === '1') return false;
  const det = argv.includes('--det') || env.DETJS === '1' || env.DETJS === 'true';
  return det && !argv.includes('--no-det');
}

/** {abs | '<root>': why} of the late-switch lines a pass wrote (first reason per file). */
function readLate(p) {
  const out = {};
  let text = '';
  try { text = fs.readFileSync(p, 'utf8'); } catch { return out; }
  for (const l of text.split('\n')) {
    if (!l.trim()) continue;
    try {
      const r = JSON.parse(l);
      if (r && typeof r.file === 'string' && !(r.file in out)) out[r.file] = String(r.why || 'late switch');
    } catch { /* a torn line: its file is not named; the pass's other lines still are */ }
  }
  return out;
}

function cacheFile(cache) {
  if (!cache || /^[a-z][a-z0-9+.-]*:\/\//i.test(String(cache))) return null;
  return path.join(path.resolve(String(cache)), CACHE_NAME);
}

/** The cached late files, less those whose file is gone (DX-23). */
function readCache(p) {
  if (!p) return {};
  let files = {};
  try {
    const j = JSON.parse(fs.readFileSync(p, 'utf8'));
    files = j && typeof j.files === 'object' && j.files && !Array.isArray(j.files) ? j.files : {};
  } catch { return {}; }
  const out = {};
  for (const [f, why] of Object.entries(files)) {
    if (typeof why !== 'string') continue;
    if (f === ROOT_KEY || fs.existsSync(f)) out[f] = why;
  }
  return out;
}

function writeCache(p, files) {
  if (!p) return;
  try {
    fs.mkdirSync(path.dirname(p), { recursive: true });
    const tmp = `${p}.${process.pid}.tmp`;
    fs.writeFileSync(tmp, JSON.stringify({ version: 1, files }, null, 1));
    fs.renameSync(tmp, p);
  } catch (e) {
    process.stderr.write(`detjs: late switch: the det cache could not keep the late files (${e && e.message}); the next run finds them again\n`);
  }
}

function stamp(p) {
  try { const s = fs.statSync(p, { bigint: true }); return `${s.ino}:${s.size}:${s.mtimeNs}`; } catch { return null; }
}

/** `<dir>/<base>.late-pass1<ext>` */
function auditName(p) {
  const ext = path.extname(p);
  return path.join(path.dirname(p), `${path.basename(p, ext)}.late-pass1${ext}`);
}

function keep(p, before) {
  if (!p) return null;
  const now = stamp(p);
  if (now === null || now === before) return null; // pass 1 did not write it
  const to = auditName(p);
  try { fs.rmSync(to, { force: true }); fs.renameSync(p, to); return to; } catch { return null; }
}

// ---- DX-22: the job's tree, as pass 1 found it -------------------------------------------------------------------
const SKIP_NAMES = new Set(['node_modules', '.git', '.detjs']);

// The job's tree is the directory the run starts in (the checkout a job runs in, or the package of a monorepo it
// runs): what its tests write there is put back. Writes outside it (a monorepo's root, the temp directory) are not.
function treeRoot(root) { return root; }

/** Walk the tree (lstat, no links followed), skipping SKIP_NAMES at any depth and the `skip` absolute paths. */
function walk(top, skip, fn) {
  const stack = [''];
  while (stack.length) {
    const rel = stack.pop();
    const abs = rel ? path.join(top, rel) : top;
    let ents;
    try { ents = fs.readdirSync(abs, { withFileTypes: true }); } catch { continue; }
    for (const e of ents) {
      if (SKIP_NAMES.has(e.name)) continue;
      const r = rel ? path.join(rel, e.name) : e.name;
      const a = path.join(top, r);
      if (skip.some((s) => a === s || a.startsWith(s + path.sep))) continue;
      let st;
      try { st = fs.lstatSync(a, { bigint: true }); } catch { continue; }
      fn(r, a, st);
      if (st.isDirectory()) stack.push(r);
    }
  }
}

function snapshot(top, skip, dir) {
  const entries = new Map(); // rel -> {kind, ...}
  fs.mkdirSync(dir, { recursive: true });
  walk(top, skip, (rel, abs, st) => {
    if (st.isDirectory()) { entries.set(rel, { kind: 'd', mode: Number(st.mode & 0o7777n) }); return; }
    if (st.isSymbolicLink()) { entries.set(rel, { kind: 'l', target: fs.readlinkSync(abs) }); return; }
    if (!st.isFile()) return; // sockets, fifos: left as they are
    const id = String(entries.size);
    fs.copyFileSync(abs, path.join(dir, id), fs.constants.COPYFILE_FICLONE);
    entries.set(rel, { kind: 'f', id, mode: Number(st.mode & 0o7777n), size: st.size, ino: st.ino, mtimeNs: st.mtimeNs, ctimeNs: st.ctimeNs, atimeMs: Number(st.atimeMs), mtimeMs: Number(st.mtimeMs) });
  });
  return { top, skip, dir, entries };
}

/** Put the tree back as the snapshot holds it: added entries removed, changed or removed files copied back. */
function restore(snap) {
  const { top, skip, dir, entries } = snap;
  let removed = 0;
  let restored = 0;
  const extra = [];
  walk(top, skip, (rel, abs, st) => {
    const e = entries.get(rel);
    const kind = st.isDirectory() ? 'd' : st.isSymbolicLink() ? 'l' : st.isFile() ? 'f' : 'o';
    if (!e || e.kind !== kind) extra.push(abs);
  });
  // deepest first; a removed directory takes its contents with it
  extra.sort((a, b) => b.length - a.length);
  for (const a of extra) { fs.rmSync(a, { recursive: true, force: true }); removed++; }
  const rels = [...entries.keys()].sort((a, b) => a.length - b.length);
  for (const rel of rels) {
    const e = entries.get(rel);
    const abs = path.join(top, rel);
    let st = null;
    try { st = fs.lstatSync(abs, { bigint: true }); } catch { st = null; }
    if (e.kind === 'd') {
      if (!st) fs.mkdirSync(abs, { recursive: true, mode: e.mode });
      continue;
    }
    if (e.kind === 'l') {
      if (!st || fs.readlinkSync(abs) !== e.target) { fs.rmSync(abs, { force: true }); fs.symlinkSync(e.target, abs); restored++; }
      continue;
    }
    if (st && st.size === e.size && st.ino === e.ino && st.mtimeNs === e.mtimeNs && st.ctimeNs === e.ctimeNs) continue;
    fs.rmSync(abs, { force: true });
    fs.copyFileSync(path.join(dir, e.id), abs, fs.constants.COPYFILE_FICLONE);
    fs.chmodSync(abs, e.mode);
    fs.utimesSync(abs, e.atimeMs / 1000, e.mtimeMs / 1000);
    restored++;
  }
  return { removed, restored };
}

// ---- the final trace's record of a late switch ---------------------------------------------------------------------
/** [{nodeid, outcome}] of a trace, or null when it cannot be read. */
function readRecords(tracePath) {
  if (!tracePath) return null;
  const recs = [];
  try {
    require('./trace-lines').forEachLine(tracePath, (line) => {
      if (!line.startsWith('{"type":"test"')) return;
      try { const t = JSON.parse(line); recs.push({ nodeid: t.nodeid, outcome: t.outcome }); } catch { recs.push({ nodeid: '<unreadable>', outcome: 'unreadable' }); }
    });
  } catch { return null; }
  return recs;
}

/**
 * The trace header gets `late_switch` (merged into what pass 2 wrote) and, for the tests of `npFiles` (abs paths, or
 * the root key for every test), NOT PROVEN: `meta.status` counts them there. Returns the status, or null when the
 * trace cannot be read or written.
 */
function stampLate(tracePath, root, info, isNp) {
  const { forEachLine, copyRange } = require('./trace-lines');
  const exitStatus = require('./exit-status');
  let head = null;
  let headLen = 0;
  const recs = [];
  try {
    forEachLine(tracePath, (line, i, off, len) => {
      if (i === 0) { head = line; headLen = len; return; }
      if (!line.startsWith('{"type":"test"')) return;
      try { const t = JSON.parse(line); recs.push({ nodeid: t.nodeid, outcome: t.outcome }); } catch { recs.push({ nodeid: '<unreadable>', outcome: 'unreadable' }); }
    });
  } catch { return null; }
  let h;
  try { h = JSON.parse(head); } catch { return null; }
  if (!h || h.type !== 'header') return null;
  const np = recs.filter((r) => isNp(r.nodeid)).map((r) => r.nodeid);
  const status = exitStatus.countStatus(recs, np);
  h.meta = { ...(h.meta || {}), late_switch: { ...((h.meta && h.meta.late_switch) || {}), ...info, not_proven_tests: np.length }, status };
  let real = tracePath;
  try { real = fs.realpathSync(tracePath); } catch { /* as given */ }
  const size = fs.statSync(real).size;
  const tmp = `${real}.late-${process.pid}`;
  let fd = null;
  try {
    fd = fs.openSync(tmp, 'w', fs.statSync(real).mode & 0o7777);
    fs.writeSync(fd, `${JSON.stringify(h)}${size > headLen ? '\n' : ''}`);
    if (size > headLen + 1) copyRange(real, headLen + 1, fd);
    fs.closeSync(fd);
    fd = null;
    fs.renameSync(tmp, real);
  } catch {
    if (fd !== null) { try { fs.closeSync(fd); } catch { /* closed */ } }
    try { fs.rmSync(tmp, { force: true }); } catch { /* best effort */ }
    return null;
  }
  return status;
}

/** The test file of a nodeid, absolute (`[project]` labels dropped, as src/parallel-rerun.js fileOf). */
function absFileOf(root, nodeid) {
  const { fileOf } = require('./parallel-rerun');
  return path.resolve(root, fileOf(String(nodeid)));
}

/** The runner report files named by the arguments (absolute): the runner's own writes, rewritten by every pass. */
function reportPaths(argv, root) {
  const out = [];
  for (let i = 0; i < argv.length; i++) {
    const a = String(argv[i]);
    const m = /^--(?:outputFile(?:\.[\w-]+)?|test-reporter-destination|reporter-options?)(?:=(.*))?$/.exec(a);
    if (!m) continue;
    let v = m[1] !== undefined ? m[1] : argv[i + 1];
    if (v === undefined) continue;
    v = String(v);
    for (const part of v.split(',')) {
      const x = part.includes('=') ? part.slice(part.indexOf('=') + 1) : part;
      if (x && x !== 'stdout' && x !== 'stderr') out.push(path.resolve(root, x));
    }
  }
  return out;
}

// ---- the passes ------------------------------------------------------------------------------------------------------
let current = null; // the running pass's child process
const FORWARD = ['SIGTERM', 'SIGINT'];
let received = null;
function onSignal(sig) {
  received = received || sig;
  // the pass and every process it started (its own process group: a re-exec, the hazard passes, the runner's workers)
  if (current) { try { process.kill(-current.pid, sig); } catch { try { current.kill(sig); } catch { /* gone */ } } }
}

function runPass(cmd, argv, root, env) {
  return new Promise((resolve) => {
    let child;
    try {
      child = spawn(process.execPath, [...process.execArgv, BIN, cmd, ...argv], { cwd: root, env, stdio: 'inherit', detached: process.platform !== 'win32' });
    } catch (error) { resolve({ error }); return; }
    current = child;
    child.once('error', (error) => { current = null; resolve({ error }); });
    child.once('exit', (status, signal) => { current = null; resolve({ status, signal }); });
  });
}

function passFailed(which, r) {
  process.stderr.write(`detjs: late switch: ${which} could not be started (${r.error && (r.error.code || r.error.message)}): exit 1\n`);
  return { status: 1 };
}

async function main(cmd, argv) {
  // a bad option is the pass's to report, as an unwrapped run reports it
  let opts = {};
  try { opts = require('./session').parseArgs(argv).opts || {}; } catch { opts = {}; }
  const root = process.cwd();
  const tracePath = path.resolve(root, opts.trace || path.join('.detjs', 'trace.jsonl'));
  const outcomesPath = opts.outcomes ? path.resolve(root, opts.outcomes) : null;
  const cacheArg = opts.cache || process.env.DETJS_CACHE_DIR;
  const cachePath = cacheFile(cacheArg);
  const known = readCache(cachePath);
  const service = Number(process.env.FENVIX_JOB_SERVICES) >= 1;

  const work = path.join(root, '.detjs', `late-${process.pid}`);
  fs.rmSync(work, { recursive: true, force: true });
  fs.mkdirSync(work, { recursive: true });
  for (const s of FORWARD) process.on(s, onSignal);
  try {
    // DX-22: the tree pass 1 starts from (not for a service job: no pass 2 there)
    let snap = null;
    let snapWhy = null;
    if (!service) {
      const top = treeRoot(root);
      const skip = [work, ...(cachePath ? [path.dirname(cachePath)] : [])];
      try { snap = snapshot(top, skip, path.join(work, 'snap')); } catch (e) { snap = null; snapWhy = `the job's tree could not be snapshotted (${e && (e.code || e.message)})`; }
    }
    const late1 = path.join(work, 'pass1.jsonl');
    const real1 = path.join(work, 'real1.json');
    fs.writeFileSync(real1, JSON.stringify(known));
    const fs1 = path.join(work, 'pass1-fs.jsonl');
    const env1 = { ...process.env, DETJS_LATE_PASS: '1', DETJS_LATE_FILE: late1, DETJS_XPROC_REAL_FILE: real1, DETJS_LATE_FS: fs1, DETJS_LATE_ROOT: root };
    delete env1.DETJS_LATE_INFO_FILE;
    const tb = stamp(tracePath);
    const ob = outcomesPath ? stamp(outcomesPath) : null;
    const p1 = await runPass(cmd, argv, root, env1);
    if (p1.error) return passFailed('pass 1', p1);
    if (p1.signal) return { signal: p1.signal };
    if (received) return { signal: received };
    const status1 = p1.status ?? 1;
    const late = readLate(late1);
    const files = Object.keys(late).sort();
    if (!files.length) return { status: status1 };

    const rel = (f) => (f === ROOT_KEY ? 'every file (a root hook)' : f.startsWith(root + path.sep) ? path.relative(root, f) : f);
    for (const f of files) process.stderr.write(`detjs: late switch, re-run real: ${rel(f)}: ${late[f]}\n`);
    const all = { ...known, ...late };
    writeCache(cachePath, all);
    const lateSet = new Set(files);
    const inLate = (nodeid) => lateSet.has(ROOT_KEY) || lateSet.has(absFileOf(root, nodeid));
    const listed = files.map((f) => ({ file: rel(f), why: late[f] }));

    // ---- no pass 2: a service job, or a tree that cannot be put back; pass 1 is taken, the late files NOT PROVEN ----
    let restoreWhy = snapWhy;
    let recs1 = null;
    let trace1 = null;
    let outcomes1 = null;
    if (!service && snap) {
      // pass 1's record first (a trace or outcomes file in the tree is pass 1's, kept beside the user's: not restored away)
      recs1 = readRecords(tracePath);
      trace1 = keep(tracePath, tb);
      outcomes1 = keep(outcomesPath, ob);
      for (const k of [trace1, outcomes1, tracePath, outcomesPath]) if (k) snap.skip.push(k);
    }
    // DX-28: outside the run's directory, what pass 1 created goes; what it modified or deleted cannot be put back,
    // and then there is no pass 2 (decided before the restore: pass 1 is then the run, with its outputs)
    let created = [];
    if (!service && !restoreWhy) {
      const own = [cachePath && path.dirname(cachePath), tracePath, outcomesPath, trace1, outcomes1, ...reportPaths(argv, root)].filter(Boolean);
      const mine = (p) => own.some((o) => p === o || p.startsWith(o + path.sep)) || p.split(path.sep).includes('.detjs');
      const got = require('./late-fs').readFs(fs1);
      const changed = got.modified.filter((p) => !mine(p));
      created = got.created.filter((p) => !mine(p));
      if (changed.length) {
        restoreWhy = `pass 1 modified or deleted ${changed.length} path(s) outside the run's directory that existed before it: ${changed.slice(0, 5).join(', ')}${changed.length > 5 ? ` (+${changed.length - 5})` : ''}`;
      }
    }
    if (!service && !restoreWhy) {
      try { restore(snap); } catch (e) { restoreWhy = `the job's tree could not be restored (${e && (e.code || e.message)})`; }
    }
    if (!service && !restoreWhy) {
      for (const p of created.sort((a, b) => b.length - a.length)) {
        try { fs.rmSync(p, { recursive: true, force: true }); } catch (e) { restoreWhy = `a path pass 1 created outside the run's directory could not be removed: ${p} (${e && (e.code || e.message)})`; break; }
      }
    }
    if (service || restoreWhy) {
      // pass 1 is the run: its trace and outcomes go back to the user's names
      for (const [kept, user] of [[trace1, tracePath], [outcomes1, outcomesPath]]) if (kept) { try { fs.renameSync(kept, user); } catch { /* left as kept */ } }
      const why = service ? 'late switch on a service job: no pass 2' : `late switch: no pass 2: ${restoreWhy}`;
      process.stderr.write(`detjs: ${why}; pass 1 is taken, the tests of ${listed.map((x) => x.file).join(', ')} are NOT PROVEN\n`);
      const st = stampLate(tracePath, root, { pass: 1, no_pass_2: why, files: listed, not_proven: listed.map((x) => x.file) }, inLate);
      if (st) process.stderr.write(`${require('./exit-status').statusLine(st)}\n`);
      else process.stderr.write(`detjs: late switch: the trace ${path.relative(root, tracePath)} could not be marked; the run is NOT PROVEN\n`);
      return { status: status1 === 2 ? 2 : 1 };
    }

    // ---- pass 2: the whole job, from the tree pass 1 started from, every late file real from its open ----
    process.stderr.write(`detjs: late switch: pass 2 taken: the whole job runs again once with ${files.includes(ROOT_KEY) ? 'every file' : `${files.length} file(s)`} real from their start; `
      + `its results and exit code are the run's (pass 1 exit ${status1})\n`);
    const late2 = path.join(work, 'pass2.jsonl');
    const real2 = path.join(work, 'real2.json');
    const info = {
      pass: 2,
      files: listed,
      pass1_exit: status1,
      pass1_trace: trace1 ? rel(trace1) : null,
      pass1_outcomes: outcomes1 ? rel(outcomes1) : null,
    };
    const infoPath = path.join(work, 'info.json');
    fs.writeFileSync(real2, JSON.stringify(all));
    fs.writeFileSync(infoPath, JSON.stringify(info));
    const env2 = { ...process.env, DETJS_LATE_FS: '', DETJS_LATE_PASS: '2', DETJS_LATE_FILE: late2, DETJS_XPROC_REAL_FILE: real2, DETJS_LATE_INFO_FILE: infoPath };
    const p2 = await runPass(cmd, argv, root, env2);
    if (p2.error) return passFailed('pass 2', p2);
    if (p2.signal) return { signal: p2.signal };
    if (received) return { signal: received };
    let status = p2.status ?? 1;

    // DX-22 guard: a test outside the late files that failed in pass 1 ran under unmixed controls: its red holds
    if (recs1 === null) {
      if (status1 !== 0 && status === 0) {
        process.stderr.write(`detjs: late switch: pass 1's trace could not be read and pass 1 was red (exit ${status1}): the run stays red\n`);
        status = 1;
      }
    } else {
      const held = recs1.filter((r) => !PASSED.has(r.outcome) && !inLate(r.nodeid));
      if (held.length && status === 0) {
        process.stderr.write(`detjs: late switch: ${held.length} test(s) outside the late files failed in pass 1, under unmixed controls; `
          + `their red holds (exit 1): ${held.slice(0, 5).map((r) => r.nodeid).join(', ')}${held.length > 5 ? ` (+${held.length - 5})` : ''}\n`);
        status = 1;
      }
    }

    // a late switch in pass 2 too: no pass 3; those files' tests are NOT PROVEN
    const again = readLate(late2);
    const still = Object.keys(again).sort();
    if (still.length) {
      writeCache(cachePath, { ...all, ...again });
      const stillSet = new Set(still);
      const np2 = (nodeid) => stillSet.has(ROOT_KEY) || stillSet.has(absFileOf(root, nodeid));
      const named = still.map((f) => `${rel(f)} (${again[f]})`).join('; ');
      process.stderr.write(`detjs: late switch in pass 2, no pass 3: the tests of ${named} are NOT PROVEN\n`);
      const st = stampLate(tracePath, root, { not_proven: still.map(rel), pass2_late: still.map((f) => ({ file: rel(f), why: again[f] })) }, np2);
      if (st) process.stderr.write(`${require('./exit-status').statusLine(st)}\n`);
      else process.stderr.write(`detjs: late switch: the trace ${path.relative(root, tracePath)} could not be marked; the run is NOT PROVEN\n`);
      return { status: status === 2 ? 2 : 1 };
    }
    return { status };
  } finally {
    for (const s of FORWARD) process.removeListener(s, onSignal);
    fs.rmSync(work, { recursive: true, force: true });
  }
}

module.exports = { shouldWrap, main, readLate, readCache, cacheFile, auditName, snapshot, restore };
