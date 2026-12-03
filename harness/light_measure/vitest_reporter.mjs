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

  // Vitest 2.x (no onTestModule* hooks; batch-2 app rekey pins 2.1.9): the same per-file fields, read from the File
  // tasks at the end of the run. Vitest 3's diagnostic() returns exactly these task fields (environmentLoad,
  // setupDuration, prepareDuration, collectDuration, result.duration). No main-process start time exists here:
  // main_start_ms is the file's result.startTime (set in the worker, same machine clock).
  onFinished(files) {
    if (this.files.length || !Array.isArray(files)) return; // Vitest 3+/4 already reported through onTestModuleEnd
    for (const f of files) {
      const res = f.result || {};
      const rel = path.relative(this.root, f.filepath);
      const st = typeof res.startTime === 'number' ? res.startTime : null;
      const failed = res.state === 'fail';
      this.files.push({
        file: rel, start_ms: st, queued_ms: null, main_start_ms: st,
        end_ms: st != null && typeof res.duration === 'number' ? st + res.duration : null,
        environmentLoad: f.environmentLoad ?? 0, setupDuration: f.setupDuration ?? 0,
        prepareDuration: f.prepareDuration ?? 0, collectDuration: f.collectDuration ?? 0,
        duration: res.duration ?? 0, state: failed ? 'failed' : (res.state === 'pass' ? 'passed' : (res.state || 'skipped')),
        errors: (res.errors || []).length, vitest2: true,
      });
      let n = 0;
      const walk = (t, names) => {
        for (const c of t.tasks || []) {
          if (c.type === 'suite') { walk(c, [...names, c.name]); continue; }
          n++;
          const s = (c.result && c.result.state) || c.mode;
          const o = s === 'pass' ? 'passed' : s === 'fail' ? 'failed' : 'skipped';
          this.tests[`${rel}::${[...names, c.name].join(' > ')}`] = o;
        }
      };
      walk(f, []);
      if (failed && !n) this.tests[`${rel}::<module>`] = 'error';
    }
    this.flush();
  }

  flush() {
    if (!this.out) return;
    const tmp = `${this.out}.tmp`;
    fs.writeFileSync(tmp, JSON.stringify({ runner: 'vitest', version: this.version, files: this.files, tests: this.tests }));
    fs.renameSync(tmp, this.out);
  }
}
