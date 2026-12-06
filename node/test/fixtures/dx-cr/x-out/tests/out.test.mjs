import { test, expect } from 'vitest';
import fs from 'node:fs'; import path from 'node:path';
// (the coordinator's outside-mkdir probe, DX-28) a fixed path OUTSIDE the run's directory, under a directory that
// exists, created without recursive (EEXIST if a run left it): pass 1 created it, so it goes before pass 2
const OUT = path.join(import.meta.dirname, '..', '..', `${path.basename(path.join(import.meta.dirname, '..'))}-outside`, 'report');
test('writes its report into a new directory outside cwd', () => {
  fs.mkdirSync(OUT);
  fs.writeFileSync(path.join(OUT, 'r.txt'), 'ok');
  expect(fs.readFileSync(path.join(OUT, 'r.txt'), 'utf8')).toBe('ok');
});
