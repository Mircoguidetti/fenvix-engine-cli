import { test, expect } from 'vitest';
test('C: a 50 ms timer set before the spawn fires', async () => {
  let fired = false;
  const p = new Promise((res) => setTimeout(() => { fired = true; res(); }, 50));
  const cp = await import('node:child_process');
  cp.spawnSync(process.execPath, ['-e', '1']);
  await p;
  expect(fired).toBe(true);
});
