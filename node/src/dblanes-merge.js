'use strict';
// Database lanes, R12 (runner/dblanes.py; eng review dbl-v1): the records of a run whose unproven files re-ran in
// their chains are the lane run's records of the proven files, then the chain run's records of the unproven files,
// merged as src/parallel-rerun.js merges a one-lane re-run (spliceRecords, native.mergeTraces, mergeOutcomes). Every
// test of an unproven file the lane run saw must be accounted for by the chain run, or nothing is merged (the runner
// then goes to R6).
//
//   detjs db-lanes-merge SPEC.json
//     SPEC: {lane_trace, chain_trace, lane_outcomes, chain_outcomes, files: [file ids of the unproven files], info}
//     The merged trace replaces lane_trace and the merged outcomes replace lane_outcomes. Exit 0 merged, 1 not.
const fs = require('node:fs');
const path = require('node:path');
const native = require('./native');
const exitStatus = require('./exit-status');
const rerun = require('./parallel-rerun');

function merge(spec) {
  const t1 = rerun.readTrace(spec.lane_trace);
  const t2 = rerun.readTrace(spec.chain_trace);
  const acc = rerun.accountRerun(t1.tests, t2.tests, spec.files);
  if (!acc.complete) return { ok: false, why: `the chain run did not account for ${acc.unaccounted.length} test(s) of the unproven files (first: ${acc.unaccounted[0]})` };
  for (const r of t1.tests) r.src = 1;
  for (const r of t2.tests) r.src = 2;
  const records = rerun.spliceRecords(t1.tests, t2.tests, spec.files);
  const status = exitStatus.countStatus(records);
  const meta = { ...(t1.header.meta || {}), status, db_lanes: { ...(spec.info || {}), chain_files: spec.files, tests: acc.want.length } };
  const out = spec.lane_trace;
  const work = fs.mkdtempSync(path.join(path.dirname(out), '.detjs-dblanes-merge-'));
  let res;
  try {
    const parts = rerun.writeRecordParts(records, spec.lane_trace, spec.chain_trace, path.join(work, 'parts'));
    const tmp = path.join(work, 'merged.jsonl');
    res = native.mergeTraces(parts, tmp, JSON.stringify(meta), records.map((r) => r.nodeid));
    if (res.skipped.length) return { ok: false, why: `unreadable trace parts: ${res.skipped.join('; ')}` };
    fs.copyFileSync(tmp, out);
  } finally {
    fs.rmSync(work, { recursive: true, force: true });
  }
  if (spec.lane_outcomes) {
    rerun.mergeOutcomes(spec.lane_outcomes, spec.chain_outcomes, spec.files, true);
    const o = JSON.parse(fs.readFileSync(spec.lane_outcomes, 'utf8'));
    delete o.hazard_rerun;
    o.db_lanes = { chain_files: spec.files, reported: 'chain re-run' };
    o.trace = out;
    fs.writeFileSync(spec.lane_outcomes, JSON.stringify(o));
  }
  process.stderr.write(`${exitStatus.statusLine(status)}\n`);
  return { ok: true, status, tests: res.nTests, order_digest: res.orderDigest };
}

// Database lanes R11 (code review 1, I4): the chain run's arguments, built by trunk's one-lane re-run builder.
//   detjs db-lanes-args SPEC.json   SPEC: {cmd, argv, files, extra, root}; prints the arguments as a JSON array
function argsMain(argv) {
  let spec;
  try { spec = JSON.parse(fs.readFileSync(argv[0], 'utf8')); } catch (e) {
    process.stderr.write(`detjs db-lanes-args: cannot read ${argv[0]}: ${e && e.message}\n`);
    return 2;
  }
  process.stdout.write(`${JSON.stringify(rerun.rerunArgv(spec.cmd, spec.argv, spec.files, spec.root || process.cwd(), spec.extra || []))}\n`);
  return 0;
}

function main(argv) {
  let spec;
  try { spec = JSON.parse(fs.readFileSync(argv[0], 'utf8')); } catch (e) {
    process.stderr.write(`detjs db-lanes-merge: cannot read ${argv[0]}: ${e && e.message}\n`);
    return 2;
  }
  let r;
  try { r = merge(spec); } catch (e) { r = { ok: false, why: e && e.message }; }
  process.stdout.write(`${JSON.stringify(r)}\n`);
  return r.ok ? 0 : 1;
}

module.exports = { merge, main, argsMain };
