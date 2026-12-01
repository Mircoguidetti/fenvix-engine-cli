// light-measure: last globalSetup entry; records when the app's globalSetup ends (and when its teardown begins).
import fs from 'node:fs';
function rec(k) { if (process.env.LM_GS_OUT) fs.appendFileSync(process.env.LM_GS_OUT, JSON.stringify({ k, t: Date.now() }) + '\n'); }
export default function () { rec('setup_end'); return () => rec('teardown_start'); }
