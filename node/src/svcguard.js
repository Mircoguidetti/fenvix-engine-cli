'use strict';
// Undeclared-service guard (work order 20261204-backenly-reds, Amendment 1; new-brain
// main-eng-review-clock-rule-20261204.md, "Decision as patched").
//
// A job that talks to real services (a database, PostgREST, Redis) declares them: FENVIX_JOB_SERVICES=<n>, n >= 1, set
// by the runner (or the exam harness from the app's services.sh). Such a run is `--det-disable=time` (src/session.js):
// the real clock and real timers, and no cache for the whole job. A run WITHOUT the declaration that still talks to an
// outside service would compare a virtual clock with a service's real one: this guard watches for it and, if it
// trips, the whole run ends "not proven: undeclared service" with the not-proven exit code (src/session.js finish):
// every test is not proven, failed ones too. The run goes on; its verdict comes from the serial path, where a failure
// is red. A red is never turned green.
//
// It trips on any of:
//   * a stream the net control tracks (src/network.js track: TCP or `unix:`) whose peer is not a server of this
//     process;
//   * a native service client opened (src/sched.js NATIVE_SERVICE: Prisma's library engine, pg-native's libpq);
//   * a descendant process holding an outbound TCP or Unix connection, read from /proc/<pid>/task/*/children,
//     /proc/<pid>/fd and /proc/net/{tcp,tcp6,unix}: at each test's end, and, while a child process of this one is
//     alive, by a sampler thread every millisecond (an `execSync('psql ...')` blocks the main thread for the child's
//     whole life, so a read at the test's end alone would never see its connection).
//
// Each trip is a line `<file>\t<what>` in <run dir>/undeclared/<pid>-<thread>.txt, read by session.finish.
const fs = require('node:fs');
const path = require('node:path');
const { STATE } = require('./state');

const RealWorker = require('node:worker_threads').Worker; // captured before src/children.js wraps it
const LOOPBACK = /^(?:127\.|::1$|::ffff:127\.|localhost$)/;

function declared() {
  const n = Number(process.env.FENVIX_JOB_SERVICES);
  return Number.isFinite(n) && n >= 1;
}

let DIR = null; // the run directory (STATE.config.dir), null when the guard is off
const SEEN = new Set();

/** Record one trip (once per process and description). */
function trip(what) {
  if (DIR === null) return;
  const file = STATE.fileScope || STATE.fileId || '';
  const key = `${file}\t${what}`;
  if (SEEN.has(key)) return;
  SEEN.add(key);
  try {
    unseen(() => {
      const d = path.join(DIR, 'undeclared');
      fs.mkdirSync(d, { recursive: true });
      fs.appendFileSync(path.join(d, `${process.pid}-${require('node:worker_threads').threadId}.txt`), `${key}\n`);
    });
  } catch { /* the run directory is gone (the run ended) */ }
  STATE.recordAt('other', 'uncontrolled.level0', '<detjs>', `undeclared service: ${what}`);
  // never reused from the cache
  if (STATE.onLevel0Gap) { try { STATE.onLevel0Gap(`undeclared service: ${what}`); } catch { /* report only */ } }
}

// ---------------------------------------------------------------- streams (src/network.js track)

/** The ports and Unix paths this process listens on. */
function ownServers() {
  const ports = new Set();
  const paths = new Set();
  let hs = [];
  try { hs = process._getActiveHandles(); } catch { /* none */ }
  const net = require('node:net');
  for (const x of hs) {
    if (!x || x instanceof net.Socket || typeof x.address !== 'function' || !x.listening) continue;
    try {
      const a = x.address();
      if (typeof a === 'string') paths.add(a);
      else if (a && typeof a === 'object') ports.add(a.port);
    } catch { /* ignore */ }
  }
  return { ports, paths };
}

/**
 * A stream the net control tracks: trips unless its peer is a server of this process. `endpoint`: the Unix path the
 * socket really connected to, when the label names something else (a replayed socket, labelled with the recorded
 * host, reaches the replay pipe of this process: src/network.js startReplayServer, net and TLS): the endpoint is
 * judged (main-eng-review-guard-net-flags-20261204, fix 1).
 */
