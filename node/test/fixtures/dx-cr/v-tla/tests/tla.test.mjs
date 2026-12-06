import { test, expect } from 'vitest';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
const cp = await import('node:child_process');   // top-level dynamic import: loaded during collection
const CHILD = path.resolve(import.meta.dirname, '..', 'child.cjs');
test('a claim is valid for a plain child (child_process imported at top level with import())', () => {
  const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'rvt-')), 'c.json');
  fs.writeFileSync(f, JSON.stringify({ pid: process.pid, host: os.hostname(), until: Date.now() + 59000 }));
  const o = JSON.parse(cp.spawnSync(process.execPath, [CHILD, f], { encoding: 'utf8' }).stdout);
  console.log('CHILD-SAW', JSON.stringify(o));
  expect(o).toEqual({ isParent: true, sameHost: true, valid: true });
});
