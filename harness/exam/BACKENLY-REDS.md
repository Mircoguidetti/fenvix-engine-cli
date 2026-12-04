# backenly engine-only reds: step 1 map, step 2, clock rule (MEASURED)

Work order `20261204-backenly-reds` (new-brain 4152c6d), step 1. Exam: `/root/exam/q2/backenly-engine` (engine-1..3 against serial-1..3, 108 engine-only reds in 30 files). Every number here is MEASURED from the probes below unless labelled otherwise.

## Result

- **Clock rule (Amendment 1): backenly's 3-run engine exam with `FENVIX_JOB_SERVICES` gives 0 engine-only reds of 4214 tests** (was 108). Gate items 1-8 met: item 8 (the engine suite against release-1) on its third run, bca30e78, after the replay fix and the net-flag test changes of the guard-net-flags review. Details in the last sections.
- **108 of 108 reds turn green with the `time` control off**: in the one-file probe with only `time` off (step 1.3) and in the probe with every green-making switch off together. Verdict for all 108: **ours**. No test is `theirs (101%)`.
- **No "order" group.** Step 1.4 (`--det-order`) is only for groups the switches leave red; there are none. The step 1.6 101% check is only for "order" groups, so it was not run.
- Cause per test (switches that each alone turned it green, step 1.3):
  - `time`: 64
  - `time or timers`: 16
  - `time (unstable all on)`: 12
  - `seeds or time or timers or fs or net`: 7
  - `seeds or time or timers`: 3
  - `time or fs`: 2
  - `seeds or time or fs or net`: 1
  - `time or net`: 1
  - `seeds or time or timers or fs`: 1
  - `seeds or time`: 1
- **Race test** `ai-credit-holds.spec.ts:100` ("lets exactly one of two racing calls take the last credits") alone, step 1.5: all on **failed** (307.6 s), seeds off **failed** (307.1 s), timers off **failed** (311.4 s), time off **passed** (8.8 s). Its cause is `time`, not `seeds` and not `timers`, so there is no H6 (seeds) rule to take from it.
- **12 tests were green alone with every control on** in step 1.3, all in the 3 evolution files. Two more all-on runs of each of those files (`again/on-2`, `on-3`) give different results from run to run for the same file under the same engine: those files are **unstable under the engine with every control on** (the serial reruns found them stable: 0 unstable). With `time` off (step 1.3) and with every switch off together (combo) every test in them passed. The engine's virtual clock restarts at UTC midnight of the day (`--det-cache` epoch) while Postgres `now()` is the real clock, so the gap between the two moves with the hour of the run; that is the likely reason the all-on outcome changes between runs (ESTIMATED, not isolated by a probe). Cause recorded as `time (unstable all on)`.
- **Whole suite under the engine in the serial run's order** (`--det-order=` the 4214 serial ids, every control on, one run): 100 failed, 83 of them among the 108; 25 of the 108 passed. 17 failures are new, outside the 108. Whole-suite order does not explain the reds; kept for the record only.
- Every engine probe here exits 1 even when every test passed: the engine's own summary says `not proven 1`. That exit is not a test result; results are read from `engine-out/outcomes.json`.

## Step 0

`--det-disable=time` given as a runner argument (`fenvix-run node … -- --det-disable=time <args>`) reaches the Jest workers: a probe test printed virtual time `2026-12-04T00:00:00Z` with the control on and the real clock with it off (MEASURED, `/root/exam/reds/step0`).

## Groups (by first failure line, engine-1..3)

| Group | Tests | First failure line |
|---|---|---|
| G1 | 50 | `expect(received).toBe(expected) // Object.is equality` |
| G2 | 13 | `expect(received).toMatchObject(expected)` |
| G3 | 9 | `expect(received).toEqual(expected) // deep equality` |
| G4 | 7 | `expect(received).rejects.toMatchObject()` |
| G5 | 4 | `thrown: "Exceeded timeout of 20000 ms for a test.` |
| G6 | 4 | `thrown: "Exceeded timeout of 60000 ms for a test.` |
| G7 | 4 | `expect(received).toBeGreaterThan(expected)` |
| G8 | 3 | `expect(received).toContain(expected) // indexOf` |
| G9 | 3 | `expect(received).toMatch(expected)` |
| G10 | 2 | `expect(received).toHaveLength(expected)` |
| G11 | 2 | `expect(received).toBeLessThanOrEqual(expected)` |
| G12 | 1 | `expect(received).rejects.toBeInstanceOf()` |
| G13 | 1 | `expect(received).toBeLessThan(expected)` |
| G14 | 1 | `expect(received).not.toBeNull()` |
| G15 | 1 | `TypeError: Cannot read properties of undefined (reading 'id')` |
| G16 | 1 | `This change was updated after you opened it. Review the current version before approving.` |
| G17 | 1 | `There is nothing to undo for this change.` |
| G18 | 1 | `TypeError: Cannot read properties of undefined (reading 'getTime')` |

Per group, the switches that turn its tests green:

| Group | Causes (tests) |
|---|---|
| G1 | `time` (30); `time (unstable all on)` (6); `time or timers` (4); `seeds or time or timers or fs or net` (4); `seeds or time or timers` (3); `seeds or time or fs or net` (1); `time or fs` (1); `seeds or time` (1) |
| G2 | `time` (10); `time or timers` (1); `seeds or time or timers or fs or net` (1); `time (unstable all on)` (1) |
| G3 | `time` (6); `time (unstable all on)` (2); `time or timers` (1) |
| G4 | `time` (7) |
| G5 | `time or timers` (4) |
| G6 | `time or timers` (4) |
| G7 | `time` (3); `time or timers` (1) |
| G8 | `time` (1); `seeds or time or timers or fs` (1); `time (unstable all on)` (1) |
| G9 | `seeds or time or timers or fs or net` (2); `time (unstable all on)` (1) |
| G10 | `time` (2) |
| G11 | `time` (2) |
| G12 | `time` (1) |
| G13 | `time` (1) |
| G14 | `time or net` (1) |
| G15 | `time or fs` (1) |
| G16 | `time (unstable all on)` (1) |
| G17 | `time` (1) |
| G18 | `time or timers` (1) |

## One row per test (108)

Columns: on/seeds/time/timers/fs/net = the test's outcome in its file's step 1.3 probe with every control on / that one control off (P = passed, F = failed); combo = every switch that turned a test of the file green, off together; again = all-on reruns 2 and 3 (evolution files only); order = whole suite in serial order.

