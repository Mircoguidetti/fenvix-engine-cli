'use strict';
// Level 1 for Node: the order of virtual timers against pending I/O (audit G-0463, G-0464, G-1478, G-1484, G-1435).
//
// Level 0 decides *when* a virtual timer fires: at once ("fast") while nothing but timers is pending, after its real
// delay while real I/O is pending. Level 1 makes that decision a rule and records it:
//
// * what counts as pending I/O: requests (file operations, DNS, writes) and handles that can complete an operation
//   of the test: sockets, child processes, UDP sockets, `fs.watchFile` pollers. Not counted: the process' standard
//   streams (a library that looks at `process.stdout` / `process.stdin` opens a pipe that stays open for the whole
//   file, G-1435), listening servers (they complete nothing by themselves: the client side of a connection is
//   counted), `fs.watch` watchers (inotify events are delivered as soon as the change is made), message ports used
//   inside the thread, and worker threads that are idle: a worker counts only while it is busy, i.e. from its start
//   until its first message or exit, and from a message posted to it until its next message (a long-lived pool with
//   nothing to do no longer turns every timer into a real wait, G-1484). Handles that existed when the test file
//   started (the runner's own) are never counted.
// * thread-pool work that libuv does not list as a request is counted while it runs: the callback forms of
//   `crypto.pbkdf2`, `scrypt`, `randomBytes`, `randomFill`, `randomInt`, `generateKeyPair`, `generateKey`,
//   `generatePrime`, `checkPrime`, `hkdf`, `sign`, `verify` and of the zlib convenience methods (`gzip`, `inflate`,
//   `brotliCompress`, ...). Before, virtual timers (and so a runner deadline, src/deadline.js) could outrun them.
// * a runner RPC call in flight: a request the test process sent to the runner's main process (birpc: `t: 'q'` with
//   an id, over a forked worker's IPC channel or a worker thread's message port) counts until its response
//   (`t: 's'`, the same id) arrives. Vitest loads a module the test imports dynamically during a test through such a
//   call (`fetch` of its module runner): the import is real work done by another process, invisible to libuv's lists,
//   so virtual time jumped past it to the next timer, and with that timer later than the hook timeout the hook failed
//   with a virtual timeout (drydock agent/portwing-event-digest.test.ts: `import()` of a watcher provider inside
//   beforeEach, a 30 s liveness timer pending, "Hook timed out in 10000ms").
// * local I/O first, then timers: when an operation of the test completes and nothing else is pending, the driver
//   goes back to fast time at once (before, a timer kept waiting its whole real delay). A timer whose real delay has
//   passed while an operation of the test that just started (a file operation, a connection waiting for its first
//   data) is still pending waits a short grace (its own delay, between 30 and 50 ms) so that local I/O that completes
//   in that time completes first.
// * recorded decisions (event source `sched`, value `<chosen>/<set size>:<stable id>`, crates/detpy-core/src/event.rs):
//   `sched.timer` when a virtual timer fires while I/O of the test is still pending (the timer was chosen before
//   the I/O: set = the timer + the pending operations), `sched.io` when an operation of the test completes while
//   virtual timers of the test are waiting (the I/O was chosen before the timers). A run where real latency decided
//   differently records a different choice, and `detjs verify` names it ("first diverging scheduling choice").
const { STATE } = require('./state');

const MIN_GRACE_MS = 30;
const MAX_GRACE_MS = 50;

// Busy accounting of worker threads (posted - received; a fresh worker is busy until it is heard).
const BUSY = new WeakMap();
let baseline = new WeakSet();
let baselineNames = new Map();
const HAS_HANDLES = typeof process._getActiveHandles === 'function' && typeof process._getActiveRequests === 'function';

function busyOf(o) {
  let b = BUSY.get(o);
  if (!b) { b = { out: 0, heard: false, exited: false, port: false }; BUSY.set(o, b); }
  return b;
}

