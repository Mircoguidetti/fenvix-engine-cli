'use strict';
// DX-15 / DX-21 (new-brain main-eng-review-detjs-child-pid-clock-20261205, "Code review round 1 of DX"): a test file
// whose controls turn real after any of its code ran virtual (a late switch, src/xproc.js makeReal) ran under mixed
// controls: values it read before the switch are virtual, values after it real (review D1, D2, D4, D5). Such a pass
// proves nothing about the file, and its exit code cannot be split by file. So, on a late switch, the WHOLE job runs
// again once, with every late file real from its open (before any of its code runs), and that second pass is taken
// whole: its records, its report files and its exit code.
//   * Triggered by the switch, never by an outcome: pass 2 is taken red or green (not a retry until green, X5).
//   * Bounded: one pass 2 per job. A file that switches late in pass 2 too (one pass 1 did not name) leaves its
//     tests NOT PROVEN: the run ends exit 2 and names it. There is no pass 3.
//   * The late files go to the det cache (`<dir>/xproc-late.json`, a local --det-cache only): the next run opens
//     them real from its start, with no pass 2.
//   * The record: pass 2's trace header carries `late_switch` (the files, their reasons, pass 1's exit code and
//     where its trace was kept); pass 1's trace and outcomes stay beside the user's as `<name>.late-pass1<ext>`.
// The wrapper sits outside the hazard wrapper (src/parallel-rerun.js): each pass is a whole detjs run, with its own
// hazard re-run when it has one. Every process of a pass (workers, threads, the hazard re-run) appends its late
// switches to one file (DETJS_LATE_FILE).
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const BIN = path.join(__dirname, '..', 'bin', 'detjs.js');
const RUNNERS = new Set(['vitest', 'jest', 'playwright', 'node-test', 'mocha', 'bun-test', 'deno-test', 'tap', 'ava', 'jasmine', 'uvu']);
const CACHE_NAME = 'xproc-late.json';

/** Whether this command is wrapped: a `--det` run of a runner, not already a pass of this wrapper or of the hazard one. */
function shouldWrap(cmd, argv, env = process.env) {
  if (!RUNNERS.has(cmd)) return false;
  if (env.DETJS_LATE_PASS) return false;
  if (env.DETJS_HAZARD_RERUN === '1') return false;
  const det = argv.includes('--det') || env.DETJS === '1' || env.DETJS === 'true';
  return det && !argv.includes('--no-det');
}

/** {abs: why} of the late-switch lines a pass wrote (first reason per file). */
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

function readCache(p) {
  if (!p) return {};
  try {
    const j = JSON.parse(fs.readFileSync(p, 'utf8'));
    return j && typeof j.files === 'object' && j.files ? j.files : {};
  } catch { return {}; }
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

async function main(cmd, argv) {
  // a bad option is the pass's to report, as an unwrapped run reports it
  let opts = {};
  try { opts = require('./session').parseArgs(argv).opts || {}; } catch { opts = {}; }
  const root = process.cwd();
  const tracePath = path.resolve(root, opts.trace || path.join('.detjs', 'trace.jsonl'));
  const outcomesPath = opts.outcomes ? path.resolve(root, opts.outcomes) : null;
  const cachePath = cacheFile(opts.cache || process.env.DETJS_CACHE_DIR);
  const known = readCache(cachePath);

  const work = path.join(root, '.detjs', `late-${process.pid}`);
  fs.rmSync(work, { recursive: true, force: true });
  fs.mkdirSync(work, { recursive: true });
  try {
    const late1 = path.join(work, 'pass1.jsonl');
    const env1 = { ...process.env, DETJS_LATE_PASS: '1', DETJS_LATE_FILE: late1 };
    if (Object.keys(known).length) env1.DETJS_XPROC_REAL = JSON.stringify(known);
    else delete env1.DETJS_XPROC_REAL;
    const tb = stamp(tracePath);
    const ob = outcomesPath ? stamp(outcomesPath) : null;
    const p1 = spawnSync(process.execPath, [...process.execArgv, BIN, cmd, ...argv], { cwd: root, env: env1, stdio: 'inherit' });
    if (p1.signal) return { signal: p1.signal };
    const status1 = p1.status ?? 1;
    const late = readLate(late1);
    const files = Object.keys(late).sort();
    if (!files.length) return { status: status1 };

    // ---- a late switch: the whole job once more, every late file real from its open; pass 2 is taken whole ----
    const rel = (f) => (f.startsWith(root + path.sep) ? path.relative(root, f) : f);
    for (const f of files) process.stderr.write(`detjs: late switch, re-run real: ${rel(f)}: ${late[f]}\n`);
    process.stderr.write(`detjs: late switch: pass 2 taken: the whole job runs again once with ${files.length} file(s) real from their start; `
      + `its results and exit code are the run's (pass 1 exit ${status1})\n`);
    const all = { ...known, ...late };
    writeCache(cachePath, all);
    const trace1 = keep(tracePath, tb);
    const outcomes1 = keep(outcomesPath, ob);
    const late2 = path.join(work, 'pass2.jsonl');
    const info = {
      pass: 2,
      files: files.map((f) => ({ file: rel(f), why: late[f] })),
      pass1_exit: status1,
      pass1_trace: trace1 ? rel(trace1) : null,
      pass1_outcomes: outcomes1 ? rel(outcomes1) : null,
    };
    const env2 = { ...process.env, DETJS_LATE_PASS: '2', DETJS_LATE_FILE: late2, DETJS_XPROC_REAL: JSON.stringify(all), DETJS_LATE_INFO: JSON.stringify(info) };
    const p2 = spawnSync(process.execPath, [...process.execArgv, BIN, cmd, ...argv], { cwd: root, env: env2, stdio: 'inherit' });
    if (p2.signal) return { signal: p2.signal };
    const status2 = p2.status ?? 1;
    const again = readLate(late2);
    const still = Object.keys(again).sort();
    if (still.length) {
      writeCache(cachePath, { ...all, ...again });
      const exitStatus = require('./exit-status');
      exitStatus.recordUnknown(`late switch in pass 2, no pass 3: the tests of ${still.map(rel).join(', ')} are NOT PROVEN (${still.map((f) => again[f]).join('; ')})`);
      return { status: exitStatus.runExit({ internalError: true }) };
    }
    return { status: status2 };
  } finally {
    fs.rmSync(work, { recursive: true, force: true });
  }
}

module.exports = { shouldWrap, main, readLate, cacheFile, auditName };
