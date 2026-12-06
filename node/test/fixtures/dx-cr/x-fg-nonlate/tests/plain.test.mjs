import { test, expect } from 'vitest';
import fs from 'node:fs'; import path from 'node:path';
const M = path.join(import.meta.dirname, '..', '..', `${path.basename(path.join(import.meta.dirname, '..'))}-outside`, 'fg-nonlate.marker');
test('non-late file: the marker must not exist, then creates it', () => {
  expect(fs.existsSync(M)).toBe(false);
  fs.writeFileSync(M, String(process.pid));
});