let net = null;
let wt = null;
function mods() {
  if (net === null) {
    net = require('node:net');
    wt = require('node:worker_threads');
  }
}

/** The public message port of a worker (Node keeps it under an internal symbol). */
function publicPort(w) {
  for (const s of Object.getOwnPropertySymbols(w)) {
    if (s.description === 'kPublicPort') return w[s];
  }
  return null;
}

const PORT_OWNER = new WeakMap(); // public port of a worker -> worker

/** Track workers and ports (process-wide, once). */
function installProcess(patcher) {
  if (STATE.__schedHooked) return;
  STATE.__schedHooked = true;
  mods();
  const W = wt.Worker && wt.Worker.prototype;
  if (W && typeof W.postMessage === 'function') {
    const post = W.postMessage;
    patcher.set(W, 'postMessage', function postMessage(...a) {
      const b = busyOf(this);
      b.out += 1;
      return post.apply(this, a);
    });
    const emit = W.emit;
    patcher.set(W, 'emit', function emit2(ev, ...a) {
      const b0 = busyOf(this);
      if (!b0.port) { b0.port = true; const p = publicPort(this); if (p) PORT_OWNER.set(p, this); }
      if (ev === 'message' || ev === 'messageerror') {
        const b = busyOf(this);
        b.heard = true;
        if (b.out > 0) b.out -= 1;
      } else if (ev === 'exit' || ev === 'error') {
        const b = busyOf(this);
        b.heard = true;
        b.out = 0;
        b.exited = true;
      }
      return emit.call(this, ev, ...a);
    });
  }
  trackWork(patcher, require('node:crypto'), ['pbkdf2', 'scrypt', 'randomBytes', 'randomFill', 'randomInt', 'generateKeyPair',
    'generateKey', 'generatePrime', 'checkPrime', 'hkdf', 'sign', 'verify']);
  trackWork(patcher, require('node:zlib'), ['deflate', 'deflateRaw', 'inflate', 'inflateRaw', 'gzip', 'gunzip', 'unzip',
    'brotliCompress', 'brotliDecompress', 'zstdCompress', 'zstdDecompress']);
  installNativeWork(patcher);
  installRunnerRpc(patcher);
}

// Native addons whose callback-style calls run on the libuv thread pool and leave no active resource (so pending()
// cannot see them): each listed method of the addon's classes counts as pending work until its callback runs, as for
// crypto and zlib above. Found on alakajam (P3, founder decision D2 = A, 2026-11-27): a node-sqlite3 query in flight
// looked idle, so virtual time jumped to tarn's 60 s acquire timeout and the 5 s runner deadline fired first.
// harness/p3_flips/NATIVE.md lists the other addons of the measured repositories and why they are not here.
const NATIVE_WORK = [
  {
    name: 'node-sqlite3', // npm `sqlite3` (better-sqlite3 is synchronous; its addon has no OPEN_READWRITE)
    match: (b) => typeof b.Database === 'function' && typeof b.Statement === 'function' && typeof b.OPEN_READWRITE === 'number',
    classes: [['Database', ['close', 'exec', 'wait', 'loadExtension']],
      ['Statement', ['bind', 'get', 'run', 'all', 'each', 'reset', 'finalize']], ['Backup', ['step', 'finish']]],
    // a statement that failed to prepare (its own callback gets the error, or an 'error' event) never calls back the
    // calls queued on it
    failing: 'Statement',
  },
];

const OPEN = new WeakMap(); // native object -> Set of release functions of its calls in flight
const IN_FLIGHT = new Set(); // release functions of every node-sqlite3 call in flight (in a test, a hook, anywhere)
const POISONED = new WeakSet(); // statements that failed to prepare: their calls never call back, so are not counted
function releaseAll(o) {
  const s = o && OPEN.get(o);
  if (!s) return;
  OPEN.delete(o);
  for (const r of [...s]) r();
}

