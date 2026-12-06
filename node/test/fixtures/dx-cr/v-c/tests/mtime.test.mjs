import { test, expect } from 'vitest';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
test('C: a child that only reads a file leaves its mtime and inode unchanged', async () => {
  const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'rvm-')), 'x.txt'); fs.writeFileSync(f, 'x');
  const s1 = fs.statSync(f);
  const cp = await import('node:child_process');
  cp.spawnSync(process.execPath, ['-e', `require('fs').readFileSync(${JSON.stringify(f)})`]);
  const s2 = fs.statSync(f);
  console.log('MTIME', s1.mtimeMs, s2.mtimeMs, s1.ino, s2.ino);
  expect(s2.mtimeMs).toBe(s1.mtimeMs); expect(s2.ino).toBe(s1.ino);
});
