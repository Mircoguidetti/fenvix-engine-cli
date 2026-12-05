'use strict';
// Block F, speed step 3 (one batch of modules per file in the Vitest shell; card F-15 to F-18; plan "Speed step 3
// build plan" with its "patch after reviewer round 1"): the fixtures S3-F1..S3-F15 and S3-MP1, tests first.
//
// Every fixture is a Vitest 2.1.9 project (rekey's version) under test/.tmp/s3root, run twice through the engine
// (`detjs vitest run --det`): step 3 off (FENVIX_LIGHT=step1) and on (FENVIX_LIGHT=step1,step3). Each test asserts
// that the per-test results (and, where named, the errors) are equal, plus what the step-3 record must show.
//
// S3_ARM=prototype runs the same fixtures with the prototype's two hooks (test/fixtures/step3-proto, copied unchanged)
// instead: plain `vitest run`, without and with the hooks. Only the result equality is asserted there; the plan's
// must-fail fixtures are red against it (S3-F2, S3-F3, S3-F4, S3-F5, S3-F12, S3-F13, S3-F14).
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { TMP, BIN, readTrace } = require('./helpers');

const T = { timeout: 600000 };
const ARM = process.env.S3_ARM || 'engine';
const PROTO = path.join(__dirname, 'fixtures', 'step3-proto');

/** A directory with the given Vitest version installed (once, from the npm registry). Fails, never skips. */
function root(version) {
  const dir = path.join(TMP, `s3root-${version}`);
  if (!fs.existsSync(path.join(dir, 'node_modules', 'vitest', 'package.json'))) {
    fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(path.join(dir, 'package.json'), JSON.stringify({ name: `s3root-${version}`, private: true }));
    const r = spawnSync('npm', ['install', '--no-audit', '--no-fund', `vitest@${version}`], { cwd: dir, encoding: 'utf8', timeout: 600000 });
    if (r.status !== 0) throw new Error(`vitest ${version} could not be installed\n${r.stdout}\n${r.stderr}`);
  }
  return dir;
}

// The fixture's main-side agent (fixture code, a Vite plugin): when the test writes `request`, it changes `mod.ts`
// (rewrite 'one' -> 'two') or `gone.ts` (break: invalid syntax; delete), invalidates the file's modules in Vite's
// module graph, and writes `ack`. As the prototype's FX_F13_FIXTURE agent, but in the fixture's own configuration.
const AGENT = `import fs from 'node:fs'; import path from 'node:path';
const D = import.meta.dirname;
export const agent = (act) => ({ name: 'fx-agent', configureServer(server) {
  const t = setInterval(() => {
    if (!fs.existsSync(path.join(D, 'request')) || fs.existsSync(path.join(D, 'ack'))) return;
    const f = path.join(D, act === 'rewrite' ? 'mod.ts' : 'gone.ts');
    const mods = [...(server.moduleGraph.getModulesByFile(f) || [])];
    if (act === 'delete') fs.unlinkSync(f);
    else if (act === 'break') fs.writeFileSync(f, 'export const G: string = ;;; (\\n');
    else fs.writeFileSync(f, fs.readFileSync(f, 'utf8').replace("'one'", "'two'"));
    for (const m of mods) server.moduleGraph.invalidateModule(m, new Set(), Date.now());
    fs.writeFileSync(path.join(D, 'ack'), 'ok');
  }, 20);
  t.unref();
} });
`;
const WAIT_ACK = "fs.writeFileSync(path.join(__dirname, 'request'), '1'); const sab = new Int32Array(new SharedArrayBuffer(4)); for (let i = 0; i < 1000 && !fs.existsSync(path.join(__dirname, 'ack')); i++) Atomics.wait(sab, 0, 0, 10);";
const FORKS = "pool: 'forks', poolOptions: { forks: { singleFork: true } }";
// files run in path order in both arms (the engine's sequencer sorts by path; plain Vitest needs this one)
const SEQ = 'import { BaseSequencer } from "vitest/node";\nexport default class extends BaseSequencer { async sort(files) { return [...files].sort((x, y) => String(x[1] ?? x.moduleId ?? x).localeCompare(String(y[1] ?? y.moduleId ?? y))); } }\n';
const cfg = (extra = FORKS, plugins = '[]') => `import { defineConfig } from 'vitest/config';\nimport { agent } from './agent.mjs';\nimport Seq from './seq.mjs';\nexport default defineConfig({ plugins: ${plugins}, test: { root: import.meta.dirname, include: ['*.test.ts'], sequence: { sequencer: Seq }, ${extra} } });\n`;