// A native call in flight counts as pending for as long as it runs: no real-time grace stops it while its test, or
// the next one, may still be waiting on it (a 3 s or 12 s grace made the alakajam pattern a wrong red as soon as a
// query outlived it: coordinator /review, 2026-11-27). Only its callback, the error paths above (eachDone,
// releaseOnError) or the opening of the next test file end it: no test of an earlier file can still wait on a call
// that never called back. The release itself is not a choice of any test (none of the new file waits on the call);
// a timer of the earlier file that fired while the call counted was recorded then (timerChosen, with the call among
// the pending work). Cost of a call that never calls back:
// the rest of its file runs its timers at real pace (a test still ends at its runner deadline, on the real watchdog),
// never a different outcome.
function releaseFileWork() {
  for (const r of [...IN_FLIGHT]) r();
}

/**
 * trackWork for the methods of a native class: each call in flight is also remembered on its object (releaseAll)
 * and in IN_FLIGHT (releaseFileWork). `each` is released by its completion callback (with only a row callback, one
 * that only releases is added) or by its row callback called with an error (a finalized statement calls only that).
 */
function trackOwned(patcher, P, names) {
  for (const n of names) {
    const real = P[n];
    if (typeof real !== 'function' || real.__detjsWork) continue;
    const w = function (...a) {
      const self = this;
      if (self && typeof self === 'object' && POISONED.has(self)) return real.apply(this, a);
      const i = a.length - 1;
      if (i < 0 || typeof a[i] !== 'function') return real.apply(this, a);
      let done = false;
      const release = () => {
        if (done) return;
        done = true;
        work -= 1;
        const s = OPEN.get(self);
        if (s) s.delete(release);
        IN_FLIGHT.delete(release);
      };
      if (n === 'each') {
        const two = i >= 1 && typeof a[i - 1] === 'function';
        const row = two ? i - 1 : i;
        const rowCb = a[row];
        a[row] = function (err, ...r) { if (err) release(); return rowCb.call(this, err, ...r); };
        if (two) { const cb = a[i]; a[i] = function (...r) { release(); return cb.apply(this, r); }; } else a.push(function eachDone() { release(); });
      } else { const cb = a[i]; a[i] = function (...r) { release(); return cb.apply(this, r); }; }
      work += 1;
      if (self && typeof self === 'object') { let s = OPEN.get(self); if (!s) OPEN.set(self, (s = new Set())); s.add(release); }
      IN_FLIGHT.add(release);
      try {
        return real.apply(this, a);
      } catch (e) {
        release();
        throw e;
      }
    };
    Object.defineProperty(w, 'name', { value: real.name, configurable: true });
    Object.defineProperty(w, '__detjsWork', { value: true });
    patcher.set(P, n, w);
  }
}

/**
 * The failing class: its constructor's callback with an error (also when it runs inside the constructor, as on a
 * closed database) ends its calls in flight, and later calls on it are not counted. A failure without a callback
 * (an 'error' event on it or on its database) never calls back its queued calls: they count until the next file
 * (releaseFileWork).
 */
function releaseOnError(patcher, b, c) {
  const Real = b[c];
  if (!Real || Real.__detjsWorkCtor) return;
  const P = new Proxy(Real, {
    construct(target, args, nt) {
      let o = null;
      let failedEarly = false;
      const i = args.length - 1;
      if (i >= 0 && typeof args[i] === 'function') {
        const cb = args[i];
        args = [...args];
        args[i] = function (err, ...r) {
          if (err) { if (o === null) failedEarly = true; else { POISONED.add(o); releaseAll(o); } }
          return cb.call(this, err, ...r);
        };
      }
      o = Reflect.construct(target, args, nt === P ? target : nt);
      if (failedEarly && o && typeof o === 'object') POISONED.add(o);
      return o;
    },
    get(t, k, r) { return k === '__detjsWorkCtor' ? true : Reflect.get(t, k, r); },
  });
  patcher.set(b, c, P);
}

