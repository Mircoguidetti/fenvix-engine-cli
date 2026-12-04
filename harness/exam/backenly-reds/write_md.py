"""Writes harness/exam/BACKENLY-REDS.md (work order 20261204-backenly-reds, step 1.7) from step1.json."""
import collections, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
rows = json.load(open(os.path.join(HERE, "step1.json")))
groups = {g: f"G{i+1}" for i, (g, _) in enumerate(collections.Counter(r["first_line"] for r in rows).most_common())}
SW = ["seeds", "time", "timers", "fs", "net"]
def cause(r):
    return " or ".join(r["green_with_off"]) if r["probe"]["on"] != "passed" else "time (unstable all on)"
def esc(s): return s.replace("|", "\\|").replace("\n", " ")
L = []
L.append("# backenly engine-only reds: step 1 map (MEASURED)\n")
L.append("Work order `20261204-backenly-reds` (new-brain 4152c6d), step 1. Exam: `/root/exam/q2/backenly-engine` "
         "(engine-1..3 against serial-1..3, 108 engine-only reds in 30 files). Every number here is MEASURED from the probes below "
         "unless labelled otherwise.\n")
L.append("## Result\n")
L.append("- **108 of 108 reds turn green with the `time` control off**: in the one-file probe with only `time` off (step 1.3) and in the probe with every "
         "green-making switch off together. Verdict for all 108: **ours**. No test is `theirs (101%)`.")
L.append("- **No \"order\" group.** Step 1.4 (`--det-order`) is only for groups the switches leave red; there are none. The step 1.6 101% check "
         "is only for \"order\" groups, so it was not run.")
cc = collections.Counter(cause(r) for r in rows)
L.append("- Cause per test (switches that each alone turned it green, step 1.3):")
for k, v in cc.most_common(): L.append(f"  - `{k}`: {v}")
L.append("- **Race test** `ai-credit-holds.spec.ts:100` (\"lets exactly one of two racing calls take the last credits\") alone, step 1.5: "
         "all on **failed** (307.6 s), seeds off **failed** (307.1 s), timers off **failed** (311.4 s), time off **passed** (8.8 s). Its cause is `time`, "
         "not `seeds` and not `timers`, so there is no H6 (seeds) rule to take from it.")
ev = [r for r in rows if r["probe"]["on"] == "passed"]
L.append(f"- **{len(ev)} tests were green alone with every control on** in step 1.3, all in the 3 evolution files. Two more all-on runs of each of those "
         "files (`again/on-2`, `on-3`) give different results from run to run for the same file under the same engine: those files are "
         "**unstable under the engine with every control on** (the serial reruns found them stable: 0 unstable). With `time` off (step 1.3) and with "
         "every switch off together (combo) every test in them passed. The engine's virtual clock restarts at UTC midnight of the day "
         "(`--det-cache` epoch) while Postgres `now()` is the real clock, so the gap between the two moves with the hour of the run; that is the "
         "likely reason the all-on outcome changes between runs (ESTIMATED, not isolated by a probe). Cause recorded as `time (unstable all on)`.")
L.append("- **Whole suite under the engine in the serial run's order** (`--det-order=` the 4214 serial ids, every control on, one run): 100 failed, "
         "83 of them among the 108; 25 of the 108 passed. 17 failures are new, outside the 108. Whole-suite order does not explain the reds; "
         "kept for the record only.")
L.append("- Every engine probe here exits 1 even when every test passed: the engine's own summary says `not proven 1`. That exit is not a test result; "
         "results are read from `engine-out/outcomes.json`.\n")
L.append("## Step 0\n")
L.append("`--det-disable=time` given as a runner argument (`fenvix-run node … -- --det-disable=time <args>`) reaches the Jest workers: a probe test "
         "printed virtual time `2026-12-04T00:00:00Z` with the control on and the real clock with it off (MEASURED, `/root/exam/reds/step0`).\n")
L.append("## Groups (by first failure line, engine-1..3)\n")
L.append("| Group | Tests | First failure line |\n|---|---|---|")
gc = collections.Counter(r["first_line"] for r in rows)
for g, k in groups.items(): L.append(f"| {k} | {gc[g]} | `{esc(g)}` |")
L.append("\nPer group, the switches that turn its tests green:\n")
L.append("| Group | Causes (tests) |\n|---|---|")
for g, k in groups.items():
    c = collections.Counter(cause(r) for r in rows if r["first_line"] == g)
    L.append(f"| {k} | " + "; ".join(f"`{a}` ({b})" for a, b in c.most_common()) + " |")
