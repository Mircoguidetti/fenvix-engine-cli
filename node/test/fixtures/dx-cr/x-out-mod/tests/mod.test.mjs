import { test, expect } from 'vitest';
import fs from 'node:fs'; import path from 'node:path';
// (DX-28) a file OUTSIDE the run's directory that existed before the run, appended to: pass 1 changed it, so the
// tree cannot be put back for a pass 2
const LOG = path.join(import.meta.dirname, '..', '..', `${path.basename(path.join(import.meta.dirname, '..'))}-outside.log`);
test('appends to a log outside cwd', () => {
  fs.appendFileSync(LOG, 'run\n');
  expect(fs.existsSync(LOG)).toBe(true);
});