/** Write a fixture project under the Vitest root (fresh each time). */
function fixture(name, files, version = '2.1.9') {
  const dir = path.join(root(version), name);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, 'agent.mjs'), AGENT);
  fs.writeFileSync(path.join(dir, 'seq.mjs'), SEQ);
  for (const [n, c] of Object.entries(files)) fs.writeFileSync(path.join(dir, n), c);
  return dir;
}

/** The originals of the files a run changes (restored before every run). */
function restore(dir, originals) {
  for (const n of ['request', 'ack']) fs.rmSync(path.join(dir, n), { force: true });
  for (const [n, c] of Object.entries(originals)) fs.writeFileSync(path.join(dir, n), c);
}

/**
 * One run. engine arm: `detjs vitest run --det` with FENVIX_LIGHT = step1 (off) or step1,step3 (on). prototype arm:
 * plain `vitest run` (off) or with the prototype's hooks (on). Returns {status, results: {test: state}, errors:
 * {test: [messages]}, stdout, stderr, trace, step3}.
 */
function runOnce(dir, on, { args = [], env = {}, originals = {}, light = null } = {}) {
  restore(dir, originals);
  const out = path.join(dir, 'out.json');
  fs.rmSync(out, { force: true });
  fs.rmSync(path.join(dir, '.detjs'), { recursive: true, force: true });
  const childEnv = { ...process.env, ...env };
  for (const k of ['CI', 'GITHUB_ACTIONS', 'DETJS', 'NODE_OPTIONS', 'FENVIX_LIGHT', 'FX_F13', 'FX_F13_FIXTURE', 'LM_APP_CONFIG']) delete childEnv[k];
  let cmd;
  const report = ['--reporter=default', '--reporter=json', `--outputFile=${out}`];
  if (ARM === 'prototype') {
    const vt = path.join(root('2.1.9'), 'node_modules', '.bin', 'vitest');
    Object.assign(childEnv, { LM_APP_CONFIG: path.join(dir, 'vitest.config.mjs'), FX_F13_DIR: fs.mkdtempSync(path.join(os.tmpdir(), 'fx13-')),
      FX_F13_SOCK: path.join(os.tmpdir(), `fx13-${process.pid}-${Date.now()}.sock`), FX_VN_CLIENT: path.join(root('2.1.9'), 'node_modules', 'vite-node', 'dist', 'client.mjs') });
    if (on) Object.assign(childEnv, { FX_F13: 'a', NODE_OPTIONS: `--import ${path.join(PROTO, 'vn_f13_hook.mjs')}` });
    cmd = [vt, ['run', '--config', path.join(PROTO, 'vitest_config_f13.mjs'), ...args, ...report]];
  } else {
    childEnv.FENVIX_LIGHT = light || (on ? 'step1,step3' : 'step1');
    cmd = [process.execPath, [BIN, 'vitest', 'run', '--det', ...args, ...report]];
  }
  const r = spawnSync(cmd[0], cmd[1], { cwd: dir, encoding: 'utf8', env: childEnv, timeout: 300000 });
  const results = {};
  const errors = {};
  if (fs.existsSync(out)) {
    const j = JSON.parse(fs.readFileSync(out, 'utf8'));
    for (const f of j.testResults || []) {
      const fname = path.basename(f.name);
      if (!(f.assertionResults || []).length) { results[`${fname} (file)`] = f.status; errors[`${fname} (file)`] = [f.message]; }
      for (const a of f.assertionResults || []) {
        const k = [fname, ...a.ancestorTitles, a.title].join(' > ');
        results[k] = a.status;
        errors[k] = a.failureMessages || [];
      }
    }
  }
  const tracePath = path.join(dir, '.detjs', 'trace.jsonl');
  const trace = ARM === 'engine' && fs.existsSync(tracePath) ? readTrace(tracePath) : null;
  const body = ARM === 'engine' && fs.existsSync(tracePath) ? fs.readFileSync(tracePath, 'utf8').split('\n').slice(1).join('\n') : null;
  const step3 = trace ? trace.header.meta.light_step3 : undefined;
  return { status: r.status, results, errors, stdout: r.stdout, stderr: r.stderr, trace, body, step3 };
}

