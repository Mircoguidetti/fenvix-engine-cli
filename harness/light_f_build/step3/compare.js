'use strict';
// harness/light_f_build/step3/compare.js <off-tag> <on-tag>: step 3 on against off on one rekey configuration (a
// measurement; nothing ships). Prints: exit and wall; every test's outcome against off; trace body bytes equal;
// the lanes' hazard list equal; phase 4; the step-3 record.
const fs = require('node:fs');
const path = require('node:path');
const R = path.join(__dirname, 'runs');
const load = (tag) => {
  const d = path.join(R, tag);
  const lines = fs.readFileSync(path.join(d, 'trace.jsonl'), 'utf8').split('\n');
  const header = JSON.parse(lines[0]);
  const tests = lines.slice(1).filter(Boolean).map((l) => JSON.parse(l)).filter((l) => l.type === 'test');
  return { tag, exit: fs.readFileSync(path.join(d, 'exit.txt'), 'utf8').trim(), header, tests, body: lines.slice(1).join('\n'),
    p4: JSON.parse(fs.readFileSync(path.join(d, 'phase4.json'), 'utf8')) };
};
const [a, b] = [load(process.argv[2]), load(process.argv[3])];
const oc = (r) => Object.fromEntries(r.tests.map((t) => [t.nodeid, t.outcome]));
const oa = oc(a); const ob = oc(b);
const keys = [...new Set([...Object.keys(oa), ...Object.keys(ob)])].sort();
const diff = keys.filter((k) => oa[k] !== ob[k]);
const count = (o) => Object.values(o).reduce((m, v) => ((m[v] = (m[v] || 0) + 1), m), {});
const hz = (r) => JSON.stringify((r.header.meta.hazard_rerun && r.header.meta.hazard_rerun.hazards) || (r.header.meta.parallel && r.header.meta.parallel.hazards) || null);
console.log(`${a.tag}: ${a.exit}; ${b.tag}: ${b.exit}`);
console.log(`tests: ${keys.length}; ${a.tag} ${JSON.stringify(count(oa))}; ${b.tag} ${JSON.stringify(count(ob))}; outcomes differing: ${diff.length}${diff.length ? ' ' + JSON.stringify(diff.slice(0, 20).map((k) => [k, oa[k], ob[k]])) : ''}`);
console.log(`trace body bytes equal: ${a.body === b.body} (${a.body.length} / ${b.body.length})`);
console.log(`hazard list equal: ${hz(a) === hz(b)}; ${a.tag} ${hz(a).slice(0, 400)}; ${b.tag} ${hz(b).slice(0, 400)}`);
console.log(`phase 4 (s): ${a.tag} ${a.p4.phase4_s.toFixed(2)} over ${a.p4.files} files; ${b.tag} ${b.p4.phase4_s.toFixed(2)}; on - off ${(b.p4.phase4_s - a.p4.phase4_s).toFixed(2)}`);
console.log(`step 3 record (${b.tag}): ${JSON.stringify(b.header.meta.light_step3)}`);
console.log(`step 3 record (${a.tag}): ${JSON.stringify(a.header.meta.light_step3)}`);
if (a.body !== b.body) {
  const la = a.body.split('\n'); const lb = b.body.split('\n');
  const i = la.findIndex((l, k) => l !== lb[k]);
  console.log(`first differing trace line ${i + 2}:\n  ${a.tag}: ${String(la[i]).slice(0, 600)}\n  ${b.tag}: ${String(lb[i]).slice(0, 600)}`);
}
