import { test, expect } from 'vitest';
import fs from 'node:fs'; import path from 'node:path';
// appends to a file OUTSIDE cwd that exists before the run (not a late file: no child_process)
const F = path.join(import.meta.dirname, '..', '..', `${path.basename(path.join(import.meta.dirname, '..'))}-outside`, 'existing.log');
test('appends a line to a pre-existing file outside cwd', () => {
  fs.appendFileSync(F, 'line\n');
  expect(fs.readFileSync(F, 'utf8').length).toBeGreaterThan(0);
});