/** Off, then on; the per-test results must be equal, and equal to `want` (the results without step 3). */
function pair(dir, want, opts = {}) {
  const off = runOnce(dir, false, opts);
  const on = runOnce(dir, true, opts);
  // the observed results and record, one line per pair (shown in the TAP output; REPORT-F-BUILD.md cites them)
  const rec = on.step3 ? { on: on.step3.on, reason: on.step3.reason, batches: on.step3.batches, batches_off: on.step3.batches_off, bytes: on.step3.bytes,
    revalidate_ms: on.step3.revalidate_ms, tombstones: on.step3.tombstones, flag: on.step3.flag, workers: on.step3.workers && { local: on.step3.workers.local, rpc: on.step3.workers.rpc, failures: on.step3.workers.failures, off: on.step3.workers.off } } : null;
  process.stdout.write(`# OBSERVED ${path.basename(dir)} [${ARM}] off=${JSON.stringify(off.results)} on=${JSON.stringify(on.results)} step3=${JSON.stringify(rec)}\n`);
  const show = () => `\noff: ${JSON.stringify(off.results)}\non: ${JSON.stringify(on.results)}\nstep3: ${JSON.stringify(on.step3)}\n--- on stdout\n${on.stdout.slice(-3000)}\n--- on stderr\n${on.stderr.slice(-3000)}`;
  assert.deepEqual(off.results, want, `the run without step 3 is the reference${show()}`);
  assert.deepEqual(on.results, off.results, `step 3 on gives the results of step 3 off${show()}`);
  // engine arm: step 3 really ran (on, and at least one batch), unless the fixture expects it refused
  if (ARM === 'engine' && opts.expectOn !== false) {
    assert.ok(on.step3 && on.step3.on === true && on.step3.batches > 0, `step 3 ran (on, batches > 0)${show()}`);
  }
  return { off, on, show };
}

const engine = ARM === 'engine';
const mod = (v) => `export const VALUE: string = '${v}';\n`;

// ------------------------------------------------------------------------------------------------ S3-F1

test('S3-F1 (fix13): a module rewritten and invalidated between two files is served anew', T, () => {
  // protects= a module changed between files is served anew; fails_when= the batch serves a pre-change entry;
  // no_claim= one module shape (a const export), one helper reused
  const files = {
    'mod.ts': mod('one'), 'helper.ts': 'export const helper = (x: string) => `h:${x}`;\n',
    'a.test.ts': `import { test, expect, afterAll } from 'vitest';\nimport fs from 'node:fs'; import path from 'node:path';\nimport { VALUE } from './mod';\nimport { helper } from './helper';\ntest('a sees one', () => { expect(VALUE).toBe('one'); expect(helper('x')).toBe('h:x'); });\nafterAll(() => { ${WAIT_ACK} });\n`,
    'b.test.ts': "import { test, expect } from 'vitest';\nimport { VALUE } from './mod';\nimport { helper } from './helper';\ntest('b sees two', () => { expect(VALUE).toBe('two'); expect(helper('y')).toBe('h:y'); });\n",
    'vitest.config.mjs': cfg(FORKS, "[agent('rewrite')]"),
  };
  const dir = fixture('s3-f1', files);
  const { on, show } = pair(dir, { 'a.test.ts > a sees one': 'passed', 'b.test.ts > b sees two': 'passed' }, { originals: { 'mod.ts': mod('one') } });
  if (engine) {
    assert.equal(on.step3.on, true, show());
    assert.ok(on.step3.flag && /mod\.ts/.test(on.step3.flag.module), `the invalidation turned step 3 off and names mod.ts${show()}`);
  }
});

// ------------------------------------------------------------------------------------------------ S3-F2 = p2

test('S3-F2 (p2): a mid-file invalidation is never answered from a batch', T, () => {
  // protects= a mid-file invalidation is never answered from a batch; fails_when= a held entry is served after an
  // invalidation; no_claim= invalidations outside invalidateModule (S3-F9 covers a write without one)
  const files = {
    'mod.ts': mod('one'),
    'a.test.ts': "import { test, expect } from 'vitest';\nimport { VALUE } from './mod';\ntest('a sees one', () => { expect(VALUE).toBe('one'); });\n",
    'b.test.ts': `import { test, expect } from 'vitest';\nimport fs from 'node:fs'; import path from 'node:path';\ntest('b: mid-file change then first import sees two', async () => {\n  ${WAIT_ACK}\n  const m = await import('./mod');\n  expect(m.VALUE).toBe('two');\n});\n`,
    'vitest.config.mjs': cfg(FORKS, "[agent('rewrite')]"),
  };
  const dir = fixture('s3-f2', files);
  const { on, show } = pair(dir, { 'a.test.ts > a sees one': 'passed', 'b.test.ts > b: mid-file change then first import sees two': 'passed' }, { originals: { 'mod.ts': mod('one') } });
  if (engine) {
    assert.ok(on.step3.flag, `the record shows the flag${show()}`);
    assert.match(String(on.step3.flag.module), /mod\.ts/, show());
    assert.match(String(on.step3.flag.file), /b\.test\.ts/, `the file in progress is b${show()}`);
  }
});