// Native clients of a real service (H1/H3 of work order 20261204-backenly-reds): their connection lives in native
// code, so no socket of theirs is an active handle. Prisma's library engine (`libquery_engine-*.so.node`, loaded with
// process.dlopen) queries Postgres from its own threads: with nothing listed as pending, virtual timers ran fast past a
// query in flight (H3), and the test read the virtual wall clock while talking to a database stamping rows with its
// real now() (H1). Each method of the client's class that returns a promise counts as pending work until the promise
// settles; the client counts as an open service from a successful `open` call until its `close` call.
const NATIVE_SERVICE = [
  {
    name: 'pg-native (libpq)',
    match: (b) => typeof b.PQ === 'function' && !!b.PQ.prototype && typeof b.PQ.prototype.$connectSync === 'function',
    cls: 'PQ',
    open: '$connect',
    close: '$finish',
  },
  {
    name: 'prisma library engine',
    match: (b) => typeof b.QueryEngine === 'function' && !!b.QueryEngine.prototype
      && typeof b.QueryEngine.prototype.query === 'function' && typeof b.QueryEngine.prototype.connect === 'function',
    cls: 'QueryEngine',
    open: 'connect',
    close: 'disconnect',
  },
];
const SERVICES = new Set(); // WeakRefs of the native service clients open now

function trackService(patcher, P, n) {
  for (const k of Reflect.ownKeys(P)) {
    if (k === 'constructor') continue;
    const d = Object.getOwnPropertyDescriptor(P, k);
    if (!d || typeof d.value !== 'function' || d.value.__detjsWork) continue;
    const real = d.value;
    const w = function (...a) {
      const self = this;
      require('./svcguard').noteNative(n.name);
      if (k === n.close) for (const r of [...SERVICES]) { const o = r.deref(); if (o === undefined || o === self) SERVICES.delete(r); }
      const p = real.apply(this, a);
      if (!p || typeof p.then !== 'function') return p;
      let done = false;
      const release = () => { if (!done) { done = true; work -= 1; IN_FLIGHT.delete(release); } };
      work += 1;
      IN_FLIGHT.add(release);
      p.then((v) => {
        release();
        if (k === n.open && self && typeof self === 'object') SERVICES.add(new WeakRef(self));
        return v;
      }, release);
      return p;
    };
    Object.defineProperty(w, 'name', { value: real.name, configurable: true });
    Object.defineProperty(w, '__detjsWork', { value: true });
    patcher.set(P, k, w);
  }
}

function nativeWork(patcher, b) {
  for (const n of NATIVE_WORK) {
    if (!n.match(b)) continue;
    for (const [c, names] of n.classes) if (b[c] && b[c].prototype) trackOwned(patcher, b[c].prototype, names);
    if (n.failing) releaseOnError(patcher, b, n.failing);
  }
  for (const n of NATIVE_SERVICE) if (n.match(b)) trackService(patcher, b[n.cls].prototype, n);
}

/** Loopback addresses: a connection to a server of this same process is not a service. */
const LOOPBACK = /^(?:127\.|::1$|::ffff:127\.|localhost$)/;

function isServiceSocket(h) {
  return h instanceof net.Socket && !h.destroyed && !h.server && !h._server
    && !!h._handle && !!h._handle.constructor && h._handle.constructor.name === 'TCP';
}

/** The ports this process listens on (a connection to one of them on loopback is to itself). */
function ownPorts(hs) {
  const own = new Set();
  for (const x of hs) {
    if (x instanceof net.Socket || typeof x.address !== 'function' || !x.listening) continue;
    try { const a = x.address(); if (a && typeof a === 'object') own.add(a.port); } catch { /* ignore */ }
  }
  return own;
}

/** Track the addons loaded through `proc.dlopen` (the process, or a test realm's copy of it: Jest's). */
function hookDlopen(patcher, proc) {
  const realDlopen = proc.dlopen;
  if (typeof realDlopen !== 'function' || realDlopen.__detjsNativeWork) return;
  const d = function dlopen(m, ...rest) {
    const r = realDlopen.call(this, m, ...rest);
    if (m && m.exports && typeof m.exports === 'object') { try { nativeWork(patcher, m.exports); } catch { /* never break the load */ } }
    return r;
  };
  Object.defineProperty(d, '__detjsNativeWork', { value: true });
  patcher.set(proc, 'dlopen', d);
}

