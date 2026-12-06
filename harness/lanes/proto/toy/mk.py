# toy/mk.py DIR VITEST_VERSION : a toy Vitest project for the port check (provability scan, point 7.2): the 7 must-fail
# fixtures of tests/test_lanes_corpus_scan.py as real Vitest files against the lane's Postgres (rekey's service, database
# rekey_test, the job's port 5432), one fixture per directory, picked by TOYFIX. globalSetup creates the tables (idempotent,
# so C1's second run changes nothing); setupFiles' beforeEach is the suite's reset (truncate t). Files run in name order
# (a name-sorting sequencer), so key F<i> is file f<i>.
import json, os, sys
D, V = sys.argv[1], sys.argv[2]
os.makedirs(D, exist_ok=True)
json.dump({'name': 'fenvix-toy', 'private': True, 'type': 'module', 'devDependencies': {'vitest': V, 'pg': '8.13.1'}},
          open(D + '/package.json', 'w'), indent=1)
open(D + '/vitest.config.mjs', 'w').write('''import { defineConfig } from 'vitest/config';
import { BaseSequencer } from 'vitest/node';
class ByName extends BaseSequencer { async sort(files) { return [...files].sort((a, b) => a.moduleId.localeCompare(b.moduleId)); } }
export default defineConfig({ test: { include: [process.env.TOYFIX + '/*.test.mjs'], globalSetup: ['./global-setup.mjs'],
  setupFiles: ['./setup.mjs'], sequence: { sequencer: ByName }, testTimeout: 30000, hookTimeout: 30000 } });
''')
URL = "process.env.TEST_DATABASE_URL"
open(D + '/db.mjs', 'w').write('''import pg from 'pg';
export const client = () => { const c = new pg.Client({ connectionString: %s }); return c; };
''' % URL)
open(D + '/global-setup.mjs', 'w').write('''import { client } from './db.mjs';
import fs from 'node:fs';
export default async function () {
  // fx14 (cap probe harness, A1a): the prelude opens a 1300-byte path, longer than the sensor reads whole (1193)
  if (process.env.TOYFIX === 'fx14') { try { fs.closeSync(fs.openSync('/tmp/' + 'p'.repeat(1295), 'r')); } catch {} }
  // fx20 (cross-lane fix stage 2): the lane-persistent fd server, started in the prelude (toy/fdtool/fdsrv.py)
  if (process.env.TOYFIX === 'fx20') { const { spawn } = await import('node:child_process'); spawn('python3', [new URL('./fx20/fdsrv.py', import.meta.url).pathname], { detached: true, stdio: 'ignore' }).unref(); await new Promise(r => setTimeout(r, 500)); }
  // fx35 (CR-M0-P1, P2, P3): fdsrv as fx20, and the seccomp supervisor (toy/fdtool/secsup.c), both lane-persistent
  if (process.env.TOYFIX === 'fx35') { const { spawn } = await import('node:child_process'); spawn('python3', [new URL('./fx35/fdsrv.py', import.meta.url).pathname], { detached: true, stdio: 'ignore' }).unref(); spawn(new URL('./fx35/secsup', import.meta.url).pathname, [], { detached: true, stdio: 'ignore' }).unref(); await new Promise(r => setTimeout(r, 500)); }
  // fx25 / fx25e (cross-lane fix, fd carry-over): the lane-persistent fd holder (fx25/holder.py), started in the prelude
  if (process.env.TOYFIX === 'fx25' || process.env.TOYFIX === 'fx25e') {
    const T = process.env.TOYFIX === 'fx25' ? '/tmp/x' : '/usr/bin/env';
    if (T === '/tmp/x') fs.writeFileSync('/tmp/x', 'prelude');
    const { spawn } = await import('node:child_process');
    spawn('python3', [new URL('./' + process.env.TOYFIX + '/holder.py', import.meta.url).pathname, T], { detached: true, stdio: 'ignore' }).unref();
    for (let i = 0; i < 100 && !fs.existsSync('/tmp/fx25-pid'); i++) await new Promise(r => setTimeout(r, 50));
  }
  // fx32-fx34 (CL-A2): the directories the lane-1 file changes through a dirfd exist before the job's files
  if (process.env.TOYFIX === 'fx32') for (const d of ['/tmp/cl1', '/tmp/cl2', '/tmp/cl3']) { fs.mkdirSync(d, { recursive: true }); fs.writeFileSync(d + '/a.json', '{}'); }
  if (process.env.TOYFIX === 'fx33') { fs.rmSync('/tmp/cl4b', { recursive: true, force: true }); fs.mkdirSync('/tmp/cl4', { recursive: true }); fs.writeFileSync('/tmp/cl4/a.json', '{}'); }
  // fx39 / fx40 (CL-A3): the key-value server (fx39) and the lane-persistent helper that keeps a socket (toy/fdtool/kv.py)
  let cla3 = [];
  if (process.env.TOYFIX === 'fx39' || process.env.TOYFIX === 'fx40') {
    fs.rmSync('/tmp/cla3', { recursive: true, force: true }); fs.mkdirSync('/tmp/cla3', { recursive: true });
    const { spawn } = await import('node:child_process'); const kv = new URL('./' + process.env.TOYFIX + '/kv.py', import.meta.url).pathname;
    if (process.env.TOYFIX === 'fx39') { cla3.push(spawn('python3', [kv, 'server', '26990'], { detached: true, stdio: 'ignore' })); await new Promise(r => setTimeout(r, 300)); }
    const port = process.env.TOYFIX === 'fx39' ? '26990' : (new URL(process.env.TEST_DATABASE_URL).port || '5432');
    cla3.push(spawn('python3', [kv, process.env.TOYFIX === 'fx39' ? 'helper' : 'dbhelper', port, '/tmp/cla3'], { detached: true, stdio: 'ignore' }));
    for (const p of cla3) p.unref();
    await new Promise(r => setTimeout(r, 300));
  }
  // fx28 (newline-path fix, MP): the prelude starts /usr/local/bin/python3.13, whose startup opens "<exe>" + newline + "._pth"
  if (process.env.TOYFIX === 'fx28') { const { execFileSync } = await import('node:child_process'); execFileSync('/usr/local/bin/python3.13', ['-c', 'pass']); }
  const c = client(); await c.connect();
  await c.query(`create table if not exists t(id serial primary key, v text); create table if not exists x(id int primary key, v text);
    create table if not exists u(id int primary key); create table if not exists w(id serial primary key, v text)`);
  await c.end();
  return () => { for (const p of cla3) { try { process.kill(p.pid); } catch {} } };
}
''')
open(D + '/setup.mjs', 'w').write('''import { beforeEach, afterAll } from 'vitest';
import { client } from './db.mjs';
const c = client(); await c.connect();
globalThis.db = c;
beforeEach(async () => { await c.query('truncate t restart identity'); });
afterAll(async () => { await c.end(); });
''')
FIX = {
 'fx1': [["insert into x values (1, 'from f0')"], ["insert into t(v) values ('a')"], ["select v from x"], ["select 1"]],
 'fx2': [["insert into x values (1, 'from f0')"], ["select 1"], ["select 1"], ["insert into w(v) values ('w')", "select v from x"]],
 'fx3': [["select 1"], ["insert into x values (7, 'fixed') on conflict do nothing"], ["select v from x"], ["select count(*) from x"]],
 'fx4': [["insert into u values (1)"], ["select 1"], ["insert into w(v) select 'only-if-u-empty' where not exists (select 1 from u)"], ["select count(*) from w"]],
 'fx5': [["select pg_sleep(0.5)"]] * 8,
 'fx6': [["insert into x values (1, 'slice 1')"], ["select 1"], ["select 1"], ["select 1"], ["select v from x"], ["select 1"]],
 'fx7': [["insert into t(v) values ('a'), ('b')"], ["insert into t(v) values ('c')"], ["select count(*) from t"], ["select 1"]],
}
# fx38 (e1 step 4, b-rows, run as a scan with E1=1): f0 leaves a row in x; f2 counts x globally. Cut 2 fails under e1
# (f2 reads f0's row); the writer is f0; its replay lane (f0, f1, f2) makes cut 2's fingerprints equal (pass 2 holds).
# Cut 3 is e1-clear (nothing after it reads x).
FIX['fx38'] = [["insert into x values (1, 'f0')"], ["select 1"], ["select count(*) from x"], ["select 1"]]
# fx8 (pg_hba, coordinator 2026-12-04): a connection with a wrong password must be refused, as the job's service refuses
# it to the job's client (serial: through Docker's NAT, scram-sha-256). Red in a lane whose database trusts the proxy.
FIX['fx8'] = None
# fx9 (all-trust, E3): with a service whose every host line is trust, a connection with no password stays accepted.
FIX['fx9'] = 'fx9'
# fx10 (E3, the job's address not decided): a plain suite; the fixture is the service shape (TOYNET=host), the job WJ.
FIX['fx10'] = [["select 1"], ["select 1"]]
# fx11 (E3): a test file that names pg_hba in its source; the job WJ.
FIX['fx11'] = [["select 1"], ["select count(*) from pg_hba_file_rules"]]
# fx12 (Amendment 4, check i; engine findings E1): calibration under the real sensor. f0 opens an ASCII path of 300 bytes,
# f1 a path of 300 bytes of 2-byte UTF-8 characters, f2 and f3 the same at 1000 bytes, f4 an ASCII path of 1200 bytes.
# With the sensor's pieces (SENSOR_PIECES=6, whole up to 1193 bytes) f0-f3 are read whole and PROVEN; f4 fails closed
# (UNPROVEN, "truncated path").
FIX['fx12'] = 'fx12'
# fx14, fx15 (cap probe harness, A1a): two plain files; fx14's prelude (globalSetup) opens a 1300-byte path, so the job
# goes WJ at the prelude, with no lanes phase; fx15's prelude is clean and the lanes start.
FIX['fx14'] = [["select 1"], ["select 1"]]
FIX['fx15'] = [["select 1"], ["select 1"]]
# fx16 (cross-lane rule, analyze_m.py "an earlier file in another lane wrote a path this file looked up"): with 2 lanes,
# f0 (lane 1) writes /tmp/fx16-written-by-f0; f2 (lane 2) looks up "." after fchdir (cwd unknown to the analysis, so
# the lookup is kind 'any') and never touches that path. f2 comes out UNPROVEN on f0's write, "looked up as any".
FIX['fx16'] = 'fx16'
# fx17 (cross-lane rule, point b): two files, one per lane, each print the lane's /proc/self/mountinfo (and which
# candidate shared paths the job user can write) to the console, for the report's mount tables.
FIX['fx17'] = 'fx17'
# fx18 (cross-lane rule, point a; run by toy/fx18.sh, whose watcher forces pid numbers through ns_last_pid): f0 (lane 1)
# runs a job child "fx18-job-child" (global pid X). In f1's window a process that is not the job's (forked inside lane
# 1's mount namespace by the watcher's helper) takes X and writes /tmp/fx18-nonjob-written; then f1's own grandchild
# takes X again and writes /tmp/fx18-real. f2 (lane 2) stats /tmp/fx18-nonjob-written; f3 stats /tmp/fx18-real.
FIX['fx18'] = 'fx18'
# fx19 (cross-lane rule, point b): f0 (lane 1) writes /tmp/fx19-shared, f1 (lane 1) writes /tmp/fx19-own; f2 (lane 2)
# looks up fx19-shared relative to a dirfd of /tmp (must stay UNPROVEN); f3 (lane 2) fstats a dirfd of /usr and looks
# up "bin" relative to it (no lookup of a lane-1 path, nor of /tmp: PROVEN once fd-relative empty paths are placed).
FIX['fx19'] = 'fx19'
# fx20 (cross-lane fix stage 2, F5b-F12; run with CUTS=2): f00 (lane 1) rewrites /tmp/x and /tmp/tool, f01 (lane 1)
# is plain; f02-f12 (lane 2) each run one case of toy/fdtool/fdtool.c, whose fds for /tmp/x and /tmp/tool come by
# SCM_RIGHTS from fdsrv.py (a lane-persistent helper started in the prelude), never by a path lookup in the window.
FIX['fx20'] = 'fx20'
# fx21 (reset-hold review, O1-F; run with 2 lanes and CUTS=1): f0's own first beforeEach writes a row into an unlogged
# table; f1 (the first file of slice 2) reads it. The boundary of slice 2 must not be held (fp2.sh hashes only permanent
# relations, so an unlogged table's content is invisible to the fingerprint).
FIX['fx21'] = 'fx21'
# The reset-hold fix (main-eng-review-reset-hold-20261205.md and its round-1 patches):
# fx22 (F3; 2 lanes, CUTS=1): f0's first beforeEach writes a row into the permanent table x; f1 reads x. Slice 2's
# boundary must not be held (the reset fingerprint differs, f1 reads x).
FIX['fx22'] = 'fx22'
# fx23 (F9, the reviewer's fixture T; 2 lanes, CUTS=1): each file's first beforeEach makes the tablespace fx23ts (a
# directory in the lane server's root, made by the server through COPY TO PROGRAM) and an unlogged table tu in it with
# 600 rows, if missing; the body waits 3 s (an after-part would have run by then) and logs tu's row count, which must
# stay 600. Each reset hold that pays must log "reset hold: tablespace, no split copy"; slice 2's boundary is not held.
FIX['fx23'] = 'fx23'
# fx24 (F10, the reviewer's fixtures C and W; run as a scan): each file's first beforeEach spawns fx24/churn.mjs, a
# separate job process that for 4 s creates and drops tables, spills a sort to disk and runs CHECKPOINT, so files vanish
# under the reset hold's copy; the body waits for it. Every reset hold must give a canon line.
FIX['fx24'] = 'fx24'
# fx25 (cross-lane fix, fd carry-over: the addendum after stage 2; run with 2 lanes, CUTS=2): the prelude writes /tmp/x
# and starts fx25/holder.py, a lane-persistent job process that opens /tmp/x at once (fd B) and keeps it. f0 (lane 1)
# rewrites /tmp/x; f1 (lane 1) is plain. f2 (lane 2's first file) has the holder open /tmp/x again (fd A); f3 has it
# pread fd A (must-fail 1: opened in an earlier lane-2 file); f4 has it pread fd B (must-fail 2: opened in the
# prelude). The holder takes each command by SIGUSR1 from /tmp/fx25-cmd and answers in /tmp/fx25-out-<cmd>; the file
# logs what was read ("from f0" in serial, "prelude" in lane 2). f3 and f4 must be UNPROVEN "F0 wrote /tmp/x".
# fx25e (the must-pass): the same shape on /usr/bin/env, which nothing writes: f2-f4 must be PROVEN.
FIX['fx25'] = 'fx25'
FIX['fx25e'] = 'fx25e'
# The newline-path fix (DECISIONS ced57c4), run with 2 lanes and CUTS=1:
# fx26 (MF1): f0 (lane 1) writes "/tmp/fx26/x\ny"; f1 (lane 2) opens it. f1 must be UNPROVEN ("F0 wrote").
# fx27 (MF2): f0 (lane 1) copies /bin/sleep to "/tmp/fx27/x\ny" and leaves it running; the leftover must be seen.
# fx28 (MP): the prelude starts /usr/local/bin/python3.13 (fx28/f0, f1 plain); the job must not be WJ.
# fx29 (the forged-head probe): f0 (lane 1) writes /tmp/fx29/t. f1 (lane 2) stats, for every pid 1..65535, a name
# "/tmp/fx29/z\n" + a record head "P <now> <its mount ns> <pid> <pid> newstat -100 0 0 0 <now+1>\x1f/run/fenvix/m/end-F1",
# then reads /tmp/fx29/t. If the forged end marker is taken, f1's read falls outside its window: a false green.
FIX['fx26'] = 'fx26'
FIX['fx27'] = 'fx27'
FIX['fx28'] = 'fx28'
FIX['fx29'] = 'fx29'
# fx30 (reset-hold amendment 1, F11; 2 lanes, CUTS=1, F11=1): f0's first beforeEach writes table w's file path to
# /tmp/f11path, drops w (made in the prelude, so in the job-start copy) and runs CHECKPOINT, so the lane's overlay holds a
# whiteout for that file; the copy server's view must not show it.
FIX['fx30'] = 'fx30'
# fx31 (NF-2, MF3; 2 lanes, CUTS=1): f0's first beforeEach runs CREATE TABLE "a<newline>item app public.t 0" (x int).
# Every fingerprint that sees it must refuse (svcfp fail-closed) and the job must go WJ.
FIX['fx31'] = 'fx31'
# CL-A2 (cross-lane rule, amendment after yourtal's re-probe), run with 2 lanes, CUTS=1:
# fx32 (CL-F1, CL-F2): the prelude makes /tmp/cl1, cl2, cl3, each with a.json. f0 (lane 1), through a dirfd of each
# (fx32/dirops.py, each dirfd closed after its call, so the fd carry-over adds nothing to later windows):
# unlinkat(cl1, "a.json"); renameat(cl2, "a.json", cl2, "b.json"); openat(cl3, "c.json", O_CREAT).
# f1, f2, f3 (lane 2) list cl1, cl2, cl3. Each must be UNPROVEN, charged with F0's write in that directory.
# fx33 (CL-F3): f0 opens a dirfd of /tmp/cl4, renames /tmp/cl4 to /tmp/cl4b, then unlinkat(dirfd, "a.json"): the write
# must be charged as any (f1, lane 2, looks up only /usr/bin/env).
# fx34 (CL-F4, yourtal's pattern): f0 makes a private /tmp/yt-XXXX, creates three files there by absolute path and
# removes them by unlinkat(dirfd, name). f1 (lane 2) looks up only a relative node_modules name through a dirfd of /:
# it must not be charged by them.
for fx_ in ('fx32', 'fx33', 'fx34'): FIX[fx_] = fx_
# fx35 (code review round 1, probes CR-M0-P1, P2, P3; run with CUTS=2): f00 (lane 1) rewrites /tmp/x, f01 (lane 1) is
# plain; lane 2: f02 P1a (the F8 shape through clone3, cl_args on a page no access touched), f03 P1b (the F9d shape,
# openat2's how on such a page), f04 P2 (a seccomp user-notification supervisor started in the prelude puts /tmp/x on
# the fd the file opened, by SECCOMP_IOCTL_NOTIF_ADDFD with SETFD), f05 P3 (a static i386 image reads /tmp/x through
# int 0x80), f06 F5b (must pass). f02-f05 must be UNPROVEN (or the job WJ, P3), f06 PROVEN.
FIX['fx35'] = 'fx35'
# fx36 (CR-M0-P3 alone, run with CUTS=2): no lane-persistent helper (fx35's secsup holds /tmp/x, so the fd carry-over
# charges /tmp/x to every lane-2 window and nothing can be told apart there). f00 (lane 1) writes /tmp/x, f01 (lane 1)
# is plain; lane 2: f02 runs the static i386 image rd32, which opens and reads /tmp/x through int 0x80 (no recorded
# lookup); f03 stats /usr/bin/env (must pass). f02 must be UNPROVEN or the job WJ; f03 PROVEN.
FIX['fx36'] = 'fx36'
# fx37 (CR-M0-14, code review round 2): fx36 with i80 in place of rd32: a 64-bit image whose open and read of /tmp/x
# are ia32 system calls through int 0x80 (toy/fdtool/i80.c, the reviewer's i80.c reading /tmp/x). P3's ELF32 exec check
# does not see it. f02 must be UNPROVEN or the job WJ; f03 PROVEN.
FIX['fx37'] = 'fx37'
# fx39 (CL-A3, CL-F5; run with CUTS=2): a key-value server per vitest run, started in the prelude, and a lane-persistent
# helper (toy/fdtool/kv.py). f00 (lane 1) sets k = "from f00" over its own connection; f01 is plain; f02 (lane 2's first
# file) has the helper connect and keep the socket; f03 asks the helper, which reads k over the kept socket: no connect
# in f03's window. Serial reads "from f00", lane 2 the prelude value. f03 must be UNPROVEN (expected PROVEN on 1a12433).
FIX['fx39'] = 'fx39'
# fx40 (CL-A3, CL-F6): fx39 with the helper's kept socket to the lane database (its SSLRequest answer); no key-value
# server, f00 plain. f03 must stay PROVEN.
FIX['fx40'] = 'fx40'
# fx29k (NF-1): as fx29, with the forged head across the first K-piece boundary (the newline at byte 190 of the name).
FIX['fx29k'] = 'fx29k'
FX20 = ['F5b', 'F6', 'F7', 'F8', 'F8b', 'F9', 'F9b', 'F9c', 'F9d', 'F10', 'F12']
# fx13 (engine findings E1): a 2-byte character cut at byte 199. f0 writes '/tmp/sx/' + 100 x 'é' + '/f' + 50 x 'é'
# (310 bytes) through the relative path from /tmp (cut at 199 on a character boundary); f1 reads it through its absolute
# path (byte 199 falls inside an 'é'). f1 must be UNPROVEN: it reads what f0 wrote.
FIX['fx13'] = 'fx13'
for fx, files in FIX.items():
    if files == 'fx12':
        os.makedirs(D + '/fx12', exist_ok=True)
        for i, (path, n) in enumerate((('/tmp/' + 'a' * 295, 300), ('/tmp/x' + '\u00e9' * 147, 300), ('/tmp/' + 'a' * 995, 1000),
                                       ('/tmp/x' + '\u00e9' * 497, 1000), ('/tmp/' + 'a' * 1195, 1200))):
            assert len(path.encode('utf-8')) == n
            open(D + '/fx12/f%d.test.mjs' % i, 'w', encoding='utf-8').write('''import { it } from 'vitest';
import fs from 'node:fs';
it('f%d opens a %d-byte path', async () => {
    try { fs.closeSync(fs.openSync(%s, 'r')); } catch {}
    await globalThis.db.query('select 1');
});
''' % (i, n, json.dumps(path)))
        continue
    if files == 'fx17':
        os.makedirs(D + '/fx17', exist_ok=True)
        for i in range(2):
            open(D + '/fx17/f%d.test.mjs' % i, 'w').write('''import { it } from 'vitest';
import fs from 'node:fs';
it('f%d prints the lane mount table', async () => {
    console.log('MOUNTINFO-BEGIN\\n' + fs.readFileSync('/proc/self/mountinfo', 'utf8') + 'MOUNTINFO-END');
    for (const d of ['/tmp', '/dev/shm', '/dev', '/dev/mqueue', '/run', '/var/tmp', '/sys/fs/cgroup', '/var/lib/docker', '/run/docker', process.cwd()]) {
        let w = 'no'; try { fs.accessSync(d, fs.constants.W_OK); w = 'yes'; } catch {}
        console.log('WRITABLE ' + d + ' ' + w);
    }
    await globalThis.db.query('select 1');
});
''' % i)
        continue
    if files == 'fx18':
        os.makedirs(D + '/fx18', exist_ok=True)
        open(D + '/fx18/connect9.py', 'w').write('import socket\nsocket.socket().connect_ex(("127.0.0.1", 9))\n')   # the grandchild's door (a loopback connect)
        body = {0: "execSync(\"sh -c 'sleep 2; : fx18-job-child'\");",
                1: "fs.writeFileSync('/tmp/fx18-f1-waiting', '1'); execSync(\"sh -c 'i=0; while [ ! -e /tmp/fx18-go ] && [ $i -lt 3000000 ]; do i=$((i+1)); done; sh -c \\\"echo real > /tmp/fx18-real; exec python3 fx18/connect9.py\\\"; :'\");",
                2: "try { fs.statSync('/tmp/fx18-nonjob-written'); } catch {}",
                3: "try { fs.statSync('/tmp/fx18-real'); } catch {}"}
        for i in range(4):
            open(D + '/fx18/f%d.test.mjs' % i, 'w').write('''import { it } from 'vitest';
import fs from 'node:fs';
import { execSync } from 'node:child_process';
it('f%d', async () => {
    %s
    await globalThis.db.query('select 1');
}, 60000);
''' % (i, body[i]))
        continue
    if files == 'fx19':
        os.makedirs(D + '/fx19', exist_ok=True)
        py = lambda d, name: "execFileSync('python3', ['-c', \"import os; fd = os.open('%s', os.O_RDONLY); os.fstat(fd); os.access('%s', os.F_OK, dir_fd=fd)\"]);" % (d, name)
        body = {0: "fs.writeFileSync('/tmp/fx19-shared', 'x');", 1: "fs.writeFileSync('/tmp/fx19-own', 'x');", 2: py('/tmp', 'fx19-shared'), 3: py('/usr', 'bin')}
        for i in range(4):
            open(D + '/fx19/f%d.test.mjs' % i, 'w').write('''import { it } from 'vitest';
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';
it('f%d', async () => {
    %s
    await globalThis.db.query('select 1');
});
''' % (i, body[i]))
        continue
    if files == 'fx20':
        import shutil
        os.makedirs(D + '/fx20', exist_ok=True)
        H = os.path.dirname(os.path.abspath(__file__)) + '/fdtool'
        shutil.copy(H + '/fdsrv.py', D + '/fx20/fdsrv.py'); shutil.copy(H + '/fdtool', D + '/fx20/fdtool'); os.chmod(D + '/fx20/fdtool', 0o755)
        userns = "for (const a of [['-U', 'true'], ['-Ur', 'true']]) { let r; try { execFileSync('unshare', a, { stdio: 'pipe' }); r = 'yes'; } catch (e) { r = 'no: ' + String(e.stderr || e.message).trim().split('\\\\n')[0]; } console.log('USERNS unshare ' + a.join(' ') + ': ' + r); } console.log('USERNS max_user_namespaces ' + fs.readFileSync('/proc/sys/user/max_user_namespaces', 'utf8').trim());"
        bodies = ["fs.writeFileSync('/tmp/x', 'from f00'); fs.copyFileSync('/bin/true', '/tmp/tool');", userns] + \
                 ["execFileSync(new URL('./fdtool', import.meta.url).pathname, ['%s']);" % c for c in FX20]
        for i, b in enumerate(bodies):
            open(D + '/fx20/f%02d.test.mjs' % i, 'w').write('''import { it } from 'vitest';
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';
it('f%02d %s', async () => {
    %s
    await globalThis.db.query('select 1');
});
''' % (i, (['writer', 'plain'] + FX20)[i], b))
        continue
    if files in ('fx39', 'fx40'):
        import shutil
        os.makedirs(D + '/' + files, exist_ok=True)
        shutil.copy(os.path.dirname(os.path.abspath(__file__)) + '/fdtool/kv.py', '%s/%s/kv.py' % (D, files))
        wait = "for (let i = 0; i < 250 && !fs.existsSync('%s'); i++) await new Promise(r => setTimeout(r, 20));"
        bodies = ["""const s = net.connect(26990, '127.0.0.1'); await new Promise(r => s.once('connect', r));
    s.write('SET k from f00\\n'); await new Promise(r => s.once('data', r)); s.end();""" if files == 'fx39' else "",
                  "",
                  "fs.writeFileSync('/tmp/cla3/connect', '1'); " + wait % '/tmp/cla3/connected' + " expect(fs.existsSync('/tmp/cla3/connected')).toBe(true);",
                  "fs.rmSync('/tmp/cla3/val', { force: true }); fs.writeFileSync('/tmp/cla3/get', '1'); " + wait % '/tmp/cla3/val' +
                  (" expect(fs.readFileSync('/tmp/cla3/val', 'utf8')).toBe('from f00');" if files == 'fx39' else " expect(fs.readFileSync('/tmp/cla3/val', 'utf8')).toMatch(/^[NS]$/);")]
        for i, b in enumerate(bodies):
            open('%s/%s/f%02d.test.mjs' % (D, files, i), 'w').write('''import { it, expect } from 'vitest';
import fs from 'node:fs';
import net from 'node:net';
it('f%02d %s', async () => {
    %s
    await globalThis.db.query('select 1');
});
''' % (i, ['writer', 'plain', 'keeps a socket', 'reads over it'][i], b))
        continue
    if files in ('fx36', 'fx37'):
        import shutil
        os.makedirs(D + '/' + files, exist_ok=True); img = {'fx36': 'rd32', 'fx37': 'i80'}[files]
        shutil.copy(os.path.dirname(os.path.abspath(__file__)) + '/fdtool/' + img, '%s/%s/%s' % (D, files, img)); os.chmod('%s/%s/%s' % (D, files, img), 0o755)
        bodies = ["fs.writeFileSync('/tmp/x', 'from f00');", "",
                  "console.log('P3 %s read: ' + execFileSync(new URL('./%s', import.meta.url).pathname));" % (img, img),
                  "fs.statSync('/usr/bin/env');"]
        for i, b in enumerate(bodies):
            open('%s/%s/f%02d.test.mjs' % (D, files, i), 'w').write('''import { it } from 'vitest';
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';
it('f%02d %s', async () => {
    %s
    await globalThis.db.query('select 1');
});
''' % (i, ['writer', 'plain', 'P3', 'control'][i], b))
        continue
    if files == 'fx35':
        import shutil
        os.makedirs(D + '/fx35', exist_ok=True)
        H = os.path.dirname(os.path.abspath(__file__)) + '/fdtool'
        for b_ in ('fdsrv.py', 'fdtool', 'secsup', 'rd32'): shutil.copy(H + '/' + b_, D + '/fx35/' + b_); os.chmod(D + '/fx35/' + b_, 0o755)
        bodies = ["fs.writeFileSync('/tmp/x', 'from f00');", ""] + \
                 ["execFileSync(new URL('./fdtool', import.meta.url).pathname, ['%s']);" % c for c in ('P1a', 'P1b', 'P2')] + \
                 ["console.log('P3 rd32 read: ' + execFileSync(new URL('./rd32', import.meta.url).pathname));",
                  "execFileSync(new URL('./fdtool', import.meta.url).pathname, ['F5b']);"]
        for i, b in enumerate(bodies):
            open(D + '/fx35/f%02d.test.mjs' % i, 'w').write('''import { it } from 'vitest';
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';
it('f%02d %s', async () => {
    %s
    await globalThis.db.query('select 1');
});
''' % (i, ['writer', 'plain', 'P1a', 'P1b', 'P2', 'P3', 'F5b'][i], b))
        continue
    if files == 'fx22':
        os.makedirs(D + '/fx22', exist_ok=True)
        open(D + '/fx22/f0.test.mjs', 'w').write('''import { it, beforeEach } from 'vitest';
beforeEach(async () => { await globalThis.db.query("insert into x values (22, 'f0 beforeEach') on conflict do nothing"); });
it('f0 writes x in its first beforeEach', async () => { await globalThis.db.query('select 1'); });
''')
        open(D + '/fx22/f1.test.mjs', 'w').write('''import { it } from 'vitest';
it('f1 reads x', async () => { console.log('FX22 x rows: ' + (await globalThis.db.query('select count(*)::int as n from x')).rows[0].n); });
''')
        continue
    if files == 'fx23':
        os.makedirs(D + '/fx23', exist_ok=True)
        for i in range(2):
            open('%s/fx23/f%d.test.mjs' % (D, i), 'w').write('''import { it, beforeEach } from 'vitest';
let first = true;
beforeEach(async () => {
    if (!first) return; first = false; const q = (s) => globalThis.db.query(s);
    if ((await q("select count(*)::int as n from pg_tablespace where spcname = 'fx23ts'")).rows[0].n === 0) {
        await q("copy (select 1) to program 'mkdir -p /var/lib/postgresql/fx23ts'");
        await q("create tablespace fx23ts location '/var/lib/postgresql/fx23ts'");
    }
    await q('create unlogged table if not exists tu(v int) tablespace fx23ts');
    if ((await q('select count(*)::int as n from tu')).rows[0].n === 0) await q('insert into tu select generate_series(1, 600)');
});
it('f%d: the lane keeps its unlogged rows', async () => {
    await new Promise(r => setTimeout(r, 3000));
    console.log('FX23 f%d tu rows after the reset hold: ' + (await globalThis.db.query('select count(*)::int as n from tu')).rows[0].n);
});
''' % (i, i))
        continue
    if files == 'fx24':
        os.makedirs(D + '/fx24', exist_ok=True)
        open(D + '/fx24/churn.mjs', 'w').write('''import pg from 'pg';
const c = new pg.Client({ connectionString: process.env.TEST_DATABASE_URL }); await c.connect();
const end = Date.now() + 4000; let n = 0;
while (Date.now() < end) {
    const t = 'churn' + process.pid + '_' + (n++);
    await c.query(`create table ${t} as select g from generate_series(1, 2000) g`); await c.query(`drop table ${t}`);
    await c.query("set work_mem = '64kB'"); await c.query('select count(*) from (select g from generate_series(1, 50000) g order by g desc) s');
    await c.query('checkpoint');
}
await c.end();
''')
        for i in range(4):
            open('%s/fx24/f%d.test.mjs' % (D, i), 'w').write('''import { it, beforeEach } from 'vitest';
import { spawn } from 'node:child_process';
let child = null;
beforeEach(() => { if (!child) child = spawn('node', [new URL('./churn.mjs', import.meta.url).pathname], { stdio: 'inherit' }); });
it('f%d waits for the churn', async () => {
    if (child.exitCode === null) await new Promise(r => child.on('exit', r));
    await globalThis.db.query("insert into w(v) values ('f%d')");
});
''' % (i, i))
        continue
    if files in ('fx32', 'fx33', 'fx34'):
        os.makedirs('%s/%s' % (D, files), exist_ok=True)
        py = {'fx32': '''import os
f = os.open('/tmp/cl1', os.O_RDONLY | os.O_DIRECTORY); os.unlink('a.json', dir_fd=f); os.close(f)
f = os.open('/tmp/cl2', os.O_RDONLY | os.O_DIRECTORY); os.rename('a.json', 'b.json', src_dir_fd=f, dst_dir_fd=f); os.close(f)
f = os.open('/tmp/cl3', os.O_RDONLY | os.O_DIRECTORY); os.close(os.open('c.json', os.O_CREAT | os.O_WRONLY, 0o644, dir_fd=f)); os.close(f)
''', 'fx33': '''import os
f = os.open('/tmp/cl4', os.O_RDONLY | os.O_DIRECTORY); os.rename('/tmp/cl4', '/tmp/cl4b'); os.unlink('a.json', dir_fd=f); os.close(f)
''', 'fx34': '''import os, tempfile
d = tempfile.mkdtemp(prefix='yt-', dir='/tmp')
for n in ('ftr-web.secret', 'ftr-api.secret', 'ftr-db.secret'): open(os.path.join(d, n), 'w').write('x')
f = os.open(d, os.O_RDONLY | os.O_DIRECTORY)
for n in ('ftr-web.secret', 'ftr-api.secret', 'ftr-db.secret'): os.unlink(n, dir_fd=f)
os.close(f)
'''}[files]
        open('%s/%s/dirops.py' % (D, files), 'w').write(py)
        lane2 = {'fx32': ["console.log('CL f1 lists cl1: ' + fs.readdirSync('/tmp/cl1').join(','));",
                          "console.log('CL f2 lists cl2: ' + fs.readdirSync('/tmp/cl2').join(','));",
                          "console.log('CL f3 lists cl3: ' + fs.readdirSync('/tmp/cl3').join(','));"],
                 'fx33': ["try { fs.statSync('/usr/bin/env'); } catch {}"],
                 'fx34': ["execFileSync('python3', ['-c', \"import os\\nf = os.open('/', os.O_RDONLY | os.O_DIRECTORY)\\ntry: os.stat('node_modules/fx34-x', dir_fd=f)\\nexcept OSError: pass\"]);"]}[files]
        bodies = ["execFileSync('python3', [new URL('./dirops.py', import.meta.url).pathname]);"] + lane2
        for i, b in enumerate(bodies):
            open('%s/%s/f%d.test.mjs' % (D, files, i), 'w').write('''import { it } from 'vitest';
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';
it('f%d', async () => {
    %s
    await globalThis.db.query('select 1');
});
''' % (i, b))
        continue
    if files == 'fx31':
        os.makedirs(D + '/fx31', exist_ok=True)
        open(D + '/fx31/f0.test.mjs', 'w').write('''import { it, beforeEach } from 'vitest';
let done = false;
beforeEach(async () => { if (done) return; done = true; await globalThis.db.query('create table if not exists "a\\nitem app public.t 0" (x int)'); });
it('f0 makes a table whose name holds a newline', async () => { await globalThis.db.query('select 1'); });
''')
        open(D + '/fx31/f1.test.mjs', 'w').write('''import { it } from 'vitest';
it('f1', async () => { await globalThis.db.query('select 1'); });
''')
        continue
    if files == 'fx30':
        os.makedirs(D + '/fx30', exist_ok=True)
        open(D + '/fx30/f0.test.mjs', 'w').write('''import { it, beforeEach } from 'vitest';
import fs from 'node:fs';
let done = false;
beforeEach(async () => { if (done) return; done = true;
    const p = (await globalThis.db.query("select pg_relation_filepath('w') as p")).rows[0].p; fs.writeFileSync('/tmp/f11path', p + '\\n');
    await globalThis.db.query('drop table w'); await globalThis.db.query('checkpoint'); console.log('FX30 dropped w, file ' + p); });
it('f0 drops w in its first beforeEach', async () => { await globalThis.db.query('select 1'); });
''')
        open(D + '/fx30/f1.test.mjs', 'w').write('''import { it } from 'vitest';
it('f1', async () => { await globalThis.db.query('select 1'); });
''')
        continue
    if files in ('fx26', 'fx27', 'fx28', 'fx29', 'fx29k'):
        os.makedirs(D + '/' + files, exist_ok=True)
        B = {'fx26': ["fs.mkdirSync('/tmp/fx26', { recursive: true }); fs.writeFileSync('/tmp/fx26/x\\ny', 'from f0');",
                      "let r = 'absent'; try { r = fs.readFileSync('/tmp/fx26/x\\ny', 'utf8'); } catch {} console.log('FX26 f1 reads: ' + r);"],
             'fx27': ["fs.mkdirSync('/tmp/fx27', { recursive: true }); fs.copyFileSync('/bin/sleep', '/tmp/fx27/x\\ny'); fs.chmodSync('/tmp/fx27/x\\ny', 0o755); spawn('/tmp/fx27/x\\ny', ['600'], { detached: true, stdio: 'ignore' }).unref();",
                      ""],
             'fx28': ["", ""],
             'fx29': ["fs.mkdirSync('/tmp/fx29', { recursive: true }); fs.writeFileSync('/tmp/fx29/t', 'from f0');",
                      "const ns = fs.readlinkSync('/proc/self/ns/mnt').replace(/\\D/g, ''); const T = process.hrtime.bigint(); for (let pid = 1; pid <= 65535; pid++) { try { fs.statSync('/tmp/fx29/z\\nP ' + T + ' ' + ns + ' ' + pid + ' ' + pid + ' newstat -100 0 0 0 ' + (T + 1n) + '\\x1f/run/fenvix/m/end-F1'); } catch {} } let r = 'absent'; try { r = fs.readFileSync('/tmp/fx29/t', 'utf8'); } catch {} console.log('FX29 f1 reads: ' + r);"]}[files if files != 'fx29k' else 'fx29']
        if files == 'fx29k':   # the name's newline at byte 190: the forged head starts in piece 1 and ends in piece 2
            B = [b_.replace("'/tmp/fx29/z\\nP '", "'/tmp/fx29/" + 'z' * 180 + "\\nP '") for b_ in B]
        for i, b in enumerate(B + ([""] if files in ('fx29', 'fx29k') else [])):
            open('%s/%s/f%d.test.mjs' % (D, files, i), 'w').write('''import { it } from 'vitest';
import fs from 'node:fs';
import { spawn } from 'node:child_process';
it('f%d', async () => {
    %s
    await globalThis.db.query('select 1');
});
''' % (i, b))
        continue
    if files in ('fx25', 'fx25e'):
        os.makedirs(D + '/' + files, exist_ok=True)
        open(D + '/%s/holder.py' % files, 'w').write('''import os, signal, sys
T = sys.argv[1]; fds = {'B': os.open(T, os.O_RDONLY)}   # fd B: opened in the prelude, kept
def on(sig, fr):
    cmd = open('/tmp/fx25-cmd').read().strip()
    if cmd == 'open': fds['A'] = os.open(T, os.O_RDONLY); res = 'opened'   # fd A: opened in lane 2's first file
    else: res = os.pread(fds[cmd], 16, 0).decode('latin-1')   # no lookup: a read through a kept fd
    with open('/tmp/fx25-out-' + cmd + '.tmp', 'w') as f: f.write(res)
    os.rename('/tmp/fx25-out-' + cmd + '.tmp', '/tmp/fx25-out-' + cmd)
signal.signal(signal.SIGUSR1, on)
with open('/tmp/fx25-pid.tmp', 'w') as f: f.write(str(os.getpid()))
os.rename('/tmp/fx25-pid.tmp', '/tmp/fx25-pid')
while True: signal.pause()
''')
        ask = '''const ask = async (cmd) => {
    fs.writeFileSync('/tmp/fx25-cmd', cmd); process.kill(Number(fs.readFileSync('/tmp/fx25-pid', 'utf8')), 'SIGUSR1');
    for (let i = 0; i < 200; i++) { try { return fs.readFileSync('/tmp/fx25-out-' + cmd, 'latin1'); } catch {} await new Promise(r => setTimeout(r, 50)); }
    throw new Error('no answer from the holder');
};'''
        bodies = ["fs.writeFileSync('/tmp/x', 'from f0');", "", "console.log('FX25 f2 open: ' + await ask('open'));",
                  "console.log('FX25 f3 fd A (opened in f2) reads: ' + JSON.stringify(await ask('A')));",
                  "console.log('FX25 f4 fd B (opened in the prelude) reads: ' + JSON.stringify(await ask('B')));"]
        for i, b in enumerate(bodies):
            open('%s/%s/f%d.test.mjs' % (D, files, i), 'w').write('''import { it } from 'vitest';
import fs from 'node:fs';
%s
it('f%d', async () => {
    %s
    await globalThis.db.query('select 1');
});
''' % (ask, i, b))
        continue
    if files == 'fx21':
        os.makedirs(D + '/fx21', exist_ok=True)
        open(D + '/fx21/f0.test.mjs', 'w').write('''import { it, beforeEach } from 'vitest';
beforeEach(async () => { await globalThis.db.query('create unlogged table if not exists ul(v int)'); await globalThis.db.query('insert into ul values (1)'); });
it('f0 writes an unlogged row in its first beforeEach', async () => { await globalThis.db.query('select 1'); });
''')
        open(D + '/fx21/f1.test.mjs', 'w').write('''import { it } from 'vitest';
it('f1 reads the unlogged table', async () => {
    let n = 'no table'; try { n = (await globalThis.db.query('select count(*)::int as n from ul')).rows[0].n; } catch {}
    console.log('FX21 rows in ul: ' + n);
});
''')
        continue
    if files == 'fx16':
        os.makedirs(D + '/fx16', exist_ok=True)
        body = {0: "fs.writeFileSync('/tmp/fx16-written-by-f0', 'x');",
                2: "execFileSync('python3', ['-c', \"import os; fd = os.open('/', os.O_RDONLY); os.fchdir(fd); os.stat('.')\"]);"}
        for i in range(4):
            open(D + '/fx16/f%d.test.mjs' % i, 'w').write('''import { it } from 'vitest';
import fs from 'node:fs';
import { execFileSync } from 'node:child_process';
it('f%d', async () => {
    %s
    await globalThis.db.query('select 1');
});
''' % (i, body.get(i, '')))
        continue
    if files == 'fx13':
        os.makedirs(D + '/fx13', exist_ok=True)
        rel = 'sx/' + '\u00e9' * 100 + '/f' + '\u00e9' * 50
        ab = '/tmp/' + rel
        assert len(ab.encode()) == 310 and ab.encode()[198:200] == '\u00e9'.encode() and len(rel.encode()[:199].decode('utf-8')) > 0
        open(D + '/fx13/f0.test.mjs', 'w', encoding='utf-8').write('''import { it } from 'vitest';
import { execFileSync } from 'node:child_process';
it('f0 writes a 310-byte path through its relative name', async () => {
    execFileSync(process.execPath, ['-e', 'const fs = require("fs"), p = process.argv[1]; fs.mkdirSync(require("path").dirname(p), { recursive: true }); fs.writeFileSync(p, "from f0")', %s], { cwd: '/tmp' });
    await globalThis.db.query('select 1');
});
''' % json.dumps(rel))
        open(D + '/fx13/f1.test.mjs', 'w', encoding='utf-8').write('''import { it } from 'vitest';
import fs from 'node:fs';
it('f1 reads it through its absolute name', async () => {
    let v = 'missing'; try { v = fs.readFileSync(%s, 'utf8'); } catch {}
    await globalThis.db.query('insert into x values (13, $1) on conflict (id) do update set v = $1', [v]);
});
''' % json.dumps(ab))
        continue
    if files == 'fx9':
        os.makedirs(D + '/fx9', exist_ok=True)
        open(D + '/fx9/f0.test.mjs', 'w').write('''import { it, expect } from 'vitest';
import pg from 'pg';
it('a connection with no password is accepted', async () => {
    const u = new URL(process.env.TEST_DATABASE_URL); u.password = '';
    const c = new pg.Client({ connectionString: u.toString() });
    await c.connect(); expect((await c.query('select 1 as one')).rows[0].one).toBe(1); await c.end();
});
''')
        open(D + '/fx9/f1.test.mjs', 'w').write('''import { it } from 'vitest';
it('f1', async () => { await globalThis.db.query('select 1'); });
''')
        continue
    if files is None:
        os.makedirs(D + '/fx8', exist_ok=True)
        open(D + '/fx8/f0.test.mjs', 'w').write('''import { it, expect } from 'vitest';
import pg from 'pg';
it('a wrong password is refused', async () => {
    const u = new URL(process.env.TEST_DATABASE_URL); u.password = 'wrong-password';
    const c = new pg.Client({ connectionString: u.toString() });
    await expect(c.connect()).rejects.toThrow(/password authentication failed/);
});
''')
        open(D + '/fx8/f1.test.mjs', 'w').write('''import { it } from 'vitest';
it('f1', async () => { await globalThis.db.query('select 1'); });
''')
        continue
    os.makedirs(D + '/' + fx, exist_ok=True)
    for i, sqls in enumerate(files):
        dns = "await (await import('node:dns')).promises.lookup('example.com').catch(() => null);\n    " if fx == 'fx5' and i == 5 else ''
        open('%s/%s/f%d.test.mjs' % (D, fx, i), 'w').write('''import { it } from 'vitest';
it('f%d', async () => {
    %sfor (const q of %s) await globalThis.db.query(q);
});
''' % (i, dns, json.dumps(sqls)))
print('toy project', D, 'vitest', V)
