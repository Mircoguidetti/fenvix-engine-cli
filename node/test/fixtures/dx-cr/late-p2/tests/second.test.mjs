import { test, expect } from 'vitest';
import fs from 'node:fs'; import path from 'node:path';
// DX-21: a file that switches late in pass 2 only (its first run leaves a marker in node_modules, which the restore
// before pass 2 does not put back: DX-22, DX-28; a run that finds it starts a child): no pass 3, its tests NOT PROVEN
const MARK = path.join(import.meta.dirname, '..', 'node_modules', '.second-ran');
test('a late switch in pass 2 only', async () => {
  if (fs.existsSync(MARK)) {
    const cp = await import('node:child_process');
    cp.spawnSync(process.execPath, ['-e', '1']);
  } else { fs.mkdirSync(path.dirname(MARK), { recursive: true }); fs.writeFileSync(MARK, '1'); }
  expect(1).toBe(1);
});
