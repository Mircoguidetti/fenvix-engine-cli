// vrun.mjs: the step-0 prototype's Vitest runner plugin (smallest version of M0 part D's observable order).
// Used in place of `vitest` in the step's own command: `node vrun.mjs run <the step's vitest arguments>`.
//  - the files are the run's own selection (the step's --shard included), in serial order = sorted by path relative to
//    the root (the engine's order, node/src/vitest/cli.js DetSequencer);
//  - one worker, each file in a fresh fork of its own (singleFork overridden, as --det-workers does: cli.js P2 C3);
//  - in the runner main, around each file's dispatch: stat /run/fenvix/m/start-<id>, run the file, wait for its
//    fork to exit, stat /run/fenvix/m/end-<id>, write <id> to the hold FIFO and block until the ack;
//  - the pre hold after the prelude (globalSetup) and before the first start marker; after its ack, the files not in
//    /run/fenvix/lane are skipped (no marker, no hold, no outcome); no lane file means every file;
//  - with no /run/fenvix directory (the serial arms) it runs the same way with no markers and no holds;
//  - R10-3: the hold code opens, reads/writes and closes by path (no fstat on an fd).
//  - FENVIX_IDS=<path>: writes "<id> <file>" lines (the id map) and exits before running anything.
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

const root = process.cwd();
const req = createRequire(path.join(root, 'noop.js'));
const vdir = path.dirname(fs.realpathSync(req.resolve('vitest/package.json')));
const api = await import(pathToFileURL(path.join(vdir, 'dist/node.js')).href);
const E = '/run/fenvix';
const held = fs.existsSync(E + '/hold');
function stat(p) { try { fs.statSync(p); } catch {} }
function rd(p) { const fd = fs.openSync(p, 'r'); const b = Buffer.alloc(65536); const n = fs.readSync(fd, b, 0, b.length, null); fs.closeSync(fd); return b.subarray(0, n).toString(); }
function wr(p, s) { const fd = fs.openSync(p, 'w'); fs.writeSync(fd, s); fs.closeSync(fd); }
function children() {   // the runner main's live child processes (its pool workers)
  const out = [];
  try { for (const t of fs.readdirSync('/proc/self/task')) { for (const c of fs.readFileSync(`/proc/self/task/${t}/children`, 'utf8').split(/\s+/)) if (c) out.push(c); } } catch {}
  return out;
}
async function settle() { for (let i = 0; i < 500 && children().length; i++) await new Promise((r) => setTimeout(r, 10)); }
function chain() {   // this process and its ancestors up to the lane init: the runner command's own process chain
  const out = []; let p = String(process.pid);
  for (let i = 0; i < 20 && p && p !== '0' && p !== '1'; i++) {
    out.push(p);
    try { const st = fs.readFileSync(`/proc/${p}/stat`, 'utf8'); p = st.slice(st.lastIndexOf(')') + 2).split(' ')[1]; } catch { break; }
  }
  return out;
}
const CHAIN = held ? chain() : [];
function hold(id) {
  // the pool's worker pids at this hold, and the runner command's process chain (lanelist.py leaves them out)
  wr(E + '/workers', [...children(), ...CHAIN].join('\n'));
  wr(E + '/hold', id + '\n');
  return rd(E + '/ack');
}
class PathSequencer extends api.BaseSequencer {
  async sort(files) { return [...files].sort((a, b) => (rel(a) < rel(b) ? -1 : rel(a) > rel(b) ? 1 : 0)); }
}
// FP-1 (third trigger): a hash of what the runner main hands a file: the worker environment and the provided context,
// minus VITEST_POOL_ID and VITEST_WORKER_ID; written to /run/fenvix/out/ctx-<id> at the pre hold and each file start.
import crypto from 'node:crypto';
function handed(id) {
  if (!held) return;
  const env = { ...process.env, ...(ctx.config.env || {}) }; delete env.VITEST_POOL_ID; delete env.VITEST_WORKER_ID;
  let provided = null;
  try { provided = (ctx.projects || []).map((p) => (p.getProvidedContext ? p.getProvidedContext() : null)); } catch (e) { provided = 'unreadable: ' + e.message; }
  const h = crypto.createHash('sha256').update(JSON.stringify([Object.keys(env).sort().map((k) => [k, env[k]]), provided])).digest('hex');
  wr(`${E}/out/ctx-${id}`, h + '\n');
}
const rel = (s) => path.relative(root, Array.isArray(s) ? s[1] : (s.moduleId ?? s.filepath));
const args = process.argv[2] === 'run' ? process.argv.slice(3) : process.argv.slice(2);
const parsed = api.parseCLI(['vitest', 'run', ...args]);
const options = { ...(parsed.options || {}), run: true, watch: false, fileParallelism: false, maxWorkers: 1, minWorkers: 0,
  sequence: { ...((parsed.options || {}).sequence || {}), shuffle: false, sequencer: PathSequencer } };
