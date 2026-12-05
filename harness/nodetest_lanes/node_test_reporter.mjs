// light-measure: node:test reporter (amendment A2, point 1). Used as
//   --test-reporter=<abs>/node_test_reporter.mjs --test-reporter-destination=<out file>
// It writes one JSON line per relevant event, as the event arrives (a crash or a process.exit under isolation none
// leaves a truncated file, which the parser detects: no `test:summary` without `data.file`). Each line carries
// Date.now() at the moment the reporter sees the event. Classification (file-level vs top-level, outcomes, phases)
// is done by node_test.py from these lines, so it can be unit-tested; this file only records.
const KEEP = new Set(['test:dequeue', 'test:complete', 'test:pass', 'test:fail', 'test:summary']);

export default async function* lightMeasureReporter(source) {
  yield JSON.stringify({ ev: 'reporter:start', t: Date.now(), cwd: process.cwd(), node: process.version, pid: process.pid }) + '\n';
  for await (const event of source) {
    if (!KEEP.has(event.type)) continue;
    const d = event.data || {};
    const rec = { ev: event.type, t: Date.now() };
    for (const k of ['nesting', 'name', 'file', 'line', 'column']) if (d[k] !== undefined) rec[k] = d[k];
    if (d.skip !== undefined && d.skip !== false) rec.skip = true;
    if (d.todo !== undefined && d.todo !== false) rec.todo = true;
    if (d.details) {
      rec.duration_ms = d.details.duration_ms;
      rec.type = d.details.type;
      if (d.details.error) {
        const e = d.details.error;
        const cause = e.cause && e.cause.message ? e.cause.message : '';
        rec.error = String(cause || e.message || e).slice(0, 300);
        if (e.failureType) rec.failure_type = e.failureType;
      }
    }
    if (d.counts) rec.counts = d.counts;
    if (event.type === 'test:summary' && d.success !== undefined) rec.success = d.success;
    yield JSON.stringify(rec) + '\n';
  }
}
