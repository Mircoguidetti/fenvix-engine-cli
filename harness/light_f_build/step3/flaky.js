// usage: node flaky.js — per-test outcomes of the serial rekey runs (runs/*/trace.jsonl): which tests change outcome
// between two runs with the same setting (off/off, on/on), and whether the off/on differences are among them
const fs = require('fs');
const O = (t) => { const m = new Map(); for (const l of fs.readFileSync(`runs/${t}/trace.jsonl`, 'utf8').split('\n').slice(1)) { if (!l) continue; const x = JSON.parse(l); if (x.nodeid) m.set(x.nodeid, x.outcome); } return m; };
const runs = Object.fromEntries(['off-serial', 'off-serial-2', 'on-serial', 'on-serial-2', 'off-nosites', 'on-nosites'].map((t) => [t, O(t)]));
const d = (a, b) => { const s = new Set(); for (const k of new Set([...runs[a].keys(), ...runs[b].keys()])) if (runs[a].get(k) !== runs[b].get(k)) s.add(k); return s; };
const same = new Set([...d('off-serial', 'off-serial-2'), ...d('on-serial', 'on-serial-2')]);
console.log(`tests that change outcome between two runs with the same setting (off/off or on/on): ${same.size}`);
for (const [a, b] of [['off-serial', 'on-serial'], ['off-serial-2', 'on-serial-2'], ['off-serial', 'on-serial-2'], ['off-serial-2', 'on-serial'], ['off-nosites', 'on-nosites']]) {
  const x = d(a, b); const out = [...x].filter((k) => !same.has(k));
  console.log(`${a} vs ${b}: ${x.size} differ; ${x.size - out.length} of them also change between same-setting runs; outside that set: ${out.length}${out.length ? ' ' + JSON.stringify(out.map((k) => [k, runs[a].get(k), runs[b].get(k)])) : ''}`);
}
// across all six serial runs (sites on and off): a test whose outcome is not the same in the three step-3-off runs,
// or not the same in the three step-3-on runs; and the tests whose outcome set off differs from the set on
const offs = ['off-serial', 'off-serial-2', 'off-nosites'], ons = ['on-serial', 'on-serial-2', 'on-nosites'];
const keys = new Set(Object.values(runs).flatMap((m) => [...m.keys()]));
let varOff = 0, varOn = 0; const onlyBySetting = [];
for (const k of keys) {
  const a = new Set(offs.map((t) => runs[t].get(k))), b = new Set(ons.map((t) => runs[t].get(k)));
  if (a.size > 1) varOff++; if (b.size > 1) varOn++;
  if (a.size === 1 && b.size === 1 && [...a][0] !== [...b][0]) onlyBySetting.push([k, [...a][0], [...b][0]]);
}
console.log(`all six serial runs: tests whose outcome varies across the 3 off runs: ${varOff}; across the 3 on runs: ${varOn}; tests with one outcome in every off run and another in every on run: ${onlyBySetting.length}${onlyBySetting.length ? ' ' + JSON.stringify(onlyBySetting) : ''}`);
