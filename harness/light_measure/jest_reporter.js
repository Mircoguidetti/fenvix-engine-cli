'use strict';
// light-measure Jest reporter (harness code, not engine code).
// onTestResult: per file the perfStats fields and the assertion durations
// with their outcome; written to LM_OUT after every file.
//
// Findings for Jest 30.x (jest-runner build/index.js runTestInternal,
// jest-circus build/runner.js):
//   perfStats.start is taken AFTER the test environment is loaded and BEFORE
//   setupFiles run; perfStats.runtime = end - start. So runtime covers
//   setupFiles, environment.setup(), setupFilesAfterEnv, the test module
//   import, every test and hook; it does NOT cover loadTestEnvironment.
//   assertionResults[].duration is measured by jest-circus from test_started
//   to test_done, i.e. it includes beforeEach/afterEach but not
//   beforeAll/afterAll; jest-circus does not time beforeAll/afterAll.
const fs = require('node:fs');
const path = require('node:path');

class LightMeasureJestReporter {
  constructor(globalConfig) {
    this.out = process.env.LM_OUT;
    this.root = (globalConfig && globalConfig.rootDir) || process.cwd();
    this.files = [];
    this.tests = {};
    try { this.version = require(require.resolve('jest/package.json', { paths: [this.root] })).version; } catch { this.version = null; }
  }

  onTestResult(test, result) {
    const p = result.perfStats || {};
    const rel = path.relative(this.root, result.testFilePath);
    const asserts = (result.testResults || []).map((a) => ({ id: `${rel}::${a.fullName}`, status: a.status, duration: a.duration }));
    this.files.push({
      file: rel,
      start: p.start, end: p.end, runtime: p.runtime,
      loadTestEnvironmentStart: p.loadTestEnvironmentStart, loadTestEnvironmentEnd: p.loadTestEnvironmentEnd,
      setupFilesStart: p.setupFilesStart, setupFilesEnd: p.setupFilesEnd,
      setupAfterEnvStart: p.setupAfterEnvStart, setupAfterEnvEnd: p.setupAfterEnvEnd,
      assertion_ms: asserts.reduce((s, a) => s + (Number(a.duration) || 0), 0),
      hooks_ms: null, // beforeAll/afterAll are not timed by jest-circus 30.x
      exec_error: result.testExecError ? String(result.testExecError.message || result.testExecError).slice(0, 300) : null,
    });
    for (const a of asserts) {
      let o = a.status;
      if (o === 'pending' || o === 'todo' || o === 'disabled' || o === 'skipped') o = 'skipped';
      this.tests[a.id] = o;
    }
    if (result.testExecError && !asserts.length) this.tests[`${rel}::<module>`] = 'error';
    this.flush();
  }

  onRunComplete() { this.flush(); }

  flush() {
    if (!this.out) return;
    fs.writeFileSync(`${this.out}.tmp`, JSON.stringify({ runner: 'jest', version: this.version, files: this.files, tests: this.tests }));
    fs.renameSync(`${this.out}.tmp`, this.out);
  }
}
module.exports = LightMeasureJestReporter;