function installNativeWork(patcher) {
  const Module = require('node:module');
  const realLoad = Module._load;
  if (realLoad.__detjsNativeWork) return;
  const w = function _load(request, ...rest) {
    const r = realLoad.call(this, request, ...rest);
    if (typeof request === 'string' && request.endsWith('.node') && r && typeof r === 'object') {
      try { nativeWork(patcher, r); } catch { /* never break the load */ }
    }
    return r;
  };
  for (const k of Reflect.ownKeys(realLoad)) {
    if (['length', 'name', 'prototype', 'arguments', 'caller'].includes(k)) continue;
    try { Object.defineProperty(w, k, Object.getOwnPropertyDescriptor(realLoad, k)); } catch { /* ignore */ }
  }
  Object.defineProperty(w, '__detjsNativeWork', { value: true });
  patcher.set(Module, '_load', w);
  // addons loaded with process.dlopen directly (Prisma's library engine)
  hookDlopen(patcher, process);
  // already loaded (an earlier file of this process)
  for (const [file, mod] of Object.entries(require.cache)) {
    if (file.endsWith('.node') && mod && mod.exports && typeof mod.exports === 'object') { try { nativeWork(patcher, mod.exports); } catch { /* ignore */ } }
  }
}

/** A worker is busy from its start until it is first heard from, and from a message posted to it until its next message. */
function workerBusy(w) {
  const b = busyOf(w);
  if (b.exited) return false;
  return b.out > 0 || !b.heard;
}

/** Classify one active handle: a string kind when it counts as pending I/O, null otherwise. */
function kindOf(h) {
  if (h === null || typeof h !== 'object') return null;
  const name = h.constructor ? h.constructor.name : 'Object';
  // standard streams (G-1435)
  if (h._isStdio || ((h.fd === 0 || h.fd === 1 || h.fd === 2) && (name === 'Socket' || name === 'ReadStream' || name === 'WriteStream'))) return null;
  if (name === 'Server' || (typeof h.listening === 'boolean' && h.listening && typeof h.address === 'function' && typeof h.close === 'function' && !(h instanceof net.Socket))) return null;
  if (name === 'FSWatcher') return null;
  if (name === 'MessagePort') {
    const w = PORT_OWNER.get(h);
    if (w) return workerBusy(w) ? 'worker' : null;
    // other ports carry messages inside the thread (their delivery is not real I/O); a worker's own port counts
    // through its worker
    return null;
  }
  if (name === 'Worker') return workerBusy(h) ? 'worker' : null;
  if (name === 'TCP' || name === 'Pipe') return null; // raw server handles without an owner
  return name;
}

/** Pending I/O kinds beyond the baseline (empty: nothing pending). */
function pending() {
  if (!HAS_HANDLES) return pendingByNames();
  const out = [];
  for (let i = 0; i < held; i++) out.push('held');
  for (let i = 0; i < work; i++) out.push('work');
  for (let i = 0; i < RPC_OUT.size; i++) out.push('rpc');
  for (const r of process._getActiveRequests()) {
    if (baseline.has(r)) continue;
    out.push(r && r.constructor ? r.constructor.name : 'request');
  }
  for (const h of process._getActiveHandles()) {
    if (baseline.has(h)) continue;
    const k = kindOf(h);
    if (k !== null) out.push(k);
  }
  return out;
}

