// light-measure Vitest config wrapper (harness code).
// Loads the app's own Vitest config (path in LM_APP_CONFIG) with the app's
// own Vite, and puts a harness globalSetup entry before and after the app's
// own globalSetup entries. Each harness entry writes a timestamp to
// LM_GS_OUT; end - start = the app's globalSetup time (in-runner database
// setup column, L3). With no LM_APP_CONFIG the wrapper only adds the two
// entries (an app with no config file).
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { readFileSync } from 'node:fs';

const HERE = path.dirname(new URL(import.meta.url).pathname);
const START = path.join(HERE, 'vitest_gs_start.mjs');
const END = path.join(HERE, 'vitest_gs_end.mjs');

// the app's own Vite: from the app config's directory, else through the app's vitest (pnpm keeps vite only as a
// dependency of vitest, not reachable from the app directory). Returns the package's ESM entry (exports '.' import):
// require.resolve gives the CJS entry, and Vite 5's CJS build has no loadConfigFromFile.
export function resolveVite(req) {
  let pj;
  try { pj = req.resolve('vite/package.json'); } catch (e) {
    pj = createRequire(req.resolve('vitest/package.json')).resolve('vite/package.json');
  }
  const meta = JSON.parse(readFileSync(pj, 'utf8'));
  let ent = meta.exports && meta.exports['.'];
  if (ent && typeof ent === 'object') ent = ent.import || ent.default;
  if (ent && typeof ent === 'object') ent = ent.default;
  return path.join(path.dirname(pj), ent || meta.module || meta.main);
}

function arr(x) { return x == null ? [] : (Array.isArray(x) ? x : [x]); }

export default async function (env) {
  const appPath = process.env.LM_APP_CONFIG;
  let cfg = {};
  if (appPath) {
    const req = createRequire(appPath);
    const vite = await import(pathToFileURL(resolveVite(req)).href);
    const loaded = await vite.loadConfigFromFile({ command: 'serve', mode: (env && env.mode) || 'test', ...(env || {}) }, appPath);
    cfg = (loaded && loaded.config) || {};
  }
  const root = cfg.root ? path.resolve(path.dirname(appPath || process.cwd()), cfg.root) : process.cwd();
  const test = { ...(cfg.test || {}) };
  const own = arr(test.globalSetup).map((p) => (typeof p === 'string' && !path.isAbsolute(p) ? path.resolve(root, p) : p));
  test.globalSetup = [START, ...own, END];
  return { ...cfg, test };
}