| # | File | Test | Group | on | seeds | time | timers | fs | net | combo | again | order | Cause | Verdict | Step 2: order H1+H3 | Step 2: candidate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `tests/integration/account-emails-answer-at-once.spec.ts` | forgot-password > answers for an existing account before its email is sent, then sends it | G1 | F | F | P | P | F | F | time,timers: P | – | P | `time or timers` | ours | P | P |
| 2 | `tests/integration/account-emails-answer-at-once.spec.ts` | resend verification > answers for an unverified account before its email is sent, then sends it | G1 | F | F | P | P | F | F | time,timers: P | – | P | `time or timers` | ours | P | P |
| 3 | `tests/integration/brain-runs.spec.ts` | a request that outlasts the window > is charged and finished even when nobody collects it, and the next request hears how it went | G1 | F | F | P | P | F | F | time,timers: P | – | F | `time or timers` | ours | P | P |
| 4 | `tests/integration/change-restore-dependents.spec.ts` | Health's undo of a fix whose restore point has expired > refuses and says why, instead of reporting the fix reverted | G1 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 5 | `tests/integration/console-realtime-sees-every-change.spec.ts` | the console realtime ticket > opens a stream that sees every change, which the anon key never could | G1 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 6 | `tests/integration/end-user-auth-me.spec.ts` | reads from one address > are limited, since no API key is needed here, and the refusal says when to try again | G1 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 7 | `tests/integration/evolution-engine-recovery.spec.ts` | "not now" from a stale tab > declines nothing once the change was approved | G1 | F | P | P | F | P | P | seeds,time,fs,net: P | P F | F | `seeds or time or fs or net` | ours | F | P |
| 8 | `tests/integration/evolution-engine-recovery.spec.ts` | a change kept after a stop > is watched again from when it was kept, and can still reach stable | G1 | F | F | P | F | F | F | seeds,time,fs,net: P | F F | F | `time` | ours | F | P |
| 9 | `tests/integration/evolution-engine-recovery.spec.ts` | a pause that lands while the change is running > stays the person's pause: no stop to decide on, and nothing walked over it | G1 | P | P | P | F | F | F | seeds,time,fs,net: P | F F | F | `time (unstable all on)` | ours | P | P |
| 10 | `tests/integration/evolution-engine-recovery.spec.ts` | a proposal pass cut off part-way > leaves the decision stopped, and a later pass asks again | G1 | P | P | P | F | F | P | seeds,time,fs,net: P | P F | P | `time (unstable all on)` | ours | F | P |
| 11 | `tests/integration/evolution-engine-recovery.spec.ts` | a request for a table that was dropped > is withdrawn from the queue, not left there to be refused forever | G1 | F | F | P | F | F | F | seeds,time,fs,net: P | F F | F | `time` | ours | F | P |
| 12 | `tests/integration/evolution-engine-recovery.spec.ts` | a table that changes after its change was approved > is asked about again, in place, for the table as it is now — not sent through undo | G1 | F | F | P | F | F | F | seeds,time,fs,net: P | F F | F | `time` | ours | P | P |
| 13 | `tests/integration/evolution-engine-recovery.spec.ts` | a table that changes after its change was approved > that already built part of itself is not asked about again over it: undo removes it | G1 | F | F | P | F | F | F | seeds,time,fs,net: P | F F | P | `time` | ours | F | P |
| 14 | `tests/integration/evolution-engine-recovery.spec.ts` | an approval claim > is held by one attempt, and lapses when that attempt died | G1 | P | P | P | F | P | F | seeds,time,fs,net: P | F F | P | `time (unstable all on)` | ours | F | P |
| 15 | `tests/integration/evolution-engine-recovery.spec.ts` | an undo that stops part-way > says what was removed, and offers only undo | G1 | F | F | P | F | F | F | seeds,time,fs,net: P | F F | F | `time` | ours | F | P |
| 16 | `tests/integration/evolution-engine-recovery.spec.ts` | pausing > is recorded every time, not only the first | G1 | F | F | P | F | F | F | seeds,time,fs,net: P | F F | F | `time` | ours | F | P |
| 17 | `tests/integration/evolution-engine-recovery.spec.ts` | undo > is claimed before anything is touched: a pass landing mid-undo is not a regression | G1 | F | F | P | F | F | F | seeds,time,fs,net: P | F F | F | `time` | ours | F | P |
| 18 | `tests/integration/evolution-engine-recovery.spec.ts` | undo > refused while something is built on the new table: nothing removed, and it says so | G1 | F | F | P | F | F | F | seeds,time,fs,net: P | F F | F | `time` | ours | F | P |
| 19 | `tests/integration/evolution-engine.spec.ts` | Backenly's own repairs wait while an architecture change carries itself out > finds the table the way the repair does, and holds a repair naming none that may act on every table | G1 | F | P | P | P | F | F | seeds,time,timers,fs,net: P | F P | P | `seeds or time or timers` | ours | P | P |
| 20 | `tests/integration/evolution-engine.spec.ts` | Backenly's own repairs wait while an architecture change carries itself out > holds nothing for a change that waits on a person or stopped moving, and nothing else | G1 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 21 | `tests/integration/evolution-engine.spec.ts` | Backenly's own repairs wait while an architecture change carries itself out > holds the repair of the new table too, and a whole self-healing pass leaves both tables as approved | G1 | F | P | P | P | F | F | seeds,time,timers,fs,net: P | F P | P | `seeds or time or timers` | ours | P | P |
| 22 | `tests/integration/evolution-engine.spec.ts` | Backenly's own repairs wait while an architecture change carries itself out > holds the repair that stopped the change on staging, leaving the finding open and the table as approved | G1 | F | P | P | P | F | F | seeds,time,timers,fs,net: P | F P | P | `seeds or time or timers` | ours | P | P |
| 23 | `tests/integration/evolution-engine.spec.ts` | Backenly's own repairs wait while an architecture change carries itself out > keeps holding while the project's changes move: a ladder holding its lock, here or elsewhere, or another of their jobs | G1 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 24 | `tests/integration/evolution-engine.spec.ts` | Backenly's own repairs wait while an architecture change carries itself out > lets go of an undo that stopped, whatever else the project does | G1 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 25 | `tests/integration/evolution-engine.spec.ts` | Backenly's own repairs wait while an architecture change carries itself out > lets the backfill finish on the table exactly as approved; then the held repair runs and does change it | G1 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 26 | `tests/integration/evolution-engine.spec.ts` | a change that misbehaves under observation > stops on the first divergence and asks the owner to keep or undo it | G1 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 27 | `tests/integration/evolution-engine.spec.ts` | a change that misbehaves under observation > undoes losslessly when the divergence lost nothing: the host still holds every value | G1 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 28 | `tests/integration/evolution-engine.spec.ts` | a request waiting while the table changes > is withdrawn — not left in the queue — when the concern it was about is gone | G1 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 29 | `tests/integration/evolution-engine.spec.ts` | after a change is done, its outcome is looked at again, and a later problem is not hidden > a month on, takes "improved" back where the person reads it when the numbers no longer show it | G1 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 30 | `tests/integration/evolution-engine.spec.ts` | after a change is done, its outcome is looked at again, and a later problem is not hidden > kept on purpose, it is watched again from now | G1 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 31 | `tests/integration/evolution-engine.spec.ts` | after a change is done, its outcome is looked at again, and a later problem is not hidden > three months on, reconciles the data again, and stops the change for a person when it no longer matches | G1 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 32 | `tests/integration/evolution-engine.spec.ts` | asking only for a change that then finishes on its own > withdraws a request that was waiting when changes stopped carrying on here, as news rather than a failure | G1 | F | F | P | F | P | F | seeds,time,timers,fs,net: P | F F | P | `time or fs` | ours | F | P |
| 33 | `tests/integration/evolution-engine.spec.ts` | one architecture change, from proposal to undo > becomes stable after the window with enough passes, and never claims more than it measured | G1 | F | P | P | P | P | P | seeds,time,timers,fs,net: P | P F | F | `seeds or time or timers or fs or net` | ours | F | P |
| 34 | `tests/integration/evolution-engine.spec.ts` | one architecture change, from proposal to undo > pausing stops the backfill at its cursor; resuming continues from it | G1 | P | P | P | P | P | P | seeds,time,timers,fs,net: P | P P | F | `time (unstable all on)` | ours | P | P |
| 35 | `tests/integration/evolution-engine.spec.ts` | one architecture change, from proposal to undo > undoes losslessly, and does not propose the same change again on the same evidence | G1 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 36 | `tests/integration/evolution-engine.spec.ts` | one architecture change, from proposal to undo > verifies, cuts over and starts watching | G1 | F | P | P | P | P | P | seeds,time,timers,fs,net: P | P P | F | `seeds or time or timers or fs or net` | ours | F | P |
| 37 | `tests/integration/evolution-engine.spec.ts` | the scheduler > carries nothing on, and looks for nothing new, for a project that is not on the rollout list | G1 | F | P | P | P | P | P | seeds,time,timers,fs,net: P | P F | F | `seeds or time or timers or fs or net` | ours | P | P |
| 38 | `tests/integration/evolution-engine.spec.ts` | the scheduler > runs nothing while it is off | G1 | F | P | P | P | P | P | seeds,time,timers,fs,net: P | P F | F | `seeds or time or timers or fs or net` | ours | P | P |
| 39 | `tests/integration/pgrst-host.spec.ts` | the PostgREST host with the real postgrest binary > answers 503 DATA_PLANE_BUSY at the cap while every child is busy, then makes room | G1 | F | F | P | F | F | F | – | – | F | `time` | ours | F | F |
| 40 | `tests/integration/pgrst-host.spec.ts` | the PostgREST host with the real postgrest binary > refuses project A’s token on project B’s path, at the host and in B’s own PostgREST | G1 | F | F | P | F | F | F | – | – | F | `time` | ours | F | F |
| 41 | `tests/integration/pgrst-host.spec.ts` | the PostgREST host with the real postgrest binary > reloads only the child of the database a NOTIFY pgrst was sent in | G1 | F | F | P | F | F | F | – | – | F | `time` | ours | F | F |
| 42 | `tests/integration/pgrst-host.spec.ts` | the PostgREST host with the real postgrest binary > serves two projects from two databases, each through a PostgREST of its own | G1 | F | F | P | F | F | F | – | – | F | `time` | ours | F | F |
| 43 | `tests/integration/pgrst-host.spec.ts` | the PostgREST host with the real postgrest binary > starts a child killed with SIGKILL again on the next request | G1 | F | F | P | F | F | F | – | – | F | `time` | ours | F | F |
| 44 | `tests/integration/pgrst-host.spec.ts` | the PostgREST host with the real postgrest binary > stops a child left idle, and its process is gone | G1 | F | F | P | F | F | F | – | – | F | `time` | ours | F | F |
| 45 | `tests/integration/reset-link-opens-a-page.spec.ts` | a published project with no App URL > says plainly when a link is not valid or has expired | G1 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 46 | `tests/integration/shared-key-rate-limits.spec.ts` | presence writes > are refused after 60 a minute for one user, on both runtimes, and another user is untouched | G1 | F | P | P | F | F | F | seeds,time: P | – | P | `seeds or time` | ours | F | P |
| 47 | `tests/integration/shared-key-rate-limits.spec.ts` | presence writes > are refused after 600 a minute from one address, before the key is looked up, on both runtimes | G1 | F | F | P | F | F | F | seeds,time: P | – | F | `time` | ours | F | P |
| 48 | `tests/integration/structural-evolution-regional.spec.ts` | the engine, for a project kept in us-east-1 > is not approved while a repair holds the build lock, and approves once it is done | G1 | P | P | P | P | P | P | seeds,time,timers,fs,net: P | P P | P | `time (unstable all on)` | ours | P | P |
| 49 | `tests/integration/structural-evolution-regional.spec.ts` | the engine, for a project kept in us-east-1 > runs nothing against the tables of a paused project, and says so | G1 | F | F | P | P | F | F | seeds,time,timers,fs,net: P | F F | F | `time or timers` | ours | F | P |
| 50 | `tests/integration/structural-evolution-regional.spec.ts` | the engine, for a project kept in us-east-1 > waits out another change running on the project, then starts | G1 | P | P | P | P | P | P | seeds,time,timers,fs,net: P | P P | P | `time (unstable all on)` | ours | P | P |
| 51 | `tests/integration/ai-credit-holds.spec.ts` | AI credit holds > lets exactly one of two racing calls take the last credits | G10 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 52 | `tests/integration/regional-bootstrap.spec.ts` | a project with a database of its own, from creation to purge, through the platform > is dropped again when the platform row that would name it cannot be written | G10 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 53 | `tests/integration/ai-credit-holds.spec.ts` | a charge > leaves room for what other turns used and are not yet charged for, so turns closing at once stay within the cap | G11 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 54 | `tests/integration/auth-rate-windows.spec.ts` | home's rules, counted in the region > allows up to the limit, then refuses with how long to wait, writing nothing home | G11 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 55 | `tests/integration/agent-version-restore.spec.ts` | an agent's rollback to a published version > is refused at once, with nothing queued, for a version never published or one nothing has changed since | G12 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 56 | `tests/integration/auth-rate-windows.spec.ts` | the mirror > writes each window's count and last use home once, and again only after the next use | G13 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 57 | `tests/integration/evolution-engine-recovery.spec.ts` | a table that changes after its change was approved > is judged part-built by the ladder's own record when its trail missed the rungs that ran | G14 | F | F | P | F | F | P | seeds,time,fs,net: P | F P | F | `time or net` | ours | F | P |
| 58 | `tests/integration/evolution-engine.spec.ts` | asking only for a change that then finishes on its own > says plainly why an approved change waits, and never offers pause and resume together | G15 | F | F | P | F | P | F | seeds,time,timers,fs,net: P | F F | F | `time or fs` | ours | F | P |
| 59 | `tests/integration/structural-evolution-regional.spec.ts` | the engine, for a project kept in us-east-1 > is approved at home and started by the region, never from the request that approved it | G16 | P | P | P | P | P | P | seeds,time,timers,fs,net: P | P P | P | `time (unstable all on)` | ours | P | P |
| 60 | `tests/integration/structural-evolution-regional.spec.ts` | the engine, for a project kept in us-east-1 > is undone by the region, never from the request that asked for it | G17 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 61 | `tests/integration/structural-evolution-regional.spec.ts` | the engine, for a project kept in us-east-1 > is watched from the region until it is stable | G18 | F | F | P | P | F | F | seeds,time,timers,fs,net: P | F F | F | `time or timers` | ours | F | P |
| 62 | `tests/integration/agent-version-restore.spec.ts` | an agent's rollback to a published version > is parked with Backenly's list of what it would undo; an admin's approval restores exactly that and records v1 as current | G2 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 63 | `tests/integration/brain-runs.spec.ts` | a request that finishes inside the window > answers in one call with its result, and its run is recorded and heard | G2 | F | F | P | P | F | F | time,timers: P | – | P | `time or timers` | ours | P | P |
| 64 | `tests/integration/evolution-engine.spec.ts` | a step that does not finish > "not now" leaves the change as it is and hands the decision to the card | G2 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 65 | `tests/integration/evolution-engine.spec.ts` | a step that does not finish > is told by what it was doing, never by a job id or the database's words, and a vanished job is not the table changing | G2 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 66 | `tests/integration/evolution-engine.spec.ts` | after a change is done, its outcome is looked at again, and a later problem is not hidden > keeps watching, instead of calling it done, while its outcome cannot be measured | G2 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 67 | `tests/integration/evolution-engine.spec.ts` | after a change is done, its outcome is looked at again, and a later problem is not hidden > says existing apps kept working, and that it improved things, when the numbers show both | G2 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 68 | `tests/integration/evolution-engine.spec.ts` | the scheduler > carries the change on at the first pass after the incident | G2 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 69 | `tests/integration/evolution-engine.spec.ts` | the scheduler > holds an approved change where it is while the project is mid-incident, and says so | G2 | F | P | P | P | P | P | seeds,time,timers,fs,net: P | P F | F | `seeds or time or timers or fs or net` | ours | P | P |
| 70 | `tests/integration/mcp-acceptance-cases.spec.ts` | approvals > DEPLOY-ROLLBACK-MEASURED: a rollback parks Backenly's list of what it would undo; a version never published is refused | G2 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 71 | `tests/integration/project-region.spec.ts` | realtime listens and notifies on the project’s own database > burns a realtime ticket once, on the regional ledger, and mints none without a connection | G2 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 72 | `tests/integration/realtime-ticket-broadcast.spec.ts` | RT-11: SSE tickets are single-use and bound > a ticket redeems once and only once | G2 | F | F | P | F | F | F | time,timers: P | – | F | `time` | ours | F | P |
| 73 | `tests/integration/regional-bootstrap.spec.ts` | a project with a database of its own, from creation to purge, through the platform > is read over v1 and v2 from its own PostgREST on the region’s host, and never from the region’s shared one | G2 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 74 | `tests/integration/structural-evolution-regional.spec.ts` | the engine, for a project kept in us-east-1 > is paused and resumed at home, and the start still waiting carries the resumed change | G2 | P | P | P | P | P | P | seeds,time,timers,fs,net: P | P P | P | `time (unstable all on)` | ours | P | P |
| 75 | `__tests__/database/realtime-row-visibility.test.ts` | a burst > is one query per identity for all its rows, and each stream gets only the rows it can read, in order | G3 | F | F | P | P | F | F | time,timers: P | – | F | `time or timers` | ours | P | P |
| 76 | `tests/bench/build-lock-advisory.spec.ts` | a live holder keeps the lock > says so when a holder has kept it past ten minutes, and still does not take it | G3 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 77 | `tests/integration/agent-version-restore.spec.ts` | an agent's rollback to a published version > runs nothing when the history changed after it was approved | G3 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 78 | `tests/integration/ai-credit-holds.spec.ts` | a turn’s price > counts what other turns hold, not what its own turn holds, and says when other work is in the way | G3 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 79 | `tests/integration/confirmed-build-holds-its-price.spec.ts` | a confirmed build > keeps the last credits for itself while it runs: its own model calls go on, another turn’s are refused | G3 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 80 | `tests/integration/connection-health-counts.spec.ts` | counts the whole day by origin, kind and key shape, as the activity card reads it | G3 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 81 | `tests/integration/evolution-engine.spec.ts` | one architecture change, from proposal to undo > with mutations on, expands and hands the backfill to the queue | G3 | P | P | P | P | P | P | seeds,time,timers,fs,net: P | P P | P | `time (unstable all on)` | ours | P | P |
| 82 | `tests/integration/import-sandbox-end-to-end.spec.ts` | what a task may not do > keeps one write of a job at a time, and gives back only its own lease | G3 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 83 | `tests/integration/structural-evolution-regional.spec.ts` | the engine, for a project kept in us-east-1 > is rehearsed again in the region when its table moved before the approval | G3 | P | P | P | P | P | P | seeds,time,timers,fs,net: P | P P | P | `time (unstable all on)` | ours | P | P |
| 84 | `tests/integration/ai-credit-holds.spec.ts` | AI credit holds > expires each hold on its own, so a busy account never keeps a stranded one alive | G4 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 85 | `tests/integration/ai-credit-holds.spec.ts` | AI credit holds > keeps a finished call counted until its turn is charged, so no second call slips into the gap | G4 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 86 | `tests/integration/ai-credit-holds.spec.ts` | AI credit holds > keeps the holds counted when the charge fails, so a billing fault never frees credits | G4 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 87 | `tests/integration/ai-credit-holds.spec.ts` | AI credit holds > starts the last call while any credit is left, and refuses the next one, unsent | G4 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 88 | `tests/integration/ai-credit-holds.spec.ts` | AI credit holds > stops counting a used hold whose turn never closed once it expires | G4 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 89 | `tests/integration/ai-credit-holds.spec.ts` | a turn’s price > covers the turn’s own calls, which hold nothing more, while another turn’s are refused | G4 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 90 | `tests/integration/ai-credit-holds.spec.ts` | a turn’s price > is held whole when it fits, as used, and the turn is charged it like any other hold | G4 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 91 | `__tests__/auth/deployment-claim.test.ts` | what the signup page is told > the endpoint answers yes or no, and never with the token | G5 | F | F | P | P | F | F | time,timers: P | – | P | `time or timers` | ours | P | P |
| 92 | `__tests__/auth/email-code-routes.test.ts` | signup proves the address before the account exists > mails a code and creates nothing until it is entered | G5 | F | F | P | P | F | F | time,timers: P | – | P | `time or timers` | ours | P | P |
| 93 | `tests/integration/admin-keys-server-only.spec.ts` | an admin-role key already issued with the browser-safe prefix > is served to a browser until a date is set, and the use is recorded | G5 | F | F | P | P | F | F | time,timers: P | – | P | `time or timers` | ours | P | P |
| 94 | `tests/integration/delete-trigger-scope.spec.ts` | the REST routes answer 404 for a trigger that is not in the project > Next.js: 404 for another project's id and the trigger survives; 200 for its own | G5 | F | F | P | P | F | F | time,timers: P | – | P | `time or timers` | ours | P | P |
| 95 | `tests/integration/agent-doors-agree.spec.ts` | AUTH-F5: a password reset is not parked on one door and run on the other > RESET_PASSWORD is low risk, so the executor gate never parks it | G6 | F | F | P | P | F | F | time,timers: P | – | P | `time or timers` | ours | P | P |
| 96 | `tests/integration/delete-trigger-scope.spec.ts` | an approved delete_trigger deletes the trigger it names, or nothing > an approved call naming no trigger deletes nothing, where it used to delete every trigger in the project | G6 | F | F | P | P | F | F | time,timers: P | – | P | `time or timers` | ours | P | P |
| 97 | `tests/integration/delete-trigger-scope.spec.ts` | an approved delete_trigger deletes the trigger it names, or nothing > an approved call with another project's trigger id is recorded as failed, not executed | G6 | F | F | P | P | F | F | time,timers: P | – | P | `time or timers` | ours | P | P |
| 98 | `tests/integration/realtime-ticket-broadcast.spec.ts` | RT-11: broadcast enforces its payload cap for real > a payload above the cap answers 413 | G6 | F | F | P | P | F | F | time,timers: P | – | F | `time or timers` | ours | P | P |
| 99 | `tests/integration/signin-enumeration.spec.ts` | the timing oracle: an unknown address costs what a known one costs > spends bcrypt work on an address that does not exist | G7 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 100 | `tests/integration/structural-evolution-regional.spec.ts` | the engine, for a project kept in us-east-1 > is expanded and backfilled in the region, and its step ledger at home keeps no statement | G7 | F | F | P | P | F | F | seeds,time,timers,fs,net: P | F F | F | `time or timers` | ours | F | P |
| 101 | `tests/integration/usage-storage-measured-on-read.spec.ts` | keeps a reading taken in the last five minutes, and says how old it is | G7 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 102 | `tests/integration/usage-storage-measured-on-read.spec.ts` | measures a reading more than five minutes old before saying how much is used, and says when | G7 | F | F | P | F | F | F | – | – | F | `time` | ours | F | P |
| 103 | `tests/integration/evolution-engine.spec.ts` | asking only for a change that then finishes on its own > asks for nothing when autonomy is off for the project, and says why | G8 | F | F | P | F | F | F | seeds,time,timers,fs,net: P | F F | F | `time` | ours | F | P |
| 104 | `tests/integration/evolution-engine.spec.ts` | asking only for a change that then finishes on its own > asks for nothing when nothing carries changes on here, and says why | G8 | F | P | P | P | P | F | seeds,time,timers,fs,net: P | P P | F | `seeds or time or timers or fs` | ours | P | P |
| 105 | `tests/integration/evolution-engine.spec.ts` | asking only for a change that then finishes on its own > asks for nothing when the project is not on the rollout list, and says why | G8 | P | F | P | F | F | F | seeds,time,timers,fs,net: P | F P | F | `time (unstable all on)` | ours | F | P |
| 106 | `tests/integration/evolution-engine.spec.ts` | declining a request > is remembered, said where the person reads it, and the same change is not asked for again on the same evidence | G9 | P | F | P | F | P | P | seeds,time,timers,fs,net: P | F F | P | `time (unstable all on)` | ours | F | P |
| 107 | `tests/integration/evolution-engine.spec.ts` | one architecture change, from proposal to undo > does not call it done before the window, however clean the passes | G9 | F | P | P | P | P | P | seeds,time,timers,fs,net: P | P P | F | `seeds or time or timers or fs or net` | ours | F | P |
| 108 | `tests/integration/evolution-engine.spec.ts` | one architecture change, from proposal to undo > reaches the Autonomy page as plain sentences, and the engine's notebook does not | G9 | F | P | P | P | P | P | seeds,time,timers,fs,net: P | P P | F | `seeds or time or timers or fs or net` | ours | F | P |

