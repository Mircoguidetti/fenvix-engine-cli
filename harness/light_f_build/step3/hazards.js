// usage: node hazards.js <runA> <runB> — the lanes' hazard lists (trace header meta.hazard_rerun) of two runs: equal or
// not, the pairs only in one of them, the re-run files
const fs = require('fs');
const H = (t) => { const m = JSON.parse(fs.readFileSync(`runs/${t}/trace.jsonl`, 'utf8').split('\n')[0]).meta.hazard_rerun || {}; return { h: (m.hazards || []).map((x) => [x.a, x.b, x.kind, x.what].join(' | ')), files: [...(m.files || [])].sort() }; };
const [a, b] = process.argv.slice(2); const A = H(a), B = H(b); const sa = new Set(A.h), sb = new Set(B.h);
const onlyA = [...sa].filter((x) => !sb.has(x)), onlyB = [...sb].filter((x) => !sa.has(x));
const kinds = (l) => l.reduce((m, x) => { const k = x.split(' | ').slice(2).join(' '); m[k] = (m[k] || 0) + 1; return m; }, {});
console.log(`${a}: ${sa.size} hazards ${JSON.stringify(kinds(A.h))}; ${b}: ${sb.size} hazards ${JSON.stringify(kinds(B.h))}`);
console.log(`hazard list equal: ${onlyA.length === 0 && onlyB.length === 0}; re-run files equal: ${JSON.stringify(A.files) === JSON.stringify(B.files)} (${A.files.length} / ${B.files.length})`);
console.log(`only in ${a} (${onlyA.length}):`); for (const x of onlyA) console.log(`  ${x}`);
console.log(`only in ${b} (${onlyB.length}):`); for (const x of onlyB) console.log(`  ${x}`);
const fa = new Set(A.files), fb = new Set(B.files);
console.log(`re-run files only in ${a}: ${JSON.stringify(A.files.filter((f) => !fb.has(f)))}; only in ${b}: ${JSON.stringify(B.files.filter((f) => !fa.has(f)))}`);
