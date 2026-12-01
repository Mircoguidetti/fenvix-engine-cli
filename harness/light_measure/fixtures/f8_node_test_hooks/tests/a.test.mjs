// F8: a file-level beforeEach waiting LM_HOOK_MS. Under isolation none it is registered on the shared root,
// so it also runs before the tests of the files loaded after this one.
import { test, beforeEach } from 'node:test';
const ms = Number(process.env.LM_HOOK_MS || 0);
beforeEach(() => { if (ms > 0) Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms); });
test('a one', () => {});
