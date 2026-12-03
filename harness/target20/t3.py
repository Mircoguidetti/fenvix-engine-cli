"""T3 extension (coordinator, founder decision 2026-12-03): company-backed serial-on-purpose suites.
Builds T3.md from the W timing reads (results 228-230), the static read (wave2/t3_static_read.md) and H reads (233).
Usage: python3 t3.py"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")

# Static read verdicts (wave2/t3_static_read.md); earlier screen from candidates.csv (pipeline build).
STATIC = {
    "twentyhq/twenty": ("serial per shard", "jest", "postgres:18, redis, clickhouse",
                        "packages/twenty-server/jest-integration.config.ts L51 maxWorkers: 1"),
    "medusajs/medusa": ("parallel per shard", "jest", "postgres, redis",
                        ".github/workflows/action.yml L260/338/416 --maxWorkers=<cpu cores>"),
    "calcom/cal.com": ("parallel per shard", "vitest + jest", "postgres:18, mailhog, redis",
                       "vitest.config.mts L110 pool forks (default workers); apps/api/v2/jest-e2e.ts L9-12 maxWorkers 4"),
    "payloadcms/payload": ("serial per shard", "vitest", "postgis-vector (docker compose), redis, storage emulators",
                           "vitest.config.ts L124-126 project int fileParallelism: false"),
    "triggerdotdev/trigger.dev": ("mixed: internal serial per vitest process, 12 processes per job; webapp parallel",
                                  "vitest", "testcontainers postgres 14/17, clickhouse, redis, minio",
                                  "vitest.internal.config.ts L14-16; apps/webapp/vitest.config.ts L66-67 maxWorkers 50%"),
    "n8n-io/n8n": ("parallel per shard", "vitest", "postgres 18.4 (testcontainers)",
                   ".github/scripts/db-test-matrix.mjs L36 --maxWorkers=100%"),
    "lightdash/lightdash": ("no regular CI Postgres test job (weekly LLM eval only)", "vitest", "pgvector pg16",
                            ".github/workflows/ai-agent-integration-tests.yml (cron, continue-on-error)"),
    "formbricks/formbricks": ("serial (one job)", "vitest", "pgvector, valkey",
                              "apps/web/vitest.integration.config.mts L63 fileParallelism: false"),
    "strapi/strapi": ("serial per shard", "jest", "postgres:18",
                      "tests/scripts/run-api-tests.js L103/L166-169 workers 1 -> --runInBand"),
}


def load(n):
    p = os.path.join(RES, f"{n}.jsonl")
    return [json.loads(l) for l in open(p) if l.strip()] if os.path.exists(p) else []


def main():
    W = [d for n in (228, 229, 230) for d in load(n)]
    H = {d["repo"]: d for d in load(233)}
    out = ["# T3 extension: company-backed serial-on-purpose suites", "",
           "Founder decision 2026-12-03 (new-brain `gstack/projects/Mircoguidetti-new-brain/"
           "main-ceo-review-validation-sources-20261203.md`, Founder answer): candidates for the 20-app set under the "
           "T3 rules unchanged; a matrix of shards each running one serial process counts as serial today.", "",
           "Durations: GitHub Actions job timestamps (completed_at - started_at) of the last 10 successful runs that ran "
           "the suite, read by reader mode W. Label: DECLARED (our rule: numbers from GitHub's own records are DECLARED; "
           "MEASURED is reserved for our own timing). Sum = all DB-test shards added per run (the pipeline's DECLARED "
           "minutes); longest = critical path; wall = first job start to last job end of the whole workflow.", "",
           "| App | Workflow (event/branch) | Runs | Shards | Shard median | Sum median (DECLARED) | Longest shard | Workflow wall | Per-shard concurrency | Runner |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for d in W:
        s = STATIC[d["repo"]]
        flt = d.get("event") or d.get("branch") or "any"
        out.append(f"| {d['repo']} | {d['workflow_file']} ({flt}) | {d['n_runs']} | {'/'.join(map(str, d['shards']))} | "
                   f"{d['shard_median_min']} | {d['sum_median_min']} | {d['max_median_min']} | {d['wall_median_min']} | "
                   f"{s[0]} | {s[1]} |")
    out += ["", "## Per app", ""]
    for d in W:
        s = STATIC[d["repo"]]
        runs = d["runs"]
        out += [f"### {d['repo']} — {d['workflow_file']}", "",
                f"- Job filter: `{d.get('job_regex') or d.get('job_name')}`; event {d.get('event')}, branch {d.get('branch')}.",
                f"- Services: {s[2]}. Concurrency evidence: {s[3]}.",
                f"- Runs ({runs[-1]['created_at'][:10] if runs else '-'} to {runs[0]['created_at'][:10] if runs else '-'}): "
                + ", ".join(f"[{x['id']}]({x['html_url']}) {x['sum_s'] / 60:.1f}" for x in runs) + " (sum, min).",
                f"- Runs passed over (suite not run or not successful): {len(d.get('passed_over', []))}.", ""]
    if H:
        out += ["## Paid offer (reader mode H, request 233)", ""]
        for r, h in H.items():
            out.append(f"- {r}: {h['url']} status {h['status']} match {h.get('match')!r}; {h['pricing_url']} status "
                       f"{h['pricing_status']} match {h.get('pricing_match')!r}")
        out.append("")
    open(os.path.join(HERE, "T3.md"), "w").write("\n".join(out))
    print("\n".join(out[:20]))


if __name__ == "__main__":
    main()
