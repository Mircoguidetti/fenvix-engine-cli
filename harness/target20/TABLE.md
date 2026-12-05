# Target 20 — table (built at c62c7ee5c)

Durations are DECLARED: the median of per-run job sums over the qualifying runs of the repository's own CI (Actions API URLs in REPORT.md). E2E minutes come from the same runs, the same method and the same n.

Status: **NOT DONE** — 9 qualifying (K1 3, K2 0, K3 6); 2 of the 20 with DECLARED >= 30 min; spares: 0 of 5; the dbsc frame ran out.

## The 20

| # | Repository | Category | Language / runner | DECLARED min (n, event) | Serial today | Company product | Pays for CI | E2E jobs (DECLARED min; serial/parallel) |
|---|---|---|---|---|---|---|---|---|
| 1 | [OneUptime/oneuptime](https://github.com/OneUptime/oneuptime) | K3 | TypeScript / jest | 149.55 (n=5, pull_request) | yes | pass | no | none in the test workflow; other workflows: build.yml: DECLARED job sum 5.45 min (n=3, pull_request); compile.yml: DECLARED job sum 25.23 min (n=3, pull_request); crossplane-provider.yml: UNKNOWN (fewer than 3 qualifying runs); release.yml: UNKNOWN (fewer than 3 qualifying runs); terraform-provider-e2e.yml: UNKNOWN (fewer than 3 qualifying runs); test-release.yaml: UNKNOWN (fewer than 3 qualifying runs); test.kubernetes-agent-ebpf-e2e.yaml: UNKNOWN (fewer than 3 qualifying runs) |
| 2 | [backenly/backenly](https://github.com/backenly/backenly) | K3 | TypeScript / jest | 31.38 (n=5, push) | yes | pass | no | not measured; unknown; other workflows: ci.yml: DECLARED job sum 8.55 min (n=5, push) |
| 3 | [rekey-dev/rekey](https://github.com/rekey-dev/rekey) | K1 | TypeScript / vitest | 27.75 (n=5, push) | yes | pass | no | none in the test workflow |
| 4 | [getyak/capir](https://github.com/getyak/capir) | K3 | TypeScript / vitest | 26.55 (n=5, push) | yes | pass | no | none in the test workflow |
| 5 | [Team-Commonly/commonly](https://github.com/Team-Commonly/commonly) | K3 | JavaScript / jest | 21.53 (n=5, push) | yes | pass | no | none in the test workflow; other workflows: playwright.yml: DECLARED job sum 2.53 min (n=5, push) |
| 6 | [plur-ai/plur](https://github.com/plur-ai/plur) | K3 | TypeScript / vitest | 19.83 (n=5, push) | yes | pass | no | none in the test workflow |
| 7 | [gaiadabali/yourtal](https://github.com/gaiadabali/yourtal) | K1 | TypeScript / vitest | 17.45 (n=5, push) | yes | pass | no | none in the test workflow |
| 8 | [Unitae/unitae](https://github.com/Unitae/unitae) | K1 | TypeScript / vitest | 16.83 (n=5, pull_request) | yes | pass | no | DECLARED job sum 3.53 min, wall 3.53 min (median of 5 runs, up to 1 jobs; cancelled,success); unknown |
| 9 | [erp-mafia/accounted](https://github.com/erp-mafia/accounted) | K3 | TypeScript / vitest | 14.37 (n=5, push) | yes | pass | unknown | none in the test workflow |

## Spares

None.
