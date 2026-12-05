// light_f F-3 config wrapper (harness code, a measurement; F-3: measure only, nothing is built from it).
// light-measure's wrapper (app config + its globalSetup timing entries) plus one timing patch in the main process:
// vite-node's server methods that serve a worker's module request (_fetchModule: every module a test file's worker
// imports, cached or not) and that transform a module (_transformRequest: a cache miss) write start/end times to
// FX_VN_OUT (JSONL, epoch ms). The app's config, the runner and its per-file setup are not changed.
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import base from '../light_measure/vitest_config.mjs';

const OUT = process.env.FX_VN_OUT;
const buf = [];
const flush = () => { if (OUT && buf.length) { fs.appendFileSync(OUT, buf.join('\n') + '\n'); buf.length = 0; } };
const now = () => performance.timeOrigin + performance.now();

async function patch(appPath) {
  const req = createRequire(appPath);
  const vreq = createRequire(req.resolve('vitest/package.json'));
  const pj = vreq.resolve('vite-node/package.json');
  const meta = JSON.parse(fs.readFileSync(pj, 'utf8'));
  let ent = meta.exports['./server'];
  if (typeof ent === 'object') ent = ent.import || ent.default;
  if (typeof ent === 'object') ent = ent.default;
  const file = fs.realpathSync(path.join(path.dirname(pj), ent));
  const { ViteNodeServer } = await import(pathToFileURL(file).href);
  const P = ViteNodeServer.prototype;
  if (P.__fx) return;
  P.__fx = true;
  for (const [name, kind] of [['_fetchModule', 'fetch'], ['_transformRequest', 'transform']]) {
    const orig = P[name];
    P[name] = async function (id, ...rest) {
      const t0 = now();
      try { return await orig.call(this, id, ...rest); } finally {
        buf.push(JSON.stringify({ k: kind, id, s: t0, e: now() }));
        if (buf.length > 2000) flush();
      }
    };
  }
  process.on('exit', flush);
  setInterval(flush, 5000).unref();
}

export default async function (env) {
  if (OUT && process.env.LM_APP_CONFIG) await patch(process.env.LM_APP_CONFIG);
  return base(env);
}
