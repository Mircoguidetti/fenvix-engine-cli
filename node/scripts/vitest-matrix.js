#!/usr/bin/env node
'use strict';
// SK2-4 (new-brain main-eng-review-skip-fix-code-round-2-20261205): the Vitest versions of the ctx.skip() matrix
// (test/vitest-skip-matrix.test.js) installed into test/.vt/<version>, one npm project each, with the exam machine's
// pins (/root/exam/vt, 2026-12-05): exact vitest and vite versions, --legacy-peer-deps (npm 10.9 crashed resolving
// the 4.x/5.x peers without it). Run by `npm test` before the node tests; a version already installed at its pins is
// left as it is. A fixture that does not run is not a fixture: the matrix test fails on a missing version.
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const ROOT = process.env.DETJS_VITEST_MATRIX || path.join(__dirname, '..', 'test', '.vt');
const PINS = {
  '2.1.9': { vitest: '2.1.9', vite: '5.4.21' },
  '3.2.4': { vitest: '3.2.4', vite: '7.3.8' },
  // vite 7.3.8 made Vitest 4.0.0 find no test ("Unknown method: getBuiltins"); 7.1.12 runs it
  '4.0.0': { vitest: '4.0.0', vite: '7.1.12' },
  '4.1.1': { vitest: '4.1.1', vite: '8.4.1' },
  '5.1.0': { vitest: '5.1.0', vite: '7.3.8' },
};

function installed(dir, name) {
  try { return JSON.parse(fs.readFileSync(path.join(dir, 'node_modules', name, 'package.json'), 'utf8')).version; } catch { return null; }
}

let failed = 0;
for (const [v, pins] of Object.entries(PINS)) {
  const dir = path.join(ROOT, v);
  if (Object.entries(pins).every(([n, want]) => installed(dir, n) === want)) continue;
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, 'package.json'), JSON.stringify({ name: `vt-${v}`, private: true }));
  const args = ['install', '--no-audit', '--no-fund', '--legacy-peer-deps', '--save-exact', ...Object.entries(pins).map(([n, x]) => `${n}@${x}`)];
  process.stderr.write(`vitest-matrix: ${dir}: npm ${args.join(' ')}\n`);
  const r = spawnSync(process.platform === 'win32' ? 'npm.cmd' : 'npm', args, { cwd: dir, stdio: 'inherit' });
  const ok = r.status === 0 && Object.entries(pins).every(([n, want]) => installed(dir, n) === want);
  if (!ok) { failed++; process.stderr.write(`vitest-matrix: Vitest ${v} not installed at its pins (npm exit ${r.status})\n`); }
}
process.exit(failed ? 1 : 0);