## Commands

Every probe is `python3 harness/exam/reds_probe.py --suite backenly --exam /root/exam/q2/backenly-engine --out <dir> --engine --det=<det args> [--runner-extra=<args>] <files>`: serial run 3's kept checkout, fresh Postgres/PostgREST containers, the `db` prepare steps, an empty engine cache. The command it runs is recorded in `<dir>/probe.json` (`cmd`); stderr is kept in `<dir>/job.log`. Examples:

```
# step 1.3, one control off (time) for one file
fenvix-run node --project /root/exam/q2/backenly-engine/runs/serial-3/src/ --runner jest --out /root/exam/reds/p1/__tests___auth_deployment-claim.test.ts/time/engine-out -- --det-disable=time --runTestsByPath __tests__/auth/deployment-claim.test.ts --ci --maxWorkers=1 --workerIdleMemoryLimit=1GB --verbose --forceExit --json --outputFile=/root/exam/reds/p1/__tests___auth_deployment-claim.test.ts/time/report.json
# step 1.3, every control on: the same with nothing before --runTestsByPath
# step 1.3, combined: --det-disable=time,timers (etc., per file in batch2.sh)
# step 1.5, the race test alone with timers off
fenvix-run node --project /root/exam/q2/backenly-engine/runs/serial-3/src/ --runner jest --out /root/exam/reds/p2/race/timers/engine-out -- --det-disable=timers --runTestsByPath tests/integration/ai-credit-holds.spec.ts --ci --maxWorkers=1 --workerIdleMemoryLimit=1GB --verbose --forceExit --json --outputFile=/root/exam/reds/p2/race/timers/report.json -t 'lets exactly one of two racing calls take the last credits'
# whole suite in serial order
fenvix-run node --project /root/exam/q2/backenly-engine/runs/serial-3/src/ --runner jest --out /root/exam/reds/p2/order/whole/engine-out -- --det-order=/root/exam/reds/serial-order.txt --runTestsByPath <the 418 files of serial-3, in its order> --ci --maxWorkers=1 --workerIdleMemoryLimit=1GB --verbose --forceExit --json --outputFile=/root/exam/reds/p2/order/whole/report.json
```

