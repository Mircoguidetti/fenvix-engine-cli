# Target 20 — table (built at 50816eba2)

All durations are DECLARED (median of per-run job sums over the last qualifying runs, from the Actions API URL given). Rows dropped by the Amendment N1 serial-today filter are charged but never screened.

## Counts per category

| Category | Charged | Screened (serial today) | Qualifying | Qualifying >= 30 min | live-required (excluded) | K3 unknown (excluded) | C10 dropped: parallel today | C10 dropped: ci_parallel unknown | Stop |
|---|---|---|---|---|---|---|---|---|---|
| K1 Node (Jest, Vitest, node:test) | 121 | 31 | 0 | 0 | 0 | 0 | 90 | 0 | candidates ran out at 31 screened, 121 charged (shortfall 29) |
| K2 Python (pytest) | 50 | 45 | 0 | 0 | 0 | 0 | 5 | 0 | candidates ran out at 45 screened, 50 charged (shortfall 15) |
| K3 AI term in test files | 177 | 60 | 4 | 2 | 2 | 38 | 96 | 5 | stopped at 60 serial-today screened (177 charged) |

K3 `unknown` category (excluded, not charged): 0. No category (Duration rule 1/3, tree not read, B error): 248. Pending: 0.

## N1 node:test (Amendment N1 item 7)

| Category | node:test rows | of which re-picked | screened | dropped | qualifying | live-required | unknown |
|---|---|---|---|---|---|---|---|
| K1 | 37 | 15 | 1 | 36 | 0 | 0 | 0 |
| K2 | 1 | 0 | 1 | 0 | 0 | 0 | 0 |
| K3 | 36 | 8 | 3 | 32 | 0 | 0 | 3 |

Rule 1/3: N before N1 = 208 (`none`/`error` picks just before the re-pick, at 8331e2f; the spec gives 208 at 517141d4), k re-picked as node:test = 23; N1 re-pick: other runner = 0.

## Direction

Rule (pre-registered): the category with the most qualifying repositories wins if it leads the second by >= 3; otherwise the two best are combined ("no direction from counts"). Ties: most DECLARED >= 30 min, then K1 > K2 > K3.

Qualifying: K1 0, K2 0, K3 4 (>= 30 min: K1 0, K2 0, K3 2); live-required K3 2, K3 unknown 38.

**Direction: K3 leads K1 by 4 (>= 3): direction K3.**

## The 20

Order: the 2 longest with DECLARED >= 30 min first, then DECLARED descending (`ci_parallel` = no first on ties).

| # | Repository | Category | DECLARED min (n, event) | ci_parallel | K3 class | DECLARED API URL |
|---|---|---|---|---|---|---|
| 1 | [Sefaria/Sefaria-Project](https://github.com/Sefaria/Sefaria-Project) | K3 | 42.23 (n=4, push) | no | recorded | https://api.github.com/repos/Sefaria/Sefaria-Project/actions/runs/46390191015/jobs |
| 2 | [backenly/backenly](https://github.com/backenly/backenly) | K3 | 31.38 (n=5, push) | no | mocked | https://api.github.com/repos/backenly/backenly/actions/runs/46426140969/jobs |
| 3 | [langwatch/langwatch](https://github.com/langwatch/langwatch) | K3 | 11.75 (n=3, push) | no | recorded | https://api.github.com/repos/langwatch/langwatch/actions/runs/46589398155/jobs |
| 4 | [xcagi/XCMAX](https://github.com/xcagi/XCMAX) | K3 | 10.42 (n=5, push) | no | mocked | https://api.github.com/repos/xcagi/XCMAX/actions/runs/46622057143/jobs |

4 of 20; 2 with DECLARED >= 30 min (2 required).

## Spares

None.
