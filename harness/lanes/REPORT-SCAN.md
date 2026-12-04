# The provability scan: rekey

Order: new-brain `specs/20261203-provability-scan.md`, with point 7 amended on 2026-12-04. Branch `claude/m0-lanes`.
Machine: this container, 4 CPUs, a correctness machine, not a speed one. Other sessions run the other apps:
- `scan-b`: formbricks, unitae, yourtal;
- `scan-c`: plur, capir.

This file covers rekey (7e6f856, `apps/api`, all 4 shards), the check on F36, and the port of the per-file holds.

## Rekey: verdict

**Not runnable here: skipped tests.** The serial run of shard 2/4 has 3 skipped tests, in
`test/checkout-creation-limit.test.ts` ("checkout creation limit, Redis window", `describe.skipIf(redis === null)` at line
27). The order's rule says one skipped test in a serial run voids the app. Shards 1, 3 and 4 have no skipped test.

The scan numbers below are given as measured, for information. Rekey is **not counted** whatever they say. They would
not have counted anyway: no shard has two balanced provable slices (S = 1 on every shard), and every shard has a DNS
door at job level, the prelude's Prisma checkpoint lookup.

## The check on F36 (point 7.1), MEASURED

Cut F36 of shard 1/4 is **unprovable**. It has the same 5 differing relations as Probe Q: `security_events`,
`signing_keys`, `tenant_mcp_refresh_tokens`, `tenant_oauth_auth_codes`, `tenant_oauth_clients`. Of these, 4 are read
by slice 2 (their counters for scans and tuples fetched moved). `tenant_mcp_refresh_tokens` is only written, and a
write counts as doubt. The first reader is F36 itself. **It matches Probe Q**, so the scan went on
(`scan/rekey/scan-1.json`, cut "36").

## Rekey per shard (MEASURED; the ceiling is ESTIMATED)

| Shard | Serial (configured) | Serial results | Provable cuts | S | Unflushed holds | Truncated-path files | File doors (kinds) | Job doors | Ceiling |
|---|---|---|---|---|---|---|---|---|---|
| 1/4 | 404.9 s | 1035 passed, 1 failed, 0 skipped | 1 of 110 | 1 | 0 | 0 | 14 (DNS 10, Redis 3, loopback 3) | DNS (prelude) | 0.52 |
| 2/4 | 376.2 s | 943 passed, 0 failed, **3 skipped** | 0 of 110 | 1 | 0 | 0 | 42 (loopback 34, unix socket 15, Redis 3, other 4, DNS 2) | DNS (prelude), netlink at teardown (not a dump) | 0.57 |
| 3/4 | 426.1 s | 1125 passed, 0 failed, 0 skipped | 2 of 110 | 1 | 0 | 0 | 10 (DNS 7, Redis 2, loopback 1) | DNS (prelude) | 0.69 |
| 4/4 | 466.9 s | 903 passed, 1 failed, 0 skipped | 0 of 110 | 1 | 0 | 0 | 11 (DNS 8, Redis 3, loopback 1) | DNS (prelude) | 0.63 |

Notes on the columns:
- **Serial results:** the one red in shard 1 is `ssrf-guard`; this container resolves no public names. The one red
  in shard 4 is `webhook-https-only`. Both are red serially and are stable results, not differences.
- **File doors:** a file can have doors of several kinds, so the kinds can add up to more than the file count.
- **Ceiling:** configured serial time ÷ (longest slice × per-file cost), which comes to configured serial ÷ the
  longest slice in the per-file arm. With S = 1 that is the whole job in the per-file arm, so a ceiling below 1 means
  the per-file arm alone is slower than the configured run.

Why the cuts fail, cut by cut (counted over every cut k = 1..110 of each shard):

| Shard | Fingerprint and bytes differ | Fingerprint differs, a differing item is read or written by the rest of the job | Fresh-at-k never reached the reset hold | Provable |
|---|---|---|---|---|
| 1/4 | 51 | 56 | 2 (F67, F76: Redis door files) | 1 |
| 2/4 | 53 | 57 | 0 | 0 |
| 3/4 | 53 | 54 | 1 | 2 |
| 4/4 | 39 | 69 | 2 | 0 |

### What the numbers say about rekey

**The reset hold sits after the first test's `beforeEach`, and that hook writes fresh state.** In most rekey files the
first `beforeEach` creates tenants, applications and roles with random ids and timestamps. So at k's reset hold,
fresh-at-k and serial differ in `tenants`, `applications`, `application_roles` and `organization_roles` at almost every
cut, and the server's replies (the bytes) differ with them.

**The tables outside the reset carry over.** `security_events`, `signing_keys` and the OAuth tables keep what slice 1
wrote, and later files read them. With I1, a cut is judged up to the end of the job, so almost every cut has some
reader after it.

The rule is unchanged (`readset.judge_boundary`); this is what it gives on rekey.

## The per-file holds on Vitest 4.1 and 5.x (point 7.2), MEASURED

`harness/lanes/proto/patch_vitest4.py` ports the main hold and the reset hold, keeping their order:
- **The main hold sits in `createPool`'s `executeTests`.** That covers the per-file arm only: every task holds one
  isolated file.
- **The reset hold sits after the first test's `beforeEach`.** In Vitest 4 that is in `@vitest/runner`; Vitest 5
  bundles the runner into its own chunk, and the hold sits there.

The check: the 7 must-fail fixtures as toy suites (`proto/toy/mk.py`), run through the lanes.

| Vitest | Result | File |
|---|---|---|
| 4.1.12 | 7/7 pass | `scan/port/check-4.1.12.txt` |
| 5.0.5 | 7/7 pass | `scan/port/check-5.0.5.txt` |
| 5.1.2 | 7/7 pass | `scan/port/check-5.1.2.txt` |

## How it was run

- **Per shard:** `bash harness/lanes/proto/scan_app.sh <i>/4 /srv/scan/rekey-<i>`. It runs the configured serial
  once, then the scan run:
  - C1's prelude copy;
  - one lane in the per-file arm, with every hold recorded and the fingerprint taken from a copy at every reset hold;
  - fresh-at-k for every k ≥ 1, three at a time.
- **Shards 2–4** ran from a frozen copy of the scripts taken after shard 1 (`/srv/proto-rekey`), so later edits to the
  branch did not reach them. The cut verdicts were then recomputed from the records with the current `scan.py`
  (`scan/rekey/scan-<i>.json`). Only the status label changed: S below 4 now reads "does not fit (S < 4); doors also
  present" instead of "fits pending doors".
- **Shared CPU:** the shard runs shared the 4 CPUs with the toy port checks and the other apps' installs. So the
  per-file times, and with them the balance and the ceiling, are ESTIMATED upper bounds. The cut verdicts do not
  depend on time.
