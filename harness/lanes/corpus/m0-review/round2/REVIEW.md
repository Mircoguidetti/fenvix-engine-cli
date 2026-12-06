# Code review round 2 (last) of the M0 fixes: CR-M0-10

Before = `109d28715`, fix = `f4730b4da` (fenvix-engine-cli, origin/claude/m0-lanes; head `fb5bcb9f8` only adds the report).
W = `/tmp/claude-0/-home-user/8ae3d65a-ea89-594a-b548-7e3144fdfefd/scratchpad/crm0-r2`. Every result below is MEASURED in
this container, on the `git archive` trees in `$W/before` and `$W/fix`.

## Verdict: FAIL

- **What meets CR-M0-10:**
  - all 8 round-1 defect tests give the required verdict on the fix;
  - the sanity tests still pass;
  - the before tree fails exactly where round 1 said;
  - every corpus fixture that could run here is green.
- **Why it still fails:** D2's fix (`/dev/fd/N` in `resolve()`) leaves the defect reachable. 4 near variants are false
  greens on the fix, each with a failing test I ran. One of them, `devfd_dotdot_symlink`, is a **regression the fix
  introduced**: it is UNPROVEN at 109d287 and PROVEN at f4730b4.
- **What happens next:** under CR-M0-10 there is no third round. These 4 are fixed, and their passing tests are the
  check.

## 1. The round-1 reviewer's tests (from new-brain `fixtures/m0-fixes-code-review/`)

**Copies.** `diff` between new-brain and `corpus/m0-review`:
- `test_decide.py`, `t1/*`, `t5/*`, `fix-sketch.diff` and `COMMANDS.txt` are identical.
- M0's `test_analyze.py` only adds `sc_procfd_dir`.
- M0's `mklanes.py` only adds the `FENVIX-TRACE nf1` first line (CR-M0-P4) and `TRACE_NOFMT`.
- No assertion was changed.

