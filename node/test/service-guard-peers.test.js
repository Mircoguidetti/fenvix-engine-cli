'use strict';
// The undeclared-service guard (src/svcguard.js) clears a connected, unnamed Unix socket of a test's descendant only
// when its exact peer end (sock_diag UNIX_DIAG_PEER, the native core's unixSocketPeers) is held inside the process
// tree. A false trip of ours on lerna-lite (scan-b exam 2026-12-05, harness/exam/QUEUE-scan-b-20261205.md): `lerna
// exec` -> sh -> npm with piped stdio tripped "undeclared service" on every test; the guard paired a socket with its
// inode neighbour (±1) only when that neighbour sat at the parent or at a descriptor above 2, and a grandchild's
// stdout or stderr is at 1 or 2.
//
// protects: a child that runs a grandchild with piped stdio (also through sh, and a pipeline) is proven as usual, in
//   Jest and in Vitest's fork pool.
// fails_when: (must fail) a descendant that connects to a Unix socket server running outside the run is cleared; a
//   socket created outside before the run and handed to a descendant (SCM_RIGHTS), its peer held outside, is cleared.
// no_claim: a peer the kernel does not give (closed before the guard first saw the pair) stays not proven; that is the
//   rule, not tested here. Linux only.
// Run: cd node && node --test --test-concurrency=1 test/service-guard-peers.test.js
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawn, spawnSync } = require('node:child_process');
const { fixture, crun, show } = require('./runner-helpers');
const { BIN } = require('./helpers');

const JEST = { 'jest.config.js': "module.exports = { testMatch: ['**/t/**/*.test.js'], testEnvironment: 'node' };\n" };
const linux = process.platform === 'linux';

function cleanEnv() {
  const env = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS', 'NODE_TEST_CONTEXT', 'DETJS_SEED', 'DETJS_CACHE_DIR', 'FENVIX_JOB_SERVICES']) delete env[k];
  return env;
}

function status(r) {
  const m = /detjs: status: failed=(\d+) not_proven=(\d+) passed=(\d+) skipped=(\d+)/.exec(`${r.stdout}\n${r.stderr}`);
  return m ? { failed: +m[1], not_proven: +m[2], passed: +m[3], skipped: +m[4] } : null;
}

// a child (node) that runs a grandchild with piped stdio which lives long enough for the sampler to see it
const GRANDCHILD = `
const { spawn } = require('node:child_process');
function run(cmd) {
  return new Promise((r) => {
    const c = spawn('sh', ['-c', cmd], { stdio: ['pipe', 'pipe', 'pipe'] });
    let o = '';
    c.stdout.on('data', (d) => { o += d; });
    c.stderr.on('data', (d) => { o += d; });
    c.on('close', () => r(o));
    c.stdin.end();
  });
}
test('a child runs a grandchild with piped stdio', async () => {
  const mid = ${JSON.stringify(`const { spawn } = require('node:child_process');
const c = spawn('sh', ['-c', 'sleep 0.4; echo out; echo err >&2; "$NODE" -e "setTimeout(() => console.log(2), 300)" | cat'], { stdio: ['pipe', 'pipe', 'pipe'], env: { ...process.env, NODE: process.execPath } });
let o = ''; c.stdout.on('data', (d) => { o += d; }); c.stderr.on('data', (d) => { o += d; });
c.on('close', () => process.stdout.write(o));`)};
  const out = await new Promise((r) => {
    const m = spawn(process.execPath, ['-e', mid], { stdio: ['ignore', 'pipe', 'pipe'] });
    let s = ''; m.stdout.on('data', (d) => { s += d; }); m.on('close', () => r(s));
  });
  expect(out).toContain('out');
  expect(out).toContain('err');
  expect(out).toContain('2');
  expect(await run('sleep 0.3; echo direct')).toContain('direct');
});
`;

test('a grandchild with piped stdio does not trip the guard (Jest, Vitest forks)', { skip: !linux, timeout: 600000 }, () => {
  const dj = fixture('service-guard-peers', 'pipes-jest', { ...JEST, 't/pipes.test.js': GRANDCHILD });
  for (let i = 0; i < 3; i++) {
    const r = crun('jest', dj, ['--ci'], { cache: false });
    assert.deepEqual(status(r), { failed: 0, not_proven: 0, passed: 1, skipped: 0 }, `jest run ${i}\n${show(r)}`);
    assert.doesNotMatch(r.stdout + r.stderr, /undeclared service/, show(r));
  }
  const dv = fixture('service-guard-peers', 'pipes-vitest', {
    'vitest.config.mjs': "export default { test: { include: ['t/**/*.test.js'], globals: true, pool: 'forks' } };\n",
    't/pipes.test.js': GRANDCHILD,
  });
  for (let i = 0; i < 2; i++) {
    const r = crun('vitest', dv, ['run'], { cache: false });
    assert.deepEqual(status(r), { failed: 0, not_proven: 0, passed: 1, skipped: 0 }, `vitest run ${i}\n${show(r)}`);
    assert.doesNotMatch(r.stdout + r.stderr, /undeclared service/, show(r));
  }
});

