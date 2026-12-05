'use strict';
// Dump the builtin surface of the running Node: every public builtin module, its own export names with their
// type, and for each function/class export the own names of its prototype. Used by block J (J-2) to diff
// Node 20 against Node 22 (the closed-world argument of crates/detpy-core/src/provable.rs: the table's claims
// are claims about named callables of a pinned runtime). Usage: node surface.js > surface-<major>.json
const mod = require('node:module');
const out = { node: process.version, modules: {}, globals: {} };
const names = mod.builtinModules.filter((m) => !m.startsWith('_')).sort();
const describe = (v) => {
  const d = {};
  for (const k of Object.getOwnPropertyNames(v).sort()) {
    let t;
    try { t = typeof v[k]; } catch { t = 'throws'; }
    const e = { t };
    if (t === 'function' && v[k] && v[k].prototype) {
      try { e.proto = Object.getOwnPropertyNames(v[k].prototype).filter((p) => p !== 'constructor').sort(); } catch { /* none */ }
    }
    d[k] = e;
  }
  return d;
};
for (const m of names) {
  let x;
  try { x = require(`node:${m}`); } catch (e) { out.modules[m] = { error: String(e.code || e.message) }; continue; }
  out.modules[m] = (x && (typeof x === 'object' || typeof x === 'function')) ? describe(x) : { value: typeof x };
}
// node: prefixed-only modules (node:test, node:sqlite, node:sea, ...)
for (const m of ['test', 'sqlite', 'sea', 'test/reporters']) {
  if (out.modules[m]) continue;
  try { out.modules[m] = describe(require(`node:${m}`)); } catch (e) { out.modules[m] = { error: String(e.code || e.message) }; }
}
out.globals = describe(globalThis);
out.process = describe(process);
process.stdout.write(JSON.stringify(out, null, 1) + '\n');
