# rekey-dev/rekey CI timing (coordinator one-off read, 2026-12-03)

Source: reader mode W, request 222, results/222.jsonl. Workflow `.github/workflows/ci.yml`, branch `main`,
last 10 successful runs (2026-09-26 to 2026-11-10). All numbers DECLARED (GitHub Actions job timestamps).

- Job "API tests (1/4)", completed_at - started_at: median **6.50 min** (n=10, range 4.37-13.88).
- Whole workflow wall, first job start to last job end: median **10.24 min** (n=10, range 8.00-28.35).

| Run | API tests (1/4) s | Wall s | Created |
|---|---|---|---|
| https://github.com/rekey-dev/rekey/actions/runs/42878086749 | 412 | 570 | 2026-11-10T18:43:33Z |
| https://github.com/rekey-dev/rekey/actions/runs/40577462964 | 262 | 659 | 2026-10-27T20:22:29Z |
| https://github.com/rekey-dev/rekey/actions/runs/40107986363 | 316 | 557 | 2026-10-24T15:39:41Z |
| https://github.com/rekey-dev/rekey/actions/runs/40026671856 | 370 | 1701 | 2026-10-23T21:25:34Z |
| https://github.com/rekey-dev/rekey/actions/runs/39670797227 | 358 | 566 | 2026-10-21T20:29:50Z |
| https://github.com/rekey-dev/rekey/actions/runs/38718142588 | 362 | 510 | 2026-10-15T10:08:39Z |
| https://github.com/rekey-dev/rekey/actions/runs/37069956826 | 833 | 892 | 2026-10-02T21:58:52Z |
| https://github.com/rekey-dev/rekey/actions/runs/36695557897 | 463 | 742 | 2026-09-30T09:21:09Z |
| https://github.com/rekey-dev/rekey/actions/runs/36354674682 | 475 | 671 | 2026-09-27T22:15:50Z |
| https://github.com/rekey-dev/rekey/actions/runs/36219849081 | 410 | 480 | 2026-09-26T05:07:17Z |