**The reviewer's copy as is, on the fix.** Every scenario fails closed: `JOB -> WJ: trace format line missing or
unknown (CR-M0-P4)`, F1 is `no complete window`, and so `sanity_miss` FAILs. That is P4 working, but it makes the
defect tests vacuous. So I made one change to the reviewer's mklanes, in my copy `$W/r1f`: the format line is prepended
when `FMTLINE=1`. The diff is that one line, `mklanes.py:69`.

**Commands:**
- `cd $W/r1f; python3 -I test_analyze.py $W/before/harness/lanes/proto`
- `FMTLINE=1 python3 -I test_analyze.py $W/fix/harness/lanes/proto`
- `python3 -I test_decide.py <tree>/harness/lanes/proto runs/<tree>/arrow_in_reason`
- `cd $W/r1; python3 -I t1/test_o1_space.py <tree>`, and the same for `t5/test_svcfp_crash.py`

| test | want | before 109d287 | fix f4730b4 |
|---|---|---|---|
| sanity_hit | UNPROVEN | pass | pass |
| sanity_miss | PROVEN | pass | pass |
| carry_sanity | UNPROVEN | pass | pass |
| dup2_same_fd / _control | UNPROVEN | pass / pass | pass / pass |
| D2 devfd_dir | UNPROVEN | **FAIL** (PROVEN) | pass |
| D3 path2_newdirfd | UNPROVEN | **FAIL** | pass ("looked up as any-write") |
| D4 dirfd_overlap | UNPROVEN | **FAIL** | pass |
| D6 leak_comm_host | UNPROVEN | **FAIL** | pass ("after a leaker ... host=1 host=101") |
| leak_comm_control | UNPROVEN | pass | pass |
| D7 dirfd_dotdot_mid | UNPROVEN | **FAIL** | pass ("looked up as any") |
| dirfd_dotdot_control | UNPROVEN | pass | pass |
| arrow_in_reason (analyze) | UNPROVEN | pass | pass |
| D8 test_decide.py | UNPROVEN + wj | **FAIL** (`['PROVEN','']`, next none) | pass (`UNPROVEN`, next `wj`) |
| D1 t1/test_o1_space.py (stored fp) | not held | **FAIL** (held=True) | pass (exit 0) |
| D5 t5/test_svcfp_crash.py (stored fp) | not held | **FAIL** (held=True) | pass (exit 0) |
| D1 live, PostgreSQL 16.15 | not held | **FAIL** (held=True, `unlogged app public.my tbl`) | pass (`unlogged app public.my\x20tbl`, held=False for that line alone) |
| D5 live, PostgreSQL 16.15 | not held | **FAIL** (traceback, held=True) | pass (svcfp exit 3: `svcfp fail-closed: a relation name in app5 holds a control byte: 'public.v\\u2028item app5 pt q'`, held=False) |

Exit codes:
- test_analyze: before 1, fix 0;
- test_decide: before 1, fix 0;
- t1 and t5: before 1, fix 0.

**The live D1/D5 runs.** I ran a scratch PostgreSQL 16.15 cluster on 127.0.0.1:25999, with trust auth and user app
(`initdb` in `/var/lib/postgresql/crm0-r2`, stopped and removed afterwards).
- Command: `bash corpus/m0-review/live_d1_d5.sh <tree>/proto $W/live/<tree>`. This script follows COMMANDS.txt step for
  step; I checked that U+2028 is in it as bytes `e2 80 a8`.
- I then ran the reviewer's own `t1`/`t5` assertion scripts on those live outputs (`$W/r1live`):
  - before: exit 1 / 1;
  - fix: exit 0 / 0.
- The stored t1/t5 fingerprints pass on the fix partly through the new `dbs` check. On t1, the `why` also lists the
  unlogged line, so CR-M0-1 holds on its own.

## 2. Corpus (`harness/lanes/corpus/` holds only `m0-review/`), on the fix tree

| fixture | result |
|---|---|
| test_analyze.py (M0 copy, 14 scenarios incl. procfd_dir) | 14/14 pass, exit 0 |
| test_decide.py | pass, exit 0 |
| t1, t5 (stored) | 2/2 exit 0 |
| live_d1_d5.sh (PG 16.15) | D1 pass, D5 pass |
| probes/test_p123.py PROTO new | P1a, P1b, P2, P3: 4/4 pass |
| probes/p4.sh | pass on the fix ((a) 0 PROVEN, (c) 1 UNPROVEN); FAIL on before, as expected |
| probes/test_p5.py | p5, p5_control: 2/2 pass |
| probes/p6.sh off off (root, overlayfs; I ran it) | "P6 identity: held" |
| rhe2/test_rhe2.py (root, unshare; I ran it) | 4/4 pass |
| toy fx35, fx36 | **not run here**: they need bpftrace/BPF, and `/sys/kernel/tracing/events/syscalls` is absent |

Total: 31 cases green, 0 red, 2 live fixtures not run.

Two notes on paths:
- `p4.sh` and `p6.sh` hard-code `/srv/e3prep.sh` and `/srv/p*w`. `/srv/e3prep.sh` does not exist here. I ran
  path-substituted copies with `e3prep.sh` from `scan/findings/e3/`, and the work dir in `$W`.
- The corpus is not self-contained: `p4.sh` depends on a file outside the repo.

## 3. The fix diff (`git diff 109d28715 f4730b4da -- harness/lanes/proto`)

### Defects (each with a failing test I ran)

**Test file:** `$W/variants/test_variants.py`. It is built on the round-1 mklanes (FMTLINE), in the same 2-lane shape:
lane 1's F0 writes the file, and lane 2's F1 must be UNPROVEN.

**Commands:**
- fix: `cd $W/variants; FMTLINE=1 python3 -I test_variants.py $W/fix/harness/lanes/proto`
- before: the same without `FMTLINE` on `$W/before/...`

**Outputs:** `$W/variants/out-{before,fix}.txt`.

| # | variant | before | fix | kernel check (MEASURED here, python `os.open`) |
|---|---|---|---|---|
| R2-1 | `devfd_dotdot_symlink`: fd 7=/work, job-start symlink /work/lnk->/else/x, F1 opens `/dev/fd/7/lnk/../out/a.json`; F0 wrote /else/out/a.json | pass (UNPROVEN, "looked up as ..out/a.json") | **FAIL: PROVEN** | the open returns /else's bytes (`b'ELSE\n'`) |
| R2-2 | `devfd_overlap`: thread 3012 `dup2(9,4)` t..t+300; thread 301 opens `/dev/fd/4/sub/a.json` at t+50; fd 4 was /work/out | FAIL | **FAIL: PROVEN** | n/a (I3 class, same as D4) |
| R2-3 | `devfd_via_dev_dirfd`: `openat(fd of /dev, "fd/7/out/a.json")` | FAIL | **FAIL: PROVEN** | the open reads /work/out/a.json (`b'work\n'`) |
| R2-4 | `devfd_dslash`: `openat("//dev/fd/7/out/a.json")` | FAIL | **FAIL: PROVEN** | the open reads /work/out/a.json |

The controls all pass on the fix:
- `devfd_cwd_dev`: UNPROVEN;
- `dirfd_overlap_read_control`, the same overlap through `openat(4,"sub/a.json")`: UNPROVEN, "looked up as any";
- `devfd_nooverlap_control`: PROVEN, which shows that R2-2 discriminates;
- `procself_dirfd`: UNPROVEN;
- `dslash_plain` (`//tmp/x`): UNPROVEN;
- `dirfd_dotdot_symlink_control`: UNPROVEN.

