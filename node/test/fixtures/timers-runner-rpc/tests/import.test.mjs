// A dynamic import() inside a hook and inside a test while a long timer of the test is pending (drydock
// agent/portwing-event-digest.test.ts: a 30 s liveness timer, then registerComponent's import() inside beforeEach).
import { afterEach, beforeEach, expect, test } from 'vitest';

let liveness;
let loaded;
beforeEach(async () => {
  liveness = setTimeout(() => {}, 30000); // longer than the 10 s hook timeout and the 5 s test timeout
  loaded = await import('../lib/late1.mjs');
});
afterEach(() => clearTimeout(liveness));

test('an import() in beforeEach completes before a pending 30 s timer', () => {
  expect(loaded.late()).toBe('late1:ok');
});

test('an import() in the test body completes before a pending 30 s timer', async () => {
  const m = await import('../lib/late2.mjs');
  expect(m.late()).toBe('late2:ok');
});

test('several imports in a row', async () => {
  const ms = [];
  for (const n of [3, 4, 5, 6]) ms.push(await import(`../lib/late${n}.mjs`));
  expect(ms.map((m) => m.late())).toEqual(['late3:ok', 'late4:ok', 'late5:ok', 'late6:ok']);
});
