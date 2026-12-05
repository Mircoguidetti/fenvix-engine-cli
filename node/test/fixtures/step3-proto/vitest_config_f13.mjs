// light_f F-13 config wrapper (harness code, a measurement of speed step 3 prototypes; nothing ships from it).
// light-measure's wrapper plus, in the main process:
//  FX_F13=a  (fewer round trips) every result vite-node's server gives a worker (fetchResult: same ids, same
//            transformed code) is recorded with a sha256 of its content and a sequence number that grows when a key
//            is first served or its content changes. A unix-socket endpoint (FX_F13_SOCK) answers a worker's
//            "since <seq>" with every entry newer than that, in one response: one round trip per file instead of one
//            per module. The worker serves its module requests from those entries (vn_f13_hook.mjs).
//  FX_F13_FIXTURE=<dir>  the must-fail fixture's main side: when <dir>/request exists, <dir>/mod.ts is rewritten
//            (VALUE 'one' -> 'two'), the module is invalidated in Vite's module graph, and <dir>/ack is written.
import fs from 'node:fs';
import http from 'node:http';
import crypto from 'node:crypto';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
const base = async () => (await import(pathToFileURL(process.env.LM_APP_CONFIG).href)).default;

const MODE = process.env.FX_F13;
const SOCK = process.env.FX_F13_SOCK;
const FIX = process.env.FX_F13_FIXTURE;
const STATS = process.env.FX_F13_DIR;

async function serverClass(appPath) {
  const req = createRequire(appPath);
  const vreq = createRequire(req.resolve('vitest/package.json'));
  const pj = vreq.resolve('vite-node/package.json');
  const meta = JSON.parse(fs.readFileSync(pj, 'utf8'));
  let ent = meta.exports['./server'];
  if (typeof ent === 'object') ent = ent.import || ent.default;
  if (typeof ent === 'object') ent = ent.default;
  return (await import(pathToFileURL(fs.realpathSync(path.join(path.dirname(pj), ent))).href)).ViteNodeServer;
}

async function setup(appPath) {
  const S = await serverClass(appPath);
  const P = S.prototype;
  if (P.__fx13) return;
  P.__fx13 = true;
  const entries = new Map();   // key -> {seq, hash, result}
  let seq = 0;
  const stats = { recorded: 0, changed: 0, batches: 0, batch_entries: 0, batch_bytes: 0, changed_keys: [] };
  let server = null;
  let vn = null;
  const orig = P.fetchResult;
  P.fetchResult = async function (id, mode) {
    server = server || this.server;
    vn = vn || this;
    const r = await orig.call(this, id, mode);
    if (MODE === 'a') {
      const key = mode + '\0' + id;
      const body = r && (r.externalize ? 'ext:' + r.externalize : 'code:' + (r.code ?? ''));
      const hash = crypto.createHash('sha256').update(body).digest('hex');
      const cur = entries.get(key);
      if (!cur || cur.hash !== hash) {
        if (cur) { stats.changed++; stats.changed_keys.push(id); }
        entries.set(key, { seq: ++seq, hash, result: r.externalize ? { externalize: r.externalize } : { code: r.code } });
        stats.recorded++;
      }
    }
    return r;
  };
  if (MODE === 'a' && SOCK) {
    try { fs.unlinkSync(SOCK); } catch {}
    const srv = http.createServer(async (q, s) => {
      // every held entry is asked of vite-node's own fetchResult again first: a module Vite invalidated is
      // transformed anew there and its entry changes (new hash, new seq), so the batch is what a per-module rpc
      // would answer now
      const t0 = performance.now();
      if (vn) await Promise.all([...entries.keys()].map((k) => { const [m, id] = k.split('\0'); return P.fetchResult.call(vn, id, m).catch(() => {}); }));
      stats.revalidate_ms = (stats.revalidate_ms || 0) + performance.now() - t0;
      const since = Number(new URL(q.url, 'http://x').searchParams.get('since') || 0);
      const out = [];
      for (const [k, v] of entries) if (v.seq > since) out.push([k, v.seq, v.hash, v.result]);
      const body = JSON.stringify({ seq, entries: out });
      stats.batches++; stats.batch_entries += out.length; stats.batch_bytes += body.length;
      s.writeHead(200, { 'content-type': 'application/json' });
      s.end(body);
    });
    srv.listen(SOCK);
    srv.unref();
  }
  if (FIX) {
    const t = setInterval(() => {
      if (!server || !fs.existsSync(path.join(FIX, 'request')) || fs.existsSync(path.join(FIX, 'ack'))) return;
      const act = process.env.FX_ACTION || 'rewrite';
      const f = path.join(FIX, act !== 'rewrite' ? 'gone.ts' : 'mod.ts');
      const mods = [...(server.moduleGraph.getModulesByFile(f) || [])];
      if (act === 'delete') fs.unlinkSync(f); else if (act === 'break') fs.writeFileSync(f, 'export const G: string = ;;; (\n'); else fs.writeFileSync(f, fs.readFileSync(f, 'utf8').replace("'one'", "'two'"));
      for (const m of mods) server.moduleGraph.invalidateModule(m, new Set(), Date.now());
      fs.writeFileSync(path.join(FIX, 'ack'), 'ok');
    }, 20);
    t.unref();
  }
  if (STATS) process.on('exit', () => {
    stats.changed_keys = stats.changed_keys.slice(0, 50);
    fs.writeFileSync(path.join(STATS, `main-${process.pid}.json`), JSON.stringify({ ...stats, entries: entries.size, seq }));
  });
}

export default async function (env) {
  if ((MODE || FIX) && process.env.LM_APP_CONFIG) await setup(process.env.LM_APP_CONFIG);
  return base(env);
}
