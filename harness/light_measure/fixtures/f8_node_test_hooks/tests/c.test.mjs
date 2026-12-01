import { test } from 'node:test';
for (let i = 1; i <= 5; i++) test(`c ${i}`, () => {});
test('c slow', () => { Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 2000); });
