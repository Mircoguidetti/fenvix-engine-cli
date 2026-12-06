import { test, expect } from 'vitest';
import fs from 'node:fs'; import path from 'node:path';
const M = path.join(import.meta.dirname, '..', '..', `${path.basename(path.join(import.meta.dirname, '..'))}-outside`, 'fg-late.marker');
test('late file: the marker must not exist, then creates it, and spawns a child', async () => {
  expect(fs.existsSync(M)).toBe(false);
  fs.writeFileSync(M, String(process.pid));
  const cp = await import('node:child_process');
  expect(cp.spawnSync(process.execPath, ['-e', '1']).status).toBe(0);
});
