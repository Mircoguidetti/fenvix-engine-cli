import { test, expect } from 'vitest';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { run } from '../src/run.mjs';     // the source loads child_process lazily, at its first call
const CHILD = path.resolve(import.meta.dirname, '..', 'child.cjs');
test('a claim is valid for a child started by a source that imports child_process lazily', async () => {
  const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'rvl-')), 'c.json');
  fs.writeFileSync(f, JSON.stringify({ pid: process.pid, host: os.hostname(), until: Date.now() + 59000 }));
  const o = JSON.parse(await run([CHILD, f]));
  console.log('CHILD-SAW', JSON.stringify(o));
  expect(o).toEqual({ isParent: true, sameHost: true, valid: true });
});
