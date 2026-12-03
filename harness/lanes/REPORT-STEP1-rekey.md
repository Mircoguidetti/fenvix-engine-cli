# M0 lanes, step 1 redone under the method change: rekey

Branch `claude/m0-lanes`. Method: `specs/20261203-method-change-amendment.md` and trip
`main-eng-review-block-a-step1-trip-20261203.md` sections 5–7 (new-brain 8a87c58). Probes P1, P2, P3, P4, P5 and P7
were run in that order, each against the outcome fixed for it in advance. Outputs are in `harness/lanes/step1-rekey/`.
Machine: this container, 4 CPUs. Suite: rekey `apps/api`, shard 1/4 (111 files, 1036 tests). Its tests call the HTTP
API, which is backed by Postgres 16 and Valkey 8.1.

## 1. The two numbers

| | Value | Label |
|---|---|---|
| **Differences against serial** | **0** (1036 tests compared, 0 unstable in serial) | MEASURED, 3 serial runs (per-file arm) and 3 engine runs |
| **Time against serial, same machine** | **1034.5 s (median of 3) against 477.4 s serially (median of 3): 0.46x serial** | MEASURED |
| Time against serial, rekey as configured (singleFork) | 340.7 s serially; under M5 a singleFork config is one lane, so the best possible is 1.0x before the engine's own cost | 340.7 s MEASURED (step 0); the 1.0x ceiling DECLARED (M5) |
| **Time against GitHub** | **UNKNOWN** until the coordinator has the GitHub median | UNKNOWN |
| Our clean-checkout job wall through the engine (per-file arm) | 1195.8 s (setup 27.5 s + test step 1168.4 s) | MEASURED, one run |

What the 0 means: in all 3 engine runs **the job went to WJ** (M6: the whole job runs serially), so every reported
result is WJ's serial result. That is the same kind of 0 as step 0. It shows the safe path reports serial's results.
It does not show that the lanes do.

**Stop line: the speed number is far a second time.** Step 0 was 0.43x serial; this run is 0.46x of the per-file serial
arm and lower against rekey as configured. Per the order I stop the speed line here and report. No P5 must-fail case
held (section 4), so that stop line is not hit.

## 2. Where the time goes (P7, MEASURED, per run, ms)

| Phase | r1 | r2 | r3 | clean |
|---|---|---|---|---|
| prep + pgcopy + store + index | 22 065 | 10 248 | 10 964 | 18 828 |
| lanes (2 lanes, wall) | 375 765 | 360 579 | 349 493 | 434 292 |
| verification lane (boundary check) | 32 905 | 32 633 | 32 222 | 32 520 |
| analysis (analyze_m + decide_m) | 110 771 | 110 341 | 110 493 | 113 406 |
| WJ (the whole job serially) | 551 016 | 510 692 | 521 993 | 559 583 |
| **total** | **1 101 955** | **1 033 699** | **1 034 289** | **1 168 077** |

The job pays for the lanes, the check and the analysis, and then pays for WJ on top. The lanes alone (about 360 s)
are already slower than the per-file serial run (477 s) would allow for a 2x gain. Lane 2 holds 75 files against lane
1's 36: the duration cache came from the configured singleFork runs, and per-file costs differ from those durations.
In the clean checkout there is no cache, so the split falls back to equal weights (55/56 files).

Even if the job had not gone to WJ, the wall would be about 360 + 33 + 110 s plus the reds' PSR. That is about
1.0x of per-file serial at best (ESTIMATED). On this machine 2 lanes cannot pay for the analysis.

## 3. P1–P4 (reported before; summary)

- **P1** (per-file arm, M5): 0 differences against configured serial over 3+3 runs. The per-file arm costs 1.40x the
  configured serial wall (477.4 s against 340.7 s, MEASURED). Outcome as fixed: rekey stays the subject.
- **P2**: every write under `/tmp/<nanoid>/<ssr|web>` comes from the runner main (lanes 1 and 2), so **M3c applies**
  (`p23/p23-shard1of40.txt`).
- **P3**: the prelude's DNS comes from `pnpm exec prisma migrate deploy` (global-setup.ts:96), which resolves
  checkpoint.prisma.io (`p23/prisma-migrate-deploy.strace`). That is a door, so the job goes to WJ: **rekey is out of
  fit until its prelude is offline.** The netlink calls are all NETLINK_ROUTE GETLINK/GETADDR dumps, so they are **M3b
  lookups**. The mirror gives the same `os.networkInterfaces()` and `ip link` output as the host.
- **P4** (fixture project `p4/`): b is UNPROVEN because M3a's ENOENT lookup conflicts with a's write, and c is a door.
  **M3a kept as written.**

## 4. P5: the boundary check

Corpus (`tests/test_lanes_corpus_boundary.py`, real PostgreSQL 16, 5 tests pass, MEASURED):

