'use strict';
// node:test report files under parallel lanes (a wrong output of ours, 2026-12-05: with --test-reporter-destination=<file>
// every lane's driver opened the same file and the last one to write won: 2 of 5 tests on the runner-node fixture,
// plain `node --test` 5 of 5). In lane mode each driver writes its run() events to a file of its own (record); the
// main process merges them in the plan's file order, numbers the top-level tests in that order, adds one plan and
// the run's totals, and runs the requested reporter over them once (replay): one file, in plain node's format.
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { Readable } = require('node:stream');

const ERR = '__detjs_error__';

function ser(v, seen = new Set()) {
  if (v === null || typeof v !== 'object') return typeof v === 'bigint' ? Number(v) : v;
  if (seen.has(v)) return undefined;
  seen.add(v);
  if (v instanceof Error) {
    const o = { [ERR]: true, name: v.name, message: v.message, stack: v.stack, cause: ser(v.cause, seen) };
    for (const k of Object.keys(v)) if (!(k in o)) o[k] = ser(v[k], seen);
    return o;
  }
  if (Array.isArray(v)) return v.map((x) => ser(x, seen));
  const o = {};
  for (const k of Object.keys(v)) o[k] = ser(v[k], seen);
  return o;
}

function de(v) {
  if (v === null || typeof v !== 'object') return v;
  if (Array.isArray(v)) return v.map(de);
  if (v[ERR]) {
    const e = new Error(v.message);
    Object.defineProperty(e, 'name', { value: v.name, enumerable: false, writable: true, configurable: true });
    e.stack = v.stack;
    for (const k of Object.keys(v)) {
      if (k === ERR || k === 'name' || k === 'message' || k === 'stack') continue;
      if (k === 'cause') { if (v.cause !== undefined) e.cause = de(v.cause); continue; }
      e[k] = de(v[k]);
    }
    return e;
  }
  const o = {};
  for (const k of Object.keys(v)) o[k] = de(v[k]);
  return o;
}

/** In a lane's driver: every event of `stream` goes to `file`, one JSON line each. */
function record(stream, file) {
  const out = fs.openSync(file, 'w');
  stream.on('data', (ev) => {
    try { fs.writeSync(out, `${JSON.stringify({ type: ev.type, data: ser(ev.data) })}\n`); } catch { /* keep the run */ }
  });
  process.on('exit', () => { try { fs.closeSync(out); } catch { /* closed */ } });
}

const TOTALS = ['tests', 'suites', 'pass', 'fail', 'cancelled', 'skipped', 'todo', 'duration_ms'];

/** The lanes' events as one run: files in `order` (paths as the plan has them), top-level tests numbered anew. */
function merge(laneFiles, order, root) {
  const rel = (f) => (f ? path.relative(root, path.resolve(root, f)).split(path.sep).join('/') : null);
  const byFile = new Map();
  const totals = Object.fromEntries(TOTALS.map((k) => [k, 0]));
  const counts = {};
  let success = true;
  let summaryDuration = 0;
  for (const [lane, f] of laneFiles.entries()) {
    let text = '';
    try { text = fs.readFileSync(f, 'utf8'); } catch { continue; }
    for (const line of text.split('\n')) {
      if (!line) continue;
      let ev;
      try { ev = JSON.parse(line); } catch { continue; }
      const d = ev.data || {};
      const file = rel(d.file);
      if (file === null) {
        // the lane's own end of run: its plan, its totals, its summary (replaced by the merged run's)
        if (ev.type === 'test:diagnostic' && d.nesting === 0) {
          const m = /^(\w+) ([\d.]+)$/.exec(String(d.message || ''));
          if (m && m[1] in totals) totals[m[1]] = m[1] === 'duration_ms' ? Math.max(totals[m[1]], Number(m[2])) : totals[m[1]] + Number(m[2]);
        } else if (ev.type === 'test:summary') {
          if (d.success === false) success = false;
          for (const [k, n] of Object.entries(d.counts || {})) counts[k] = (counts[k] || 0) + n;
          summaryDuration = Math.max(summaryDuration, d.duration_ms || 0);
        }
        continue;
      }
      if (!byFile.has(file)) byFile.set(file, []);
      byFile.get(file).push({ lane, ev });
    }
  }
  const out = [];
  const renumber = new Map();
  let next = 0;
  const ordered = [...order.map(rel).filter((f) => byFile.has(f)), ...[...byFile.keys()].filter((f) => !order.map(rel).includes(f))];
  for (const f of ordered) {
    for (const { lane, ev } of byFile.get(f)) {
      const d = ev.data || {};
      if (d.nesting === 0 && typeof d.testNumber === 'number') {
        const k = `${lane}:${d.testNumber}`;
        if (!renumber.has(k)) renumber.set(k, ++next);
        d.testNumber = renumber.get(k);
      }
      out.push({ type: ev.type, data: de(d) });
    }
  }
  out.push({ type: 'test:plan', data: { nesting: 0, count: next } });
  for (const k of TOTALS) out.push({ type: 'test:diagnostic', data: { nesting: 0, message: `${k} ${totals[k]}` } });
  out.push({ type: 'test:summary', data: { success, counts, duration_ms: summaryDuration } });
  return out;
}

async function reporterOf(name, cwd) {
  const builtin = require('node:test/reporters');
  let r = Object.prototype.hasOwnProperty.call(builtin, name) ? builtin[name] : undefined;
  if (r === undefined) {
    let spec = name;
    if (spec.startsWith('.') || path.isAbsolute(spec)) spec = pathToFileURL(path.resolve(cwd, spec)).href;
    else {
      try { spec = pathToFileURL(require('node:module').createRequire(path.join(cwd, 'noop.js')).resolve(spec)).href; } catch { /* bare import */ }
    }
    r = await import(spec);
  }
  if (r && r.default) r = r.default;
  if (r && r.prototype && Object.getOwnPropertyDescriptor(r.prototype, 'constructor')) r = new r(); // eslint-disable-line new-cap
  if (!r) throw new Error(`detjs: ${name} is not a valid test reporter`);
  return r;
}

/** Run `reporter` over `events` into `dest` (a file path), once. */
async function replay(events, reporter, dest, cwd) {
  const rep = await reporterOf(reporter, cwd);
  await new Promise((resolve, reject) => {
    const w = fs.createWriteStream(path.resolve(cwd, dest), { flush: true });
    w.on('finish', resolve);
    w.on('error', reject);
    Readable.from(events, { objectMode: true }).compose(rep).pipe(w);
  });
}

module.exports = { record, merge, replay, reporterOf, ser, de };