function noteStream(sock, label, endpoint = null) {
  if (DIR === null || !sock) return;
  const check = () => {
    const own = ownServers();
    const l = String(label);
    if (endpoint !== null && endpoint !== undefined) {
      // the replay server is unref'd, so process._getActiveHandles() does not list it: network.js names its pipes
      if (require('./network').isReplayPipe(endpoint) || own.paths.has(String(endpoint))) return;
      trip(`stream ${l}`);
      return;
    }
    if (l.startsWith('unix:')) {
      const p = l.slice('unix:'.length);
      if (own.paths.has(p)) return;
      trip(`stream ${l}`);
      return;
    }
    const port = Number(sock.remotePort);
    if (own.ports.has(port) && LOOPBACK.test(String(sock.remoteAddress))) return;
    trip(`stream ${l}`);
  };
  if (sock.connecting || (sock.remotePort === undefined && !String(label).startsWith('unix:') && endpoint == null)) sock.once('connect', check);
  else check();
}

// ---------------------------------------------------------------- native clients (src/sched.js)

function noteNative(name) { trip(`native service client: ${name}`); }

// ---------------------------------------------------------------- descendants (/proc)

function read(p) { try { return fs.readFileSync(p, 'utf8'); } catch { return ''; } }

function descendants(pid) {
  const out = [];
  const todo = [pid];
  while (todo.length) {
    const p = todo.pop();
    let tasks = [];
    try { tasks = fs.readdirSync(`/proc/${p}/task`); } catch { continue; }
    for (const t of tasks) {
      for (const c of read(`/proc/${p}/task/${t}/children`).split(/\s+/).filter(Boolean)) {
        if (!out.includes(c)) { out.push(c); todo.push(c); }
      }
    }
  }
  return out;
}

/** socket inode -> fd number, of process `pid`. */
function socketsOf(pid) {
  const m = new Map();
  let fds = [];
  try { fds = fs.readdirSync(`/proc/${pid}/fd`); } catch { return m; }
  for (const fd of fds) {
    let l;
    try { l = fs.readlinkSync(`/proc/${pid}/fd/${fd}`); } catch { continue; }
    const r = /^socket:\[(\d+)\]$/.exec(l);
    if (r) m.set(r[1], Number(fd));
  }
  return m;
}

function hexAddr(h) {
  // /proc/net/tcp: little-endian IPv4 "0100007F:1538"; tcp6: 32 hex digits
  const [a, p] = h.split(':');
  const port = parseInt(p, 16);
  let ip;
  if (a.length === 8) ip = [3, 2, 1, 0].map((i) => parseInt(a.slice(i * 2, i * 2 + 2), 16)).join('.');
  else if (/^0{16}0000FFFF/i.test(a)) ip = `::ffff:${[3, 2, 1, 0].map((i) => parseInt(a.slice(24 + i * 2, 24 + i * 2 + 2), 16)).join('.')}`;
  else ip = a === '00000000000000000000000001000000' ? '::1' : a;
  return { ip, port };
}

/** inode -> {state, local, remote} of every TCP socket. */
function tcpTable() {
  const t = new Map();
  for (const f of ['/proc/net/tcp', '/proc/net/tcp6']) {
    for (const line of read(f).split('\n').slice(1)) {
      const c = line.trim().split(/\s+/);
      if (c.length < 10) continue;
      t.set(c[9], { st: c[3], local: hexAddr(c[1]), remote: hexAddr(c[2]) });
    }
  }
  return t;
}

/** inode -> {st, path} of every Unix socket. */
function unixTable() {
  const t = new Map();
  for (const line of read('/proc/net/unix').split('\n').slice(1)) {
    const c = line.trim().split(/\s+/);
    if (c.length < 7) continue;
    t.set(c[6], { st: c[5], path: c[7] || '' });
  }
  return t;
}

/**
 * A connected, unnamed Unix socket of a descendant talks to a server unless its peer end is held inside this process
 * tree: a child's standard streams, a `stdio: 'pipe'` or IPC channel (a socket pair, at any descriptor of any process
 * of the tree: a grandchild's stdout is the peer of its parent's pipe), or a server the tree runs itself. The peer is
 * the kernel's (sock_diag UNIX_DIAG_PEER, what `ss -xp` prints), read by the native core in well under a millisecond:
 * an `ss` call takes longer than a short-lived client (psql over a Unix socket) lives. The other end of a connection to
 * an outside server (Postgres, also in another network namespace: a container whose socket directory is mounted here)
 * is the server's, outside the tree. A socket whose peer is unknown (the kernel does not give it, or its peer was
 * closed before this process first saw the pair) is not cleared.
 */