const IGNORED_NAMES = new Set(['Timeout', 'Immediate', 'TTYWrap', 'TCPServerWrap', 'PipeServerWrap', 'FSEventWrap', 'MessagePort']);
function pendingByNames() {
  const m = new Map();
  for (const r of process.getActiveResourcesInfo()) {
    if (IGNORED_NAMES.has(r)) continue;
    m.set(r, (m.get(r) || 0) + 1);
  }
  const out = [];
  for (const [k, n] of m) for (let i = baselineNames.get(k) || 0; i < n; i++) out.push(k);
  for (let i = 0; i < held; i++) out.push('held'); // as pending(): what isPending() counts
  for (let i = 0; i < work; i++) out.push('work');
  for (let i = 0; i < RPC_OUT.size; i++) out.push('rpc');
  return out;
}

let work = 0; // thread-pool jobs in flight (crypto, zlib callback forms, NATIVE_WORK addons)
let held = 0; // completions src/ioorder.js holds for ordering: delivered later, so still pending
function setHeld(n) { held = n; }

function isPending() {
  return held > 0 || work > 0 || RPC_OUT.size > 0 || pending().length > 0;
}

// Runner RPC calls in flight (birpc ids). Only the shape of birpc's messages is read: a request carries `t: 'q'`, a
// string id `i` and a method name `m` (an event, which expects no answer, has no id); its response carries `t: 's'`
// and the same id.
const RPC_OUT = new Set();
function isRpcRequest(m) {
  return m !== null && typeof m === 'object' && m.t === 'q' && typeof m.i === 'string' && typeof m.m === 'string';
}
function isRpcResponse(m) {
  return m !== null && typeof m === 'object' && m.t === 's' && typeof m.i === 'string';
}

let HYBRID = undefined; // Node's internal symbol through which a message port delivers a message (per port lookup)
function hybridSymbol(port) {
  if (HYBRID !== undefined) return HYBRID;
  HYBRID = null;
  for (let p = port; p && HYBRID === null; p = Object.getPrototypeOf(p)) {
    HYBRID = Object.getOwnPropertySymbols(p).find((x) => x.description === 'nodejs.internal.kHybridDispatch') || null;
  }
  return HYBRID;
}

const HOOKED_PORTS = new WeakSet();
/** See the responses that arrive on `port` (the port a request was posted on): without adding a listener. */
function hookPort(port) {
  if (HOOKED_PORTS.has(port)) return;
  HOOKED_PORTS.add(port);
  const k = hybridSymbol(port);
  const real = k && port[k];
  if (typeof real !== 'function') return;
  try {
    Object.defineProperty(port, k, {
      configurable: true,
      writable: true,
      value: function hybridDispatch(data, type, ...rest) {
        if (type === 'message' && isRpcResponse(data)) RPC_OUT.delete(data.i);
        return real.call(this, data, type, ...rest);
      },
    });
  } catch { /* the port keeps its own dispatch: its calls are not counted */ }
}

function installRunnerRpc(patcher) {
  // forked worker (Vitest's `forks` pool): the IPC channel to the runner. Vitest keeps `process.send.bind(process)`
  // from before this hook; Node's `send` passes every message on to `process._send`, which is wrapped instead.
  if (typeof process._send === 'function') {
    const send = process._send;
    patcher.set(process, '_send', function send2(m, ...a) {
      if (isRpcRequest(m)) RPC_OUT.add(m.i);
      return send.call(this, m, ...a);
    });
    const emit = process.emit;
    patcher.set(process, 'emit', function emit2(ev, m, ...a) {
      if (ev === 'message' && isRpcResponse(m)) RPC_OUT.delete(m.i);
      return emit.call(this, ev, m, ...a);
    });
  }
  // worker thread (Vitest's `threads` pool): the message port a request is posted on
  const MP = wt.MessagePort && wt.MessagePort.prototype;
  if (MP && typeof MP.postMessage === 'function') {
    const post = MP.postMessage;
    patcher.set(MP, 'postMessage', function postMessage(m, ...a) {
      if (isRpcRequest(m)) { hookPort(this); RPC_OUT.add(m.i); }
      return post.call(this, m, ...a);
    });
  }
}

