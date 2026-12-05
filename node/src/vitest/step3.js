'use strict';
// Block F speed step 3, the main side (card F-15 to F-18; plan "Speed step 3 build plan" items 1-4, 7, 8, with the
// patch after reviewer round 1: P-S3-B1, P-S3-B2).
//
// The switch (item 1): step 3 is asked for only when FENVIX_LIGHT holds `step3`. Without it nothing here runs and the
// shell is byte for byte today's (no preload, no channel, no record key). Asked for, it is still off, with the reason
// in the record, for a Vitest version outside the list the fixtures pass on (2.1.x), a collect-only run, or a project
// whose pool is not forks (threads, vmThreads, vmForks, browser, typecheck): those projects run as today.
//
// Per project (one ViteNodeServer each, D-S3-3), from the moment it is installed:
//  * every `fetchResult(id, mode)` key is recorded; a batch request of a worker of that project first revalidates
//    every recorded entry through that project's own server, then answers the entries newer than the worker's last
//    sequence number. The held answer is exactly what Vitest's forks rpc answers (cacheFs is on for forks): `{id}`
//    when the revalidated result object carries the id Vitest wrote for it, `{externalize}` for an externalized
//    module. Anything else (a throw, a rejection, neither form) is a tombstone with a new sequence number (item 3,
//    D-S3-1, P-S3-B1). There is no catch-all.
//  * any call of the project server's `moduleGraph.invalidateModule` (Vite 5's onFileChange and invalidateAll reach
//    it) sets the per-run flag, synchronously and before the original runs: the flag file is written and the module
//    and the file in progress are recorded (item 4, P-S3-B2: armed from install). From then on no revalidation runs
//    and every batch is answered "off"; each worker checks the flag before every local answer (D-S3-2).
// Transport (item 7): a unix socket in a fresh 0700 directory, one length-prefixed JSON exchange per batch; the path
// goes to the workers in DETJS_S3, which the worker preload removes from process.env before any test code runs.
const fs = require('node:fs');
const net = require('node:net');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');

const PRELOAD = path.join(__dirname, 'step3-worker.js');
const VERSIONS = /^2\.1\./; // the list the fixtures pass on (rekey: 2.1.9); a further major joins only with them (D-S3-6)

/** FENVIX_LIGHT holds `step3`. */
function wanted(env = process.env) {
  return String(env.FENVIX_LIGHT || '').split(',').map((s) => s.trim()).includes('step3');
}

/** Why a project cannot run step 3, or null. */
function refuse(c, pr) {
  if (!c) return 'no resolved configuration';
  if (c.browser && c.browser.enabled) return 'browser mode';
  if (c.typecheck && c.typecheck.enabled && c.typecheck.only) return 'typecheck';
  const pool = c.pool || 'forks';
  if (pool !== 'forks') return `pool ${pool} (step 3 runs on the forks pool only)`;
  if (!pr || !pr.vitenode || typeof pr.vitenode.fetchResult !== 'function') return 'no vite-node server';
  if (!pr.server || !pr.server.moduleGraph || typeof pr.server.moduleGraph.invalidateModule !== 'function') return 'no module graph';
  return null;
}

/**
 * The decision for this run (null when step 3 is not asked for). `projects`: [{pr, c}]; `lanes`: the run's final lane
 * count; `sites`: false under --det-sites=off. Returns {on, reason, eligible: [{pr, c, name}], refused: {name: reason}}.
 */