const TREE_SEEN = new Map();
/** inode -> peer inode, as the kernel last gave it (a pair whose one end has closed since keeps its known peer). */
const PEER = new Map();
let NATIVE;
function readPeers() {
  if (NATIVE === undefined) {
    try { NATIVE = require('./native'); } catch { NATIVE = null; }
    if (NATIVE && typeof NATIVE.unixSocketPeers !== 'function') NATIVE = null;
  }
  const p = NATIVE ? NATIVE.unixSocketPeers() : null;
  if (!p) return false;
  for (let i = 0; i + 1 < p.length; i += 2) PEER.set(String(p[i]), String(p[i + 1]));
  return true;
}
function peerInTree(ino, held) {
  const peer = PEER.get(ino);
  return peer !== undefined && (held.has(peer) || TREE_SEEN.has(peer));
}

/**
 * The outbound connections descendants of `pid` hold now: a list of descriptions. TCP: established, to a peer that is
 * not a port this process listens on over loopback. Unix: connected, at a descriptor other than the standard streams
 * and the Node IPC channel, to a named server socket.
 */
/** This process's Node IPC channel descriptor (a runner's fork worker), or -1. */
function ownChannelFd() {
  try { const fd = process.channel && process.channel.fd; return Number.isInteger(fd) ? fd : -1; } catch { return -1; }
}

function descendantConnections(pid = process.pid, channelFd = ownChannelFd()) {
  const kids = descendants(String(pid));
  if (!kids.length) return [];
  const per = kids.map((k) => [k, socketsOf(k)]).filter(([, m]) => m.size);
  if (!per.length) return [];
  // the tables are read only for a socket above the standard streams (a client's connection): a scan stays short, so
  // the sampler sees a connection that lives a few milliseconds
  if (!per.some(([, m]) => [...m.values()].some((fd) => fd > 2))) {
    for (const [, m] of per) for (const [i, fd] of m) if (!TREE_SEEN.has(i)) TREE_SEEN.set(i, fd <= 2 ? 'std' : 'hi');
    return [];
  }
  const own = socketsOf(String(pid));
  // every socket this tree was seen holding, and where (an end of a pair the parent has closed since is still known):
  // 'own' in this process, 'std' at a descendant's descriptor 0-2, 'hi' at a higher one
  for (const i of own.keys()) TREE_SEEN.set(i, 'own');
  for (const [, m] of per) for (const [i, fd] of m) if (!TREE_SEEN.has(i)) TREE_SEEN.set(i, fd <= 2 ? 'std' : 'hi');
  // sockets the tree holds now; this process's own IPC channel and standard streams, which a child inherits across
  // exec (a runner worker's channel to its main process): the runner's, not a connection the child opened
  const held = new Set(own.keys());
  for (const [, m] of per) for (const i of m.keys()) held.add(i);
  const ownIpc = new Set();
  for (const [i, fd] of own) if (fd <= 2 || fd === channelFd) ownIpc.add(i);
  const tcp = tcpTable();
  let unix = null;
  const ownPorts = new Set();
  for (const [ino] of own) { const e = tcp.get(ino); if (e && e.st === '0A') ownPorts.add(e.local.port); }
  const out = [];
  for (const [k, socks] of per) {
    const ipc = Number((/(?:^|\0)NODE_CHANNEL_FD=(\d+)/.exec(read(`/proc/${k}/environ`)) || [])[1]);
    for (const [ino, fd] of socks) {
      const e = tcp.get(ino);
      if (e) {
        if (e.st !== '01') continue; // ESTABLISHED
        if (ownPorts.has(e.remote.port) && LOOPBACK.test(e.remote.ip)) continue;
        out.push(`descendant ${k} (${read(`/proc/${k}/comm`).trim()}) tcp ${e.remote.ip}:${e.remote.port}`);
        continue;
      }
      if (fd <= 2 || fd === ipc) continue;
      // a descriptor the child inherited from this process's IPC channel or standard streams (Node leaves them open
      // across exec). Any other socket is judged by its peer: one this process opened itself and handed down, or one
      // passed in from outside the run, is cleared only when its peer is in the tree (a connection this process
      // opened and uses itself is a stream of its own: noteStream)
      if (ownIpc.has(ino)) continue;
      if (unix === null) { unix = unixTable(); readPeers(); }
      const u = unix.get(ino);
      if (!u || u.st !== '03' || u.path) continue; // connected, unnamed (the client end)
      if (peerInTree(ino, held)) continue;
      // the descriptor list was read before the peers: a child read between fork and exec still held its end of a
      // pair at the descriptor socketpair(2) gave it (closed at exec, the end now at 0-2), and its parent may have
      // closed the other end since (then the kernel gives no peer). A spawn returns only after the child's exec, so a
      // descriptor that no longer holds the socket now was such a one
      let now = '';
      try { now = fs.readlinkSync(`/proc/${k}/fd/${fd}`); } catch { /* closed */ }
      if (now !== `socket:[${ino}]`) continue;
      out.push(`descendant ${k} (${read(`/proc/${k}/comm`).trim()}) unix socket ${ino}`);
    }
  }
  return out;
}

