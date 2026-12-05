# patch_vitest.py ROOT CHUNK : the prototype's hold in the real Vitest runner main (work order part D, the smallest
# version that works, for Vitest 2.1.x with pool 'forks' and singleFork, rekey's config). Applied to the lane's view of
# Vitest's pool chunk (ROOT + CHUNK, so the write lands in the lane's store before snap-0, never on the host).
#
# What changes in the runner main:
# - the singleFork branch dispatches the files one at a time to the same worker (one pool.run per file instead of one
#   for all; isolateWorkers is off for singleFork so the one worker process is kept between files, as in the serial
#   single-task run; it is recycled once before the first file, as Vitest does);
# - around each file, part D's observable order: stat /run/fenvix/m/start-<key>, run the file, stat
#   /run/fenvix/m/end-<key>, write the pool's worker pids to /run/fenvix/workers, write the key to the hold FIFO, block
#   until the engine's ack;
# - the pre hold before the first start marker (after globalSetup and provide); before it the main writes the serial
#   order it computed (sharded and sorted by Vitest's own sequencer) to /run/fenvix/out/order and its pid to
#   /run/fenvix/main; after the ack it reads /run/fenvix/keys (path -> key) and /run/fenvix/lane (the lane's files; no
#   file: every file) and skips the other files (no marker, no hold, no outcome);
# - FP-1 third bullet: at the pre hold and at each file start, a sha256 of the worker environment and of the provided
#   context, minus VITEST_POOL_ID and VITEST_WORKER_ID, to /run/fenvix/out/_handed-<key>.
# R10-3: the hold code opens, reads and closes by path (no readFileSync, no fstat on an fd).
# Method change (trip section 5, M5): the per-file arm (forks, isolate, no singleFork; --no-file-parallelism caps the
# pool at 1) dispatches the same way, one file at a time with the holds; each file gets a fresh fork (isolateWorkers
# stays on), as in serial. M2's reset hold: patch_runner() below (the worker side).
import sys, re
root, chunk = sys.argv[1], sys.argv[2]
RUNNER = sys.argv[3] if len(sys.argv) > 3 else None
p = root + chunk
s = open(p).read()
if '__fenvixHold' in s:
    print('already patched'); sys.exit(0)
HOLD = r'''
globalThis.__fenvixHold = async (files, pool, project, run) => {
  const fs = process.getBuiltinModule('node:fs'), crypto = process.getBuiltinModule('node:crypto'), C = '/run/fenvix';
  const rd = (p) => { const fd = fs.openSync(p, 'r'), b = Buffer.alloc(1 << 22); let n = 0, k; while ((k = fs.readSync(fd, b, n, b.length - n)) > 0) n += k; fs.closeSync(fd); return b.subarray(0, n).toString(); };
  const pids = () => pool.threads.map((w) => w && w.threadId).filter(Boolean).join(' ');
  const hold = (id) => { fs.writeFileSync(C + '/workers', pids()); fs.writeFileSync(C + '/hold', id + '\n'); rd(C + '/ack'); };
  const handed = (key) => { const e = { ...(pool.options.env || {}) }; delete e.VITEST_POOL_ID; delete e.VITEST_WORKER_ID;
    fs.writeFileSync(C + '/out/_handed-' + key, crypto.createHash('sha256').update(JSON.stringify([Object.entries(e).sort(), project.getProvidedContext()])).digest('hex') + '\n'); };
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
# 1. one worker kept across the per-file tasks (forks pool, singleFork only)
fp = s.index('function createForksPool(')
iso_old = '  if (isolated) {\n    options.isolateWorkers = true;\n  }'
i = s.index(iso_old, fp)
s = s[:i] + '  if (isolated && !poolOptions.singleFork) {\n    options.isolateWorkers = true;\n  }' + s[i + len(iso_old):]
# 1b. the per-file arm: no idle worker kept (tinypool's minThreads 0, so it spawns on demand), so each file's fresh fork
#     is born inside that file's window (M4's classification: a pre-spawned fork would be born in the prelude or a gap and
#     count as lane-persistent). Serial runs one fresh fork per file either way; only when the fork starts changes.
cap_old = '''  if (poolOptions.singleFork || !ctx.config.fileParallelism) {
    options.maxThreads = 1;
    options.minThreads = 1;
  }'''
i = s.index(cap_old, fp)
s = s[:i] + cap_old + '''
  if (isolated && !poolOptions.singleFork) {
    options.minThreads = 0;
  }''' + s[i + len(cap_old):]
# 2. the singleFork dispatch, one file at a time with the holds
run_old = re.compile(r'''            const filenames = files2\.map\(\(f\) => f\.file\);
            await runFiles\(
              files2\[0\]\.project,
              getConfig\(files2\[0\]\.project\),
              filenames,
              files2\[0\]\.environment,
              invalidates
            \);''')
m = run_old.search(s, fp)
assert m, 'singleFork dispatch not found'
s = s[:m.start()] + '''            const filenames = files2.map((f) => f.file);
            await globalThis.__fenvixHold(filenames, pool, files2[0].project, (one) => runFiles(
              files2[0].project,
              getConfig(files2[0].project),
              [one],
              files2[0].environment,
              invalidates
            ));''' + s[m.end():]
# 3. the per-file arm: the isolated multiple-forks dispatch, one file at a time with the holds (fresh fork per file)
mf_old = '''        if (isolated) {
          results.push(
            ...await Promise.allSettled(
              files.map(
                ({ file, environment, project }) => runFiles(
                  project,
                  getConfig(project),
                  [file],
                  environment,
                  invalidates
                )
              )
            )
          );
        }'''
i = s.index(mf_old, fp)
s = s[:i] + '''        if (isolated) {
          const byFile = new Map(files.map((x) => [x.file, x]));
          await globalThis.__fenvixHold(files.map((x) => x.file), pool, files[0].project, async (one) => {
            const x = byFile.get(one);
            try { await runFiles(x.project, getConfig(x.project), [one], x.environment, invalidates); }
            catch (e) { results.push({ status: "rejected", reason: e }); }
          });
        }''' + s[i + len(mf_old):]
s = s.replace('function createForksPool(', HOLD + '\nfunction createForksPool(', 1)
open(p, 'w').write(s)
print('patched', p)

# M2's reset hold, in the worker (@vitest/runner): after the first test's beforeEach hooks and before its body, once
# per process (one fresh process per file under M5). It writes "R <key>" to the hold FIFO and blocks on the separate
# ack FIFO /run/fenvix/rack (so the analysis's hold times, the main's acks of /run/fenvix/ack, are unchanged). The key
# comes from /run/fenvix/keys; without that file (no engine) it does nothing. Opens, reads and closes by path (R10-3).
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
if RUNNER:
    rp = root + RUNNER; r = open(rp).read()
    if '__fenvixResetHold' not in r:
        anchor = '''        beforeEachCleanups = await callSuiteHook(
          suite,
          test,
          "beforeEach",
          runner,
          [test.context, suite]
        );
'''
        assert anchor in r, 'beforeEach call not found'
        r = r.replace(anchor, anchor + '        __fenvixResetHold(test);\n', 1)
        r = r.replace('async function callSuiteHook(', RHOLD + '\nasync function callSuiteHook(', 1)
        open(rp, 'w').write(r); print('patched', rp)
