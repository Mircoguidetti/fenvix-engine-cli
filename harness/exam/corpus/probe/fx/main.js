// main.js: a mini runner shaped like Vitest's main process.
// - Serves two modules from its own cache (gen.js, lib/served2.js) and reads /dev/null once (a device, never a module).
// - Keeps one persistent worker and reports its pid to the engine (like a tinypool child).
// - Prelude, like a globalSetup with provide: asks the job-start server on 18555 for a value, hands it to every file.
//   It also starts an in-process, in-memory mock API on 127.0.0.1:4700 (round 3 BLOCKING 1: its state lives in the
//   runner main's heap and crosses files).
// - The prelude also writes a seed file, like a globalSetup that seeds fixtures (IMPORTANT 3: attributed to no file).
// - Hold before the first start marker (round 3 IMPORTANT 3): the engine takes the first file's baseline there.
// - Runs each test file in a fresh child, one at a time (async, so the in-process server answers during a file), with
//   in-band markers and a hold at each file end.
// - Teardown, like a globalSetup teardown: asks 18555 once more after the last file.
// - Round 4 (revision 7, R7-2): the command line is the serial run's (every file, serial order) in every lane. The
//   prelude sees that full list: it writes setup-out/files.json from it (BLOCKING 2's fixture) and hands FILES_N to
//   every file (LATER 1's memory form). After the pre hold the runner skips the files not in the lane's list (the engine's
//   lane assignment): no marker, no hold, no output for a skipped file.
// - Round 5 (revision 8, R8-2): the lane's files are read from /run/fenvix/lane after the pre hold, never from the
//   environment; the prelude writes envkey.txt (V4) and inputs.json (V5) from what it sees of its own process.
// - NODOOR=1 drops the prelude and teardown asks to 18555, so the job is not sent to WJ (the reviewer's harness shape).
// R11-2 (revision 11, round 8 BLOCKING 2): the run-level phase runs once, over every file's reported results, as
// `vitest --merge-reports` does over the lanes' blob reports. FENVIX_MERGE=<dir> runs only that phase: the same
// run-level code (tdm) over every result file in <dir>, then exits with its result. No prelude, no files, no teardown.
const tdm = left => left > 1;   // the run-level check (TDM): red when more than one file reported LEFT
if (process.env.FENVIX_MERGE) { const fs = require('fs'), d = process.env.FENVIX_MERGE; let left = 0;
  for (const n of fs.readdirSync(d).sort()) if (process.env.TDM && fs.readFileSync(d + '/' + n, 'utf8').includes('LEFT')) left++;
  console.log('merged results ' + fs.readdirSync(d).length + (process.env.TDM ? ' reported LEFT ' + left : ''));
  process.exit(process.env.TDM && tdm(left) ? 1 : 0); }
const fs = require('fs'), cp = require('child_process'), net = require('net'), http = require('http');
const served = require('./gen.js'); require('./lib/served2.js'); fs.readFileSync('/dev/null');
const worker = cp.spawn(process.execPath, ['-e', 'setInterval(() => {}, 1e9)'], { stdio: 'ignore' });
fs.writeFileSync('/run/fenvix/workers', String(worker.pid));
const store = {};
const srv = http.createServer((q, r) => { const u = new URL(q.url, 'http://x');
  if (q.method === 'POST') store[u.searchParams.get('k')] = u.searchParams.get('v');
  r.end(JSON.stringify(store[u.searchParams.get('k')] ?? null)); });
const ask = cb => { if (process.env.NODOOR) return cb('na'); const s = net.connect(18555, '127.0.0.1');
  s.on('connect', () => { s.destroy(); cb('online'); }); s.on('error', () => cb('offline')); };
// R10-1 (revision 10): the engine's own code in the runner (the hold, the lane file) makes no fd-relative call (no fstat
// on an fd: readFileSync does one), so nothing of the engine's reads as an any-lookup of the next file.
const rd = p => { const fd = fs.openSync(p, 'r'), b = Buffer.alloc(65536); let n = 0, k; while ((k = fs.readSync(fd, b, n, b.length - n)) > 0) n += k; fs.closeSync(fd); return b.slice(0, n).toString(); };
const hold = id => { fs.writeFileSync('/run/fenvix/hold', id + '\n'); rd('/run/fenvix/ack'); };
// R11-3 (revision 11): the engine (the runner plugin) records what the main hands each file: the worker's environment and
// the provided context (here: the child's env), minus the placement variables (L6, I7), as a hash, at the pre hold and at
// every file start. A hash that differs from the pre hold's sends the job to WJ: the main may have derived it from files
// of other lanes, through no syscall.
const handed = (pre) => ({ ...process.env, SERVED: String(served.v), PRE: pre, FILES_N: String(process.argv.length - 2) });
const hh = (id, e) => { const x = { ...e }; delete x.VITEST_POOL_ID; delete x.VITEST_WORKER_ID;
  fs.writeFileSync('/run/fenvix/out/_handed-' + id, require('crypto').createHash('sha256').update(JSON.stringify(Object.entries(x).sort())).digest('hex') + '\n'); };
