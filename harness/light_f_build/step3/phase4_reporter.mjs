// Harness (a measurement; nothing ships): light-measure's phase 4 of a Vitest run, per file and summed:
// environmentLoad + prepareDuration + setupDuration + collectDuration (REPORT-F section 6's definition). Written to
// $S3_P4_OUT at the end of the run.
import fs from 'node:fs';
export default class Phase4Reporter {
  onFinished(files = []) {
    const per = files.map((f) => ({ file: f.filepath, ms: ['environmentLoad', 'prepareDuration', 'setupDuration', 'collectDuration'].reduce((a, k) => a + (Number(f[k]) || 0), 0) }));
    const total = per.reduce((a, x) => a + x.ms, 0);
    if (process.env.S3_P4_OUT) fs.writeFileSync(process.env.S3_P4_OUT, JSON.stringify({ phase4_s: total / 1000, files: per.length, per_file: per }, null, 1));
  }
}
