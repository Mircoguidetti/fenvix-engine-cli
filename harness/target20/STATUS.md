# Target 20 status (paused 2026-12-05 22:40 UTC, coordinator PAUSE: founder, credits)

**Node apps that qualify: 11 of 20** (runner Jest, Vitest or node:test, Postgres in the test job; no Python app).

| App | Runner | DECLARED min | Where |
|---|---|---|---|
| OneUptime/oneuptime | jest | 149.55 | TABLE.md / REPORT.md |
| backenly/backenly | jest | 31.38 | TABLE.md / REPORT.md |
| rekey-dev/rekey | vitest | 27.75 | TABLE.md / REPORT.md |
| getyak/capir | vitest | 26.55 | TABLE.md / REPORT.md |
| Team-Commonly/commonly | jest | 21.53 | TABLE.md / REPORT.md |
| plur-ai/plur | vitest | 19.83 | TABLE.md / REPORT.md |
| gaiadabali/yourtal | vitest | 17.45 | TABLE.md / REPORT.md |
| Unitae/unitae | vitest | 16.83 | TABLE.md / REPORT.md |
| erp-mafia/accounted | vitest | 14.37 | TABLE.md / REPORT.md |
| twentyhq/twenty | jest | 276.42 | T3.md (REPORT.md T3 section) |
| formbricks/formbricks | vitest | 19.24 | T3.md (REPORT.md T3 section) |

node:test: 0 qualifying so far. Two of the 11 are at >= 30 min among the pipeline rows (OneUptime, backenly) plus twenty (T3).

## Where the work stopped (to resume)

- q13 size-sliced search (`python3 search_sliced.py 13`): stopped mid-run; resumable (finished slices are skipped).
- Requests 256-261 (A, 1,800 q13 Organization rows) were pushed before the pause; their reader run may finish on its own.
  On RESUME: pull, `pipeline.py pick`, repick, `parallel-all`, K3 (`k3-todo` + `k3session.py`), `next-b`, build, report.
- More q13 Organization rows still need A reads: `pipeline.py next-a 300` loop.
- Yield so far is low: most Jest/Vitest candidates run test files in parallel today (runner default), and q12-style
  config hits mostly have no Postgres test job.
