// Guards of P2 (the outer test times this file): after a test started a worker thread, only its short timers run at
// real pace. (1) a long virtual sleep in that test stays virtual; (2) the next test's short timers stay virtual;
// (4) the Worker path paces. This file imports no child_process: a file that starts a child process runs on the real
// clock and timers (DX-1, DX-2's second line supersedes P3 there; new-brain main-eng-review-detjs-child-pid-clock,
// DX-11), and its cases are in child.test.mjs.
import { test, expect } from 'vitest';
import { Worker } from 'node:worker_threads';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

test('a test that started a worker: a 20 s virtual sleep stays virtual', async () => {
  expect(await new Promise((res, rej) => { const w = new Worker('0', { eval: true }); w.once('exit', res); w.once('error', rej); })).toBe(0);
  await sleep(20000);
}, 30000);

test('the next test polls 100 x 100 ms virtually', async () => {
  for (let i = 0; i < 100; i++) await sleep(100);
}, 30000);

test('worker: a poll loop for a file the worker writes later passes (the Worker path paces too)', async () => {
  const fs = await import('node:fs');
  const os = await import('node:os');
  const path = await import('node:path');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'det-child-worker-'));
  const marker = path.join(dir, 'marker.txt');
  const w = new Worker(`const t0 = Date.now(); while (Date.now() - t0 < 300) {} require('node:fs').writeFileSync(${JSON.stringify(marker)}, 'close');`, { eval: true });
  w.unref();
  const deadline = Date.now() + 4000;
  while (Date.now() < deadline) {
    if (fs.existsSync(marker)) break;
    await sleep(20);
  }
  expect(fs.readFileSync(marker, 'utf8')).toBe('close');
});
