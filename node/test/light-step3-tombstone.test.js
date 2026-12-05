'use strict';
// Block F speed step 3, S3-F16: the tombstone path (amendment after the build report, S3-A3).
//
// The main side (src/vitest/step3.js) with a project server whose `fetchResult` answers `{id}` while it holds, then,
// one case each, throws, rejects, or returns `{code}` without `id`; no `invalidateModule` call anywhere. The worker side
// (src/vitest/step3-worker.js) is loaded fresh per case on that main side's channel, with a stand-in for Vitest's
// worker state whose `rpc.fetch` calls the project server as Vitest's forks rpc does.
//
// It must show: the next batch carries a tombstone with a new sequence number; the worker deletes the entry; the next
// `fetch` goes over rpc and gives the same result as step 3 off; the record counts the tombstone.
//
// Red first: S3_F16_MAIN=<path> loads another main side, e.g. a mutant that keeps the old answer on a revalidation
// error (the prototype's p3c path; harness/light_f_build/step3/mutant-keep-old-answer.sh makes one).
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const MAIN = process.env.S3_F16_MAIN || path.join(__dirname, '..', 'src', 'vitest', 'step3.js');
const WORKER = path.join(__dirname, '..', 'src', 'vitest', 'step3-worker.js');
const ID = '/tmp/detjs-s3-f16/mod.ts';
const HELD = { id: '/tmp/vitest-cache/mod.ts.mjs' };

/** The three failure forms of a revalidation (S3-A3), and step 3 off's own answer to the same fetch. */
const CASES = {
  throws: () => { throw new Error('transform failed: mod.ts'); },
  rejects: () => Promise.reject(new Error('load failed: mod.ts')),
  'returns {code} without id': () => Promise.resolve({ code: 'export const VALUE = 1;' }),
};

async function settle(p) {
  try { return { ok: await p }; } catch (e) { return { err: String(e && e.message) }; }
}

function freshWorker(channel) {
  delete require.cache[require.resolve(WORKER)];
  process.env.DETJS_S3 = channel;
  const w = require(WORKER);
  assert.equal(process.env.DETJS_S3, undefined, 'the worker removed its channel from the environment');
  return w;
}

for (const [name, failing] of Object.entries(CASES)) {
  test(`S3-F16 (tombstone, revalidation ${name}): the entry is tombstoned, dropped, and the next fetch goes over rpc`, async () => {
    // protects= a held entry whose revalidation fails with no invalidation is never answered again from the batch;
    // fails_when= the main side keeps the old answer (no tombstone, no new sequence number), the worker keeps serving
    // it, or the record does not count it; no_claim= a real Vitest 2.1.9 trigger (none found: REPORT-F-BUILD.md 12.5)
    const { Main } = require(MAIN);
    let fail = false;
    let calls = 0;
    const vitenode = {
      fetchResult(id, mode) {
        calls++;
        if (fail) return failing(id, mode);
        return Promise.resolve({ ...HELD, code: undefined });
      },
    };
    let invalidations = 0;
    const pr = { vitenode, server: { moduleGraph: { invalidateModule() { invalidations++; } } } };
    const main = new Main([{ pr, name: '' }]);
    try {
      // Vitest's forks rpc: `fetch(id, mode)` -> the project server's (wrapped) fetchResult, answered as {id}; an
      // async call over birpc, so a throw of the server reaches the worker as a rejection
      const rpcFetch = async (id, mode) => Promise.resolve(vitenode.fetchResult(id, mode)).then((r) => (r && r.externalize ? { externalize: r.externalize } : r && typeof r.id === 'string' ? { id: r.id } : r));
      const ws = { config: { name: undefined }, rpc: { fetch: rpcFetch, other: () => 'forwarded' } };

      // file 0 imports mod.ts over rpc: recorded by the main side
      assert.deepEqual(await ws.rpc.fetch(ID, 'ssr'), HELD);
      await new Promise((r) => setImmediate(r));
      const entry = main.projects.get('').entries.get(`ssr\0${ID}`);
      assert.ok(entry, 'the main side recorded the fetch');

      const worker = freshWorker(main.channel());
      // file 1: the batch holds mod.ts (revalidated: {id}); the next fetch is answered locally
      await worker.beforeFile(ws, 'file1.test.ts');
      const seqHeld = entry.seq;
      assert.ok(seqHeld > 0, 'the entry was sent with a sequence number');
      assert.deepEqual(entry.answer, HELD);
      const before = calls;
      assert.deepEqual(await ws.rpc.fetch(ID, 'ssr'), HELD);
      assert.equal(calls, before, 'answered from the batch (no call of the project server)');
      assert.equal(ws.rpc.other(), 'forwarded', 'everything else is forwarded');

      // the module stops answering; nothing calls invalidateModule
      fail = true;
      await worker.beforeFile(ws, 'file2.test.ts');
      assert.equal(invalidations, 0, 'no invalidation: this is not the flag path');
      assert.equal(main.flag, null);
      assert.ok(entry.seq > seqHeld, `the tombstone carries a new sequence number (${seqHeld} -> ${entry.seq})`);
      assert.equal(entry.answer, null, 'the entry is a tombstone');
      assert.equal(entry.seq, main.seq, 'it is the newest sequence number of the batch');

      // the next fetch goes over rpc, with the same result as step 3 off (the rpc itself)
      const callsBefore = calls;
      const on = await settle(ws.rpc.fetch(ID, 'ssr'));
      assert.equal(calls, callsBefore + 1, 'the fetch went over rpc to the project server');
      const off = await settle(rpcFetch(ID, 'ssr'));
      assert.deepEqual(on, off, 'the same result as step 3 off');
      assert.notDeepEqual(on, { ok: HELD }, 'not the old answer');

      // the record counts it, on both sides
      worker.flush();
      const rec = main.meta({ version: '2.1.9', refused: {} });
      assert.equal(rec.tombstones, 1, 'main side: one tombstone');
      assert.equal(rec.workers.tombstones, 1, 'worker side: one entry deleted by a tombstone');
      assert.equal(rec.workers.local, 1, 'one local answer, before the tombstone');
      assert.equal(rec.workers.failures.length, 0);
      assert.equal(rec.flag, null);
      process.stdout.write(`# OBSERVED S3-F16 [${name}] seq ${seqHeld} -> ${entry.seq}; on=${JSON.stringify(on)} off=${JSON.stringify(off)}; record tombstones=${rec.tombstones} workers.tombstones=${rec.workers.tombstones} local=${rec.workers.local} rpc=${rec.workers.rpc}\n`);
    } finally {
      main.server.close();
    }
  });
}
