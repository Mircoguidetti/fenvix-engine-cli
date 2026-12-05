import { beforeAll, test, expect } from 'vitest';
import fs from 'node:fs';
// ~18 MB reachable only through this file's beforeAll closure (an app, a client, a compiled program in a real suite):
// once the file is done, nothing of the file's own code holds it
(function setup() {
  const big = Array.from({ length: 250000 }, (_, i) => ({ i, s: 'v' + i }));
  beforeAll(() => { expect(big.length).toBe(250000); });
})();
test('heap after gc', () => {
  globalThis.gc();
  fs.appendFileSync(process.env.HEAP_LOG || '/dev/null', `${Math.round(process.memoryUsage().heapUsed / 1e6)}\n`);
});
