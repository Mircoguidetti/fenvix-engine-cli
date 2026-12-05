#!/usr/bin/env python3
"""F-13 must-fail fixture (measurement): a module whose transformed source changes between two files of one run is
served and compiled anew.

A two-file Vitest project (pool forks, singleFork, as rekey) is written into rekey's `apps/api/.fx13/` (so rekey's
vitest 2.1.9 runs it). `a.test.ts` imports `mod.ts` (VALUE 'one') and `helper.ts`; its afterAll asks the main process
(vitest_config_f13.mjs, FX_F13_FIXTURE) to rewrite `mod.ts` to VALUE 'two' and invalidate it in Vite's module graph,
and waits for the ack; `b.test.ts` (run after it in the same worker) imports both and must see 'two'. Run three ways:
baseline (no F-13 change), (a) batch, (b) compile cache. Each must pass 2/2, and the hooks' records must show mod.ts
served anew (a) / compiled anew (b) in file b, while helper.ts is reused.
"""
import glob
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fcopy as F  # noqa: E402

FILES = {
    "mod.ts": "export const VALUE: string = 'one';\n",
    "helper.ts": "export const helper = (x: string) => `h:${x}`;\n",
    "a.test.ts": """import { test, expect, afterAll } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import { VALUE } from './mod';
import { helper } from './helper';
test('a sees one', () => { expect(VALUE).toBe('one'); expect(helper('x')).toBe('h:x'); });
afterAll(() => {
  const d = process.env.FX_F13_FIXTURE as string;
  fs.writeFileSync(path.join(d, 'request'), '1');
  const sab = new Int32Array(new SharedArrayBuffer(4));
  for (let i = 0; i < 1000 && !fs.existsSync(path.join(d, 'ack')); i++) Atomics.wait(sab, 0, 0, 10);
});
""",
    "b.test.ts": """import { test, expect } from 'vitest';
import { VALUE } from './mod';
import { helper } from './helper';
test('b sees two', () => { expect(VALUE).toBe('two'); expect(helper('y')).toBe('h:y'); });
""",
    "seq.mjs": """import { BaseSequencer } from 'vitest/node';
export default class extends BaseSequencer { async sort(files) { return [...files].sort((x, y) => (x[1] || x).toString().localeCompare((y[1] || y).toString())); } }
""",
    "vitest.config.mjs": """import { defineConfig } from 'vitest/config';
import Seq from './seq.mjs';
export default defineConfig({ test: { root: import.meta.dirname, include: ['*.test.ts'], pool: 'forks',
  poolOptions: { forks: { singleFork: true } }, sequence: { sequencer: Seq } } });
""",
}


def main():
    F.frozen_env()
    job, P, ctx = F.ctx_of("rekey-dev__rekey")
    F.reset_tree(job, P, ctx)
    lk = F.lookup_install(job, P, ctx)
    F.restore_copy(P, lk["key"])
    api = os.path.join(P["src"], "apps", "api")
    d = os.path.join(api, ".fx13")
    vt = os.path.realpath(os.path.join(api, "node_modules", "vitest"))
    client = os.path.join(os.path.dirname(vt), "vite-node", "dist", "client.mjs")
    out = {"machine": F.machine.record(), "commit": F.M.commit_sha(), "runs": {}}
    for mode in ("", "a", "b"):
        if os.path.isdir(d):
            shutil.rmtree(d)
        os.makedirs(d)
        for n, c in FILES.items():
            open(os.path.join(d, n), "w").write(c)
        sd = os.path.join(F.LF, "logs", "fix13", mode or "base")
        if os.path.isdir(sd):
            shutil.rmtree(sd)
        os.makedirs(sd)
        env = dict(ctx["env"], LM_APP_CONFIG=os.path.join(d, "vitest.config.mjs"), LM_GS_OUT=os.path.join(sd, "gs"),
                   FX_F13_FIXTURE=d, FX_F13_DIR=sd, FX_F13_SOCK=f"/tmp/fx13-fix-{mode or 'base'}.sock", FX_VN_CLIENT=client)
        if mode:
            env["FX_F13"] = mode
            env["NODE_OPTIONS"] = (env.get("NODE_OPTIONS", "") + " --import " + os.path.join(HERE, "vn_f13_hook.mjs")).strip()
        cmd = [os.path.join(api, "node_modules", ".bin", "vitest"), "run", "--config", os.path.join(HERE, "vitest_config_f13.mjs"),
               "--reporter=verbose"]
        r = subprocess.run(cmd, cwd=d, env=env, capture_output=True, text=True, timeout=600)
        stats = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(sd, "*.json")))]
        txt = r.stdout + r.stderr
        out["runs"][mode or "baseline"] = {
            "exit": r.returncode, "passed_a": "a sees one" in txt and "✓" in txt, "tail": txt[-1500:],
            "ack": os.path.exists(os.path.join(d, "ack")), "mod_after": open(os.path.join(d, "mod.ts")).read().strip(),
            "worker_fixture_records": [s.get("fixture") for s in stats if s.get("fixture")],
            "main": [s for s in stats if "recorded" in s]}
        F.log(f"fix13 {mode or 'baseline'}: exit {r.returncode}")
    shutil.rmtree(d)
    F.reset_tree(job, P, ctx)
    F.jdump(os.path.join(HERE, "runs", "rekey-dev__rekey", "f13-fixture.json"), out)
    for k, v in out["runs"].items():
        print(k, v["exit"], v["ack"], v["mod_after"], json.dumps(v["worker_fixture_records"])[:900], [ (m.get("changed"), m.get("changed_keys")) for m in v["main"]])


if __name__ == "__main__":
    main()
