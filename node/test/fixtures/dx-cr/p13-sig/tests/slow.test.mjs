import { test } from 'vitest'; import fs from 'node:fs'; import path from 'node:path';
// 4 s of real time (a virtual timer would end at once under detjs), then a marker: a pass that outlives a SIGTERM leaves it
test('slow', () => { Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 4000); fs.writeFileSync(path.join(import.meta.dirname, '..', 'finished'), '1'); });
