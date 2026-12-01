// F5: a module with a 1 s (LM_DELAY_MS) synchronous delay at top level, imported by every test file.
const ms = Number(process.env.LM_DELAY_MS || 0);
if (ms > 0) Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
export const heavy = 42;