| Case | Fixed outcome | Result |
|---|---|---|
| 1+2: lane without the predecessor's row | must fail | fails (bytes) |
| 3: overlap left a different row | must fail | fails (fingerprint) |
| module-variable reset (same DB at the hold, different reads) | must fail | fails, by the bytes alone |
| 4: control, reset covers everything X wrote | must hold | holds |
| 4 with history: plain vs canon fingerprint | plain fails, canon holds | as fixed |

**No must-fail case holds.**

On rekey there is one boundary (slice 2's first file). Every run gave the same verdict, MEASURED:

| Run | Overlap | Canon FP equal | Plain FP equal | Bytes equal (connections lane/verif) | Held |
|---|---|---|---|---|---|
| r1 | OF35 | no | no | yes (1/1) | **no** |
| r2 | OF35 | no | no | yes (1/1) | **no** |
| r3 | OF35 | no | no | yes (1/1) | **no** |
| r-noov | none | no | no | **no (2/1)** | **no** |
| clean (equal weights, first F55) | OF54 | no | no | no (2/2) | **no** |

The failure has two causes, both visible item by item in `p5/*/rfp-F36-{2,v2}.items`:

1. **Real state crossing files (the check is right to fail).** Slice 1 leaves rows that rekey's reset
   (`test/domain-tables.ts`, `DOMAIN_TABLES` plus what CASCADE reaches) does not remove. The tables are
   `signing_keys`, `security_events`, `tenant_oauth_clients`, `tenant_oauth_auth_codes`, `tenant_mcp_refresh_tokens`,
   and the sequence `billing_events_seq_seq` (21 in the lane, 2 in serial). In serial, F36 starts with those rows; in
   lane 2 the tables are empty, because the overlap file alone does not recreate them. The overlap does not make up
   for state that slice 1 built over many files. That is the trip's case 2, on the real suite.
2. **Structural: the prelude migrates in each lane.** The job-start database `rekey_test` is empty (as in rekey's CI),
   and every lane's globalSetup runs `prisma migrate deploy` itself. `_prisma_migrations` (timestamps) and
   `pg_class`/`pg_attribute` (new OIDs) then differ between lane 2 and the verification, which inherits lane 1's
   migration. Canonicalising relfilenode does not remove this. Even with a complete reset this boundary would fail
   until the job-start state is taken after the prelude, or OIDs and migration timestamps are canonicalised. Neither
   is in the order, so I changed neither. This is an unsettled item (section 6).

Without the overlap (r-noov) the bytes also differ: the lane opens 2 connections before the reset hold where the
verification opens 1. So **the overlap is needed for the bytes**, and the fingerprint fails either way.

Per file (r1–r3): 98 of 112 PROVEN (111 files plus the overlap run OF35=PROVEN). FP-1 a/b/c and FP-2 found nothing.
14 files are UNPROVEN on doors:
- DNS: F3, F12, F14, F17, F27, F39, F44, F45, F69, F101.
- Redis: F8, F67, F76.
- Their own loopback servers: F8, F76, F98.

4 files are red. The lanes' raw results (`p7/compare-lanes.txt`, diagnostic) differ from serial in 18 tests in 3 files
(`analytics-cache`, `redis-stalled`, `webhook-endpoint-isolation`), all among the unproven Redis door files, so none
would have been reported.

## 5. Decision per run

`JOB -> WJ` in every run, MEASURED. Triggers: the prelude door (DNS 8.8.8.8/8.8.4.4:53), the failed slice-2
boundary, and M6 (14 unproven files). The verification lane hits the same prelude door before its hold.

## 6. Unsettled (stopped, not decided)

- Whether the job-start state for M2 is taken **after** the prelude (one migration, copied to every lane), or OIDs and
  migration timestamps are canonicalised. Without one of these, every boundary fails on a suite that migrates in
  globalSetup.
- Whether 2 lanes on 4 CPUs is the right shape for P7. The analysis phase (110 s) alone is a quarter of serial.
- GitHub time: UNKNOWN until the coordinator has it. The `add_repo` push for rekey was refused by the permission
  classifier and I did not retry it.

## 7. Next

The step-1 report is done. Next, as the coordinator ordered:
1. The hook interface amendment: `fingerprints`/`byte_hashes`/`hold(lane, 'reset')` in `runner/lanes/hooks.py`, with
   the DB session's `services.py`, `pgfp.py`, `valkeyfp.py` and `svcproxy.py`.
2. Section 7: canonicalise the SCRAM/md5 fields.
3. Section 8: probes in a user namespace, without a root helper.

## Commands

```
bash harness/lanes/proto/p57.sh                       # r-noov, r2, r3, clean (r1: ARM=perfile proto_m.sh /srv/s1/r1 2)
python3 harness/lanes/proto/compare.py --serial /srv/s0/p1/perfile-{1,2,3} --proto /srv/s1/r1 /srv/s1/r2 /srv/s1/r3
python3 -m pytest tests/test_lanes_corpus_boundary.py # as root, PostgreSQL 16 installed
```