const run = (f, pre) => new Promise(res => {
  const env = handed(pre); hh(f, env);
  const c = cp.spawn(process.execPath, [f + '.js'], { cwd: __dirname, env });
  let o = ''; c.stdout.on('data', d => o += d); c.stderr.on('data', d => o += d); c.on('close', () => res(o)); });
srv.listen({ port: 4700, host: '127.0.0.1', reusePort: !!process.env.REUSE }, () => ask(async pre => {
  fs.writeFileSync('/home/runner/r2e2e/setup-out/state.json', 'seeded');
  fs.writeFileSync('/home/runner/r2e2e/setup-out/files.json', JSON.stringify({ count: process.argv.length - 2, e2e: process.argv.includes('E2E') }));
  // round 5 reviewer (V4): a globalSetup that derives a cache key from its environment (as build-cache helpers do)
  fs.writeFileSync('/home/runner/r2e2e/setup-out/envkey.txt', require('crypto').createHash('md5').update(JSON.stringify(Object.entries(process.env).sort())).digest('hex').slice(0, 12));
  // R8-2 premise dimensions (V5): everything else the prelude can see of its own process: argv, cwd, ids, umask,
  // hostname, limits, the engine directory's listing; revision 9: the CPU count, affinity and cgroup (round 6 IMPORTANT 2)
  const lim = fs.readFileSync('/proc/self/limits', 'utf8').split('\n').filter(x => /open files|processes|stack/.test(x)).map(x => x.replace(/\s+/g, ' ')).join(';');
  fs.writeFileSync('/home/runner/r2e2e/setup-out/inputs.json', JSON.stringify({ argv: process.argv.slice(2), cwd: process.cwd(), uid: process.getuid(), gid: process.getgid(), groups: process.getgroups(), umask: process.umask(), host: require('os').hostname(), lim, cpus: require('os').availableParallelism(), affinity: (fs.readFileSync('/proc/self/status', 'utf8').match(/Cpus_allowed_list:\s*(\S+)/) || [])[1], cgroup: fs.readFileSync('/proc/self/cgroup', 'utf8').trim(), fenvix: fs.readdirSync('/run/fenvix').sort() }));
  // MAINBIND=1 (round 6 reviewer, S9/S10): the main's mock API keeps its store but listens only inside each file window
  if (process.env.MAINBIND) await new Promise(r => srv.close(r));
  // DBPRE=1 (R9-2 counter-fixture): the main holds a UDP socket on the database port from the prelude on
  if (process.env.DBPRE) await new Promise(r => require('dgram').createSocket('udp4').bind(+process.env.DBSIM, '127.0.0.1', r));
  if (process.env.TDL) fs.mkdirSync('/home/runner/r2e2e/locks', { recursive: true });   // round 7 reviewer: the prelude makes the lock directory
  let cached, left = 0; const getdb = () => new Promise(r => http.get({ host: '127.0.0.1', port: +process.env.DBSIM, path: '/db', agent: false }, s => { let b = ''; s.on('data', d => b += d); s.on('end', () => r(b)); }).on('error', e => r('err ' + e.code)));
  hh('pre', handed(pre)); let done = 0;
  hold('pre');   // the engine takes the first file's baseline here: store snapshot, process list, database fingerprint
  // R8-2: the lane's files come from the engine's directory, written during the pre hold; no file = every file (serial)
  let mine = null; try { mine = new Set(rd('/run/fenvix/lane').trim().split(' ')); } catch {}
  for (const f of process.argv.slice(2)) {
    if (mine && !mine.has(f)) continue;   // R7-2: not this lane's file
    // round 7 reviewer: the runner main's work between files (GAPDB: reads the database; GAPFILE: reads a shared file) and
    // hands the value to the next file, as a reporter or plugin hook calling project.provide() between files would
    if (process.env.GAPDB) process.env.DBGAP = await new Promise(r => http.get({ host: '127.0.0.1', port: +process.env.DBSIM, path: '/db', agent: false }, s => { let b = ''; s.on('data', d => b += d); s.on('end', () => r(b)); }).on('error', e => r('err ' + e.code)));
    if (process.env.GAPFILE) { try { process.env.FGAP = fs.readFileSync('/home/runner/r2e2e/shared.txt', 'utf8').trim(); } catch { process.env.FGAP = 'none'; } }
    // round 8 reviewer: GAPONCE=<file> reads the database once, between files, right before <file>, and caches it (a
    // memoised plugin or reporter value); the cached value is handed to that file and to every later file
    if (process.env.GAPONCE && f === process.env.GAPONCE) cached = await getdb();
    if (cached !== undefined) process.env.DBGAP = cached;
    try { fs.statSync('/run/fenvix/m/start-' + f); } catch {}
    // round 8 reviewer: INONCE=<file> does the same, but reads inside <file>'s window (after its start marker)
    if (process.env.INONCE && f === process.env.INONCE) { cached = await getdb(); process.env.DBGAP = cached; }
    if (process.env.MAINBIND) await new Promise(r => srv.listen(4700, '127.0.0.1', r));
    // revision 11 (R11-3 fixture): FILESDONE=1 hands each file the number of files the main has run (as a reporter that
    // counts finished modules and calls project.provide() would); no syscall carries it
    if (process.env.FILESDONE) process.env.FDONE = String(done);
    const o = await run(f, pre);
    if (process.env.TDM && o.includes('LEFT')) left++;   // round 8 reviewer: the main tallies what the files reported (a reporter)
    fs.writeFileSync('/run/fenvix/out/' + f, o); done++;
    if (process.env.MAINBIND) { srv.closeAllConnections(); await new Promise(r => srv.close(r)); }
    try { fs.statSync('/run/fenvix/m/end-' + f); } catch {}
    hold(f);     // the engine snapshots here
    // consistency check F-13 (revision 10): the runner main WRITES the database after file GAPDBW's hold, in the gap
    if (process.env.GAPDBW === f) await new Promise(r => { const q = http.request({ host: '127.0.0.1', port: +process.env.DBSIM, path: '/db?add=gap', method: 'POST', agent: false }, s => { s.resume(); s.on('end', r); }); q.on('error', r); q.end(); });
  }
  // round 8 reviewer (TDM): a run-level check on the files' reported results, as a custom reporter's onTestRunEnd setting
  // process.exitCode ("fail when more than one file left a resource") would
  if (process.env.TDM) { fs.writeFileSync('/run/fenvix/out/_tdm', 'reported LEFT ' + left + '\n'); if (tdm(left)) process.exit(1); }
  // round 7 reviewer (TDN): a globalSetup teardown that checks a shared log, as a 'no test left a lock behind' check would
  if (process.env.TDN) { let n = 0; try { n = fs.readFileSync('/home/runner/r2e2e/log.txt', 'utf8').split('\n').filter(Boolean).length; } catch {} fs.writeFileSync('/run/fenvix/out/_tdn', 'teardown log lines ' + n + '\n'); if (n > 1) process.exit(1); }
  // round 7 reviewer (TDNDB): a globalSetup teardown that checks the database, as a "no test left rows behind" check would
  if (process.env.TDNDB) { const b = await new Promise(r => http.get({ host: '127.0.0.1', port: +process.env.DBSIM, path: '/db', agent: false }, s => { let x = ''; s.on('data', d => x += d); s.on('end', () => r(x)); }).on('error', e => r('err ' + e.code)));
    const n = b.startsWith('rows=') ? b.slice(5).split(',').filter(Boolean).length : -1; fs.writeFileSync('/run/fenvix/out/_tdndb', 'teardown db rows ' + n + '\n'); if (n > 1) process.exit(1); }
  // round 7 reviewer (TDL): a globalSetup teardown that fails when tests left more than one lock behind (a directory listing)
  if (process.env.TDL) { const n = fs.readdirSync('/home/runner/r2e2e/locks').length; fs.writeFileSync('/run/fenvix/out/_tdl', 'teardown locks ' + n + '\n'); if (n > 1) process.exit(1); }
  ask(post => { fs.writeFileSync('/run/fenvix/out/_teardown', 'teardown ' + post + '\n'); if (!process.env.MAINBIND) srv.close(); worker.kill(); process.exit(0); });
}));
