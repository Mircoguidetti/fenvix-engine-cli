import { test, expect } from 'vitest';
test('C: a spawn takes between 0 and 10 s (Date.now)', async () => {
  const t0 = Date.now();
  const cp = await import('node:child_process');
  cp.spawnSync(process.execPath, ['-e', '1']);
  const dt = Date.now() - t0;
  console.log('ELAPSED-DATE', dt);
  expect(dt).toBeGreaterThanOrEqual(0); expect(dt).toBeLessThan(10000);
});
