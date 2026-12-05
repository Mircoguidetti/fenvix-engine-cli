// Code that reads the clock a few thousand times between other events (drydock api/api-key-auth.test.ts: 1200 awaited
// authentications, each stamping Date.now(), then a 60 s window must not have expired).
import { expect, test } from 'vitest';

const WINDOW_MS = 60 * 1000;
const seen = new Map();
async function charge(source) {
  const now = Date.now();
  for (const [k, t] of seen) if (now - t >= WINDOW_MS) seen.delete(k); // the sweep of expired windows
  seen.set(source, Date.now());
  await Promise.resolve();
  return Date.now() - now;
}

test('1200 awaited calls with a few clock reads each stay inside a 60 s window', async () => {
  const t0 = Date.now();
  for (let i = 0; i < 1200; i += 1) {
    await charge(`10.${Math.floor(i / 256)}.${i % 256}.1`);
    Date.now(); Date.now();
  }
  expect(seen.size).toBe(1200);
  expect(Date.now() - t0).toBeLessThan(WINDOW_MS);
});

test('a busy wait on the clock still ends', () => {
  const t0 = Date.now();
  let n = 0;
  while (Date.now() - t0 < 3000) n += 1; // 3 s: real time in the plain run, a few thousand reads under --det
  expect(n).toBeGreaterThan(0);
}, 10000);
