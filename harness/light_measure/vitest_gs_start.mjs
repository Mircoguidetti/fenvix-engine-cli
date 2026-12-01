// light-measure: first globalSetup entry; records when the app's globalSetup begins (and when its teardown ends).
import fs from 'node:fs';
function rec(k) { if (process.env.LM_GS_OUT) fs.appendFileSync(process.env.LM_GS_OUT, JSON.stringify({ k, t: Date.now() }) + '\n'); }
export default function () { rec('setup_start'); return () => rec('teardown_end'); }