// ------------------------------------------------------------------------------------------------ S3-F3, S3-F4

const GONE = "export const G: string = 'here';\n";
function goneFixture(name, bTest, act) {
  return fixture(name, {
    'gone.ts': GONE,
    'a.test.ts': `import { test, expect, afterAll } from 'vitest';\nimport fs from 'node:fs'; import path from 'node:path';\nimport { G } from './gone';\ntest('a sees gone.ts', () => { expect(G).toBe('here'); });\nafterAll(() => { ${WAIT_ACK} });\n`,
    'b.test.ts': bTest,
    'vitest.config.mjs': cfg(FORKS, `[agent('${act}')]`),
  });
}

test('S3-F3 (p3c): a module that no longer transforms fails exactly as without step 3', T, () => {
  // protects= no false green from a module that no longer transforms; fails_when= a revalidation error leaves the
  // entry held; no_claim= one syntax error
  const dir = goneFixture('s3-f3', "import { test, expect } from 'vitest';\nimport { G } from './gone';\ntest('b: imports gone.ts statically and sees here', () => { expect(G).toBe('here'); });\n", 'break');
  const { off, on, show } = pair(dir, { 'a.test.ts > a sees gone.ts': 'passed', 'b.test.ts (file)': 'failed' }, { originals: { 'gone.ts': GONE } });
  assert.deepEqual(on.errors['b.test.ts (file)'], off.errors['b.test.ts (file)'], `the same transform error${show()}`);
});

test('S3-F4 (p3b, p3): a module broken or deleted on disk fails to import as without step 3', T, () => {
  // protects= as S3-F3; fails_when= the old entry is served for a module that is broken or gone
  const b = (what) => `import { test, expect } from 'vitest';\ntest('b: a module ${what} fails to import', async () => {\n  await expect(import('./gone')).rejects.toThrow();\n});\n`;
  for (const [act, what] of [['break', 'broken on disk'], ['delete', 'deleted']]) {
    const dir = goneFixture(`s3-f4-${act}`, b(what), act);
    pair(dir, { 'a.test.ts > a sees gone.ts': 'passed', [`b.test.ts > b: a module ${what} fails to import`]: 'passed' }, { originals: { 'gone.ts': GONE } });
  }
});

// ------------------------------------------------------------------------------------------------ S3-F5

test('S3-F5 (p4c, p4, p4b): each project sees its own code', T, () => {
  // protects= entries never cross projects; fails_when= a key or a revalidation ignores the project; no_claim= two
  // projects with the forks pool
  const tests = {
    'p1.test.ts': "import { test, expect } from 'vitest';\nimport { V } from './shared';\ntest('p1 sees one', () => { expect(V).toBe('one'); });\n",
    'p2.test.ts': "import { test, expect } from 'vitest';\nimport { V } from './shared';\ntest('p2 sees two', () => { expect(V).toBe('two'); });\n",
    'vitest.config.mjs': "import { defineConfig } from 'vitest/config';\nimport Seq from './seq.mjs';\nexport default defineConfig({ test: { root: import.meta.dirname, sequence: { sequencer: Seq } } });\n",
  };
  const ws = (proj) => `const d = import.meta.dirname;\nconst f = { pool: 'forks', poolOptions: { forks: { singleFork: true } } };\nexport default [\n  { ${proj('one')}, test: { name: 'p1', root: d, include: ['p1.test.ts'], ...f } },\n  { ${proj('two')}, test: { name: 'p2', root: d, include: ['p2.test.ts'], ...f } },\n];\n`;
  const variants = {
    p4c: { 'shared.ts': "export const V: string = 'MARK';\n",
      'vitest.workspace.mjs': ws((v) => `plugins: [{ name: 'mark-${v}', transform(code, id) { if (id.endsWith('shared.ts')) return code.replace('MARK', '${v}'); } }]`) },
    p4: { 'shared.ts': 'export const V: string = __FX_V__;\n', 'vitest.workspace.mjs': ws((v) => `define: { __FX_V__: JSON.stringify('${v}') }`) },
    p4b: { 'shared.ts': "export { V } from '@v';\n", 'v1.ts': "export const V: string = 'one';\n", 'v2.ts': "export const V: string = 'two';\n",
      'vitest.workspace.mjs': ws((v) => `resolve: { alias: { '@v': d + '/v${v === 'one' ? 1 : 2}.ts' } }`) },
  };
  for (const [name, extra] of Object.entries(variants)) {
    const dir = fixture(`s3-f5-${name}`, { ...tests, ...extra });
    const { on, show } = pair(dir, { 'p1.test.ts > p1 sees one': 'passed', 'p2.test.ts > p2 sees two': 'passed' }, { args: ['--workspace', path.join(dir, 'vitest.workspace.mjs')] });
    if (engine) {
      assert.deepEqual(Object.keys(on.step3.projects || {}).sort(), ['p1', 'p2'], `per-project main sides${show()}`);
      assert.ok(on.step3.workers.count >= 2, `the workers of both projects loaded the step-3 preload${show()}`);
    }
  }
});