Scripts and data, in `harness/exam/backenly-reds/`: `rows.py` (the 108 rows and first failure lines from engine-1..3), `batch1.sh` (step 1.3: 30 files × on/seeds/time/timers/fs/net, 180 probes), `batch2.sh` (combos, the race test, all-on repeats, whole suite in serial order), `analyze1.py`, `analyze2.py` → `step1.json`, `write_md.py` → this file.

## Step 2: fixes and what they leave (MEASURED)

Each of the 30 files alone under the engine, every control on, fresh database (`reds_probe.py --fenvix-home`), one run per file (the 3 evolution files are unstable all on, step 1: their counts are one run). Columns `Step 2: …` in the table above.

| Engine | Rule | Green of the 108 | New reds outside the 108 |
|---|---|---|---|
| de3d8437 (default) | the order's H1 (real clock only while an exchange is pending on a connection open at file start) + H3 (a Prisma query in flight, or a request pending on such a connection, is pending I/O) | **29** | 0 |
| 9a13b12 (`--det-service-clock=open` in de3d8437) | CANDIDATE: real clock whenever a service connection is open | **102** | 0 |

Serial reds turned green by the candidate: **not measurable on backenly**: every one of its 4214 tests passes in all 3 serial runs (0 serial reds). The fixtures carry that check instead: a test red serially stays red under the engine with either rule.

