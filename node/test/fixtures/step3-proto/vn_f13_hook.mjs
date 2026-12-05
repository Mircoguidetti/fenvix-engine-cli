// light_f F-13 worker hook (harness code, a measurement; loaded with NODE_OPTIONS=--import on the F-13 runs only).
// Isolation is unchanged: every file still requests and evaluates its modules in its own fresh module cache.
//  FX_F13=a  fewer round trips: at a file's start (a new worker state object) the worker asks the main process once
//            for every served entry newer than the last one it holds (vitest_config_f13.mjs); a module request whose
//            key (transform mode + id) is held is answered from that entry (the same id, the same transformed code
//            the main process served); any other request goes over the usual fetchModule rpc.
//  FX_F13=b  a compile cache: runModule compiles the same wrapper vite-node compiles, with V8 cached data keyed by the
//            sha256 of that source (in memory, for the worker process); evaluation runs as before, per file.
// Counters go to FX_F13_DIR/w-<pid>.json at exit.
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import vm from 'node:vm';
import crypto from 'node:crypto';
import { pathToFileURL } from 'node:url';

const MODE = process.env.FX_F13;
const CLIENT = process.env.FX_VN_CLIENT;
const SOCK = process.env.FX_F13_SOCK;
const DIR = process.env.FX_F13_DIR;
if (MODE && CLIENT && fs.existsSync(CLIENT)) {
  const st = { mode: MODE, syncs: 0, sync_ms: 0, sync_entries: 0, local: 0, rpc: 0, cc_hit: 0, cc_miss: 0, cc_rejected: 0,
    hash_ms: 0, local_ids_changed: [], fixture: [] };
  // the pool kills its workers at the end (no 'exit' event there): the counters are also written every second
  const write = () => {
    if (!DIR) return;
    st.local_ids_changed = st.local_ids_changed.slice(0, 50);
    try { fs.writeFileSync(path.join(DIR, `w-${process.pid}.json`), JSON.stringify(st)); } catch {}
  };
  if (DIR) { process.on('exit', write); setInterval(write, 1000).unref(); }
  const { ViteNodeRunner } = await import(pathToFileURL(CLIENT).href);
  const P = ViteNodeRunner.prototype;
  if (MODE === 'a') {
    const held = new Map();   // key -> {hash, result}
    let since = 0;
    let lastState = null;
    let syncing = null;
    const sync = () => new Promise((resolve) => {
      const t0 = performance.now();
      const q = http.request({ socketPath: SOCK, path: `/batch?since=${since}`, method: 'GET' }, (res) => {
        const chunks = [];
        res.on('data', (c) => chunks.push(c));
        res.on('end', () => {
          try {
            const b = JSON.parse(Buffer.concat(chunks).toString('utf8'));
            for (const [k, , hash, result] of b.entries) {
              const cur = held.get(k);
              if (cur && cur.hash !== hash) st.local_ids_changed.push(k.split('\0')[1]);
              held.set(k, { hash, result });
            }
            since = b.seq;
            st.sync_entries += b.entries.length;
          } catch (e) { /* no entries: every request goes over rpc */ }
          st.syncs++; st.sync_ms += performance.now() - t0;
          resolve();
        });
      });
      q.on('error', () => { st.syncs++; resolve(); });
      q.end();
    });
    const origDirect = P.directRequest;
    P.directRequest = async function (id, fsPath, callstack) {
      const ws = globalThis.__vitest_worker__;
      const cur = ws ? (ws.filepath || ws) : null;
      if (cur && cur !== lastState) {   // a new file (Vitest resets the module cache, then sets filepath): one batch
        lastState = cur;                 // for everything the main process has served so far
        syncing = sync();
      }
      if (syncing) await syncing;
      if (!this.__fx13 && this.options && typeof this.options.fetchModule === 'function') {
        const f = this.options.fetchModule;
        this.options.fetchModule = async (mid) => {
          const w = globalThis.__vitest_worker__;
          const mode = (w && w.environment && w.environment.transformMode) || 'ssr';
          const h = held.get(mode + '\0' + mid);
          if (process.env.FX_F13_FIXTURE) { st.fixture.push([mid, h ? 'local ' + h.hash.slice(0, 12) : 'rpc']); write(); }
          if (h) { st.local++; return h.result; }
          st.rpc++;
          return f(mid);
        };
        this.__fx13 = true;
      }
      return origDirect.call(this, id, fsPath, callstack);
    };
  }
  if (MODE === 'b') {
    const cache = new Map();   // sha256(source) -> cached data
    P.runModule = async function (context, transformed) {
      const codeDefinition = `'use strict';async (${Object.keys(context).join(',')})=>{{`;
      const code = `${codeDefinition}${transformed}\n}}`;
      const t0 = performance.now();
      const key = crypto.createHash('sha256').update(code).digest('hex');
      st.hash_ms += performance.now() - t0;
      const cachedData = cache.get(key);
      const script = new vm.Script(code, { filename: context.__filename, lineOffset: 0, columnOffset: -codeDefinition.length,
        cachedData });
      if (cachedData) { if (script.cachedDataRejected) st.cc_rejected++; else st.cc_hit++; } else st.cc_miss++;
      if (String(context.__filename).includes('.fx13')) { st.fixture.push([context.__filename, key.slice(0, 12), cachedData ? 'cache hit' : 'compiled anew']); write(); }
      const fn = script.runInThisContext();
      const p = fn(...Object.values(context));
      if (!cachedData || script.cachedDataRejected) { try { cache.set(key, script.createCachedData()); } catch {} }
      await p;
    };
  }
}
