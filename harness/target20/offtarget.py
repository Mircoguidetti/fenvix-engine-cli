"""W2-9 founder D2 = A (2026-12-04): remove every off-target (pytest) app from Target 20.

Every pick whose runner is pytest is picked again with the target runners only (Jest, Vitest, node:test). A repo
that has a target-runner Postgres job keeps it (new pick, parallel, pays, e2e files); a repo with none is removed:
its per-repo files go and its name is listed in offtarget.json, which prefiltered() and cmd_pick skip.
Shared reader output (results/*.jsonl, hits/*.jsonl) is history and stays. No re-measuring.
Usage: python3 offtarget.py"""
import glob
import json
import os

import pipeline as P
import yamlpick as Y

DIRS = ("picks", "parallel", "pays", "e2e", "k3")


def main():
    A, idx = P.results("A"), P.a0_index()
    off = set(json.load(open(P.OFFTARGET))["repos"]) if os.path.exists(P.OFFTARGET) else set()
    kept, removed = [], []
    for f in sorted(glob.glob(os.path.join(P.PICKS, "*.json"))):
        p = json.load(open(f))
        if p.get("runner") != "pytest":
            continue
        name = os.path.basename(f)[:-5]
        r = next((x for x in A if x.replace("/", "__") == name), None)
        new = None
        if r is not None and (A[r].get("tree") or {}).get("kept"):
            a = A[r]
            rp = Y.Repo(r, a["sha"], a["tree"]["kept"])
            try:
                new = rp.pick(P.a0_of(r, idx)["default_branch"])
            except Exception as e:
                new = {"error": repr(e)[:300]}
        if new and not new.get("none") and not new.get("error") and new.get("runner") in Y.TARGET_RUNNERS:
            new["ci_parallel"] = Y.parallel_of(new, rp)
            new["w2_9"] = "re-picked: the pytest job is off-target"
            json.dump(new, open(f, "w"), indent=1, default=str)
            P.write_par(r, new, rp, a["tree"].get("n_kept"))
            P.write_pay(r, new, rp)
            P.write_e2e(r, new, rp)
            kept.append((r, new["runner"]))
            print("kept", r, new["runner"], flush=True)
            continue
        repo = r or name.replace("__", "/", 1)
        off.add(repo)
        for d in DIRS:
            x = os.path.join(P.HERE, d, name + ".json")
            if os.path.exists(x):
                os.remove(x)
        removed.append(repo)
        print("removed", repo, flush=True)
    json.dump({"rule": "W2-9 founder D2 = A (2026-12-04): runners Vitest, node:test and Jest only; pytest apps removed",
               "repos": sorted(off)}, open(P.OFFTARGET, "w"), indent=0)
    print("kept with a target runner:", len(kept), "removed:", len(removed))


if __name__ == "__main__":
    main()
