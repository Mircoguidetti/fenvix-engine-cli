#!/usr/bin/env python3
"""Summary of the timed runs with the copies (F-5): per phase, median of the copy runs vs light-measure's medians
(and vs this boot's own fresh installs / loads), and every test's outcome vs light-measure's serial runs."""
import glob
import json
import os
import statistics as S
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LM = os.path.join(os.path.dirname(HERE), "light_measure", "runs")


def med(x):
    x = [v for v in x if v is not None]
    return S.median(x) if x else None


def lm_ref(app):
    rs = [json.load(open(os.path.join(LM, app, f"serial-{k}.json"))) for k in (1, 2, 3)]
    job = json.load(open(os.path.join(os.path.dirname(LM), "apps", app, "job.json")))
    db_idx = [i for i, s in enumerate(job["prepare"]) if isinstance(s, dict) and s.get("service_step")]
    I = med([r["phases"]["install"] for r in rs])
    P = med([r["phases"]["prepare"] for r in rs])
    D = med([sum(r["phases"]["prepare_steps"][i]["wall_s"] for i in db_idx if i < len(r["phases"]["prepare_steps"])) for r in rs])
    Pn = med([r["phases"]["prepare"] - sum(r["phases"]["prepare_steps"][i]["wall_s"] for i in db_idx if i < len(r["phases"]["prepare_steps"])) for r in rs])
    tests = {}
    for r in rs:
        for t, o in r["tests"].items():
            tests.setdefault(t, []).append(o)
    return {"install": I, "prepare": P, "db": D, "prepare_nondb": Pn, "tests": tests,
            "test_wall": med([r["test_wall_s"] for r in rs]), "boot": rs[0]["machine"].get("boot_id"),
            "commit": rs[0].get("commit")}


def main(app):
    ref = lm_ref(app)
    runs = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(HERE, "runs", app, "copy-[123].json")))]
    b = json.load(open(os.path.join(HERE, "runs", app, "build.json")))
    c = json.load(open(os.path.join(HERE, "runs", app, "check.json")))
    ph = lambda k: [r["phases"].get(k) for r in runs]
    inst = med(ph("install"))
    db = med(ph("database_load"))
    pre = med(ph("prepare_other_s"))
    fresh_inst = med([b["install"]["fresh1_install_s"], c["fresh2_install_s"]])
    out = {"app": app, "n_runs": len(runs),
           "install": {"lm_median": ref["install"], "copy_median": inst, "removed_vs_lm": ref["install"] - inst if inst is not None else None,
                       "fresh_this_boot_median": fresh_inst, "removed_vs_this_boot": fresh_inst - inst if inst is not None else None,
                       "restore_s": ph("install_restore_s"), "key_s": ph("install_key_s"), "full_s": ph("install_full_s"),
                       "paths": [r["install_lookup"]["why"] or "copy" for r in runs]},
           "prepare_nondb": {"lm_median": ref["prepare_nondb"], "copy_median": pre,
                             "removed_vs_lm": ref["prepare_nondb"] - pre if pre is not None else None, "runs": ph("prepare_other_s")},
           "database_load": {"lm_median": ref["db"], "copy_median": db, "removed_vs_lm": ref["db"] - db if db is not None else None,
                             "fresh_this_boot": c.get("fresh2_db_setup_s"), "restore_s": ph("db_restore_s"), "key_s": ph("db_key_s"),
                             "full_s": [r["phases"].get("db_setup_s") for r in runs],
                             "paths": [r["db_lookup"]["why"] or "copy" for r in runs], "svc_start_s": ph("svc_start_s")},
           "prepare_total": {"lm_median": ref["prepare"], "copy_median": (pre or 0) + (db or 0)},
           "test_wall": {"lm_median": ref["test_wall"], "runs": [r["test"]["test_wall_s"] for r in runs]},
           "machine": runs[0]["machine"] if runs else None, "commits": sorted({r["commit"] for r in runs}),
           "lm_boot": ref["boot"], "lm_commit": ref["commit"]}
    # every test's outcome vs light-measure's serial runs (majority of the 3 there)
    cmp = []
    for r in runs:
        diff, missing = [], 0
        for t, os_ in ref["tests"].items():
            maj = max(set(os_), key=os_.count)
            o = r["tests"].get(t)
            if o is None:
                missing += 1
            elif o != maj:
                diff.append((t, maj, o, os_))
        extra = [t for t in r["tests"] if t not in ref["tests"]]
        cmp.append({"k": r["k"], "counts": r["counts"], "differ": len(diff), "missing": missing, "extra": len(extra),
                    "first_diff": diff[:15], "lm_flaky_among_diff": sum(1 for d in diff if len(set(d[3])) > 1)})
    out["tests_vs_lm_serial"] = cmp
    json.dump(out, open(os.path.join(HERE, "runs", app, "summary.json"), "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in out.items() if k != "machine"}, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main(sys.argv[1])