function decide({ version, projects, collect, lanes = 1, sites = true }) {
  if (!wanted()) return null;
  const out = { on: false, reason: null, version, eligible: [], refused: {} };
  if (!VERSIONS.test(String(version))) { out.reason = `vitest ${version} is not in the step-3 list (2.1.x)`; return out; }
  if (collect) { out.reason = 'a collect-only run takes no batch'; return out; }
  // P-S3-I1 on rekey apps/api with --det-workers=2: the hazard list and the trace bytes of step 3 on were not those of
  // step 3 off (REPORT-F-BUILD.md 12.4); work order: step 3 is off in that mode, and the record says so (rule 6)
  if (Number(lanes) > 1) { out.reason = `${lanes} parallel lanes (P-S3-I1: the hazard list on was not the list off on rekey apps/api, --det-workers=2)`; return out; }
  // P-S3-I1 with --det-sites=off: the trace bytes of step 3 on were not those of step 3 off (REPORT-F-BUILD.md 12.4)
  if (sites === false) { out.reason = '--det-sites=off (P-S3-I1: the trace bytes on were not the bytes off on rekey apps/api, --det-sites=off)'; return out; }
  for (const { pr, c } of projects) {
    const name = pr && typeof pr.getName === 'function' ? pr.getName() : ((c && c.name) || ''); // Vitest's own rule
    const why = refuse(c, pr);
    if (why) out.refused[name || '(root)'] = why;
    else out.eligible.push({ pr, c, name });
  }
  if (!out.eligible.length) {
    out.reason = `no project can run step 3: ${Object.entries(out.refused).map(([n, r]) => `${n}: ${r}`).join('; ')}`;
    return out;
  }
  out.on = true;
  return out;
}

class Main {
  constructor(eligible) {
    this.dir = fs.mkdtempSync(path.join(os.tmpdir(), 'detjs-s3-'));
    fs.chmodSync(this.dir, 0o700);
    this.sock = path.join(this.dir, 'batch.sock');
    this.flagFile = path.join(this.dir, 'flag');
    this.seq = 0;
    this.flag = null;
    this.st = { batches: 0, batches_off: 0, bytes: 0, revalidate_ms: 0, revalidated: 0, tombstones: 0, errors: 0 };
    this.projects = new Map();
    for (const { pr, name } of eligible) this.install(pr, name);
    this.server = net.createServer((s) => this.serve(s));
    this.server.listen(this.sock);
    this.server.unref();
    process.on('exit', () => { try { fs.rmSync(this.dir, { recursive: true, force: true }); } catch { /* ignore */ } });
  }

  install(pr, name) {
    const vn = pr.vitenode;
    const p = { name, vn, orig: vn.fetchResult, entries: new Map(), lastFile: null, recorded: 0 };
    this.projects.set(name, p);
    const self = this;
    vn.fetchResult = function step3FetchResult(id, mode) {
      const r = p.orig.call(this, id, mode);
      Promise.resolve(r).then(() => {
        const k = `${mode}\0${id}`;
        if (!p.entries.has(k)) { p.entries.set(k, { mode, id, seq: 0, hash: null, answer: undefined }); p.recorded++; }
      }, () => { /* a failed fetch is not recorded: the next request goes over rpc */ });
      return r;
    };
    const mg = pr.server.moduleGraph;
    const inv = mg.invalidateModule;
    mg.invalidateModule = function step3Invalidate(mod, ...rest) {
      if (!self.flag) {
        try { fs.writeFileSync(self.flagFile, '1'); } catch { /* the workers also get "off" from every later batch */ }
        self.flag = { module: String((mod && (mod.id || mod.file || mod.url)) || '?'), file: p.lastFile, project: name, after_batches: self.st.batches };
      }
      return inv.call(this, mod, ...rest);
    };
  }

  /** What the workers need: the socket, the flag file, the directory for their counters (JSON for DETJS_S3). */
  channel() {
    return JSON.stringify({ sock: this.sock, flag: this.flagFile, dir: this.dir });
  }

  serve(s) {
    let buf = Buffer.alloc(0);
    s.on('error', () => { /* a worker gone: nothing to answer */ });
    s.on('data', (d) => {
      buf = Buffer.concat([buf, d]);
      if (buf.length < 4) return;
      const n = buf.readUInt32BE(0);
      if (buf.length < 4 + n) return;
      let req;
      try { req = JSON.parse(buf.subarray(4, 4 + n).toString('utf8')); } catch { req = null; }
      buf = Buffer.alloc(0);
      this.answer(req).then((res) => {
        const body = Buffer.from(JSON.stringify(res), 'utf8');
        const head = Buffer.alloc(4);
        head.writeUInt32BE(body.length, 0);
        this.st.bytes += body.length + 4;
        s.end(Buffer.concat([head, body]));
      }, (e) => { this.st.errors++; s.destroy(e); });
    });
  }

