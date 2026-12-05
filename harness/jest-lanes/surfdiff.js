'use strict';
// surfdiff.js A.json B.json : the builtin-surface diff of two runtimes (surface.js output), block J (J-2).
// Prints every module, export, prototype name, global and process key present in one and not the other, and every
// name whose type differs. Plain text, for a CI log.
const fs = require('node:fs');
const [a, b] = process.argv.slice(2).map((p) => JSON.parse(fs.readFileSync(p, 'utf8')));
const flat = (s) => {
  const out = new Map();
  const add = (pre, d) => {
    if (!d || d.error || d.value) { out.set(pre, JSON.stringify(d)); return; }
    for (const [k, e] of Object.entries(d)) {
      out.set(`${pre}.${k}`, e.t);
      for (const p of e.proto || []) out.set(`${pre}.${k}#${p}`, 'proto');
    }
  };
  for (const [m, d] of Object.entries(s.modules)) { out.set(`module:${m}`, d && d.error ? `error ${d.error}` : 'module'); add(`module:${m}`, d); }
  add('global', s.globals);
  add('process', s.process);
  return out;
};
const A = flat(a), B = flat(b);
const onlyA = [...A.keys()].filter((k) => !B.has(k)).sort();
const onlyB = [...B.keys()].filter((k) => !A.has(k)).sort();
const typ = [...A.keys()].filter((k) => B.has(k) && A.get(k) !== B.get(k)).sort();
console.log(`SURFACE DIFF ${a.node} (${A.size} names) vs ${b.node} (${B.size} names)`);
console.log(`ONLY IN ${a.node}: ${onlyA.length}`); for (const k of onlyA) console.log(`  - ${k} (${A.get(k)})`);
console.log(`ONLY IN ${b.node}: ${onlyB.length}`); for (const k of onlyB) console.log(`  + ${k} (${B.get(k)})`);
console.log(`TYPE DIFFERS: ${typ.length}`); for (const k of typ) console.log(`  ~ ${k}: ${A.get(k)} vs ${B.get(k)}`);