process.env.TEST = 'true'; process.env.VITEST = 'true'; process.env.NODE_ENV ??= 'test';
const ctx = await api.createVitest('test', options, undefined, { cliFilters: parsed.filter || [] });
for (const c of [ctx.config, ...(ctx.projects || []).map((p) => p.config)]) {
  if (!c) continue;
  c.fileParallelism = false; c.maxWorkers = 1; c.minWorkers = 0;
  c.poolOptions ??= {};
  for (const k of ['forks', 'threads']) { c.poolOptions[k] = { ...(c.poolOptions[k] || {}), singleFork: false, singleThread: false, maxForks: 1, minForks: 0, maxThreads: 1, minThreads: 0 }; }
}
// FENVIX_IDS: list only; globalSetup is not run, so the listing never touches the job's database. FP-2's input (the
// resolved reporters) is written next to it.
const BUILTIN = new Set(['default', 'basic', 'verbose', 'dot', 'json', 'junit', 'tap', 'tap-flat', 'hanging-process', 'github-actions', 'blob', 'html', 'tree']);
if (process.env.FENVIX_IDS) {
  for (const c of [ctx.config, ...(ctx.projects || []).map((p) => p.config)]) if (c) c.globalSetup = [];
  const custom = (ctx.config.reporters || []).map((r) => (Array.isArray(r) ? r[0] : r)).filter((r) => typeof r !== 'string' || !BUILTIN.has(r));
  wr(process.env.FENVIX_IDS + '.reporters', JSON.stringify(custom.map(String)) + '\n');
}
let pool;
Object.defineProperty(ctx, 'pool', { configurable: true, get: () => pool, set: (v) => { pool = v && wrap(v); } });
function wrap(p) {
  return { ...p, name: p.name, close: p.close?.bind(p), collectTests: p.collectTests?.bind(p),
    async runTests(specs, inv) {
      const shard = ctx.config.shard;
      const seq = new PathSequencer(ctx);
      let sel = shard ? await seq.shard(specs) : specs;
      sel = await seq.sort(sel);
      const ids = sel.map((s, i) => ['f' + String(i + 1).padStart(3, '0'), s]);
      if (process.env.FENVIX_IDS) { wr(process.env.FENVIX_IDS, ids.map(([id, s]) => `${id} ${rel(s)}`).join('\n') + '\n'); process.exit(0); }
      ctx.config.shard = undefined;   // the selection is made once, above; each call below gets one file
      let lane = null;
      if (held) { handed('pre'); hold('pre'); try { lane = new Set(rd(E + '/lane').split(/\s+/).filter(Boolean)); } catch { lane = null; } }
      try {
        for (const [id, s] of ids) {
          if (lane && !lane.has(id)) continue;
          if (held) { handed(id); stat(`${E}/m/start-${id}`); }
          await p.runTests([s], inv);
          await settle();
          if (held) { stat(`${E}/m/end-${id}`); hold(id); }
        }
      } finally { ctx.config.shard = shard; }
    } };
}
try { await ctx.start(parsed.filter || []); } catch (e) { if (!(e && e.code === 'VITEST_FILES_NOT_FOUND')) throw e; process.exitCode = 1; }
// the runner main's outcome, apart from the files' (plan L1: a prelude or teardown red is reported apart from file reds)
if (held) {
  const files = ctx.state.getFiles();
  const failed = files.filter((f) => f.result?.state === 'fail').length;
  const outside = ctx.state.getUnhandledErrors().length;
  wr(E + '/out/outcome.json', JSON.stringify({ exitCode: process.exitCode ?? 0, failedFiles: failed, unhandledErrors: outside }) + '\n');
}
await ctx.close();
process.exit(process.exitCode ?? 0);