// ------------------------------------------------------------------------------------------------ S3-F6

test('S3-F6: no step-3 code or channel in a test\'s child processes or environment', T, () => {
  // protects= no step-3 code in a test's child processes (D-S3-4) and no socket path visible to test code; fails_when=
  // execArgv, NODE_OPTIONS or the environment's keys differ with step 3 on
  const probe = `import { test, expect } from 'vitest';\nimport fs from 'node:fs'; import path from 'node:path'; import { execFileSync } from 'node:child_process';\nimport { A } from './shared';\ntest('probe', () => {\n  const child = execFileSync(process.execPath, ['-p', "process.execArgv.join(' ')+'|'+(process.env.NODE_OPTIONS||'')"], { encoding: 'utf8' });\n  const keys = Object.keys(process.env).filter((k) => !/^(VITEST_POOL_ID|VITEST_WORKER_ID)$/.test(k)).sort().join(',');\n  fs.appendFileSync(path.join(__dirname, 'seen.txt'), JSON.stringify({ child, execArgv: process.execArgv, keys, A }) + '\\n');\n  expect(A).toBe('a');\n});\n`;
  const dir = fixture('s3-f6', { 'shared.ts': "export const A: string = 'a';\n", 'a.test.ts': probe, 'b.test.ts': probe, 'vitest.config.mjs': cfg() });
  const seen = [];
  for (const on of [false, true]) {
    fs.rmSync(path.join(dir, 'seen.txt'), { force: true });
    const r = runOnce(dir, on);
    assert.equal(r.status, 0, r.stdout + r.stderr);
    seen.push(fs.readFileSync(path.join(dir, 'seen.txt'), 'utf8'));
    if (on && engine) assert.ok(r.step3 && r.step3.on, `step 3 ran: ${JSON.stringify(r.step3)}`);
  }
  assert.equal(seen[1], seen[0], 'the same child command line, execArgv and environment keys with step 3 on and off');
});

// ------------------------------------------------------------------------------------------------ S3-F7

test('S3-F7: the batch socket gone after file 1: the worker goes over rpc and the record shows the failure', T, () => {
  // protects= any transport failure turns step 3 off for that worker (D-S3-5); fails_when= results differ, or the
  // worker keeps answering from old entries, or the failure is not recorded; no_claim= the socket is removed from the
  // file system (the test cannot reach the main side otherwise: the path is hidden from it)
  const t = (n) => `import { test, expect, afterAll } from 'vitest';\nimport fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';\nimport { A } from './shared';\ntest('${n}', () => { expect(A).toBe('a'); });\n`
    + (n === 'f1' ? "afterAll(() => { for (const e of fs.readdirSync(os.tmpdir())) if (e.startsWith('detjs-s3-')) fs.rmSync(path.join(os.tmpdir(), e, 'batch.sock'), { force: true }); });\n" : '');
  const dir = fixture('s3-f7', { 'shared.ts': "export const A: string = 'a';\n", 'f1.test.ts': t('f1'), 'f2.test.ts': t('f2'), 'f3.test.ts': t('f3'), 'vitest.config.mjs': cfg() });
  const { on, show } = pair(dir, { 'f1.test.ts > f1': 'passed', 'f2.test.ts > f2': 'passed', 'f3.test.ts > f3': 'passed' });
  if (engine) {
    assert.ok((on.step3.workers.failures || []).length > 0, `the failure is recorded${show()}`);
    assert.match(JSON.stringify(on.step3.workers.failures), /ENOENT|ECONNREFUSED|socket/, show());
  }
});