What is left, per test (the last columns), by class:

- left red: clock read on a connection the file opened, nothing pending (candidate turns it green): 73
- green (order H1+H3): 29
- left red: JWT signed on the virtual clock, checked by a real PostgREST (neither rule): 6

### Fixes (engine code, `node/src/`)

- **H3, Prisma** (`sched.js` NATIVE_SERVICE, `hookDlopen`; `controls.js` installRealm): Prisma's library engine is loaded with the Jest realm's own `process.dlopen` (a copy made before the controls were installed), and keeps its Postgres connection in native code. Each promise-returning method of its `QueryEngine` now counts as pending I/O until it settles, so virtual timers (and a runner deadline) no longer jump past a query in flight.
- **H3, sockets** (`sched.js` pending): a TCP connection that existed when the file started counts while bytes written on it have no answer yet. A Jest environment's own connections (opened in its setup, `jest/environment.js` getVmContext) count as existing at file start.
- **H1, as the order writes it** and the **candidate** `--det-service-clock=open`: measured here (table above), then **removed** by Amendment 1 (the clock rule, below). Neither is in the engine at the commit of this report.

### Fixtures (`node/test/`, real Postgres in Docker)

- `service-clock.test.js` (pg, Prisma, a Jest environment holding a connection): red on the release-1 engine (the pending read and the Prisma race fail), green at de3d8437. It also shows: the file with no service reads the virtual day and is reused with proof; the tests red serially stay red; the two `candidate` tests (a clock read before or after a query on a connection the file opened) stay red under the order's rule and are green only under the candidate. Class of the 73 tests the candidate alone turns green.
- `service-clock-jwt.test.js` (Postgres + PostgREST): a JWT signed with `exp` from the wall clock while no connection is open, checked by PostgREST's real clock: green serially, red under the engine with either rule. Class of the 6 `pgrst-host.spec.ts` tests. No fix invented (order: a cause outside the rules goes to `/plan-eng-review` with its fixture).