  async answer(req) {
    if (!req || req.v !== 1) return { status: 400, reason: 'bad request' };
    this.st.batches++;
    const p = this.projects.get(String(req.project));
    if (!p) { this.st.batches_off++; return { status: 200, state: 'off', reason: `project ${JSON.stringify(req.project)} has no step-3 main side` }; }
    p.lastFile = typeof req.file === 'string' ? req.file : null;
    if (this.flag) { this.st.batches_off++; return { status: 200, state: 'off', reason: `flag: ${this.flag.module} was invalidated` }; }
    const t0 = process.hrtime.bigint();
    await Promise.all([...p.entries.values()].map((e) => this.revalidate(p, e)));
    this.st.revalidate_ms += Number(process.hrtime.bigint() - t0) / 1e6;
    // an invalidation during the revalidation: nothing of this batch is served
    if (this.flag) { this.st.batches_off++; return { status: 200, state: 'off', reason: `flag: ${this.flag.module} was invalidated` }; }
    const since = Number(req.since) || 0;
    const entries = [];
    for (const [k, e] of p.entries) if (e.seq > since) entries.push([k, e.seq, e.answer]);
    return { status: 200, state: 'on', seq: this.seq, entries };
  }

  async revalidate(p, e) {
    let answer = null;
    try {
      const r = await p.orig.call(p.vn, e.id, e.mode);
      if (r && typeof r.externalize === 'string') answer = { externalize: r.externalize };
      else if (r && typeof r.id === 'string') answer = { id: r.id };
    } catch { answer = null; }
    this.st.revalidated++;
    const hash = answer === null ? 'tombstone' : crypto.createHash('sha256').update(JSON.stringify(answer)).digest('hex');
    if (hash === e.hash) return;
    if (answer === null && e.hash === null) { e.hash = hash; return; } // never held, nothing to tombstone
    e.hash = hash;
    e.seq = ++this.seq;
    e.answer = answer;
    if (answer === null) this.st.tombstones++;
  }

  /** The job record's counters (item 8), with the workers' own counters. */
  meta(decision) {
    const workers = { count: 0, batches: 0, entries: 0, bytes: 0, local: 0, rpc: 0, tombstones: 0, dropped: 0, batch_ms: 0, failures: [], off: [] };
    let names = [];
    try { names = fs.readdirSync(this.dir).filter((n) => /^w-\d+\.json$/.test(n)); } catch { /* none */ }
    for (const n of names) {
      let w;
      try { w = JSON.parse(fs.readFileSync(path.join(this.dir, n), 'utf8')); } catch { continue; }
      workers.count++;
      for (const k of ['batches', 'entries', 'bytes', 'local', 'rpc', 'tombstones', 'dropped', 'batch_ms']) workers[k] += Number(w[k]) || 0;
      workers.failures.push(...(w.failures || []));
      if (w.off) workers.off.push(w.off);
    }
    workers.batch_ms = Math.round(workers.batch_ms * 1000) / 1000;
    const projects = {};
    for (const [name, p] of this.projects) projects[name] = { recorded: p.recorded, entries: p.entries.size };
    return {
      on: true, reason: null, version: decision.version, refused: decision.refused, projects,
      batches: this.st.batches, batches_off: this.st.batches_off, bytes: this.st.bytes,
      revalidate_ms: Math.round(this.st.revalidate_ms * 1000) / 1000, revalidated: this.st.revalidated, tombstones: this.st.tombstones,
      errors: this.st.errors, flag: this.flag, workers,
    };
  }
}

module.exports = { wanted, decide, Main, PRELOAD };