// ------------------------------------------------------------------------------------------------ S3-F8

test('S3-F8: a failing assertion inside a module served from the batch reports the same error, frames and code frame', T, () => {
  // protects= the error a test sees from a batch-served module (the code and its inline source map come from the same
  // file Vitest wrote); fails_when= the message, the stack frames or the code frame differ
  const files = {
    'check.ts': "import { expect } from 'vitest';\n\nexport function check(v: number) {\n  expect(v).toBe(2);\n}\n",
    'a.test.ts': "import { test } from 'vitest';\nimport { check } from './check';\ntest('a passes', () => { check(2); });\n",
    'b.test.ts': "import { test } from 'vitest';\nimport { check } from './check';\ntest('b fails inside check', () => { check(1); });\n",
    'vitest.config.mjs': cfg(),
  };
  const dir = fixture('s3-f8', files);
  const { off, on, show } = pair(dir, { 'a.test.ts > a passes': 'passed', 'b.test.ts > b fails inside check': 'failed' });
  assert.deepEqual(on.errors['b.test.ts > b fails inside check'], off.errors['b.test.ts > b fails inside check'], `the same message and stack frames${show()}`);
  const frame = (s) => { const i = s.indexOf('AssertionError'); const j = s.indexOf('⎯⎯', i); return i < 0 ? '' : s.slice(i, j < 0 ? undefined : j); };
  // Vitest prints the failed test's error block (message, frames, code frame) on stderr
  assert.ok(frame(off.stderr).includes('check.ts'), `the reference shows the frame in check.ts\n${off.stderr}`);
  assert.equal(frame(on.stderr), frame(off.stderr), `the same code frame${show()}`);
  if (engine) assert.ok(on.step3.workers.local > 0, `check.ts was answered from the batch in file b${show()}`);
});

// ------------------------------------------------------------------------------------------------ S3-F9

test('S3-F9: a source file written mid-file with no invalidation, then imported, as without step 3', T, () => {
  // protects= a change on disk without an invalidation (Vite's watcher is closed in run mode: cli-api 11408/11426);
  // fails_when= the result differs from step 3 off, whatever that result is
  const files = {
    'mod.ts': mod('one'),
    'a.test.ts': "import { test, expect } from 'vitest';\nimport { VALUE } from './mod';\ntest('a sees one', () => { expect(VALUE).toBe('one'); });\n",
    'b.test.ts': "import { test, expect } from 'vitest';\nimport fs from 'node:fs'; import path from 'node:path';\ntest('b writes mod.ts then imports it', async () => {\n  fs.writeFileSync(path.join(__dirname, 'mod.ts'), \"export const VALUE: string = 'three';\\n\");\n  const m = await import('./mod');\n  fs.writeFileSync(path.join(__dirname, 'seen-b.txt'), String(m.VALUE));\n});\n",
    'vitest.config.mjs': cfg(),
  };
  const dir = fixture('s3-f9', files);
  const seen = [];
  for (const on of [false, true]) {
    fs.rmSync(path.join(dir, 'seen-b.txt'), { force: true });
    const r = runOnce(dir, on, { originals: { 'mod.ts': mod('one') } });
    assert.equal(r.status, 0, r.stdout + r.stderr);
    seen.push(fs.readFileSync(path.join(dir, 'seen-b.txt'), 'utf8'));
  }
  assert.equal(seen[1], seen[0], 'b sees the same value with step 3 on and off');
});

// ------------------------------------------------------------------------------------------------ S3-F10, S3-F15

const SIMPLE = {
  'shared.ts': "export const A: string = 'a';\n",
  'f1.test.ts': "import { test, expect } from 'vitest';\nimport { A } from './shared';\ntest('f1', () => { expect(A).toBe('a'); });\n",
  'f2.test.ts': "import { test, expect } from 'vitest';\nimport { A } from './shared';\ntest('f2', () => { expect(A).toBe('a'); });\n",
};
const SIMPLE_WANT = { 'f1.test.ts > f1': 'passed', 'f2.test.ts > f2': 'passed' };

