# Target 20 — table (built at f649b44d9)

Durations are DECLARED: the median of per-run job sums over the qualifying runs of the repository's own CI (Actions API URLs in REPORT.md). E2E minutes come from the same runs, the same method and the same n.

Status: **NOT DONE** — 16 qualifying (K1 3, K2 5, K3 8); 4 of the 20 with DECLARED >= 30 min; spares: 0 of 5; the dbsc frame ran out.

## The 20

| # | Repository | Category | Language / runner | DECLARED min (n, event) | Serial today | Company product | Pays for CI | E2E jobs (DECLARED min; serial/parallel) |
|---|---|---|---|---|---|---|---|---|
| 1 | [OneUptime/oneuptime](https://github.com/OneUptime/oneuptime) | K3 | TypeScript / jest | 149.55 (n=5, pull_request) | yes | pass | no | none in the test workflow |
| 2 | [scaleapi/scale-agentex](https://github.com/scaleapi/scale-agentex) | K2 | Python / pytest | 116.82 (n=5, push) | yes | pass | no | none in the test workflow |
| 3 | [OpenSpeleo/SpeleoDB](https://github.com/OpenSpeleo/SpeleoDB) | K2 | Python / pytest | 38.32 (n=5, push) | yes | pass | no | none in the test workflow |
| 4 | [backenly/backenly](https://github.com/backenly/backenly) | K3 | TypeScript / jest | 31.38 (n=5, push) | yes | pass | no | not measured; unknown; other workflows: ci.yml: DECLARED job sum 8.55 min (n=5, push) |
| 5 | [rekey-dev/rekey](https://github.com/rekey-dev/rekey) | K1 | TypeScript / vitest | 27.75 (n=5, push) | yes | pass | no | none in the test workflow |
| 6 | [getyak/capir](https://github.com/getyak/capir) | K3 | TypeScript / vitest | 26.55 (n=5, push) | yes | pass | no | none in the test workflow |
| 7 | [Viindoo/odoo-semantic-server](https://github.com/Viindoo/odoo-semantic-server) | K3 | Python / pytest | 25.8 (n=5, push) | yes | pass | no | none in the test workflow |
| 8 | [itambox-community/itambox-webapp](https://github.com/itambox-community/itambox-webapp) | K2 | Python / pytest | 25.43 (n=5, push) | yes | pass | no | none in the test workflow; other workflows: e2e.yml: DECLARED job sum 11.33 min (n=5, push) |
| 9 | [linagora/openrag](https://github.com/linagora/openrag) | K3 | Python / pytest | 24.95 (n=5, push) | yes | pass | no | none in the test workflow |
| 10 | [plur-ai/plur](https://github.com/plur-ai/plur) | K3 | TypeScript / vitest | 19.83 (n=5, push) | yes | pass | no | none in the test workflow |
| 11 | [gaiadabali/yourtal](https://github.com/gaiadabali/yourtal) | K1 | TypeScript / vitest | 17.45 (n=5, push) | yes | pass | no | none in the test workflow |
| 12 | [Unitae/unitae](https://github.com/Unitae/unitae) | K1 | TypeScript / vitest | 16.83 (n=5, pull_request) | yes | pass | no | DECLARED job sum 3.53 min, wall 3.53 min (median of 5 runs, up to 1 jobs; cancelled,success); unknown |
| 13 | [fibtecltd/pyvar](https://github.com/fibtecltd/pyvar) | K3 | Python / pytest | 15.22 (n=5, pull_request) | yes | pass | no | none in the test workflow |
| 14 | [openwhistle/OpenWhistle](https://github.com/openwhistle/OpenWhistle) | K2 | Python / pytest | 13.17 (n=5, push) | yes | pass | no | none in the test workflow; other workflows: e2e.yml: DECLARED job sum 8.62 min (n=5, push) |
| 15 | [langwatch/langwatch](https://github.com/langwatch/langwatch) | K3 | TypeScript / pytest | 11.75 (n=3, push) | yes | pass | no | none in the test workflow; other workflows: clickhouse-serverless-chart.yml: DECLARED job sum 5.78 min (n=5, push); clickhouse-serverless.yml: DECLARED job sum 5.08 min (n=5, push); e2e-ci.yml: DECLARED job sum 10.95 min (n=5, push); langwatch-chart.yml: DECLARED job sum 79.68 min (n=5, push); sdk-javascript-ci.yml: DECLARED job sum 9.7 min (n=5, push) |
| 16 | [pucardotorg/dristi-be](https://github.com/pucardotorg/dristi-be) | K2 | Python / pytest | 10.77 (n=5, push) | yes | pass | no | none in the test workflow |

## Spares

None.
