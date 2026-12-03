// light-measure: Vitest isolation detector (amendment A2 point 6). Run with node in the app's working directory:
//   LM_APP_CONFIG=<app config or empty> node vitest_detect.mjs <out.json>
// Calls vitest_config.mjs's default export with {command: 'serve', mode: 'test'} and writes, for the top config and
// each project (inline `test.projects` entries; for 3.x also a vitest.workspace.{ts,mts,js,mjs,json} file), the
// fields the isolation and lanes rules read: isolate, pool, poolOptions.<pool>.{isolate,singleFork,singleThread},
// browser.enabled, typecheck.enabled. The decision is made by formulas.vitest_isolation() in Python.
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import wrapper, { resolveVite } from './vitest_config.mjs';

const out = process.argv[2];
const cwd = process.cwd();
const req = createRequire(path.join(cwd, 'package.json'));
const res = { cwd, projects: null, errors: [] };

function pick(test) {
  test = test || {};
  const po = {};
  for (const [k, v] of Object.entries(test.poolOptions || {})) {
    po[k] = { isolate: v && v.isolate, singleFork: v && v.singleFork, singleThread: v && v.singleThread };
  }
  return { isolate: test.isolate, pool: test.pool, poolOptions: po,
           browser: { enabled: !!(test.browser && test.browser.enabled) },
           typecheck: { enabled: !!(test.typecheck && test.typecheck.enabled) } };
}

function globDirs(pattern, base) {
  // `packages/*`-style entries: expand the last `*` segment to matching directories (enough for workspace globs)
  const parts = pattern.split('/');
  let dirs = [base];
  for (const p of parts) {
    const next = [];
    for (const d of dirs) {
      if (p.includes('*')) {
        const re = new RegExp('^' + p.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*') + '$');
        let ents = [];
        try { ents = fs.readdirSync(d, { withFileTypes: true }); } catch { ents = []; }
        for (const e of ents) if (re.test(e.name) && (e.isDirectory() || e.isFile())) next.push(path.join(d, e.name));
      } else next.push(path.join(d, p));
    }
    dirs = next;
  }
  return dirs.filter((d) => fs.existsSync(d));
}

const CONFIG_NAMES = ['vitest.config.ts', 'vitest.config.mts', 'vitest.config.js', 'vitest.config.mjs', 'vitest.config.cjs',
  'vite.config.ts', 'vite.config.mts', 'vite.config.js', 'vite.config.mjs', 'vite.config.cjs'];

async function loadEntry(vite, entry, base) {
  let file = path.resolve(base, entry);
  if (fs.existsSync(file) && fs.statSync(file).isDirectory()) {
    const name = CONFIG_NAMES.find((n) => fs.existsSync(path.join(file, n)));
    if (!name) return { test: {} };              // a project directory without a config: defaults
    file = path.join(file, name);
  }
  const loaded = await vite.loadConfigFromFile({ command: 'serve', mode: 'test' }, file);
  if (!loaded) throw new Error('not loaded: ' + file);
  return loaded.config || {};
}

async function projectsOf(entries, base, vite) {
  const out = [];
  for (const e of entries) {
    if (typeof e === 'string') {
      const paths = e.includes('*') ? globDirs(e, base) : [e];
      for (const p of paths) out.push({ test: pick((await loadEntry(vite, p, base)).test) });
    } else if (typeof e === 'function') {
      out.push({ test: pick(((await e({ command: "serve", mode: "test" })) || {}).test) });
    } else {
      out.push({ test: pick((e || {}).test) });
    }
  }
  return out;
}

try {
  const vpkg = JSON.parse(fs.readFileSync(req.resolve('vitest/package.json'), 'utf8'));
  res.vitest = vpkg.version;
  res.major = Number(vpkg.version.split('.')[0]);
  const cfg = await wrapper({ command: 'serve', mode: 'test' });
  res.test = pick(cfg.test);
  const vite = await import(pathToFileURL(resolveVite(req)).href);
  const base = cfg.root ? path.resolve(cwd, cfg.root) : cwd;
  try {
    let entries = null;
    if (Array.isArray(cfg.test && cfg.test.projects)) entries = cfg.test.projects;
    else if (res.major < 4) {
      const ws = ['ts', 'mts', 'js', 'mjs', 'json'].map((x) => path.join(base, `vitest.workspace.${x}`)).find((p) => fs.existsSync(p));
      if (ws) {
        res.workspace = ws;
        if (ws.endsWith('.json')) entries = JSON.parse(fs.readFileSync(ws, 'utf8'));
        else {
          const mod = await vite.loadConfigFromFile({ command: 'serve', mode: 'test' }, ws);
          entries = mod && mod.config;
          if (!Array.isArray(entries)) entries = (await import(pathToFileURL(ws).href)).default;
        }
      }
    }
    if (entries) res.projects = await projectsOf(entries, base, vite);
  } catch (e) {
    res.projects = 'unreadable';
    res.errors.push(String(e && e.message || e).slice(0, 300));
  }
} catch (e) {
  res.errors.push(String(e && e.message || e).slice(0, 300));
}
fs.writeFileSync(out, JSON.stringify(res, null, 1));