/** Step 3 asked for and refused: the reason recorded, and the trace body byte-identical to step 3 off. */
function refused(dir, reason, opts = {}) {
  const { off, on, show } = pair(dir, SIMPLE_WANT, { ...opts, expectOn: false });
  if (!engine) return;
  assert.equal(on.step3.on, false, show());
  assert.match(String(on.step3.reason), reason, show());
  assert.equal(on.body, off.body, 'the trace body (every test line, the footer) is byte-identical to step 3 off');
}

test('S3-F10: an unlisted Vitest version (3.x) and a vm pool: step 3 off with the reason, output as off', T, () => {
  // protects= the version and pool allow-list (D-S3-6); fails_when= step 3 runs there, or the output differs
  refused(fixture('s3-f10-v3', { ...SIMPLE, 'vitest.config.mjs': cfg() }, '3.2.4'), /vitest 3\.2\.4/);
  refused(fixture('s3-f10-vmforks', { ...SIMPLE, 'vitest.config.mjs': cfg("pool: 'vmForks'") }), /pool vmForks/);
});

test('S3-I1 (lanes): a run in more than one lane: step 3 off with its reason, output as off', T, () => {
  // protects= the P-S3-I1 outcome on rekey apps/api (--det-workers=2: the hazard list on was not the list off), so
  // step 3 is off in that mode; fails_when= step 3 runs in a multi-lane run, or the output differs from off;
  // no_claim= why the rekey lists differed (REPORT-F-BUILD.md 12.4)
  refused(fixture('s3-i1-lanes', { ...SIMPLE, 'vitest.config.mjs': cfg("pool: 'forks'") }), /2 parallel lanes/, { args: ['--det-workers=2'] });
});

test('S3-I1 (sites off): a --det-sites=off run: step 3 off with its reason, output as off', T, () => {
  // protects= the P-S3-I1 outcome on rekey apps/api (--det-sites=off: the trace bytes on were not the bytes off), so
  // step 3 is off in that mode; fails_when= step 3 runs under --det-sites=off, or the output differs from off;
  // no_claim= why the rekey bytes differed (REPORT-F-BUILD.md 12.4)
  refused(fixture('s3-i1-nosites', { ...SIMPLE, 'vitest.config.mjs': cfg() }), /--det-sites=off/, { args: ['--det-sites=off'] });
});

test('S3-F15 (r1-threads): the threads pool: step 3 off with its reason', T, () => {
  // protects= forks only (P-S3-B1); fails_when= step 3 runs on threads
  refused(fixture('s3-f15', { ...SIMPLE, 'vitest.config.mjs': cfg("pool: 'threads', poolOptions: { threads: { singleThread: true } }") }), /pool threads/);
});

// ------------------------------------------------------------------------------------------------ S3-F11

test('S3-F11 (r1-cachefs): forks: local answers greater than 0 and results equal to step 3 off', T, () => {
  // protects= the forks pool's {id} answers are held and served (P-S3-B1, P-S3-I2's interception is live); fails_when=
  // no local answer, or a result differs
  const t = (n) => `import { test, expect } from 'vitest';\nimport { A } from './shared';\nimport { B } from './util';\ntest('${n}', () => { expect(A + B).toBe('ab'); });\n`;
  const dir = fixture('s3-f11', { 'shared.ts': "export const A: string = 'a';\n", 'util.ts': "export const B: string = 'b';\n", 'f1.test.ts': t('f1'), 'f2.test.ts': t('f2'), 'f3.test.ts': t('f3'), 'vitest.config.mjs': cfg() });
  const { on, show } = pair(dir, { 'f1.test.ts > f1': 'passed', 'f2.test.ts > f2': 'passed', 'f3.test.ts > f3': 'passed' });
  if (engine) {
    assert.equal(on.step3.on, true, show());
    assert.ok(on.step3.workers.local > 0, `local answers > 0${show()}`);
    assert.ok(on.step3.batches > 0 && on.step3.bytes > 0, show());
    assert.equal(on.step3.flag, null, show());
  }
});

// ------------------------------------------------------------------------------------------------ S3-F12