let CHILDREN = false; // a test of this process started a child process
/** The engine's own reads, not the test's: the cache capture does not see them. */
function unseen(fn) {
  let cap = null;
  try { cap = require('./cache/capture').CAPTURE; } catch { /* no cache */ }
  if (cap) cap.busy++;
  STATE.quietDepth++;
  try { return fn(); } finally { STATE.quietDepth--; if (cap) cap.busy--; }
}

function scanNow() {
  if (DIR === null || !CHILDREN || process.platform !== 'linux') return;
  for (const w of unseen(() => descendantConnections())) trip(w);
}

// The sampler: a thread that scans while a child of this process is alive (ALIVE[0] > 0).
let SHARED = null;
let ALIVE = null;
let SAMPLER = null;
const SAMPLER_SRC = `
const { workerData } = require('node:worker_threads');
const g = require(workerData.self);
const A = new Int32Array(workerData.shared);
g.samplerLoop(A, workerData.pid, workerData.channelFd);
`;

function samplerLoop(A, pid, channelFd = -1) {
  const SEEN_W = new Set();
  let since = 0; // when the current run of children started (a short-lived client lives a few ms: scan it closely)
  for (;;) {
    if (Atomics.load(A, 0) === 0) { Atomics.wait(A, 0, 0); since = Date.now(); } // nothing alive: sleep until a child starts
    let found = [];
    try { found = descendantConnections(pid, channelFd); } catch { /* keep sampling */ }
    for (const w of found) {
      if (SEEN_W.has(w)) continue;
      SEEN_W.add(w);
      // handed to the main thread through the shared buffer's text area: [1] = bytes written
      const b = Buffer.from(`${w}\n`);
      const at = Atomics.add(A, 1, b.length);
      const u8 = new Uint8Array(A.buffer, 16);
      if (at + b.length <= u8.length) u8.set(b, at);
    }
    if (Date.now() - since > 200) Atomics.wait(A, 2, 0, 1); // after its first 200 ms: every millisecond
  }
}

let DRAINED = 0;
/** Trips the sampler found, recorded from the main thread (at a test's end, at a child's exit, at the run's end). */
function drain() {
  if (!ALIVE) return;
  const n = Math.min(Atomics.load(ALIVE, 1), ALIVE.buffer.byteLength - 16);
  if (n <= DRAINED) return;
  const text = Buffer.from(new Uint8Array(ALIVE.buffer, 16 + DRAINED, n - DRAINED)).toString('utf8');
  DRAINED = n;
  for (const l of text.split('\n')) if (l) trip(l);
}

function childStarted() {
  CHILDREN = true;
  if (!ALIVE) return;
  Atomics.add(ALIVE, 0, 1);
  Atomics.notify(ALIVE, 0);
}
function childEnded() {
  if (!ALIVE) return;
  if (Atomics.sub(ALIVE, 0, 1) <= 0) Atomics.store(ALIVE, 0, 0);
  drain();
}

/** Turn the guard on in this process (a run without FENVIX_JOB_SERVICES). */
function install(c) {
  if (DIR !== null || declared() || !c || !c.dir) return;
  DIR = c.dir;
  STATE.onTestEnd.push(() => { drain(); scanNow(); });
  if (process.platform === 'linux' && require('node:worker_threads').isMainThread) {
    try {
      SHARED = new SharedArrayBuffer(16 + 64 * 1024);
      ALIVE = new Int32Array(SHARED);
      // inside unseen(): where the cache capture loaded first, RealWorker is its wrapper, which would flag the
      // file as starting a worker thread (not cacheable)
      SAMPLER = unseen(() => new RealWorker(SAMPLER_SRC, { eval: true, execArgv: [], workerData: { self: __filename, shared: SHARED, pid: process.pid, channelFd: ownChannelFd() }, env: { DETJS: '0' } }));
      // its environment is a fixed one: copying process.env would read every variable through the recording
      // environment (the runner's pool id included) and make every file not cacheable
      SAMPLER.unref();
    } catch { SAMPLER = null; ALIVE = null; }
  }
  process.on('exit', () => { drain(); });
}

module.exports = { install, declared, noteStream, noteNative, childStarted, childEnded, drain, scanNow, samplerLoop, descendantConnections, trip };
