// light-measure Vitest reporter (harness code, not engine code).
// Writes one JSON file (path in LM_OUT) with, per test file, the Vitest
// per-module fields and, per test, its outcome. Written on the reporter API
// of Vitest 3.x / 4.x (onTestModuleStart / onTestModuleEnd /
// testModule.diagnostic()), as the spec's revision 3 addendum requires.
//
// Field mapping (Vitest 3.2.x, ModuleDiagnostic):
//   environmentLoad  <- diagnostic().environmentSetupDuration
//   setupDuration    <- diagnostic().setupDuration
//   prepareDuration  <- diagnostic().prepareDuration
//   collectDuration  <- diagnostic().collectDuration
//   duration (phase 5) <- diagnostic().duration (tests + hooks of the module)
// Phase 4 of a file = environmentLoad + setupDuration + prepareDuration + collectDuration.
import fs from 'node:fs';
import path from 'node:path';

export default class LightMeasureVitestReporter {
  constructor() {
    this.out = process.env.LM_OUT;
    this.files = [];
    this.tests = {};
    this.root = process.cwd();
    this.started = new Map();
  }

  onInit(ctx) {
    try { this.root = ctx.config.root || this.root; } catch { /* keep cwd */ }
    this.version = ctx.version || null;
  }

  onTestModuleQueued(testModule) {
    this.queued = this.queued || new Map();
    this.queued.set(testModule.moduleId, Date.now());
  }

  onTestModuleStart(testModule) {
    this.started.set(testModule.moduleId, Date.now());
  }

  onTestModuleEnd(testModule) {
    const d = testModule.diagnostic();
    const rel = path.relative(this.root, testModule.moduleId);
    const task = testModule.task || {};
    const res = task.result || {};
    this.files.push({
      file: rel,
      start_ms: typeof res.startTime === 'number' ? res.startTime : null,
      queued_ms: (this.queued && this.queued.get(testModule.moduleId)) ?? null,
      main_start_ms: this.started.get(testModule.moduleId) ?? null,
      end_ms: Date.now(),
      environmentLoad: d.environmentSetupDuration,
      setupDuration: d.setupDuration,
      prepareDuration: d.prepareDuration,
      collectDuration: d.collectDuration,
      duration: d.duration,
      state: testModule.state(),
      errors: (testModule.errors ? testModule.errors() : []).length,
    });
    for (const t of testModule.children.allTests()) {
      const r = t.result();
      let o = r.state;
      if (o === 'pending' || o === 'skipped') o = 'skipped';
      this.tests[`${rel}::${t.fullName}`] = o;
    }
    // an error at module level with no test ran counts as an error entry
    if (testModule.state() === 'failed' && ![...testModule.children.allTests()].length) {
      this.tests[`${rel}::<module>`] = 'error';
    }
    this.flush();
  }

  onTestRunEnd() { this.flush(); }

  flush() {
    if (!this.out) return;
    const tmp = `${this.out}.tmp`;
    fs.writeFileSync(tmp, JSON.stringify({ runner: 'vitest', version: this.version, files: this.files, tests: this.tests }));
    fs.renameSync(tmp, this.out);
  }
}
