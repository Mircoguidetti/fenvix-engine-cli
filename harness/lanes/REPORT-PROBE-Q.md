# Probe Q on rekey: the read-set rule fails, so the order's stop outcome applies

Order: new-brain `specs/20261203-probe-q.md` (ebe651b). Branch `claude/m0-lanes`. Machine: this container, 4 CPUs.
Suite: rekey `apps/api`, shard 1/4 (111 files), per-file arm, 2 lanes, P7's split fixed (`CUTS=36`: slice 1 is F0..F35,
slice 2 is F36..F110, overlap OF35). Outputs are in `harness/lanes/probe-q/q1/`.

**Outcome: "Any differing relation read in a run" (MEASURED, run 1).** Slice 2 reads 4 of the 5 relations that differ
at its boundary, and writes the fifth. Per the order I stopped after that run. Runs 2 and 3 were not made. The corner
question goes to the coordinator for `/plan-ceo-review`.

Note on order: the hook interface amendment (points 1–2, 898180d) was done and reported (3c58faf) before this order
arrived. Probe Q's work does not depend on it.

## 1. Must-fail fixtures (point 1), MEASURED

Source: `tests/test_lanes_corpus_readset.py`, on real PostgreSQL 16 through the prototype's proxy, `svcfp.py`,
`boundary.judge` and the new `readset.py`. The tests were committed red at 7a75144 (`readset` did not exist), then
went green at 6ee4c12.

| Case | Fixed outcome | Result |
|---|---|---|
| slice 2 reads a row that slice 1 left (`keep`) | must fail | fails ("read or wrote it") |
| slice 2 never touches `keep` or `s` (both differ) | must hold | holds by the read-set rule |
| slice 2 inserts into `child`, which has a foreign key to `keep` | must fail | fails ("foreign key") |
| slice 2 inserts into `trig`, whose trigger reads `keep` | must fail | fails |
| slice 2 calls `nextval` on the differing sequence `s` | must fail | fails ("sequence") |

**No must-fail fixture holds.** The 5 cases of `test_lanes_corpus_boundary.py` still pass beside them (10 of 10).

The rule (`harness/lanes/proto/readset.py`): a fingerprint-only failure at a boundary holds only if every differing
item passes all of these checks:
- it is a user relation or sequence of the job's database (a catalog, another database or an unknown name counts as
  doubt);
- its counters in lane i did not move between the boundary and the end of the slice;
- no foreign-key chain (either direction, transitively) links it to anything the slice touched;
- no user trigger on a touched relation names it or uses `EXECUTE` (doubt);
- for a sequence: no touched relation's default calls it, and its owner was not touched.

Counters come from `pg_stat_user_tables`, `pg_statio_user_tables` and `pg_statio_user_sequences`. The end sample is
taken after the job's backends have exited, so their counts are flushed. Writes count as touches, as doubt.

## 2. C1: the prelude once, then copy (point 2), MEASURED

How it ran:
- A prelude lane starts from the job-start copy and runs the runner up to the pre hold (globalSetup:
  `prisma migrate deploy`).
- At the pre hold it fingerprints the database, copies it with `pg_basebackup` (2.2 s), and the lane is ended.
- Lanes 1 and 2 start from that copy. The verification lane starts, as before, from lane 1's copy at its last hold,
  which itself descends from it.
- The prelude phase took 38.0 s.

Results:
- **Idempotence: yes.** Each lane's database at its own pre hold (after its own globalSetup ran a second time) has the
  same plain fingerprint as the prelude's (`c1.json`: lanes 1 and 2 equal). So the job does not go to WJ for C1.
