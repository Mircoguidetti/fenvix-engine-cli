// light_f F-10 worker hook (harness code, a measurement; loaded with NODE_OPTIONS=--import only on the profile run).
// Times every module vite-node's runner loads in a Vitest worker, per module:
//   rpc    the worker's fetchModule call (the round trip to the main process; serving is timed there by
//          vitest_config_f3.mjs)
//   eval   runModule (the module's own top-level code), exclusive of the nested module requests made inside it
//   ext    interopedImport of an externalized module (Node's own import of a dependency; Node caches it per process)
//   incl   the whole directRequest
// Written to FX_VNW_DIR/w-<pid>.jsonl as {id, s, rpc, eval, ext, incl, file}. The app, its config and the runner's
// per-file setup are not changed.
import fs from 'node:fs';
import path from 'node:path';
import { AsyncLocalStorage } from 'node:async_hooks';
import { pathToFileURL } from 'node:url';

const DIR = process.env.FX_VNW_DIR;
const CLIENT = process.env.FX_VN_CLIENT;
if (DIR && CLIENT && fs.existsSync(CLIENT)) {
  const out = path.join(DIR, `w-${process.pid}.jsonl`);
  const buf = [];
  const flush = () => { if (buf.length) { fs.appendFileSync(out, buf.join('\n') + '\n'); buf.length = 0; } };
  process.on('exit', flush);
  setInterval(flush, 3000).unref();
  const now = () => performance.timeOrigin + performance.now();
  const als = new AsyncLocalStorage();
  const { ViteNodeRunner } = await import(pathToFileURL(CLIENT).href);
  const P = ViteNodeRunner.prototype;
  const origDirect = P.directRequest;
  const origRun = P.runModule;
  const origExt = P.interopedImport;
  P.directRequest = async function (id, fsPath, callstack) {
    if (!this.__fxWrapped && this.options && typeof this.options.fetchModule === 'function') {
      const f = this.options.fetchModule;
      this.options.fetchModule = async (mid) => {
        const t0 = now();
        try { return await f(mid); } finally { const fr = als.getStore(); if (fr) fr.rpc += now() - t0; }
      };
      this.__fxWrapped = true;
    }
    const parent = als.getStore();
    const fr = { id: fsPath || id, s: now(), rpc: 0, evalIncl: 0, child: 0, childInEval: 0, ext: 0, inEval: false };
    try {
      return await als.run(fr, () => origDirect.call(this, id, fsPath, callstack));
    } finally {
      const incl = now() - fr.s;
      if (parent) { parent.child += incl; if (parent.inEval) parent.childInEval += incl; }
      const st = globalThis.__vitest_worker__;
      buf.push(JSON.stringify({ id: fr.id, s: fr.s, rpc: fr.rpc, eval: fr.evalIncl - fr.childInEval, ext: fr.ext, incl,
        file: st && st.filepath ? st.filepath : null }));
      if (buf.length > 3000) flush();
    }
  };
  P.runModule = async function (context, transformed) {
    const fr = als.getStore();
    const t0 = now();
    if (fr) fr.inEval = true;
    try { return await origRun.call(this, context, transformed); } finally {
      if (fr) { fr.evalIncl += now() - t0; fr.inEval = false; }
    }
  };
  P.interopedImport = async function (p) {
    const fr = als.getStore();
    const t0 = now();
    try { return await origExt.call(this, p); } finally { if (fr) fr.ext += now() - t0; }
  };
}