/** Wrap callback-style thread-pool functions of module `m`: pending while their job runs. */
function trackWork(patcher, m, names) {
  for (const n of names) {
    const real = m && m[n];
    if (typeof real !== 'function' || real.__detjsWork) continue;
    const w = function (...a) {
      const i = a.length - 1;
      if (i < 0 || typeof a[i] !== 'function') return real.apply(this, a);
      const cb = a[i];
      let done = false;
      a[i] = function (...r) { if (!done) { done = true; work -= 1; } return cb.apply(this, r); };
      work += 1;
      try {
        return real.apply(this, a);
      } catch (e) {
        if (!done) { done = true; work -= 1; }
        throw e;
      }
    };
    for (const k of Reflect.ownKeys(real)) {
      if (['length', 'name', 'prototype', 'arguments', 'caller'].includes(k)) continue;
      try { Object.defineProperty(w, k, Object.getOwnPropertyDescriptor(real, k)); } catch { /* ignore */ }
    }
    Object.defineProperty(w, 'name', { value: real.name, configurable: true });
    Object.defineProperty(w, '__detjsWork', { value: true });
    patcher.set(m, n, w);
  }
}

/**
 * Handles and requests present now are the runner's own: never counted (taken when a test file opens and again at its
 * first test). It does not release native calls in flight: a call the file's module scope or hooks started may be one
 * its first test waits on (releaseFileWork runs only when a file opens, src/controls.js openFile).
 */
function takeBaseline() {
  if (HAS_HANDLES) {
    baseline = new WeakSet();
    for (const h of process._getActiveHandles()) if (h && typeof h === 'object') baseline.add(h);
    for (const r of process._getActiveRequests()) if (r && typeof r === 'object') baseline.add(r);
  }
  baselineNames = new Map();
  for (const r of process.getActiveResourcesInfo()) {
    if (IGNORED_NAMES.has(r)) continue;
    baselineNames.set(r, (baselineNames.get(r) || 0) + 1);
  }
}

function graceFor(delayMs) {
  return Math.min(MAX_GRACE_MS, Math.max(MIN_GRACE_MS, delayMs));
}

// Stable ids: creation site plus a per-site counter, per test (the shared vocabulary).
let siteCounters = new Map();
function stableId(site) {
  const s = site || '<unknown>';
  const n = (siteCounters.get(s) || 0) + 1;
  siteCounters.set(s, n);
  return `${s}#${n}`;
}
function startTest() { siteCounters = new Map(); CHOSEN_WHY = new Set(); }

// per-test state of a concurrent test (src/concur.js)
require('./concur').register({ name: 'sched', save: () => [siteCounters, CHOSEN_WHY], restore: (x) => { [siteCounters, CHOSEN_WHY] = x; } });

/**
 * A virtual timer was chosen by real time: while `n` operations of the test were still pending, or (n = 0) while the
 * driver ran at real pace for a runner poll or a child-starting test; `why` is the reason given to the cache (once
 * per test and reason: the capture keeps one flag per reason).
 */
let CHOSEN_WHY = new Set(); // per test (also per concurrent test: saved with its context above)
function timerChosen(site, n, why) {
  STATE.recordAt('sched', 'sched.timer', site || '', `0/${1 + n}:${stableId(site)}`);
  // real time decided the order: the test's result is not reusable (src/cache/capture.js)
  const reason = why || 'a virtual timer fired while I/O of the test was pending (real time decided the order)';
  if (STATE.onRealClock && !CHOSEN_WHY.has(reason)) { CHOSEN_WHY.add(reason); STATE.onRealClock(reason); }
}

/** An operation of the test completed while `n` virtual timers of the test were waiting. */
function ioChosen(site, kind, n) {
  STATE.recordAt('sched', 'sched.io', site || '', `0/${1 + n}:${stableId(site)}|${kind}`);
}

module.exports = {
  installProcess, takeBaseline, pending, isPending, graceFor, timerChosen, ioChosen, startTest, setHeld,
  kindOf, HAS_HANDLES, nativeWork, releaseFileWork, hookDlopen,
};