L.append("\n## One row per test (108)\n")
L.append("Columns: on/seeds/time/timers/fs/net = the test's outcome in its file's step 1.3 probe with every control on / that one control off "
         "(P = passed, F = failed); combo = every switch that turned a test of the file green, off together; again = all-on reruns 2 and 3 "
         "(evolution files only); order = whole suite in serial order.\n")
L.append("| # | File | Test | Group | on | seeds | time | timers | fs | net | combo | again | order | Cause | Verdict |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
ab = lambda v: {"passed": "P", "failed": "F"}.get(v, v)
for i, r in enumerate(sorted(rows, key=lambda r: (groups[r["first_line"]], r["id"])), 1):
    name = r["id"].split("::", 1)[1]
    combo = "; ".join(f"{k}: {ab(v)}" for k, v in r["combo"].items()) or "–"
    again = " ".join(ab(v) for v in r["again"].values()) or "–"
    L.append(f"| {i} | `{r['file']}` | {esc(name)} | {groups[r['first_line']]} | " + " | ".join(ab(r["probe"][c]) for c in ["on"] + SW)
             + f" | {combo} | {again} | {ab(r['order_whole'])} | `{cause(r)}` | ours |")
L.append("\n## Commands\n")
L.append("Every probe is `python3 harness/exam/reds_probe.py --suite backenly --exam /root/exam/q2/backenly-engine --out <dir> --engine "
         "--det=<det args> [--runner-extra=<args>] <files>`: serial run 3's kept checkout, fresh Postgres/PostgREST containers, the `db` prepare "
         "steps, an empty engine cache. The command it runs is recorded in `<dir>/probe.json` (`cmd`); stderr is kept in `<dir>/job.log`. Examples:\n")
L.append("```\n# step 1.3, one control off (time) for one file\nfenvix-run node --project /root/exam/q2/backenly-engine/runs/serial-3/src/ --runner jest "
         "--out /root/exam/reds/p1/__tests___auth_deployment-claim.test.ts/time/engine-out -- --det-disable=time --runTestsByPath "
         "__tests__/auth/deployment-claim.test.ts --ci --maxWorkers=1 --workerIdleMemoryLimit=1GB --verbose --forceExit --json "
         "--outputFile=/root/exam/reds/p1/__tests___auth_deployment-claim.test.ts/time/report.json\n"
         "# step 1.3, every control on: the same with nothing before --runTestsByPath\n"
         "# step 1.3, combined: --det-disable=time,timers (etc., per file in batch2.sh)\n"
         "# step 1.5, the race test alone with timers off\nfenvix-run node --project /root/exam/q2/backenly-engine/runs/serial-3/src/ --runner jest "
         "--out /root/exam/reds/p2/race/timers/engine-out -- --det-disable=timers --runTestsByPath tests/integration/ai-credit-holds.spec.ts --ci "
         "--maxWorkers=1 --workerIdleMemoryLimit=1GB --verbose --forceExit --json --outputFile=/root/exam/reds/p2/race/timers/report.json "
         "-t 'lets exactly one of two racing calls take the last credits'\n"
         "# whole suite in serial order\nfenvix-run node --project /root/exam/q2/backenly-engine/runs/serial-3/src/ --runner jest "
         "--out /root/exam/reds/p2/order/whole/engine-out -- --det-order=/root/exam/reds/serial-order.txt --runTestsByPath <the 418 files of serial-3, "
         "in its order> --ci --maxWorkers=1 --workerIdleMemoryLimit=1GB --verbose --forceExit --json --outputFile=/root/exam/reds/p2/order/whole/report.json\n```\n")
L.append("Scripts and data, in `harness/exam/backenly-reds/`: `rows.py` (the 108 rows and first failure lines from engine-1..3), `batch1.sh` "
         "(step 1.3: 30 files × on/seeds/time/timers/fs/net, 180 probes), `batch2.sh` (combos, the race test, all-on repeats, whole suite in "
         "serial order), `analyze1.py`, `analyze2.py` → `step1.json`, `write_md.py` → this file.\n")
L.append("## Next (step 2)\n")
L.append("Every cause includes `time`, so the step 2 fix is H1 (the real clock while a test exchanges bytes with a socket that existed when its file "
         "started), with H3 for the tests that also go green with `timers` off. One Jest fixture first, red before the fix.")
open(os.path.join(HERE, "..", "BACKENLY-REDS.md"), "w").write("\n".join(L) + "\n")
print(dict(cc))
