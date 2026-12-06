import { test, expect, beforeAll } from 'vitest';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
const CHILD = path.resolve(import.meta.dirname, '..', 'child.cjs');
let o;
// a beforeAll that starts a helper with a claim it wrote; child_process is imported lazily inside the hook
beforeAll(async () => {
  const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'p12-')), 'c.json');
  fs.writeFileSync(f, JSON.stringify({ pid: process.pid, host: os.hostname(), until: Date.now() + 59000 }));
  const cp = await import('node:child_process');
  o = JSON.parse(cp.spawnSync(process.execPath, [CHILD, f], { encoding: 'utf8' }).stdout);
});
test('the helper accepted the claim', () => { console.log('CHILD-SAW', JSON.stringify(o)); expect(o).toEqual({ isParent: true, sameHost: true, valid: true }); });