### Other suites to check at their next exam run

- H3 Prisma and H1 (Prisma): **rekey** (Postgres + Valkey, Prisma; its engine exam is still to resume).
- H1/H3 sockets (Postgres from the test process): **capir** (postgres:18), **plur** (pgvector pg16), rekey.
- JWT class (left for the review): the same Postgres suites, where a token signed in the test is checked by a separate service.
- Not concerned (no service declared): codex-multi-auth, drydock, ironcurtain, lerna-lite.

- Scripts: `batch3.sh` (candidate), `batch4.sh` (order), `analyze3.py` → `step2.json`.

## Clock rule (Amendment 1, new-brain e80c663)

### What the engine does now

1. **Declared service job.** With `FENVIX_JOB_SERVICES=n` (n ≥ 1) the run is `--det-disable=time` (`session.js`): real wall clock and real timers (`config.js`: `time` off takes `timers` with it), no mixed mode, cache off for the whole job. Header field `service_job=n`. The exam harness sets the variable (`job.py` `job_env`) from the suite spec's `services:` list; backenly has no `services.sh`, so its spec's 2 services give `FENVIX_JOB_SERVICES=2`.
2. **Honest header.** With `time` off, `timers` is not listed among the controls, and each test records 5 `uncontrolled.level0` marks (`controls.js` `timeOffMarks`): wall clock and timers real; SQLite/WASI randomness; inode/device numbers; file times; `timeOrigin`.
3. **Undeclared-service guard** (`svcguard.js`, runs without the variable). It trips on a `net` stream to a peer that is not a server of this process (TCP or `unix:`, `network.js`), on a native service client (Prisma's library engine, pg-native: `sched.js` `NATIVE_SERVICE`, hooked through the realm's `process.dlopen`), and on a descendant process holding an outbound TCP or Unix connection (read from `/proc`: at each test end after a child was started, and by a sampler thread while a child of the test lives). On a trip the run goes on, then ends `not proven: undeclared service: <what>`: header `undeclared_service`, every test not proven, the not-proven exit.
4. **Removed:** `--det-service-clock=open` and the H1 pending-exchange rule (`clock.js`, `jest/environment.js` back to release-1; the socket exchange code in `sched.js`). Kept: H3 for native clients (a Prisma/pg-native call in flight is pending I/O).
5. **`fenvix-run`** (`service_job_exempt`): a run whose header has `service_job ≥ 1` with the cache off is not refused for `time`/`timers` being off (C2).

### Gate (MEASURED, this container, Postgres in Docker; fixtures in `node/test/` and new-brain `fixtures/clock-rule`)

| # | Item | Result |
|---|---|---|
| 1 | F2 with the variable | 2 passed; `BUG=1 -t false-green`: 1 failed (a serial red stays red) |
| 2 | F3b `BUG=1`, no variable, Postgres over a Unix socket | `not_proven=1 passed=0`, exit 1 |
| 3 | F3b over Prisma only (`service-guard.test.js`) | never passed: not proven, `native service client: prisma library engine` |
| 4 | psql child reading the database clock | not proven 10/10 over a Unix socket, 5/5 over TCP; no-trip case (pipes, fork IPC, local http) 0/5 false trips |
| 5 | `service-clock.test.js`, `service-clock-jwt.test.js` with the variable | green: serial outcomes (`failed 3 / passed 4`; the PostgREST token accepted); without it: not proven, exit 1 |
| 6 | the file with no service | reads the virtual day and is reused with proof |
| 7 | F4, `time` off | no `timers` in the header; 5 `uncontrolled.level0` marks per test |
| 8 | engine suite (`cd node && npm test`) against release-1 | **met (third and last run, bca30e78): no test fails that passes on release-1.** Branch (`cd node && npm test`, /root/exam/mine-suite-3.log): 1274 tests, 1266 pass, 4 fail, 3 cancelled, 2979 s. release-1 (/root/exam/rel1-suite.log): 1270 tests, 1262 pass, 4 fail, 3 cancelled, 3213 s. The failing tests are the same on both, top level (5: a flaky test becomes a defect, no `detpy` module in this container; jest: parallel lanes; repro options (vitest); bun: Level 0 controls; node-test: adversarial) and subtest (6, identical lists). Runs 1 and 2 (e84c4d5c: 37 failing; 096af588: 13 net-flag trips) are below. MEASURED |

### Gate item 8: the engine suite

The first run, on e84c4d5c (/root/exam/mine-suite.log), had 37 failing tests; 096af588 fixed the engine causes of 19 of them (section Gate item 8 fixes).

