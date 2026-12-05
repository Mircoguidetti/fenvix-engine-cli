'use strict';
// From the code review of 0b8bca821 (new-brain fixtures/skip-fix-code-review/tests, round 1), paths adapted.
// Review harness: run one fixture file under `detjs vitest run --det --det-outcomes` (with Vitest's own JSON
// reporter in the same run) and under plain Vitest; compare detjs' outcome of every test with Vitest's final state.
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

// one npm project per Vitest version under the matrix root: <root>/<version>/node_modules (node/test/vitest-skip-matrix.test.js)
const S = process.env.DETJS_VITEST_MATRIX || path.resolve(__dirname, '..', '.vt');
const BIN = process.env.DETJS_BIN || path.resolve(__dirname, '..', '..', 'bin', 'detjs.js');

function env() {
  const e = { ...process.env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS']) delete e[k];
  return e;
}

function fixture(version, name, body, cfg = {}, files = {}) {
  const dir = path.join(S, version, 'fx', name);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(path.join(dir, 'tests'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'package.json'), JSON.stringify({ name: `fx-${name}`, private: true, type: 'module' }));
  fs.writeFileSync(path.join(dir, 'vitest.config.mjs'), `export default { test: ${JSON.stringify({ include: ['tests/**/*.test.mjs'], ...cfg })} };\n`);
  fs.writeFileSync(path.join(dir, 'tests', 'a.test.mjs'),
    `import { test, it, expect, describe, beforeEach, afterEach, onTestFinished } from 'vitest';\nimport * as V from 'vitest';\n${body}\n`);
  for (const [f, text] of Object.entries(files)) fs.writeFileSync(path.join(dir, f), text);
  return dir;
}

const norm = (s) => ({ passed: 'passed', failed: 'failed', skipped: 'skipped', pending: 'skipped', todo: 'skipped', disabled: 'skipped' }[s] || s);

function vitestStates(file) {
  const j = JSON.parse(fs.readFileSync(file, 'utf8'));
  const out = {};
  for (const f of j.testResults || []) for (const a of f.assertionResults || []) out[['tests/a.test.mjs', ...a.ancestorTitles, a.title].join('::')] = norm(a.status);
  return out;
}

function run(version, name, body, cfg, files) {
  const dir = fixture(version, name, body, cfg, files);
  const r = spawnSync(process.execPath, [BIN, 'vitest', 'run', '--det', '--det-outcomes=o.json', '--reporter=json', '--outputFile=v.json'],
    { cwd: dir, encoding: 'utf8', env: env(), timeout: 180000 });
  const vbin = path.join(S, version, 'node_modules', 'vitest', 'vitest.mjs');
  const p = spawnSync(process.execPath, [vbin, 'run', '--reporter=json', '--outputFile=plain.json'], { cwd: dir, encoding: 'utf8', env: env(), timeout: 180000 });
  let det = null; let trace = null; let vit = null; let plain = null;
  try { det = JSON.parse(fs.readFileSync(path.join(dir, 'o.json'), 'utf8')).outcomes; } catch { /* none */ }
  try {
    trace = {};
    for (const l of fs.readFileSync(path.join(dir, '.detjs', 'trace.jsonl'), 'utf8').split('\n')) {
      if (!l.startsWith('{"type":"test"')) continue;
      const t = JSON.parse(l);
      const o = t.outcome === 'todo' ? 'skipped' : t.outcome; if (!(t.nodeid in trace)) trace[t.nodeid] = o; else trace[t.nodeid] += `+${o}`;
    }
  } catch { trace = null; }
  try { vit = vitestStates(path.join(dir, 'v.json')); } catch { /* none */ }
  try { plain = vitestStates(path.join(dir, 'plain.json')); } catch { /* none */ }
  // plain Vitest that ran no test is no reference (a Vitest that cannot start in this install gave {} on both sides,
  // and the cases matched vacuously: 4.0.0 with vite 7.3.8, 2026-12-05): a missing result, which the cases fail on
  if (plain && Object.keys(plain).length === 0) plain = null;
  return { dir, status: r.status, plainStatus: p.status, det, trace, vit, plain, out: `${r.stdout}\n${r.stderr}` };
}

module.exports = { run, fixture };
