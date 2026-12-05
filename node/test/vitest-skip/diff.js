'use strict';
// Print, for one output file of skip-cases.test.js, every test whose detjs outcome differs from plain Vitest.
const fs = require('node:fs');
const txt = fs.readFileSync(process.argv[2], 'utf8');
let cur = null; const rows = [];
for (const line of txt.split('\n')) {
  const m = /^not ok \d+ - (.*)$/.exec(line); if (m) { cur = { name: m[1] }; rows.push(cur); continue; }
  if (!cur) continue;
  const g = (k, re) => { const x = re.exec(line); if (x) cur[k] = x[1]; };
  g('plain', /^\s+plain vitest: (\{.*\}) exit/); g('pexit', /^\s+plain vitest: .* exit (\d+)/);
  g('det', /^\s+det-outcomes: (.*)$/); g('trace', /^\s+trace: (.*)$/); g('dexit', /^\s+detjs exit (\d+)/);
}
for (const r of rows) {
  const p = r.plain ? JSON.parse(r.plain) : {}; const d = r.det && r.det !== 'null' ? JSON.parse(r.det) : {}; const t = r.trace && r.trace !== 'null' ? JSON.parse(r.trace) : {};
  const diffs = Object.keys({ ...p, ...d }).filter((k) => p[k] !== d[k] || p[k] !== t[k]).map((k) => `${k.replace('tests/a.test.mjs::', '')}: vitest=${p[k]} det=${d[k]} trace=${t[k]}`);
  console.log(`${r.name}  [exit plain=${r.pexit} detjs=${r.dexit}]`); for (const x of diffs) console.log(`    ${x}`);
}
