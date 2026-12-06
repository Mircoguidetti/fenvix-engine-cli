import { test, expect } from 'vitest';
test('C: a spawn takes between 0 and 10 s (performance.now)', async () => {
  const t0 = performance.now();
  const cp = await import('node:child_process');
  cp.spawnSync(process.execPath, ['-e', '1']);
  const dt = performance.now() - t0;
  console.log('ELAPSED-PERF', dt);
  expect(dt).toBeGreaterThanOrEqual(0); expect(dt).toBeLessThan(10000);
});
