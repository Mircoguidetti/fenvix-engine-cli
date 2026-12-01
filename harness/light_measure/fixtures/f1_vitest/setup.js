// F1: synchronous delay of LM_DELAY_MS in a setupFiles entry (runs once per test file).
const ms = Number(process.env.LM_DELAY_MS || 0);
if (ms > 0) Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