test('S3-F12 (r3-tmpclean): a temporary file removed during the run gives the same ENOENT as without step 3', T, () => {
  // protects= the held answer on forks is {id}: the worker reads the module from Vitest's own file (P-S3-B1);
  // fails_when= a held code answer hides a removed file (the prototype's false green)
  const files = {
    'shared.ts': "export const S: string = 'shared';\n",
    'a.test.ts': "import { test, expect } from 'vitest';\nimport { S } from './shared';\ntest('a sees shared', () => { expect(S).toBe('shared'); });\n",
    'b.test.ts': "import { test, expect } from 'vitest';\nimport fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';\ntest('b: empties the temporary directory, then imports a module served before', async () => {\n  for (const e of fs.readdirSync(os.tmpdir())) fs.rmSync(path.join(os.tmpdir(), e), { recursive: true, force: true });\n  const m = await import('./shared');\n  expect(m.S).toBe('shared');\n});\n",
    'vitest.config.mjs': cfg(),
  };
  const dir = fixture('s3-f12', files);
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 's3f12-'));
  const { off, on, show } = pair(dir, { 'a.test.ts > a sees shared': 'passed', 'b.test.ts > b: empties the temporary directory, then imports a module served before': 'failed' }, { env: { TMPDIR: tmp } });
  const k = 'b.test.ts > b: empties the temporary directory, then imports a module served before';
  const msg = (r) => String((r.errors[k] || [])[0] || '').split('\n')[0].replace(/\/[^ ']*\/(ssr|web)\/[0-9a-f]+/g, '<tmp>/$1/<sha1>');
  assert.match(msg(off), /ENOENT/, show());
  assert.equal(msg(on), msg(off), `the same ENOENT${show()}`);
});

// ------------------------------------------------------------------------------------------------ S3-F13, S3-F14

function r2(name, expectValue) {
  const files = {
    'mod.ts': mod('one'),
    'a.test.ts': `import { test, expect, afterAll } from 'vitest';\nimport fs from 'node:fs'; import path from 'node:path';\nimport { VALUE } from './mod';\ntest('a sees one', () => { expect(VALUE).toBe('one'); });\nafterAll(() => { ${WAIT_ACK} });\n`,
    'b.test.ts': `import { test, expect } from 'vitest';\nimport fs from 'node:fs'; import path from 'node:path';\ntest('b: writes mod.ts, then imports it for the first time since the invalidation', async () => {\n  fs.writeFileSync(path.join(__dirname, 'mod.ts'), "export const VALUE: string = 'three';\\n");\n  const m = await import('./mod');\n  expect(m.VALUE).toBe('${expectValue}');\n});\n`,
    'vitest.config.mjs': cfg(FORKS, "[agent('rewrite')]"),
  };
  return fixture(name, files);
}

test('S3-F13 (r2-pretransform): no revalidation after an invalidation (no early transform)', T, () => {
  // protects= the flag armed from install: after any invalidation no revalidation runs (P-S3-B2); fails_when= b sees
  // the value an early revalidation transformed ('two') instead of its own write ('three')
  const dir = r2('s3-f13', 'three');
  const { on, show } = pair(dir, { 'a.test.ts > a sees one': 'passed', 'b.test.ts > b: writes mod.ts, then imports it for the first time since the invalidation': 'passed' }, { originals: { 'mod.ts': mod('one') } });
  if (engine) assert.ok(on.step3.flag, show());
});

test('S3-F14 (r2b-falsegreen): the same result as without step 3 (a test expecting the stale value fails)', T, () => {
  // protects= as S3-F13; fails_when= b passes (a false green)
  const dir = r2('s3-f14', 'two');
  pair(dir, { 'a.test.ts > a sees one': 'passed', 'b.test.ts > b: writes mod.ts, then imports it for the first time since the invalidation': 'failed' }, { originals: { 'mod.ts': mod('one') } });
});

// ------------------------------------------------------------------------------------------------ S3-MP1

test('S3-MP1: FENVIX_LIGHT=step1 (no step3): the shell is today\'s (no step-3 record, preload or channel)', T, (t) => {
  // protects= the switch (item 1): without `step3` every byte the shell sends and loads is today's; fails_when= a
  // step-3 key in the trace, or the trace body differs from the switch unset
  if (!engine) return t.skip('engine arm only');
  const dir = fixture('s3-mp1', { ...SIMPLE, 'vitest.config.mjs': cfg() });
  const unset = runOnce(dir, false, { light: 'off' });
  const step1 = runOnce(dir, false, { light: 'step1' });
  assert.deepEqual(step1.results, SIMPLE_WANT);
  assert.equal(step1.step3, undefined, 'no step-3 record');
  assert.ok(!Object.keys(step1.trace.header.meta).some((k) => /step3/.test(k)), Object.keys(step1.trace.header.meta).join(','));
  assert.equal(step1.body, unset.body, 'the trace body equals the switch off');
  assert.ok(!/step3/.test(step1.stdout + step1.stderr), step1.stdout + step1.stderr);
});