Fixes in 096af588 (engine causes, each found by the suite):
- **False trips on plain children** (G-0144 `sleep`, P1 C `sh`/`sleep`, `child_process`, `test.concurrent`): a child started from a Vitest/Jest worker inherits the worker's IPC socket (fd 3, MEASURED in /proc: the same inode as the test process's own); the guard took it for an outbound Unix connection. A socket this process holds or held is now skipped (`svcguard.js`).
- **Every file not cacheable** (r021b G4, "not cached: worker thread" and the runner's pool id read): the sampler thread was created with a copy of `process.env` (read through the recording environment) and through the cache capture's `Worker` wrapper. It now gets a fixed environment and is created unseen.
- **`--det-isolate` failed closed on every run** (isolate-signals, provable-threads): no merge rule for `undeclared_service` (now a union: a trip in any session makes every test of the run not proven, `isolate.js`) and `service_job` (must be equal). Unit test in `isolate-meta.test.js`.
- **`--det-cache-real-clock`** (G-0121): with time off the timers are off too (D1), so the real-clock check's configuration no longer matched the virtual day's. The decision keys both controls as the virtual day's, and the Vitest configuration digest leaves out the engine's deadline preload (present only with timers on). Effect: existing Vitest caches miss once (new digest).

### Net-flag trips (run 2: the 13 tests left; MEASURED on 096af588; resolved by the amendment below)

The question (whether `--det-record` and `--det-allow-host` count as a declared service) is at `/plan-eng-review` (plan input: new-brain `plan-guard-net-flags-20261204.md`). The tests are unchanged. Each was run alone, per runner, with `node --test --test-name-pattern=<id> test/<file>`, without and with `FENVIX_JOB_SERVICES=1` in the environment (the test helper passes it to every engine run of the test); logs in `harness/exam/backenly-reds/netflag-logs/` (`<file>-off.log`, `<file>-on.log`, `replay-*.log`).

| Test (file:line, both runners unless named) | Flag | Fails without the variable at | Guard line | With `FENVIX_JOB_SERVICES=1` |
|---|---|---|---|---|
| `cache-p041.test.js:304` G-2222 net-record: a --det-record session records nothing in the cache (in "refusals kept") | record | :320 `assert.equal(r1.status, 0)`: 1 (the record run is not proven) | `t/a.test.mjs: stream counter.detjs.test:<port>` (jest `t/a.test.js`) | fails at :321: `summary.not_cached_detail` is `{}`, not "network recording (--det-record)" (the service job's cache is off, so nothing is recorded or refused) |
| `network-p041.test.js:152` G-1416 a connection to a host given with --det-allow-host is an event with its bytes | allow-host | :158 `r1.status`: 1 | `t/a.test.mjs: stream allowed.detjs.test:<port>` | passes |
| `network-p041.test.js:171` G-1417 G-1419 recorded and replayed bytes are in the fingerprint (globalSetup) | record | :176 `rec.status`: 1 | `t/a.test.mjs: stream svc.detjs.test:<port>` | fails at :210 "two replays identical": 0 of 2 stable (the replays run on the real clock) |
| `network-p041.test.js:227` G-1418 cassette recordings carry their age | record | :231 status of the record run: 1 | `t/a.test.mjs: stream svc.detjs.test:<port>` (reproduced by hand: the assertion prints no output) | fails at :245: the run with `--det-cassette-max-age=1000` reuses nothing (cache off) |
| `network-p041.test.js:286` G-1420 G-2165 HTTP/2 over TLS replays with the recorded ALPN | record | :293 `rec.status`: 1 | `t/a.test.mjs: stream 127.0.0.1:<port>; stream h1.detjs.test:<port>; stream h2.detjs.test:<port>` | passes |
| `network-p041.test.js:421` G-1421 a recorded WebSocket conversation replays alone and shuffled | record | :428 `rec.status`: 1 | `t/a.test.mjs: stream ws.detjs.test:<port>` | passes |
| `node-p041.test.js:337` G-0129 G-0131 keep-alive connections do not cross tests | record | :342 `rec.status`: 1 | `t/a.test.mjs: stream counter.detjs.test:<port>` | passes |
| `node-p041.test.js:356` G-0130 a request that differs from the recording is not answered | record | :360 status of the record run: 1 | `t/a.test.mjs: stream counter.detjs.test:<port>` (reproduced by hand) | passes |
| `parallel-proof-gaps.test.js:885` (a-neg) two lanes connect to two different local ports (vitest only) | neither (a live connection to servers the test's parent process runs) | :99 `r.status`: 1 | `tests/x.test.mjs: stream 127.0.0.1:<port>; tests/y.test.mjs: stream 127.0.0.1:<port>` | passes |

In every row the trip is in the first engine run of the test (the record, allow-host or live run): no test reaches its replay step.

**Replay check.** The cassettes of G-1421 (vitest, jest) and G-0129 (vitest) replayed alone, without the variable, with nothing listening on the cassette's port (`ss -ltn`): `detjs <runner> --det --det-epoch=fixed --det-net=closed` in the fixture, `network=replay`. All three runs **trip the guard**: `not proven: undeclared service: t/a.test.mjs: stream ws.detjs.test:<port>` (and `counter.detjs.test` for G-0129), exit 1, while every test in their traces passed. So the replay path opens a stream the guard sees: `network.js` `track()` calls `svcguard.noteStream` for a replayed socket as for a live one, and the peer of a replayed socket is never a server of this process. No engine code changed for this item (coordinator).

**Side effect of declaring.** With the variable, two tests that pass without it fail (same runs): G-1415 G-1417 (`network-p041.test.js:128`, the local server's `Date` header is the real date, not the virtual 2025-01-01) and G-1421 handshake keys and frame masks (`:416`, 0 of 2 stable): both assume the virtual clock. Declaring a service per test file is therefore not a drop-in fix for these suites either.


### Gate item 8, amendment: the replay path and the net-flag tests (review guard-net-flags, new-brain)

Decided in `main-eng-review-guard-net-flags-20261204.md`: fix 1 (engine), decision A (`--det-record` and `--det-allow-host` are not a declaration), finding 3 (each test declares its live step only). Commit bca30e78.

**Fix 1.** A replayed socket connects to `startReplayServer`'s pipe, a server of this process, but the guard judged its recorded label. `network.js` `track()` now passes the endpoint the socket really reached (the net replay pipe; the TLS replay through `REPLAY_PIPES`), and `svcguard.noteStream` judges it: a pipe of this process's replay servers is not a trip (`network.js` `isReplayPipe`: the servers are unref'd, so `process._getActiveHandles()` does not list them: MEASURED, the first version of the fix compared with `ownServers()` and still tripped). Live sockets are judged as before.

**Fixtures, run alone before the third suite run (MEASURED at bca30e78; logs `netflag-logs/fx*.log`, `replay-*.log`):**

| # | Fixture | Command | Result |
|---|---|---|---|
| 1 | G-1421 (vitest, jest) and G-0129 (vitest) cassettes replayed, nothing listening on the cassette port, no variable | `detjs <runner> --det --det-epoch=fixed --det-net=closed` in the fixture | proven, exit 0, `passed=2` each (before the fix: `not proven: undeclared service: stream ws.detjs.test:<port>`) |
| 2 | G-1420/G-2165 HTTP/2 over TLS replay (vitest, jest), no variable | same | proven, exit 0, `passed=2` each |
| 3 | G-0129 record run (vitest, jest), no variable, counter live | `… --det --det-record …` | `not proven: undeclared service: t/a.test.mjs: stream counter.detjs.test:<port>`, exit 1 |
| 4 | F3b `BUG=1` (Postgres over a Unix socket), I4 psql child (Unix, TCP), no signal; Prisma-only F3b (`service-guard.test.js`) | new-brain `fixtures/clock-rule` | F3b `not_proven=1 passed=0` (`stream unix:<abs>/.s.PGSQL.5432`); psql `descendant … (psql) unix socket …` and `… tcp 127.0.0.1:55432`, `not_proven=1`; service-guard.test.js passes |
| 5 | F2 `BUG=1 -t false-green` with the signal | `FENVIX_JOB_SERVICES=1 … jest --det --ci t/expiry-env -t false-green` | `failed=1`, exit 1 |
| 6 | the 13 tests alone, per runner, with finding 3's changes | `node --test --test-name-pattern=<id> test/<file>` | all pass (G-1420 after declaring its `-t strict` live run too, below) |

**Test changes (finding 3), each with its line at bca30e78 and the rule:** every change adds `FENVIX_JOB_SERVICES=1` (`SERVICE_JOB`) to one live engine run (rule: clock rule D1, a job with a service declares it; decision A, the net flags do not):
- `cache-p041.test.js` G-2222: the two record runs (r1, r2). The reason string changes (rule: D1, the service job's cache is off for the whole job, `proof.js` `disabled`) from `not_cached_detail` ~ "network recording (--det-record)" to `summary.disabled` = "Level 0 control(s) off: time (--det-disable); results would depend on unrecorded sources". Its subject holds: nothing is reused.
- `network-p041.test.js` G-1416: the two allow-host runs. G-1417 G-1419: the two record runs (the replays are not declared). G-1418: the record run (the max-age and cache runs are not). G-1420 G-2165: the record run and the `-t strict` run (it opens a live connection to the counter's TLS server, another process; found by fixture 6: `stream 127.0.0.1:<port>`); the replay is not. G-1421 (ws replay): the record run.
- `node-p041.test.js` G-0129 G-0131 and G-0130: the record runs.
- `parallel-proof-gaps.test.js` (a-neg): the live run.
- Unchanged: G-1415 and the G-1421 handshake test. Nothing skipped or loosened beyond the G-2222 string.

**Third suite run** (gate item 8's third and last, `BUILD.md`): 1274 tests, 1266 pass, 4 fail, 3 cancelled, 2979 s; the failing tests, top level and subtest, are exactly release-1's (`diff` of the sorted subtest lists: identical). No `BUILD.md` stop line. MEASURED (/root/exam/mine-suite-3.log)


### Code review

- **C1** (round 1): after a trip, a test that failed stayed `failed`, so the job read red instead of not proven. Fixed: a trip makes every test not proven (`session.js` `stampStatus`). Checked: F2 without the variable gives `failed=0 not_proven=2`, exit 1, also with `BUG=1 -t false-green`.
- **C2** (round 2): `fenvix-run` refused a service job because `time` and `timers` were off. Fixed with `service_job_exempt` (needs the cache off as well). Checked: R1 with the signal exit 0 (exit 1 before the fix); a serial red with the signal: failed 1, exit 1; F2 `BUG=1` with the signal: failed 1, exit 1; F3b without the signal: not proven 1, exit 1. Test in `tests/test_runner_proof.py`.

### backenly's 3-run engine exam with the variable

Exam `/root/exam/q3/backenly-clock` (copy in `harness/exam/backenly-reds/exam-clock/`), engine commit `e84c4d5c1fe8`, serial runs reused from `/root/exam/q2/backenly-engine` (`exam.py run --serial-from`).

| | Value |
|---|---|
| Tests per run, serial / engine | [4214, 4214, 4214] / [4214, 4214, 4214] — MEASURED |
| Tests compared | 4214 — MEASURED |
| **Engine-only reds (differences)** | **0** (outcome 0, missing 0) — MEASURED; bar 0: **met** |
| Unstable / variable in serial | 0 / 0 — MEASURED |
| Engine status per run | `failed=0 not_proven=0 passed=4214` ×3 — MEASURED (job logs) |
| Header | `service_job=2`, controls `fs,isolation,net,order,seeds`, `undeclared_service` empty — MEASURED (engine-1 trace) |
| Engine walls (s) | 1488, 1496, 1505; serial 1652, 1646, 1576 — MEASURED; serial walls have no machine record (run before machines were recorded), so same machine is UNKNOWN |

Was 108 engine-only reds in 30 files (`/root/exam/q2/backenly-engine`, every control on); now 0. The engine exits 1 in all 3 runs: its summary's `not_proven 1` is run-level (`provable_absent`: the accounting table was not audited against node20), as in the q2 exam; it is not a test result.

### Other suites at their next exam run

- Declared services, so run with the variable (real clock, cache off): **rekey** (Postgres + Valkey, Prisma), **capir**, **plur**.
- No service declared, so the guard decides: codex-multi-auth, drydock, ironcurtain, lerna-lite. A trip there shows as `not proven: undeclared service`, never as a red or a green.

## Step 2 groups: status after the clock rule (MEASURED)

Each of the 108 tests, in the 3 engine runs of the clock-rule exam (`/root/exam/q3/backenly-clock`, engine e84c4d5c, `FENVIX_JOB_SERVICES=2`), by its step 1 group (first failure line). Ids are matched with Jest's ` > ` as `::`. Table data: `harness/exam/backenly-reds/step2-groups.json`.

| Group | Tests | Cause (step 1.3) | Fix | engine-1/2/3 |
|---|---|---|---|---|
| G1 | 50 | `time` (30); `time (unstable all on)` (6); `time or timers` (4); `seeds or time or timers or fs or net` (4); `seeds or time or timers` (3); `seeds or time or fs or net` (1); `time or fs` (1); `seeds or time` (1) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 50 |
| G2 | 13 | `time` (10); `time or timers` (1); `seeds or time or timers or fs or net` (1); `time (unstable all on)` (1) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 13 |
| G3 | 9 | `time` (6); `time (unstable all on)` (2); `time or timers` (1) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 9 |
| G4 | 7 | `time` (7) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 7 |
| G5 | 4 | `time or timers` (4) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 4 |
| G6 | 4 | `time or timers` (4) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 4 |
| G7 | 4 | `time` (3); `time or timers` (1) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 4 |
| G8 | 3 | `time` (1); `seeds or time or timers or fs` (1); `time (unstable all on)` (1) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 3 |
| G9 | 3 | `seeds or time or timers or fs or net` (2); `time (unstable all on)` (1) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 3 |
| G10 | 2 | `time` (2) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 2 |
| G11 | 2 | `time` (2) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 2 |
| G12 | 1 | `time` (1) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 1 |
| G13 | 1 | `time` (1) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 1 |
| G14 | 1 | `time or net` (1) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 1 |
| G15 | 1 | `time or fs` (1) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 1 |
| G16 | 1 | `time (unstable all on)` (1) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 1 |
| G17 | 1 | `time` (1) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 1 |
| G18 | 1 | `time or timers` (1) | clock rule (Amendment 1): time off in a service job | passed / passed / passed: 1 |

- **time / timers (H1, H3):** every group above. Closed by the clock rule: all 108 passed in each of the 3 runs (0 engine-only reds of 4214, gate in the clock-rule section). Other suites to check at their next run: in that section.
- **seeds (H6): no group.** The order: "the fix rule comes from step 1.5's result, through the coordinator. Do not invent it." Step 1.5 (the race test `ai-credit-holds.spec.ts:100` alone): seeds off **failed**, timers off **failed**, time off **passed**. Every one of the 108 is green with `time` off alone (step 1.3), and none needs `seeds` off. No H6 rule exists to apply; none invented.
- **child pacing (H5): no group.** No row of the 108 involves a child process: 0 rows name Redis, Valkey or `docker` (file, test or first failure line), and no group stays red with `time` off. The H5 rule (pacing does not apply to a child the test waits on through its exit) has no backenly red to be red before a fix, so no fixture of backenly's can be written for it. Needed to start: a measured engine-only red caused by child pacing (a suite at its next exam run; the 2 Redis suites named by the review are not among backenly's reds).
- **other / unknown: no group.** Every group's cause is `time` (step 1.3).

Step 2 is done for backenly: every engine-only red is gone (0 of 4214), none is theirs. The exam queue resumes (order: "Pause the queue after backenly's self-test. Resume it when step 2 is reported").

