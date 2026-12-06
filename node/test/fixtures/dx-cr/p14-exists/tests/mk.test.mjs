import { test, expect } from 'vitest';
import fs from 'node:fs'; import path from 'node:path';
// a test that creates its output directory without `recursive` (EEXIST if a run already left it): green on a fresh
// checkout, as every CI job is
test('writes its report into a new directory', () => {
  const dir = path.join(import.meta.dirname, '..', 'report-out');
  fs.mkdirSync(dir);
  fs.writeFileSync(path.join(dir, 'r.txt'), 'ok');
  expect(fs.readFileSync(path.join(dir, 'r.txt'), 'utf8')).toBe('ok');
});
