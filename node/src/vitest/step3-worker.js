'use strict';
// Block F speed step 3, the worker side (plan "Speed step 3 build plan" items 5-8, with the patch after reviewer round 1).
//
// Loaded as a hidden worker preload (`--require`, first among the worker's preloads; hidden from process.execArgv by
// shell.js hideOwnExecArgv, G-2164) only on a run whose main side turned step 3 on (src/vitest/step3.js). It never
// loads through NODE_OPTIONS, so no step-3 code reaches a process a test spawns (D-S3-4).
//
// At load, before any control of the shell installs (P-S3-I1): it keeps the real `net.Socket` and its `connect`, and
// the real `fs.existsSync` / `fs.writeFileSync`; it reads its channel (socket, flag file, record directory) from
// DETJS_S3 and removes that variable from process.env, so test code never sees it.
//
// Per test file (shell.js DetRunner.onBeforeCollect, before the file's `__open`, its setup files and its imports):
// one batch over the unix socket (a 4-byte length, then JSON, each way): every entry of this worker's project newer
// than the last one it holds, each one revalidated by that project's own server first, tombstones included. The
// worker's `state.rpc` (a Proxy that ignores assignment to its members) is replaced by a forwarding wrapper whose
// `fetch(id, mode)` answers from a held entry (a fresh `{id}` or `{externalize}` object, what Vitest's forks rpc
// itself answers) and forwards everything else (P-S3-I2). Vitest's worker then reads the module from that `{id}` file
// itself, as without step 3. The key is (project, mode as the worker computes it, id).
//
// Before every local answer it checks the per-run flag file: once the main side saw any module invalidation, the
// worker drops its entries and every later request goes over rpc (D-S3-2). Any transport failure (a socket error, a
// status other than 200, a parse error, a sequence number that goes backwards) turns step 3 off for this worker for
// the rest of the run, entries dropped (D-S3-5).
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');

const REAL = { Socket: net.Socket, connect: net.Socket.prototype.connect, existsSync: fs.existsSync, writeFileSync: fs.writeFileSync };

let CH = null;
if (typeof process.env.DETJS_S3 === 'string') {
  try { CH = JSON.parse(process.env.DETJS_S3); } catch { CH = null; }
  delete process.env.DETJS_S3;
}

const held = new Map(); // `${project}\0${mode}\0${id}` -> {id} | {externalize}
let since = 0;
let off = CH ? null : 'no channel';
const st = { batches: 0, entries: 0, bytes: 0, local: 0, rpc: 0, tombstones: 0, dropped: 0, failures: [], off: null, batch_ms: 0 };
const wrapped = new WeakSet();

function enabled() {
  return CH !== null;
}

function drop(reason) {
  if (!off) off = reason;
  st.off = st.off || reason;
  st.dropped += held.size;
  held.clear();
}

function fail(reason) {
  st.failures.push(reason);
  drop(`transport failure: ${reason}`);
}

function flagged() {
  try { return REAL.existsSync(CH.flag); } catch { return true; }
}

function flush() {
  if (!CH) return;
  try { REAL.writeFileSync(path.join(CH.dir, `w-${process.pid}.json`), JSON.stringify(st)); } catch { /* the record misses this worker */ }
}

/** One length-prefixed exchange on the unix socket, with the real `net.Socket` and `connect`. */
function exchange(req) {
  return new Promise((resolve) => {
    const s = new REAL.Socket();
    let buf = Buffer.alloc(0);
    let done = false;
    const fin = (err, val) => {
      if (done) return;
      done = true;
      s.destroy();
      resolve(err ? { err } : { val, bytes: buf.length });
    };
    s.on('error', (e) => fin(`socket: ${(e && (e.code || e.message)) || e}`));
    s.on('data', (d) => {
      buf = Buffer.concat([buf, d]);
      if (buf.length < 4) return;
      const n = buf.readUInt32BE(0);
      if (buf.length < 4 + n) return;
      let v;
      try { v = JSON.parse(buf.subarray(4, 4 + n).toString('utf8')); } catch (e) { fin(`parse: ${e.message}`); return; }
      fin(null, v);
    });
    s.on('close', () => fin('socket: closed before a full answer'));
    REAL.connect.call(s, { path: CH.sock }, () => {
      const body = Buffer.from(JSON.stringify(req), 'utf8');
      const head = Buffer.alloc(4);
      head.writeUInt32BE(body.length, 0);
      s.write(Buffer.concat([head, body]));
    });
  });
}

/** The forwarding wrapper around the worker state's rpc (P-S3-I2). */
function wrap(ws, project) {
  const orig = ws.rpc;
  if (!orig || wrapped.has(orig)) return;
  const fetchLocal = (id, mode, ...rest) => {
    if (!off && flagged()) drop('flag: a module was invalidated in the main process');
    if (!off) {
      const h = held.get(`${project}\0${mode}\0${id}`);
      if (h) {
        st.local++;
        return Promise.resolve(h.externalize !== undefined ? { externalize: h.externalize } : { id: h.id });
      }
    }
    st.rpc++;
    return orig.fetch(id, mode, ...rest);
  };
  const proxy = new Proxy(orig, { get(t, k) { return k === 'fetch' ? fetchLocal : Reflect.get(t, k); } });
  wrapped.add(proxy);
  ws.rpc = proxy;
}

/** The batch at a test file's start (before the shell opens the file). */
async function beforeFile(ws, file) {
  if (!CH || off || !ws) return;
  // Vitest's own rule (TestProject.getName: `config.name || ""`): the root project's name is serialized as undefined
  const raw = ws.config ? ws.config.name : null;
  const project = raw === undefined ? '' : raw;
  if (typeof project !== 'string') { drop('the worker cannot read its project name'); flush(); return; }
  if (flagged()) { drop('flag: a module was invalidated in the main process'); flush(); return; }
  const t0 = process.hrtime.bigint();
  const r = await exchange({ v: 1, project, since, file });
  st.batch_ms += Number(process.hrtime.bigint() - t0) / 1e6;
  st.batches++;
  if (r.err) { fail(r.err); flush(); return; }
  const b = r.val;
  st.bytes += r.bytes;
  if (!b || b.status !== 200) { fail(`status ${b && b.status}`); flush(); return; }
  if (b.state !== 'on') { drop(`main side: ${b.reason || 'off'}`); flush(); return; }
  if (typeof b.seq !== 'number' || b.seq < since) { fail(`sequence went backwards (${since} -> ${b.seq})`); flush(); return; }
  for (const [key, , answer] of b.entries || []) {
    const k = `${project}\0${key}`;
    if (answer === null) { if (held.delete(k)) st.tombstones++; continue; }
    if (answer && (typeof answer.id === 'string' || typeof answer.externalize === 'string')) held.set(k, answer);
  }
  st.entries += (b.entries || []).length;
  since = b.seq;
  wrap(ws, project);
  flush();
}

if (CH) process.on('exit', flush);

module.exports = { enabled, beforeFile, flush };