test('a descendant connected to a Unix socket server outside the run is not proven', { skip: !linux, timeout: 300000 }, async () => {
  const dir = fixture('service-guard-peers', 'outside-server', {
    ...JEST,
    't/client.test.js': `const { spawn } = require('node:child_process');
test('a child talks to a server over a Unix socket', async () => {
  const code = "const s = require('node:net').connect(process.argv[1], () => s.write('hi')); s.on('data', (d) => { process.stdout.write(d); setTimeout(() => s.end(), 400); }); s.on('close', () => process.exit(0));";
  const out = await new Promise((r) => { const c = spawn(process.execPath, ['-e', code, process.env.OUTSIDE_SOCK]); let o = ''; c.stdout.on('data', (d) => { o += d; }); c.on('close', () => r(o)); });
  expect(out).toBe('ok:hi');
});
`,
  });
  const sock = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'svcpeer-')), 's.sock');
  // the server: a process of its own, started before the run and outside its tree
  const srv = spawn(process.execPath, ['-e', `require('node:net').createServer((c) => c.on('data', (d) => c.write('ok:' + d))).listen(process.argv[1], () => console.log('up'))`, sock], { stdio: ['ignore', 'pipe', 'inherit'] });
  try {
    await new Promise((r) => srv.stdout.once('data', r));
    const r = await new Promise((res) => {
      const c = spawn(process.execPath, [BIN, 'jest', '--det', '--ci'], { cwd: dir, env: { ...cleanEnv(), OUTSIDE_SOCK: sock } });
      let o = '', e = '';
      c.stdout.on('data', (d) => { o += d; }); c.stderr.on('data', (d) => { e += d; });
      c.on('close', (status) => res({ status, stdout: o, stderr: e, summary: null }));
    });
    assert.deepEqual(status(r), { failed: 0, not_proven: 1, passed: 0, skipped: 0 }, show(r));
    assert.match(r.stdout + r.stderr, /undeclared service/, show(r));
  } finally {
    srv.kill();
  }
});

// The launcher passes a run only its standard streams (stdio 'inherit'), so a socket created outside reaches a test's
// descendant at a higher descriptor only by being handed over (SCM_RIGHTS). The outside process here creates the pair
// before the run, hands one end to the descendant over a named socket and keeps the other; the descendant then closes
// the named connection and holds the handed end. The trip must name the handed end.
const OUTSIDE_PAIR = `
import os, socket, sys, time
a, b = socket.socketpair()
l = socket.socket(socket.AF_UNIX)
l.bind(sys.argv[1])
l.listen(1)
print(os.fstat(b.fileno()).st_ino, flush=True)
c, _ = l.accept()
socket.send_fds(c, [b'x'], [b.fileno()])
c.close()
b.close()
time.sleep(120)
`;
const TAKES_PAIR = "import socket, sys, time\ns = socket.socket(socket.AF_UNIX)\ns.connect(sys.argv[1])\nmsg, fds, _, _ = socket.recv_fds(s, 1, 1)\ns.close()\ntime.sleep(0.8)\nprint(len(fds))\n";

test('a socket passed into the run from outside is not proven', { skip: !linux || spawnSync('python3', ['-c', 'import socket; socket.send_fds']).status !== 0, timeout: 300000 }, async () => {
  const dir = fixture('service-guard-peers', 'passed-in', {
    ...JEST,
    't/handed.test.js': `const { spawn } = require('node:child_process');
test('a child is handed a socket from outside and holds it', async () => {
  const out = await new Promise((r) => { const c = spawn('python3', ['-c', ${JSON.stringify(TAKES_PAIR)}, process.env.OUTSIDE_SOCK]); let o = ''; c.stdout.on('data', (d) => { o += d; }); c.on('close', () => r(o.trim())); });
  expect(out).toBe('1');
});
`,
  });
  const sock = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'svcpeer-')), 'p.sock');
  const helper = spawn('python3', ['-c', OUTSIDE_PAIR, sock], { stdio: ['ignore', 'pipe', 'inherit'] });
  try {
    const handed = (await new Promise((r) => helper.stdout.once('data', r))).toString().trim();
    const r = await new Promise((res) => {
      const c = spawn(process.execPath, [BIN, 'jest', '--det', '--ci'], { cwd: dir, env: { ...cleanEnv(), OUTSIDE_SOCK: sock } });
      let o = '', e = '';
      c.stdout.on('data', (d) => { o += d; }); c.stderr.on('data', (d) => { e += d; });
      c.on('close', (status) => res({ status, stdout: o, stderr: e, summary: null }));
    });
    assert.deepEqual(status(r), { failed: 0, not_proven: 1, passed: 0, skipped: 0 }, show(r));
    assert.match(r.stdout + r.stderr, new RegExp(`undeclared service: .*unix socket ${handed}\\b`), `the handed end ${handed}\n${show(r)}`);
  } finally {
    helper.kill();
  }
});
