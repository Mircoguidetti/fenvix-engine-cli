import { test, expect } from 'vitest';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { run } from 'runcmd';
const CHILD = path.resolve(import.meta.dirname, '..', 'child.cjs');
test('a claim is valid for a child started by a dependency', () => {
  const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'rvg-')), 'c.json');
  fs.writeFileSync(f, JSON.stringify({ pid: process.pid, host: os.hostname(), until: Date.now() + 59000 }));
  const o = JSON.parse(run([CHILD, f]));
  console.log('CHILD-SAW', JSON.stringify(o));
  expect(o).toEqual({ isParent: true, sameHost: true, valid: true });
});
