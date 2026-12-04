"""STEPS-TRIANGLE.md and STEPS-TRIANGLE.json from request 239 (reader mode S), coordinator order
new-brain specs/20261204-target20-steps.md. Every number DECLARED (GitHub's job and step timestamps).
Usage: python3 steps_triangle.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ORDER = {"rekey-dev/rekey": 358, "getyak/capir": 1030, "plur-ai/plur": 1190, "gaiadabali/yourtal": 1047,
         "Unitae/unitae": 1010, "formbricks/formbricks": 19.24 * 60}


def main():
    L = [json.loads(l) for l in open(os.path.join(HERE, "results", "239.jsonl"))]
    probe, apps = L[0], L[1:]
    pj = probe["runs"][0]["jobs"][0]
    ok = pj["steps_all_timestamps"] and pj["steps_within_5pct"]
    out = ["# Per-step times for the six triangle apps (Target 20)", "",
           "Order: new-brain `gstack/projects/Mircoguidetti-fenvix-engine-cli/specs/20261204-target20-steps.md` "
           "(from `main-eng-review-triangle-coverage-20261204.md` Amendment 1, A3). Source: reader mode S, request 239, "
           "`results/239.jsonl`; JSON beside this file. Every number is DECLARED: GitHub's own job and step timestamps "
           "(`completed_at - started_at`), whole seconds. One job per app; a sum over several jobs is never a speed "
           "reference.", "",
           "## Probe", "",
           f"rekey run [{probe['runs'][0]['run_id']}]({probe['runs'][0]['run_url']}), job \"{pj['name']}\" "
           f"([job]({pj['html_url']})): {len(pj['steps'])} steps, every step has both timestamps: "
           f"{pj['steps_all_timestamps']}; step sum {pj['steps_sum_s']:.0f} s vs job {pj['job_s']:.0f} s "
           f"({100 * (pj['job_s'] - pj['steps_sum_s']) / pj['job_s']:.1f}% gap, limit 5%): "
           f"**{'per-step times available' if ok else 'per-step times not available'}**.", "",
           "## Job medians from the same runs", "",
           "| App | Job | Runs | Median (s) | Order table (s) | Match | Steps sum within 5% of job, every run |",
           "|---|---|---|---|---|---|---|"]
    for d in apps:
        jobs = [j for x in d["runs"] for j in x["jobs"]]
        o = ORDER[d["repo"]]
        out.append(f"| {d['repo']} | {jobs[0]['name']} | {d['n_jobs']} | {d['job_median_s']:.1f} | {o:.1f} | "
                   f"{'yes' if abs(d['job_median_s'] - o) < 1 else 'NO: the data wins'} | "
                   f"{all(j['steps_within_5pct'] and j['steps_all_timestamps'] for j in jobs)} |")
    for d in apps:
        runs = [x for x in d["runs"] if x["jobs"]]
        j0 = runs[0]["jobs"][0]
        out += ["", f"## {d['repo']}: {j0['name']}", "",
                "Runs: " + ", ".join(f"[{x['run_id']}]({x['run_url']})" for x in runs), "",
                "| # | Step | " + " | ".join(str(x["run_id"]) for x in runs) + " |",
                "|---|---|" + "---|" * len(runs)]
        names = [(s["number"], s["name"]) for s in j0["steps"]]
        for num, nm in names:
            cells = []
            for x in runs:
                s = next((s for s in x["jobs"][0]["steps"] if s["name"] == nm), None)
                cells.append("" if s is None or s["dur_s"] is None else f"{s['dur_s']:.0f}")
            out.append(f"| {num} | {nm} | " + " | ".join(cells) + " |")
        out.append("| | **job (matrix " + str(j0["matrix"]) + ")** | " +
                   " | ".join(f"**{x['jobs'][0]['job_s']:.0f}**" for x in runs) + " |")
        out.append("| | steps sum | " + " | ".join(f"{x['jobs'][0]['steps_sum_s']:.0f}" for x in runs) + " |")
    open(os.path.join(HERE, "STEPS-TRIANGLE.md"), "w").write("\n".join(out) + "\n")
    json.dump({"order": "new-brain specs/20261204-target20-steps.md", "label": "DECLARED", "source": "results/239.jsonl",
               "probe": probe, "apps": apps}, open(os.path.join(HERE, "STEPS-TRIANGLE.json"), "w"), indent=1)
    print("\n".join(out[:22]))


if __name__ == "__main__":
    main()
