# patch_vitest4.py ROOT VITEST_PKG : patch_vitest.py's holds ported to Vitest 4.1 and 5.x (provability scan, point 7.2).
# Vitest 4 replaced tinypool with its own Pool (one PoolRunner per task; an isolated task gets a fresh fork that is
# stopped after the task), and Vitest 5 bundles @vitest/runner into its own chunks. The order of events is kept as in
# patch_vitest.py:
# - the main hold, in createPool's executeTests (the runner main), for the per-file arm only (every task holds one file
#   and is isolated: `--pool=forks --isolate --no-file-parallelism` gives maxWorkers 1 and one task per file): before
#   the first start marker the main writes the serial order (sharded and sorted by Vitest's sequencer) to
#   /run/fenvix/out/order and its pid to /run/fenvix/main, then the pre hold (after globalSetup and provide); after the
#   ack it reads /run/fenvix/keys and /run/fenvix/lane and runs the lane's files one at a time: stat start-<key>, run,
#   stat end-<key>, write the worker pids, hold <key>, block on the ack. Other files are skipped (no marker, no outcome).
#   Any other shape of tasks (a shared runner, several files per task) runs unpatched.
# - the reset hold, in the worker's runner, after the first test's beforeEach hooks and before its body, once per
#   process: "R <key>" on the hold FIFO, block on /run/fenvix/rack.
# Worker pids come from /proc (the main's child processes): the Pool keeps no list of them. FP-1's handed hash uses the
# task's env (minus VITEST_POOL_ID and VITEST_WORKER_ID) and its provided context. R10-3: reads by path.
# Files are found by content under ROOT + VITEST_PKG (dist/chunks) and its sibling @vitest/runner (Vitest 4).
import glob, os, re, sys
root, pkg = sys.argv[1], sys.argv[2]
P = root + pkg
HOLD = r'''
globalThis.__fenvixHold = async (files, task0, run) => {
  const fs = process.getBuiltinModule('node:fs'), crypto = process.getBuiltinModule('node:crypto'), C = '/run/fenvix';
  const rd = (p) => { const fd = fs.openSync(p, 'r'), b = Buffer.alloc(1 << 22); let n = 0, k; while ((k = fs.readSync(fd, b, n, b.length - n)) > 0) n += k; fs.closeSync(fd); return b.subarray(0, n).toString(); };
  const pids = () => { try { return fs.readdirSync('/proc/self/task').map((t) => { try { return rd('/proc/self/task/' + t + '/children').trim(); } catch { return ''; } }).filter(Boolean).join(' '); } catch { return ''; } };
  const hold = (id) => { fs.writeFileSync(C + '/workers', pids()); fs.writeFileSync(C + '/hold', id + '\n'); rd(C + '/ack'); };
  const handed = (key) => { const e = { ...(task0.env || {}) }; delete e.VITEST_POOL_ID; delete e.VITEST_WORKER_ID;
    fs.writeFileSync(C + '/out/_handed-' + key, crypto.createHash('sha256').update(JSON.stringify([Object.entries(e).sort(), task0.context.providedContext])).digest('hex') + '\n'); };
  const st = (globalThis.__fenvixState ??= { pre: false, mine: null, keys: {} });
  if (!st.pre) {
    fs.writeFileSync(C + '/out/order', JSON.stringify(files));   /* newline-path fix: a JSON array, a file name may hold a newline */ fs.writeFileSync(C + '/main', String(process.pid));
    handed('pre'); hold('pre'); st.pre = true;
    st.keys = JSON.parse(rd(C + '/keys'));
    try { st.mine = new Set(rd(C + '/lane').split('\n').filter(Boolean)); } catch { st.mine = null; }
  }
  for (const f of files) {
    if (st.mine && !st.mine.has(f)) continue;
    const k = st.keys[f];
    handed(k);
    try { fs.statSync(C + '/m/start-' + k); } catch {}
    try { await run(f); } finally {
      try { fs.statSync(C + '/m/end-' + k); } catch {}
      hold(k);
    }
  }
};
'''
RHOLD = r'''
const __fenvixResetHold = (test) => {
  if (globalThis.__fenvixResetDone) return; globalThis.__fenvixResetDone = true;
  const fs = process.getBuiltinModule('node:fs'), C = '/run/fenvix';
  const rd = (p) => { const fd = fs.openSync(p, 'r'), b = Buffer.alloc(1 << 22); let n = 0, k; while ((k = fs.readSync(fd, b, n, b.length - n)) > 0) n += k; fs.closeSync(fd); return b.subarray(0, n).toString(); };
  let keys; try { keys = JSON.parse(rd(C + '/keys')); } catch { return; }
  const k = keys[test.file && test.file.filepath]; if (!k) return;
  fs.writeFileSync(C + '/hold', 'R ' + k + '\n'); rd(C + '/rack');
};
'''
DISPATCH = re.compile(r'''(?P<ind>[ \t]*)const promises = tasks\.map\(async \(task\) => \{
\s*if \(ctx\.isCancelling\) return ctx\.state\.cancelFiles\(task\.context\.files, task\.project\);
\s*try \{
\s*await pool\.run\(task, method\);
\s*\} catch \(error\) \{
(?:\s*//[^\n]*\n)?\s*if \(ctx\.isCancelling && error instanceof Error && error\.message === "Cancelled"\) ctx\.state\.cancelFiles\(task\.context\.files, task\.project\);
\s*else throw error;
\s*\}
\s*\}\);''')
done = []
for f in sorted(glob.glob(P + '/dist/chunks/*.js') + glob.glob(P + '/dist/*.js')):
    s = open(f).read()
    if '__fenvixHold' in s: done.append('main (already) ' + f); continue
    m = DISPATCH.search(s)
    if not m or 'async function executeTests(method, specs, invalidates)' not in s: continue
    ind = m.group('ind')
    new = (ind + 'const promises = [];\n' + ind +
           'if (method === "run" && tasks.length && tasks.every((t) => t.context.files.length === 1 && t.isolate !== false)) {\n' + ind +
           '\tconst byFile = new Map(tasks.map((t) => [t.context.files[0].filepath, t]));\n' + ind +
           '\tpromises.push(globalThis.__fenvixHold(tasks.map((t) => t.context.files[0].filepath), tasks[0], async (one) => {\n' + ind +
           '\t\tconst task = byFile.get(one);\n' + ind +
           '\t\tif (ctx.isCancelling) return ctx.state.cancelFiles(task.context.files, task.project);\n' + ind +
           '\t\ttry { await pool.run(task, method); } catch (error) { results.push({ status: "rejected", reason: error }); }\n' + ind +
           '\t}));\n' + ind + '} else promises.push(...' + m.group(0).strip()[len('const promises = '):-1] + ');')
    s = s[:m.start()] + new + s[m.end():]
    s = s.replace('function createPool(ctx) {', HOLD + '\nfunction createPool(ctx) {', 1)
    assert '__fenvixHold = async' in s, 'createPool not found in ' + f
    open(f, 'w').write(s); done.append('main ' + f)
runner_files = glob.glob(P + '/dist/chunks/*.js') + glob.glob(P + '/dist/*.js')
sib = os.path.join(os.path.dirname(os.path.realpath(P)), '@vitest', 'runner', 'dist')
runner_files += glob.glob(sib + '/*.js')
BE = re.compile(r'^(?P<ind>[ \t]*)(?:beforeEachCleanups = )?await \$\("test\.beforeEach", \(\) => callSuiteHook\(suite, test, "beforeEach", runner, \[test\.context, suite\](?:, beforeEachCleanups)?\)\);\n', re.M)
for f in sorted(set(runner_files)):
    s = open(f).read()
    if '__fenvixResetHold' in s: done.append('runner (already) ' + f); continue
    m = BE.search(s)
    if not m or 'async function callSuiteHook(' not in s: continue
    s = s[:m.end()] + m.group('ind') + '__fenvixResetHold(test);\n' + s[m.end():]
    s = s.replace('async function callSuiteHook(', RHOLD + '\nasync function callSuiteHook(', 1)
    open(f, 'w').write(s); done.append('runner ' + f)
print('\n'.join(done))
if not any(d.startswith('main') for d in done) or not any(d.startswith('runner') for d in done):
    print('patch incomplete'); sys.exit(1)