**Why the real run behaves like these synthetic ones.** The engine's symlink index excludes `/dev`
(`run_m.sh:49`, `case ... /dev ... continue`). The stored fx29 `rec/sl.txt` has 31914 symlinks and none under `/dev`,
so `walk()` never turns `/dev/fd` into `/proc/self/fd` and PROCMAGIC never fires.

**Causes, all at `analyze_m.py` `resolve()` on the fix:**
- **R2-1.** The new `/dev/` branch returns early with a lexical `normpath`. It skips the absolute branch's `'/../'`
  conservative suffix, which caught this at 109d287. It also skips CR-M0-7's rule that a `..` after a dirfd is `any`.
- **R2-2.** The branch calls `fd_get(pid, N)` with no `fd_touch(pid, N, t, te)`. CR-M0-4 applied I3 to the dirfd form
  only. In addition, the cwd recursion `resolve(pp.join(c, path), pid, -100)` drops `t`/`te`.
- **R2-3.** The CL-A2 dirfd join (`pp.join(d_, path)`) can produce `/dev/fd/N/...`, which is never re-resolved.
- **R2-4.** `path.startswith('/dev/')` is false for `//dev/...`, and `posixpath.normpath` keeps a leading `//`.

**Fix to apply, fail closed, inside CR-M0-2/4/7 as decided:**
- Collapse leading slashes before the match.
- Call `fd_touch` before `fd_get`, and pass `t`/`te` through the cwd recursion.
- A remainder holding a `..` component gives `('any','')`.
- Any CL-A2 result path matching `^/dev/(fd|stdin|stdout|stderr)(/|$)` is `('any','')`, or is re-resolved.

### Notes (no failing test run here)

- **ia32 syscalls without an ELF32 exec (CR-M0-P3).** The P3 fix keys only on an exec whose `task_size <= 0xffffffff`.
  A 64-bit image can make ia32 syscalls with `int 0x80` directly. I MEASURED that here: `$W/i80/i80.c`, an ELF64 PIE,
  opened and read a file through `int 0x80`, giving `fd=3 n=13`.
  - Whether the sensor misses those calls cannot be run here (no tracefs/BPF). The same tracepoint behaviour is the
    premise of P3 itself.
  - Under rule 7 this is IMPORTANT, the first probe for M0: fx36 with `i80` in place of `rd32`.
  - Suggested fix to decide in advance (ESTIMATED; the probe must confirm it): a door record on `raw_syscalls:sys_enter`
    when the task is in a compat syscall (x86 `thread_info.status & TS_COMPAT`). The ELF32 exec check alone does not
    cover this case.
- **Fail-open search.**
  - svcfp: an exception inside `main()` after the last `canon` line leaves a whole-looking fingerprint. decide_m scans
    `rfp-*.txt` for `svcfp fail-closed:` and makes it WJ (`decide_m.py:230-233`), so the case is covered.
  - tracefile: a missing or unknown format line goes to `bad`, and the job is WJ (seen in the unmodified run).
  - decide_m: a file missing from `g['verdict']` defaults to UNPROVEN (`decide_m.py:235`).
  - I found no exception-to-PROVEN path.
- **Weakened assertions.** None.
  - In the corpus copies, the only change is the added `procfd_dir` and the format line.
  - `toy/mk.py` fx32 now closes each dirfd after its call. That isolates CL-A2 from the fd carry-over, so it does not
    weaken the fixture.
