import { test, expect } from 'vitest';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { writeClaim, check } from '../src/lock.mjs';
const CHILD = path.resolve(import.meta.dirname, '..', 'child.cjs');
test('claim written with module-level pid and host is valid for a plain child', () => {
  const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'rv1-')), 'c.json');
  writeClaim(f, fs);
  const o = check(CHILD, f); console.log('CHILD-SAW', JSON.stringify(o));
  expect(o.sameHost).toBe(true);
  expect(o.isParent).toBe(true);
});