- **The `_prisma_migrations` / OID part of the F36 difference disappears: yes** (the order's "must").
  - Before C1 (step 1, r1–r3), these differed: `_prisma_migrations`, `pg_class`, `pg_attribute`, the
    `billing_events_seq_seq` access count, plus the 5 tables below.
  - With C1, these differ: `security_events`, `signing_keys`, `tenant_mcp_refresh_tokens`, `tenant_oauth_auth_codes`,
    `tenant_oauth_clients`.
  - `pg_class` differs only in the plain fingerprint. Its canonical item is equal: the remaining difference is
    relfilenodes from TRUNCATE.

What is left is only real state that slice 1 leaves in tables outside rekey's reset (`test/domain-tables.ts`).

To keep the engine's own reads out of the lane's counters, lane 2's fingerprint at the reset hold is taken from a copy
of its database (`pg_basebackup` plus a throwaway server, `rsnap-F36.log`), not from the live server.

## 3. The read-set rule on rekey (points 3–4), run 1, MEASURED

Lane 2, from the boundary (hold OF35) to the end of slice 2. Counter deltas come from `pg_stat_user_tables`. Statement
counts come from lane 2's server log (`log_statement=all`), with the engine's own queries left out.

| Differing relation | Read by slice 2? | Read counters (seq_scan, seq_tup_read, idx_scan, idx_tup_fetch) | Writes (ins/upd/del) | Files that read it | Read statements |
|---|---|---|---|---|---|
| `security_events` | **yes** | 1, 16, 90, 123 | 987/0/0 | 16 files: F36 F37 F39 F45 F51 F52 F60 F62 F72 F74 F80 F87 F88 F89 F95 F96 | 46 (Prisma `SELECT … FROM "public"."security_events" WHERE …`) |
| `signing_keys` | **yes** | 2, 1, 0, 0 | 1/0/0 | F92 (`end-user-metadata-ceiling.test.ts`) | 2 (`SELECT … FROM "public"."signing_keys"`, then an `INSERT` because none was found) |
| `tenant_oauth_auth_codes` | **yes** | 0, 0, 30, 30 | 15/15/0 | F36, F51, F61, F73 | 15 |
| `tenant_oauth_clients` | **yes** | 0, 0, 30, 30 | 15/0/0 | F36, F51, F61, F73 | 15 |
| `tenant_mcp_refresh_tokens` | no read; **written** (a touch, so doubt) | 0, 0, 0, 0 | 15/0/0 | written by F36, F51, F61, F73 | 0 read, 15 write |

The files that read the OAuth tables:
- F36 `operator-scopes-mcp.test.ts`
- F51 `operator-mcp-admin.test.ts`
- F61 `operator-mcp-lists-and-profile.test.ts`
- F73 `operator-mcp-members.test.ts`

F92 shows the danger plainly. In lane 2 it finds no signing key and creates one. In serial it would find the key slice
1 left and use it.

The forms of the read statements are in `probe-q/q1/readset.json`. The numbers come from `boundary.json`'s `readset`
entries and the counter samples at every hold.

**The rule's verdict is unproven, so the slice goes serial.** In this run the boundary also failed on a second,
separate ground: the verification lane's own globalSetup made DNS connects before the hold (section 4).

## 4. Prisma's DNS with C1 (point 5), MEASURED, not decided

- **The prelude lane:** 6 connects to port 53 (8.8.8.8 and 8.8.4.4), from `prisma migrate deploy`.
- **Lanes 1 and 2: still yes.** Each lane's own globalSetup runs `prisma migrate deploy` again, which makes 6 port-53
  connects in the prelude window of each lane (3 to 8.8.8.8 and 3 to 8.8.4.4, by the runner's lane-persistent node
  process). The analysis still sees a prelude door, so the job goes to WJ.
- **The verification lane: still yes.** 6 port-53 connects before the reset hold; that is the boundary's door.

C1 moves the migration's database effect out of the lanes, but not the prelude's process. Each lane still runs its
globalSetup, and so still runs Prisma's checkpoint lookup.

## 5. Wall and proven count, as they came (run 1, MEASURED, 4 CPUs; not the speed verdict)

| Phase | ms |
|---|---|
| prep | 45 268 |
| pgcopy | 3 382 |
| store | 339 |
| index | 32 872 |
| prelude (C1) | 38 030 |
| lanes | 421 387 |
| verify | 35 679 |
| analysis | 142 895 |
| WJ | 636 810 |
| **total** | **1 369 702** (wall 1 370.9 s) |

- **Per file:** 98 of 112 PROVEN (111 files plus OF35=PROVEN); 14 UNPROVEN on doors, the same files as step 1.
- **Job:** went to WJ, because of the prelude door, the failed boundary and M6.
- **Why it is slower than step 1 (about 1034 s):** the statement log, a counter sample at every hold, and the
  fingerprint taken from a copy. That cost is from the probe's instruments, ESTIMATED from the phase times; it was not
  measured apart.

## 6. Unsettled

- `tenant_mcp_refresh_tokens` is written by slice 2 but never read. The order says "reads"; the rule counts any touch
  as doubt. It does not change the outcome, because 4 other relations are read.
- Reads before the boundary that were not yet flushed count as slice 2's (the safe side). The end sample was taken with
  0 client backends left (`stats-end.log`).

## Commands

```
python3 -m pytest tests/test_lanes_corpus_readset.py tests/test_lanes_corpus_boundary.py    # as root, PostgreSQL 16
C1=1 CUTS=36 ARM=perfile bash harness/lanes/proto/proto_m.sh /srv/sq/q1 2
python3 harness/lanes/proto/q_report.py /srv/sq/q1 > harness/lanes/probe-q/q1/readset.json
python3 harness/lanes/proto/p23.py /srv/sq/q1           # DNS by window (section 4)
```
