'use strict';
// hold.cjs: block H prototype (decision H-2), the holds of a node:test lane, loaded with `--require` after detjs'
// preload (NODE_OPTIONS; detjs' cli.js moves it after its own preload, and node gives the driver's execArgv to every
// test file process). It speaks M0's lane protocol (harness/lanes/proto/run_lane_m.sh on claude/m0-lanes):
//   /run/fenvix/hold   FIFO: "<id>\n" a main hold (ack: read /run/fenvix/ack), "R <key>\n" a reset hold (ack: rack)
//   /run/fenvix/m/start-<key>, end-<key>   stat'ed markers: the sensor sees the window of a file
//   /run/fenvix/keys   {absolute path: key} (written by the engine before the lane starts)
//   /run/fenvix/lane   the lane's file list, in run order (the driver runs exactly these, one at a time)
// Holds (H-2):
//   isolation=process: in the file's own process at file open (this module's load, before the test file loads):
//     hold "pre" for the lane's first file, else hold <previous file's key> (the previous file's end hold: its process
//     has exited), then stat start-<key>. At that process's exit (after every other exit listener, detjs' included)
//     stat end-<key>. The driver holds the lane's last key at its own exit.
//   isolation=none (the driver is the test process): at the driver's next file, i.e. when the first test of a file
//     begins (node 22 imports every file, and runs their top-level before hooks, before the first test): end-<prev>,
//     hold <prev> (or "pre"), start-<key>. At the driver's exit: end-<last>, hold <last>.
//   reset hold: in the root beforeEach of the file's first test (registered on the root test when the file first
//     resolves node:test): "R <key>", block on rack.
// A file whose hold cannot be taken (no key, no lane list, FIFO missing) writes /run/fenvix/out/nohold-<pid> and the
// engine runs the step whole-job serial (H-2).
// Outside a lane (no /run/fenvix/hold) this module does nothing.
const fs = require('node:fs');
const path = require('node:path');
const C = '/run/fenvix';
const env = process.env;
const KEY = Symbol.for('detjs.nodetest');

function rd(p) {
  const fd = fs.openSync(p, 'r'); const b = Buffer.alloc(1 << 22); let n = 0; let k;
  while ((k = fs.readSync(fd, b, n, b.length - n)) > 0) n += k;
  fs.closeSync(fd); return b.subarray(0, n).toString();
}
function marker(name) { try { fs.statSync(`${C}/m/${name}`); } catch { /* the stat is the marker */ } }
function noHold(why) { try { fs.writeFileSync(`${C}/out/nohold-${process.pid}`, `${why}\n`); } catch { /* engine sees no hold */ } }
// the real pid in the lane's pid namespace (detjs' Level 0 gives the test process a virtual process.pid)
const realPid = () => { try { return fs.readlinkSync('/proc/self'); } catch { return String(process.pid); } };
// FP-1 c (M0's "what the runner main hands a file"): what node:test's driver hands a file process, i.e. its
// environment and execArgv (the file path in argv is the file itself, not handed state)
function handed(key) {
  const e = Object.entries(process.env).filter(([k]) => k !== 'DETJS_NT_INNER').sort();
  fs.writeFileSync(`${C}/out/_handed-${key}`, `${require('node:crypto').createHash('sha256').update(JSON.stringify([e, process.execArgv])).digest('hex')}\n`);
}
function hold(id) {
  fs.writeFileSync(`${C}/workers`, realPid());
  fs.writeFileSync(`${C}/hold`, `${id}\n`); rd(`${C}/ack`);
}
function resetHold(k) { fs.writeFileSync(`${C}/hold`, `R ${k}\n`); rd(`${C}/rack`); }

const inLane = fs.existsSync(`${C}/hold`);
const nt = globalThis[KEY];
const isFile = inLane && nt && nt.role === 'file';
const isShared = inLane && nt && nt.role === 'shared';
const isDriver = inLane && !nt && env.DETJS_NT_DRIVER === '1' && !env.NODE_TEST_CONTEXT && !env.DETJS_NT_INNER;

let keys = null; let lane = null;
if (isFile || isShared || isDriver) {
  try { keys = JSON.parse(rd(`${C}/keys`)); lane = rd(`${C}/lane`).split('\n').filter(Boolean); } catch (e) { noHold(`keys or lane list unreadable: ${e.message}`); }
}
const keyOf = (f) => (keys && f ? keys[path.resolve(f)] : undefined);

function onRootBeforeEach(fn, shared) {
  // a root beforeEach: in a file process when the file first resolves node:test (as detjs' preload does); in the
  // isolation=none driver right after detjs attaches its own, once run() has created the root (driver.js attachShared)
  const m = require('node:module');
  let done = false;
  const attach = () => {
    if (done) return; done = true;
    const t = process.getBuiltinModule('node:test');
    new (require('node:async_hooks').AsyncResource)('fenvix-hold').runInAsyncScope(() => t.beforeEach(fn));
  };
  if (shared) {
    const real = nt.attachShared;
    nt.attachShared = function attachShared(...a) { const r = real.apply(this, a); attach(); return r; };
  } else if (typeof m.registerHooks === 'function') {
    m.registerHooks({ resolve(spec, context, next) { if (spec === 'node:test' || spec === 'test') attach(); return next(spec, context); } });
  } else noHold('module.registerHooks unavailable');
  return attach;
}

if (isFile && keys) {
  const file = process.argv[1] ? fs.realpathSync(path.resolve(process.argv[1])) : null;
  const k = keyOf(file);
  const i = lane.indexOf(file);
  if (!k || i < 0) noHold(`file ${file} has no key or is not in the lane list`);
  else {
    if (i === 0) handed('pre');
    hold(i === 0 ? 'pre' : keys[lane[i - 1]]);
    handed(k);
    marker(`start-${k}`);
    let reset = false;
    onRootBeforeEach(() => { if (!reset) { reset = true; resetHold(k); } });
    const realEmit = process.emit;   // detjs' wrapper: the file closes after every exit listener; the end marker after it
    let closed = false;
    process.emit = function emit(ev, ...a) {
      if (ev !== 'exit' || closed) return realEmit.call(this, ev, ...a);
      try { return realEmit.call(this, ev, ...a); } finally { closed = true; marker(`end-${k}`); }
    };
  }
} else if (isDriver && keys && lane.length) {
  const last = keys[lane[lane.length - 1]];
  fs.writeFileSync(`${C}/main`, realPid());
  process.on('exit', () => { try { hold(last); } catch (e) { noHold(`driver end hold: ${e.message}`); } });
} else if (isShared && keys && lane.length) {
  fs.writeFileSync(`${C}/main`, realPid());
  let cur = null; const resetDone = new Set();
  onRootBeforeEach((t) => {
    let f = null; try { f = t.filePath; } catch { /* older node */ }
    const k = keyOf(f);
    if (!k) { noHold(`a test with no file key (${f})`); return; }
    if (k !== cur) {
      if (cur) marker(`end-${cur}`);
      if (!cur) handed('pre');
      hold(cur || 'pre'); cur = k; handed(k); marker(`start-${k}`);
    }
    if (!resetDone.has(k)) { resetDone.add(k); resetHold(k); }
  }, true);
  const realEmit = process.emit;
  let closed = false;
  process.emit = function emit(ev, ...a) {
    if (ev !== 'exit' || closed) return realEmit.call(this, ev, ...a);
    try { return realEmit.call(this, ev, ...a); } finally {
      closed = true;
      if (cur) { marker(`end-${cur}`); try { hold(cur); } catch (e) { noHold(`end hold: ${e.message}`); } }
    }
  };
}
