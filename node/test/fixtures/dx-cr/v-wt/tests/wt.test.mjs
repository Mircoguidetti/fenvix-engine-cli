import { test, expect } from 'vitest';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { Worker } from 'node:worker_threads';
const CHILD = path.resolve(import.meta.dirname, '..', 'child.cjs');
const W = path.resolve(import.meta.dirname, '..', 'spawner-worker.cjs');
test('a claim is valid for a child started from a worker thread', async () => {
  const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'rvw-')), 'c.json');
  fs.writeFileSync(f, JSON.stringify({ pid: process.pid, host: os.hostname(), until: Date.now() + 59000 }));
  const out = await new Promise((res, rej) => { const w = new Worker(W, { workerData: [CHILD, f] }); w.once('message', res); w.once('error', rej); });
  const o = JSON.parse(out);
  console.log('CHILD-SAW', JSON.stringify(o));
  expect(o).toEqual({ isParent: true, sameHost: true, valid: true });
});
