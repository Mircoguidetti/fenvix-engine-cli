# Engine findings E1, E3, E2

The order is new-brain `gstack/projects/Mircoguidetti-fenvix-engine-cli/specs/20261204-engine-findings.md` (decisions
E1-E9 and "Patches (fixed)" 1-9 of `main-eng-review-engine-findings-20261204.md`). This report covers E1, E3 and E2,
in the order run, plus the coordinator's review points P1-P5 on them. E4-E9, E7 and E10 come later.

- **Branch:** `claude/m0-lanes`. Base: b5130012f, the triangle ENGINE_PIN, which stays where it is.
- **Pin candidate:** **84942cf**. The a–n checks ran on it, from a worktree of that commit.
  - Every later commit adds outputs, or the cap probe harness (a separate order).
  - The code of 84942cf equals that of aebbab9, its parent. aebbab9 holds the last code change of E1-E3: a comment.
- **Machine:** this container, MEASURED:
  - 4 CPUs, 16473424 kB RAM, kernel 6.18.44;
  - bpftrace v0.20.2, Python 3.13.18.

  It is a correctness machine, not a speed one. Some runs shared the CPUs, as marked.
- **Labels:** every number below is MEASURED unless it says otherwise.
- **Raw outputs:** in `harness/lanes/scan/findings/`. The appendix pastes the short ones.

## Summary

| Step | Result | Head |
|---|---|---|
| E1, long fields in pieces | The order's fixtures give their verdicts, with one deviation: SENSOR_PIECES = 6, not 5 (see below). The toy calibration reads the 300- and 1000-byte paths whole and PROVEN, and the 1200-byte path fails closed. Rekey 1/4 shows 0 `Lost` and 0 truncated paths. plur and capir scan lanes show 0 truncated paths (plur had 12 at the pin). Their longest paths are 376 and 222 bytes. | 801c851 (code), runs at 801c851-c5c03fc |
| E3, analysis memory | analyze_m.py and decide_m.py give outputs cmp-identical to b5130012f on the toy, rekey 1/4 and plur j. Peak RSS, pin → now: 521 → 318 MB, 2585 → 537 MB and 818 → 366 MB. On a 4.47 GB synthetic trace the peak is **564 MB** (bar: under 4 GB). The records spill to disk, sorted, and stream on every pass, so memory no longer grows with the trace. No numpy. | d4f9bdd |
| E2, lost events | Every trace ends with `Z end`, and tracefile.read requires it, else WJ. sensor_stop records `wait` status. A kill -9 from outside ends the job WJ: wait status 137, no `Z end`. All three buffers lose 0 events on rekey 1/4, so `-B line` stays. Nothing is dropped in the kernel: every syscall's record is read by an analyzer (code read below). | 75a0b32, 47e1f05 (P1), 8148e1e |
| Checks a–n | Reproduced on the pin candidate (see "Checks a–n"). | 84942cf |

## Deviations from the order, and where I went beyond it

1. **SENSOR_PIECES = 6, not the order's default 5.**
   - With 5 pieces of 199 bytes, a field is whole only up to 994 bytes (the last piece must be under 199).
   - So the order's "1000-byte toy paths read whole", and its "0 truncated paths ≤ 995 bytes", cannot both hold
     at 5.
   - With 6, a field is whole up to 1193 bytes, and the 1200-byte path still fails closed. Every one of the
     order's verdicts holds at 6.
   - The fixtures also run at 5 (`-p5`): there the 1000-byte paths fail closed. That is safe, and it is shown.
   - The cost: 609 probes. They load with `BPFTRACE_MAX_PROBES=1024` (the default limit is 512), in 38.9 s
     (MEASURED, load plus `/bin/true`).
2. **A gapped field is also cut.** The order says a missing middle piece gives WJ, and it does. The field is now also
   put in the cut set, so the file fails closed: before that change, b was PROVEN on a wrong path while the job was WJ.
3. **sensor_stop waits up to 300 s (SENSOR_STOP_S), not 20.**
   - With about 600 probes, bpftrace takes 33-38 s from SIGINT to exit (MEASURED on every run, `sensor-stop.txt`).
   - The first toy run under the old 20 s wait was killed with -9 (sensor-killed) and went WJ.
   - A kill -9 still takes about 36 s to end the process: the kernel detaches the probes either way.
4. **A hold record whose path holds a newline** (a line joined to it, such as "Z end" or a map dump) is dropped as a
   hold. That file then has no complete window and fails closed, as at the pin; before, analyze_m.py could crash.
   A5's `mapdump` keeps its recorded verdict.
5. **capir needed its CI build step.**
   - capir's ci.yml:42 builds `contracts`, `agent` and `evaluation` before the database steps.
   - `capir/setup.sh` stopped at the install, so the seed failed (ERR_MODULE_NOT_FOUND).
   - The three builds are added to setup.sh.
6. **The E1 runs predate E2.** Their traces have no `Z end`, so E2's reader would now call them not whole. The E3
   identity checks on this head use the old traces with `Z end` appended (`toy/ef/zend.py`). A stated conversion,
   like `conv_b3.py` for the reviewer's piece records.
7. **The reviewer's K records** (`K t ns tid i`, i from 1) are converted to the engine's format
   (`K t ns tid P i+1`) by `toy/ef/conv_b3.py`. Their pieces all continue a P path.

## E1: long fields in pieces

**Sensor** (`gen_sensor2.py`, `sensor2.bt` = `python3 gen_sensor2.py 6`).
- A string field (the P path, the Q second path, the E name) prints as one `str()` of at most 199 bytes, as before.
- For piece i = 2..6, its own probe on the same tracepoint runs a loop over the 199 bytes of piece i-1. The probe
  prints `K <enter t> <ns> <tid> <P|Q|E> <i>\x1f<piece>` only when that loop finds no NUL.
- Probes of one tracepoint run in script order, so the pieces come before the record's own probe, which deletes
  the saved pointer.
- The E name is in kernel memory (`kptr`).

**Reader** (`tracefile.py`):
- Pieces join only by the key (t, tid, field), as raw bytes, and the field is decoded after the join.
- Pieces must be numbered 2..k, with no gap and no duplicate, and must have their record. Otherwise the record is not
  whole (WJ), and the field is cut.
- A field is whole only if its last piece is under 199 bytes and k ≤ SENSOR_PIECES. A field without pieces keeps
  the 199-byte limit.
- The analyzers fail a cut field closed: "truncated path", "exec truncated name".
- There is no global MAXLEN. The run's SENSOR_PIECES is in `pieces.txt`.

**Trace fixtures**: `bash harness/lanes/proto/toy/ef/run_ef.sh <OUT>`, output `scan/findings/e1-fixtures.txt`
(appendix). It covers the reviewer's cases, converted, and mine (`mkfx_e1.py`):

| Case | Order's verdict | Result |
|---|---|---|
| whole300a, whole1000a, whole1000u (300 and 1000 bytes, ASCII and 2-byte UTF-8) | read whole | a PROVEN; b UNPROVEN on "a wrote <the full path>" |
| long1200 | fails closed | b UNPROVEN, "openat truncated path" |
| split199 (2-byte character cut at byte 199; a relative write, b absolute read) | b UNPROVEN | b UNPROVEN, "a wrote /tmp/xéé…" |
| qcut, ecut (reviewer), at strlen 200 and 996 | b UNPROVEN | b UNPROVEN ("link truncated path", "exec truncated name") |
| utf8, inter (reviewer) | b UNPROVEN | b UNPROVEN on a's write |
| miss (piece 3 missing) | WJ | JOB WJ "pieces … are [2, 4, 5, 6], not 2..k"; b fails closed |
| the 1000/1200 cases at SENSOR_PIECES=5 (`-p5`) | (shown) | 1000-byte paths fail closed; 1200 fails closed |

**Toy calibration under the real sensor:**
- `APP=toy TOYV=4.1.12 TOYFIX=fx12 NOWJ=1 C1=1 ARM=perfile bash harness/lanes/proto/proto_m.sh <OUT> 3`:
  - F0 and F1: 300 bytes, ASCII and UTF-8, PROVEN;
  - F2 and F3: 1000 bytes, ASCII and UTF-8, PROVEN;
  - F4: 1200 bytes, UNPROVEN, "openat truncated path";
  - 0 `Lost` in every trace (`e1-toy-fx12/`).
- fx13 (the split at byte 199 for real):
  - F0 writes `/tmp/sx/é×100/fé×50` (310 bytes) through `sx/…` from /tmp;
  - F1 reads it absolute, and its byte 199 falls inside an é;
  - F1 is UNPROVEN on F0's write, with the path decoded whole (no replacement character), and 0 `Lost`
    (`e1-toy-fx13/`).

**Speed check (MEASURED):**

| Run | Lost | Truncated paths in analyze_m.txt | K records | Longest P/Q path |
|---|---|---|---|---|
| rekey 1/4, `proto_m.sh <OUT> 2` | 0 (3 traces) | 0 | 0 | 205 bytes * |
| plur scan lane, `APP=plur scan_app.sh 1/1` | 0 | **0** (12 at the pin, check j) | 8042 | 376 bytes |
| capir scan lane, `APP=capir scan_app.sh 1/1` | 0 | **0** | 16670 | 222 bytes |

\* On rekey, the one field over 199 bytes is bpftrace's exit-time map dump, joined to the trace's last record.
There was no END clean-up before E2; E2's END clears the maps (`pathstats.py`, `e1-pathstats.txt`).

- Every truncated-path count for paths up to 995 bytes is 0.
- plur's and capir's jobs are still WJ, by FP-1a (`/tmp/<app>-*` looked up "as any": that is E9) and by M6 doors.
- plur's scan gives S = 2 (3 provable cuts); capir's gives S = 1 (0 provable cuts; DNS and loopback doors).

## E3: analysis memory

**Probe** (tracemalloc top 20, `scan/findings/e3/tm-pin-*.txt`):
- On the pin's analyze_m.py, the memory sits in two places:
  - the record lists of `tracefile.read`: lines 44, 45 and 28 at the pin; 425 MiB on plur j;
  - the job-start hard-link index: analyze_m.py:171; 229 MiB on every app, one set per name.
- decide_m.py runs analyze_m.py inside itself (runpy), so its peak is the same.
- On rekey 1/4, tracemalloc itself ran out of memory: the cgroup killed it at 13.2 GB. Its RSS figures come from the
  runs without tracemalloc.

**Change, in three steps:**
1. **c5c03fc.**
   - The reader streams the file in chunks (`TRACE_CHUNK`) and interns the head fields.
   - It drops the raw line unless asked for it; boundary.py asks.
   - The hard-link groups become tuples.
2. **7a721b9.** Records go in one byte buffer with numpy arrays. Superseded by step 3: memory still grew with the
   trace (P4), and numpy was a new dependency (P5).
3. **d4f9bdd.**
   - `tracefile.read(..., compact=True)` returns `tracefile.Records`, which spills the records to disk sorted by time.
   - The sort works in runs of `TRACE_SORTRUN` bytes (64 MiB). Each run is sorted stably, and at most 64 runs are
     merged at a time with `heapq.merge`, which keeps ties in run order. The result is the stable `list.sort(key=t)`
     of the file order.
   - Each pass of analyze_m.py and decide_m.py streams the file.
   - The job filter writes a new spill. A spill file is deleted when its Records goes, and at exit.
   - Stdlib only: struct, heapq, tempfile, atexit.

**Identity, `cmp` against b5130012f** (`scan/findings/e3/`):
- The traces are the kept b513001 runs: the toy calibration (`/srv/fin/k-cal`), rekey 1/4 (`/srv/fin/m-rekey`,
  check m) and plur j (`/srv/fin/plur-scan`, check j).
- First, the pin's analyze_m.py and decide_m.py were run again on them. They reproduce the stored analyze_m.txt and
  decision.txt byte for byte.
- On this head, with `Z end` appended (zend.py): analyze_m.txt and decision.txt are **cmp-identical** to the pin's
  on all three (`e3/rss-spill.txt`).
- With `TRACE_SORTRUN=1000`, so thousands of runs and two merge levels, and with 1000000: still identical on the
  toy and on rekey 1/4 (`e3/sortrun.txt`).
- **Chunk fixture** (`toy/ef/run_e3_chunk.sh`):
  - the traces: the E3 fixture, which has a newline-joined P path, an E name holding a newline and a 2-piece path,
    and the 16 A5 traces;
  - analyze_m.py ran with `TRACE_CHUNK` = 1 … size + 1 bytes;
  - result: 0 differences on all 17 traces at every chunk size.

**Peak RSS (wait4 ru_maxrss), MEASURED:**

| Trace | Size | Pin analyze / decide | Now analyze / decide |
|---|---|---|---|
| toy calibration | 22 MB | 521428 / 521496 kB | 318108 / 318404 kB |
| plur j | 49 MB | 817648 / 817952 kB | 366464 / 364196 kB |
| rekey 1/4 | 214 MB | 2585092 / 2585728 kB | 536968 / 537680 kB |
| synthetic (rekey 1/4, P and Q lines ×20, `e3/mksyn.py`) | 4473033934 B | not run (the pin OOMs at about 13.75 GB on formbricks' 1.59 GB, scan-b) | **564060 / 564908 kB**, 405 s / 417 s |

- The cost is disk: the spill needs about twice the trace in temporary space (`TRACE_SPILL`, default the trace's
  directory). Free disk fell to 796 MB at its lowest during the synthetic run.
- Wall time did not rise: rekey 1/4 went from 27.9 s to 20.0 s, and plur j from 46.3 s to 39.9 s. The 4.47 GB
  synthetic took about 7 minutes.

## E2: lost events

**Patch 6.** The sensor's END clears every map and then prints `Z end`. bpftrace prints the maps left at exit
after END, so clearing them keeps `Z end` last. `tracefile.read` requires `Z end` as the last non-blank line, else
"the trace does not end with "Z end"", which means WJ and the boundary not held.
- **P1 (review round 1, fixed patch).** A line equal to `Z end` is END only when it is the last line. It is held when
  seen, and if any line follows, it goes through the ordinary path. A path holding `\nZ end` keeps its tail.
- **Fixtures** (`toy/ef/run_zend.sh` on new-brain `fixtures/m0-e2-zend`, `scan/findings/e2-zend.txt`):
  - zpath keeps `/w/py\nZ end`, JOB lanes;
  - noz is WJ;
  - zmid has its middle `Z end` joined to the hold before it, so file a fails closed ("no complete window"), JOB lanes;
  - e2-noend and e2-afterend (`run_ef.sh`) are WJ.
- Checks g and l, the A4 and A5 fixtures with `Z end` appended (`toy/ef/check_gl.sh`): 5/5 and 16/16 give their
  recorded verdicts.

**Patch 7.** sensor_stop writes one line per trace to `sensor-stop.txt`:
- the status of `wait $BP`;
- the time from SIGINT to exit;
- the buffer mode;
- the records;
- the write syscalls last seen in `/proc/<pid>/io`;
- the sensor's seconds;
- the `Lost` lines.

**Outside kill -9 probe** (`/srv/e2kill.sh`, `scan/findings/e2-kill*`):
- A watcher outside the run waits for the prelude's bpftrace to exit and the lanes' bpftrace to start. 45 s later it
  runs `kill -9` (`e2-kill.txt`: "lanes sensor 10298: kill -9 at 19:54:06").
- The run's sensor_stop recorded `trace.out wait-status 137`. The trace has no `Z end`.
- analyze_m.py and decide_m.py: "JOB -> WJ: the trace does not end with "Z end" …"; next.txt `wj`.
- A first attempt watched `/lanes`, which lives in the run's private mount namespace, so the watcher never fired
  (that run is not counted).

**Buffering probe** (rekey 1/4, `SENSOR_BUF=line|full|none bash proto_m.sh <OUT> 2`, SENSOR_RB 4096; from a worktree
of 7a721b9; MEASURED, `e2-buf-*/rec/sensor-stop.txt`):

| Buffer | Lane trace records | Sensor seconds | Records / s | Write syscalls (last seen) | Records / write | `Lost` lines (lane + verification) |
|---|---|---|---|---|---|---|
| line | 2129639 | 332 | 6415 | 2339321 | 0.91 | 0 + 0 |
| full | 3083049 | 360 | 8564 | 286825 | 10.7 | 0 + 0 |
| none | 2117941 | 344 | 6157 | 2327624 | 0.91 | 0 + 0 |

- The write-syscall count is every write by bpftrace, not only stdout. In the verification traces it runs above the
  records (about 250000-300000 writes for 89000 records), so records per write is a lower bound.
- `-B full`'s extra million records are readlink calls: 1371467 against 411412. Its lanes phase also ran 28 s
  longer (361 s against 333 s). The other syscalls match within 1%. This looks like a time-driven loop in the job,
  not the buffer (ESTIMATED).
- All three lose 0 events with the 4096-page buffer, so the fewest-`Lost` rule is a tie. **`-B line` stays** (the
  default, `SENSOR_BUF`): a record is written as it comes.

**Dropping records in the kernel by syscall: not done.** The order allows it only for syscalls none of the readers
reads. Code read:
- `analyze_m.py:379-422` and `analyze7.py:334-377` classify every P record of every path syscall as a lookup or a
  write: `writes = sc in MUT or (sc in OPENS and flags & WRFL)`, then the per-path loop.
- `analyze_m.py:251, 256` (and analyze7.py:233) read P records of any syscall to find the holds (`<engine>/m/`).
- The one skip, `analyze_m.py:380` (`execve`/`execveat` with ret 0), still reads that P record at 251/256.
- `decide_m.py:106-130` reads P, N, S, F and C records. `boundary.py` reads the door records.

So every syscall the sensor records is read by some reader. `Lost` stays WJ.

## Review points P1-P5

| Point | Where |
|---|---|
| P1, a continuation line equal to `Z end` | Fixed as patched (47e1f05); fixtures above |
| P2, pieces.txt and SENSOR_PIECES | Closed by the coordinator. Also fixed: the gen_sensor2.py comment said "default 5" (aebbab9). `sensor2.bt` is cmp-equal to `python3 gen_sensor2.py 6` on this kernel. |
| P3, re-run one cmp against b5130012f | Commands: `/srv/e3prep.sh` (copy in `scan/findings/e3/`), then `e3/run.sh W pin <pin tree>` and `e3/run.sh W-z new <this tree>` on a copy plus `Z end`, then `cmp`. |
| P4, memory that does not grow with the trace | d4f9bdd: the disk spill; the 4.47 GB synthetic peaks at 564 MB |
| P5, numpy | Dropped; stdlib only |

## Checks a–n on the pin candidate

Run from a worktree of 84942cf (`scan/findings/an/an.sh`):
- `bash toy/run_all.sh <OUT> <V>` for V = 4.1.12, 5.0.5 and 5.1.2;
- then the guard, `TOYPORT=26432 bash toy/run_all.sh <OUT> 4.1.12`.

| Run | Toy checks (Amendments 2-4, fixtures 1-11) | Port fixtures |
|---|---|---|
| Vitest 4.1.12 | 11/11 PASS | 7/7, PORT PASSES |
| Vitest 5.0.5 | 11/11 PASS | 7/7, PORT PASSES |
| Vitest 5.1.2 | 11/11 PASS | 7/7, PORT PASSES |
| guard, TOYPORT=26432, 4.1.12 | 11/11 PASS | 7/7, PORT PASSES |

The other checks:
- **Checks g and l** (the A4 and A5 fixtures): 5/5 and 16/16 recorded verdicts (`check_gl.sh`).
- **Checks i and k** (the toy calibration under the real sensor): superseded by E1's fx12, whose verdicts the order
  changes: 300 and 1000 bytes are now read whole.
- **Check m** (rekey 1/4, 0 `Lost`): rerun as E1's rekey run and E2's three buffering runs, all 0 `Lost`.
- **Check j** (plur): rerun as E1's plur scan lane.

## Appendix: outputs

Built by `scan/findings/mkappendix.sh` from the saved outputs; lines are cut at 240 characters.

### e1-fixtures.txt ($ bash harness/lanes/proto/toy/ef/run_ef.sh <OUT>)

```
== e2-afterend (exit 0)
JOB -> WJ: the trace does not end with "Z end": the sensor did not stop cleanly (engine findings E2)
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 2 writes 0 leftover 0 -> UNPROVEN: a wrote /tmp/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
== e2-noend (exit 0)
JOB -> WJ: the trace does not end with "Z end": the sensor did not stop cleanly (engine findings E2)
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /tmp/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
== ecut-200 (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: fail-closed: exec truncated name
== ecut-996 (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: fail-closed: exec truncated name
== inter-200 (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 2 writes 0 leftover 0 -> UNPROVEN: a wrote /w/LLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLL/mmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmm
== inter-996 (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 2 writes 0 leftover 0 -> UNPROVEN: a wrote /w/LLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLLL/mmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmm
== long1200-p5 (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
== long1200 (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
== miss (exit 0)
JOB -> WJ: pieces of (22, '201', 'P') are [2, 4, 5, 6], not 2..k
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
== qcut-200 (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
b lane 2 lookups 2 writes 2 leftover 0 -> UNPROVEN: fail-closed: link truncated path
== qcut-996 (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
b lane 2 lookups 2 writes 2 leftover 0 -> UNPROVEN: fail-closed: link truncated path
== split199 (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 2 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /tmp/xéééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééé
== utf8-200 (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 2 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /tmp/xéééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééé
== utf8-996 (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 2 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /tmp/xéééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééé
== whole1000a-p5 (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /tmp/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
== whole1000a (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /tmp/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
== whole1000u-p5 (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /tmp/xéééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééé
== whole1000u (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /tmp/xéééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééé
== whole300a (exit 0)
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /tmp/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
```

### e1-toy-fx12 ($ APP=toy TOYV=4.1.12 TOYFIX=fx12 NOWJ=1 C1=1 ARM=perfile bash harness/lanes/proto/proto_m.sh <OUT> 3; head 801c851)

```
JOB -> lanes (no WJ trigger)
F0 lane 1 lookups 433 writes 0 leftover 0 -> PROVEN
F1 lane 2 lookups 401 writes 0 leftover 0 -> PROVEN
F2 lane 2 lookups 401 writes 0 leftover 0 -> PROVEN
F3 lane 3 lookups 401 writes 0 leftover 0 -> PROVEN
F4 lane 3 lookups 401 writes 0 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
trace-p.out wait-status 0 int-to-exit-ms 35333
trace.out wait-status 0 int-to-exit-ms 32933
trace-v2.out wait-status 0 int-to-exit-ms 33152
trace-v3.out wait-status 0 int-to-exit-ms 33340
prep 344
pgcopy 2515
store 34
index 14778
prelude 51561
lanes 60532
verify 93834
analysis 12827
total 237140
```

### e1-toy-fx13 ($ … TOYFIX=fx13 … proto_m.sh <OUT> 2; head 51437df)

```
JOB -> lanes (no WJ trigger)
F0 lane 1 lookups 436 writes 3 leftover 0 -> PROVEN
F1 lane 2 lookups 401 writes 0 leftover 0 -> UNPROVEN: F0 wrote /tmp/sx (looked up as /tmp/sx/ééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééééé
trace-p.out wait-status 0 int-to-exit-ms 34505
trace.out wait-status 0 int-to-exit-ms 32674
trace-v2.out wait-status 0 int-to-exit-ms 32933
```

### e1-rekey1 ($ bash harness/lanes/proto/proto_m.sh <OUT> 2; head 25e0a65)

```
e1-rekey1/analyze_m.txt:JOB -> WJ: prelude door: connect 8.8.4.4:53; connect 8.8.8.8:53 | teardown door: connect job-start port 6379 | lane 1 runner main exit 1 (prelude or teardown red) | lane 2 runner main exit 1 (prelude or teardown red)
e1-rekey1/decision.txt:JOB -> WJ: prelude door: connect 8.8.4.4:53; connect 8.8.8.8:53 | teardown door: connect job-start port 6379 | teardown of lane 1 (R10-2): connect inet 127.0.0.1:6379 | teardown of lane 2 (R10-2): connect inet 127.0.0
trace.out wait-status 0 int-to-exit-ms 33094
trace-v2.out wait-status 0 int-to-exit-ms 33106
e1-rekey1/rec/trace-v2.out.gz Lost 0
e1-rekey1/rec/trace-wj.out.gz Lost 0
e1-rekey1/rec/trace.out.gz Lost 0
truncated lines in analyze_m.txt: 0
```

### e1-plur ($ APP=plur bash harness/lanes/proto/scan_app.sh 1/1 <OUT>; head 25e0a65)

```
e1-plur/scan/analyze_m.txt:JOB -> lanes (no WJ trigger)
e1-plur/scan/decision.txt:JOB -> WJ: FP-1 a: F0 (lane 1) wrote /tmp/plur-parity-CIySbT; a lane-persistent process looked it up as any | M6: 5 files unproven (F1: door: connect job-start port 43691)
truncated lines in analyze_m.txt: 0
e1-plur/scan/rec/trace-p.out.gz Lost 0
e1-plur/scan/rec/trace.out.gz Lost 0
```

### e1-capir ($ APP=capir bash harness/lanes/proto/scan_app.sh 1/1 <OUT>; worktree of c5c03fc)

```
e1-capir/scan/analyze_m.txt:JOB -> lanes (no WJ trigger)
e1-capir/scan/decision.txt:JOB -> WJ: FP-1 a: F0 (lane 1) wrote /tmp/capir-memory-content-lab-87sCY0; a lane-persistent process looked it up as any | M6: 11 files unproven (F1: door: connect loopback 127.0.0.1:36423 (R9-1: no own-endpoint e
truncated lines in analyze_m.txt: 0
e1-capir/scan/rec/trace-p.out.gz Lost 0
e1-capir/scan/rec/trace.out.gz Lost 0
```

### e1-pathstats.txt ($ python3 harness/lanes/proto/toy/ef/pathstats.py <run>/rec)

```
e1-capir/scan/rec: records 6997917 | not whole 1 ['the trace does not end with "Z end": the sensor did not stop cleanly (engine findings E2)'] | cut fields 0 | longest P/Q path 222 bytes | P/Q paths >= 199 bytes 16670
e1-plur/scan/rec: records 493265 | not whole 1 ['the trace does not end with "Z end": the sensor did not stop cleanly (engine findings E2)'] | cut fields 0 | longest P/Q path 376 bytes | P/Q paths >= 199 bytes 8042
e1-rekey1/rec: records 2143969 | not whole 1 ['the trace does not end with "Z end": the sensor did not stop cleanly (engine findings E2)'] | cut fields 1 | longest P/Q path 205 bytes | P/Q paths >= 199 bytes 1
e1-toy-fx12/rec: records 354963 | not whole 1 ['the trace does not end with "Z end": the sensor did not stop cleanly (engine findings E2)'] | cut fields 1 | longest P/Q path 1194 bytes | P/Q paths >= 199 bytes 7
e1-toy-fx13/rec: records 216719 | not whole 1 ['the trace does not end with "Z end": the sensor did not stop cleanly (engine findings E2)'] | cut fields 0 | longest P/Q path 322 bytes | P/Q paths >= 199 bytes 25
```

### e3/tm-pin-plurj-analyze_m.txt ($ python3 tm.py <top> <pin>/analyze_m.py <plur j>)

```
traced at exit 690.2 MiB, peak 717.6 MiB
/srv/pin/harness/lanes/proto/tracefile.py:44: size=277 MiB, count=5179170, average=56 B
/srv/pin/harness/lanes/proto/analyze_m.py:171: size=229 MiB, count=1804394, average=133 B
/srv/pin/harness/lanes/proto/tracefile.py:45: size=81.9 MiB, count=1940298, average=44 B
/srv/pin/harness/lanes/proto/tracefile.py:28: size=66.8 MiB, count=486593, average=144 B
/srv/pin/harness/lanes/proto/analyze_m.py:173: size=14.7 MiB, count=1, average=14.7 MiB
/srv/pin/harness/lanes/proto/analyze_m.py:179: size=6740 KiB, count=61896, average=112 B
/srv/pin/harness/lanes/proto/analyze_m.py:238: size=4495 KiB, count=63133, average=73 B
/srv/pin/harness/lanes/proto/analyze_m.py:298: size=2722 KiB, count=30584, average=91 B
/usr/local/lib/python3.13/json/decoder.py:361: size=1702 KiB, count=32910, average=53 B
/srv/pin/harness/lanes/proto/analyze_m.py:184: size=1001 KiB, count=15337, average=67 B
<frozen importlib._bootstrap_external>:781: size=840 KiB, count=8008, average=107 B
/srv/pin/harness/lanes/proto/analyze_m.py:415: size=584 KiB, count=13, average=44.9 KiB
/srv/pin/harness/lanes/proto/analyze_m.py:404: size=528 KiB, count=7750, average=70 B
<frozen posixpath>:171: size=414 KiB, count=7666, average=55 B
<frozen runpy>:266: size=297 KiB, count=2357, average=129 B
<frozen posixpath>:88: size=165 KiB, count=1256, average=134 B
/srv/pin/harness/lanes/proto/analyze_m.py:428: size=128 KiB, count=1, average=128 KiB
/srv/pin/harness/lanes/proto/analyze_m.py:221: size=125 KiB, count=1997, average=64 B
/srv/pin/harness/lanes/proto/analyze_m.py:431: size=74.0 KiB, count=6, average=12.3 KiB
<frozen abc>:106: size=70.7 KiB, count=284, average=255 B
```

### e3/tm-pin-toy-analyze_m.txt

```
traced at exit 443.0 MiB, peak 457.0 MiB
/srv/pin/harness/lanes/proto/analyze_m.py:171: size=229 MiB, count=1802744, average=133 B
/srv/pin/harness/lanes/proto/tracefile.py:44: size=122 MiB, count=2283517, average=56 B
/srv/pin/harness/lanes/proto/tracefile.py:45: size=35.7 MiB, count=845304, average=44 B
/srv/pin/harness/lanes/proto/tracefile.py:28: size=29.5 MiB, count=212186, average=146 B
/srv/pin/harness/lanes/proto/analyze_m.py:173: size=14.7 MiB, count=1, average=14.7 MiB
/srv/pin/harness/lanes/proto/analyze_m.py:179: size=6626 KiB, count=60306, average=113 B
/srv/pin/harness/lanes/proto/analyze_m.py:238: size=1203 KiB, count=19248, average=64 B
/srv/pin/harness/lanes/proto/analyze_m.py:184: size=985 KiB, count=15337, average=66 B
<frozen importlib._bootstrap_external>:781: size=840 KiB, count=8008, average=107 B
/srv/pin/harness/lanes/proto/analyze_m.py:298: size=602 KiB, count=7502, average=82 B
<frozen posixpath>:171: size=414 KiB, count=7666, average=55 B
<frozen runpy>:266: size=297 KiB, count=2357, average=129 B
/srv/pin/harness/lanes/proto/analyze_m.py:231: size=176 KiB, count=112, average=1608 B
/srv/pin/harness/lanes/proto/analyze_m.py:221: size=125 KiB, count=1997, average=64 B
/usr/local/lib/python3.13/json/decoder.py:361: size=121 KiB, count=2401, average=52 B
/srv/pin/harness/lanes/proto/analyze_m.py:415: size=112 KiB, count=5, average=22.5 KiB
<frozen abc>:106: size=70.7 KiB, count=284, average=255 B
<frozen importlib._bootstrap>:488: size=41.7 KiB, count=556, average=77 B
/usr/local/lib/python3.13/locale.py:1498: size=18.1 KiB, count=2, average=9256 B
/srv/pin/harness/lanes/proto/analyze_m.py:225: size=14.1 KiB, count=223, average=65 B
```

### e3/rss.txt (c5c03fc, streamed reader)

```
toy pin analyze: 521428 KB 4.1 s exit 0  new analyze: 364612 KB 2.9 s exit 0
toy pin decide: 521496 KB 4.2 s exit 0  new decide: 365324 KB 2.9 s exit 0
plurj pin analyze: 817648 KB 46.3 s exit 0  new analyze: 580684 KB 29.7 s exit 0
plurj pin decide: 817952 KB 45.1 s exit 0  new decide: 580288 KB 41.9 s exit 0
rekey1 pin analyze: 2585092 KB 27.9 s exit 0  new analyze: 1380024 KB 22.2 s exit 0
rekey1 pin decide: 2585728 KB 28.8 s exit 0  new decide: 1370060 KB 23.3 s exit 0
toy: analyze_m.txt and decision.txt cmp identical to b5130012f
plurj: analyze_m.txt and decision.txt cmp identical to b5130012f
rekey1: analyze_m.txt and decision.txt cmp identical to b5130012f
```

### e3/rss-spill.txt ($ e3/run.sh W pin <pin>; e3/run.sh W-z new <head>; cmp)

```
# head d4f9bdd (tracefile.Records, disk spill). Traces: the kept b513001 runs plus 'Z end' (zend.py); pin = b5130012f on the original traces
toy pin analyze: 521428 KB 4.1 s exit 0 | pin decide: 521496 KB 4.2 s exit 0 | now analyze: 318108 KB 2.9 s exit 0 | now decide: 318404 KB 2.6 s exit 0
toy: analyze_m.txt and decision.txt cmp-identical to the pin
plurj pin analyze: 817648 KB 46.3 s exit 0 | pin decide: 817952 KB 45.1 s exit 0 | now analyze: 366464 KB 39.9 s exit 0 | now decide: 364196 KB 31.3 s exit 0
plurj: analyze_m.txt and decision.txt cmp-identical to the pin
rekey1 pin analyze: 2585092 KB 27.9 s exit 0 | pin decide: 2585728 KB 28.8 s exit 0 | now analyze: 536968 KB 20.0 s exit 0 | now decide: 537680 KB 21.0 s exit 0
rekey1: analyze_m.txt and decision.txt cmp-identical to the pin
```

### e3/sortrun.txt ($ TRACE_SORTRUN=<n> e3/run.sh …)

```
toy TRACE_SORTRUN=1000: analyze_m.txt and decision.txt IDENTICAL to the pin; analyze 318184 KB 17.1 s exit 0
toy TRACE_SORTRUN=1000000: analyze_m.txt and decision.txt IDENTICAL to the pin; analyze 318292 KB 3.0 s exit 0
rekey1 TRACE_SORTRUN=1000: analyze_m.txt and decision.txt IDENTICAL to the pin; analyze 541580 KB 149.9 s exit 0
rekey1 TRACE_SORTRUN=1000000: analyze_m.txt and decision.txt IDENTICAL to the pin; analyze 516912 KB 22.7 s exit 0
```

### e3/rss-synthetic-4.47GB.txt ($ python3 e3/mksyn.py <rekey1+Z end> <syn> 20; e3/run.sh <syn> new <head>)

```
synthetic (mksyn.py rekey1+Z end, P/Q x20): trace.out 4473033934 B; head d4f9bdd (spill)
analyze_m.py: 564060 KB 405.4 s exit 0
decide_m.py: 564908 KB 417.3 s exit 0
lowest free disk during the run (df every 5 s): 796 MB
```

### e3-chunk.txt ($ bash harness/lanes/proto/toy/ef/run_e3_chunk.sh <OUT> <A5 fixtures>)

```
e3chunk: trace 1223 bytes, chunk sizes 1..1224: 0 differ; JOB -> lanes (no WJ trigger) | b lane 2 lookups 3 writes 0 leftover 0 -> UNPROVEN: a wrote /tmp/qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq
a5-cr: trace 506 bytes, chunk sizes 1..507: 0 differ; JOB -> lanes (no WJ trigger) | b lane 2 lookups 2 writes 0 leftover 0 -> UNPROVEN: a wrote /w/d
/f (looked up as /w/d
)
a5-crlftr: trace 986 bytes, chunk sizes 1..987: 0 differ; JOB -> lanes (no WJ trigger) | b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: fail-closed: openat path holds a newline or unit
a5-eus: trace 491 bytes, chunk sizes 1..492: 0 differ; JOB -> lanes (no WJ trigger) | b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /w/f (looked up as /w/f)
a5-exus: trace 490 bytes, chunk sizes 1..491: 0 differ; JOB -> lanes (no WJ trigger) | b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /w/ab (looked up as /w/ab) | fail-clos
a5-forge: trace 515 bytes, chunk sizes 1..516: 0 differ; JOB -> WJ: a record of no known namespace: E 1 2 (and 1 more) | b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /w/d/f (looked up as /w/d)
a5-forge2: trace 516 bytes, chunk sizes 1..517: 0 differ; JOB -> WJ: a record of no known namespace: E 1 2/f (and 1 more) | b lane 2 lookups 2 writes 0 leftover 0 -> UNPROVEN: a wrote /w/d (looked up as /w/d)
a5-forge3: trace 530 bytes, chunk sizes 1..531: 0 differ; JOB -> lanes (no WJ trigger) | b lane 2 lookups 2 writes 0 leftover 0 -> UNPROVEN: a wrote /w/d (looked up as /w/d)
a5-lost: trace 479 bytes, chunk sizes 1..480: 0 differ; JOB -> WJ: sensor lost events: Lost 3 events | b lane 2 lookups 1 writes 0 leftover 0 -> PROVEN
a5-mapdump: trace 688 bytes, chunk sizes 1..689: 0 differ; JOB -> lanes (no WJ trigger) | b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: fail-closed: no complete window in the record
a5-nl: trace 467 bytes, chunk sizes 1..468: 0 differ; JOB -> lanes (no WJ trigger) | b lane 2 lookups 1 writes 0 leftover 0 -> PROVEN
a5-nlend: trace 506 bytes, chunk sizes 1..507: 0 differ; JOB -> lanes (no WJ trigger) | b lane 2 lookups 2 writes 0 leftover 0 -> UNPROVEN: a wrote /w/d
a5-nnl: trace 526 bytes, chunk sizes 1..527: 0 differ; JOB -> lanes (no WJ trigger) | b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /w/f (looked up as /w/f)
a5-nus: trace 526 bytes, chunk sizes 1..527: 0 differ; JOB -> lanes (no WJ trigger) | b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /w/f (looked up as /w/f)
a5-plain: trace 465 bytes, chunk sizes 1..466: 0 differ; JOB -> lanes (no WJ trigger) | b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /w/f (looked up as /w/f)
a5-pth: trace 599 bytes, chunk sizes 1..600: 0 differ; JOB -> lanes (no WJ trigger) | b lane 2 lookups 1 writes 0 leftover 0 -> PROVEN
a5-us: trace 507 bytes, chunk sizes 1..508: 0 differ; JOB -> lanes (no WJ trigger) | b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /w/dx/f (looked up as /w/dx/f) | fail-
```

### check-gl.txt ($ bash harness/lanes/proto/toy/ef/check_gl.sh <OUT> <A4 fixtures> <A5 fixtures>)

```
check g: every fixture gives its recorded verdict (5 fixtures)
check l: every fixture gives its recorded verdict (16 fixtures)
```

### e2-zend.txt ($ bash harness/lanes/proto/toy/ef/run_zend.sh <OUT> <new-brain>/fixtures/m0-e2-zend)

```
== noz: JOB -> WJ: the trace does not end with "Z end": the sensor did not stop cleanly (engine findings E2)
   P paths holding a newline: ['/w/py\n._pth', '/w/py\n._pth'] | bad: ['the trace does not end with "Z end": the sensor did not stop cleanly (engine findings E2)']
== zmid: JOB -> lanes (no WJ trigger)
   P paths holding a newline: ['/w/py\n._pth', '/run/fenvix/m/end-a\nZ end', '/w/py\n._pth'] | bad: []
== zpath: JOB -> lanes (no WJ trigger)
   P paths holding a newline: ['/w/py\nZ end', '/w/py\nZ end'] | bad: []
```

### e2 buffering ($ SENSOR_BUF=<b> bash harness/lanes/proto/proto_m.sh <OUT> 2; worktree of 7a721b9)

```
== line
trace.out wait-status 0 int-to-exit-ms 37127 buffer line records 2129639 write-syscalls 2339321 (last seen) sensor-s 332 lost-lines 0
trace-v2.out wait-status 0 int-to-exit-ms 38517 buffer line records 89143 write-syscalls 299291 (last seen) sensor-s 58 lost-lines 0
JOB -> WJ: prelude door: connect 8.8.4.4:53; connect 8.8.8.8:53 | teardown door: connect job-start port 6379 | teardown of lane 1 (R10-2): connect inet 127.0.0.
== full
trace.out wait-status 0 int-to-exit-ms 39909 buffer full records 3083049 write-syscalls 286825 (last seen) sensor-s 360 lost-lines 0
trace-v2.out wait-status 0 int-to-exit-ms 37776 buffer full records 89121 write-syscalls 212794 (last seen) sensor-s 57 lost-lines 0
JOB -> WJ: prelude door: connect 8.8.4.4:53; connect 8.8.8.8:53 | teardown door: connect job-start port 6379 | teardown of lane 1 (R10-2): connect inet 127.0.0.
== none
trace.out wait-status 0 int-to-exit-ms 35899 buffer none records 2117941 write-syscalls 2327624 (last seen) sensor-s 344 lost-lines 0
trace-v2.out wait-status 0 int-to-exit-ms 35549 buffer none records 89102 write-syscalls 299251 (last seen) sensor-s 56 lost-lines 0
JOB -> WJ: prelude door: connect 8.8.4.4:53; connect 8.8.8.8:53 | teardown door: connect job-start port 6379 | teardown of lane 1 (R10-2): connect inet 127.0.0.
```

### e2-kill ($ bash /srv/e2kill.sh: the watcher kills the lanes sensor with -9, 45 s after it starts)

```
prelude sensor 8414 exited; lanes sensor 10298: kill -9 at 19:54:06.240908035 (bpftrace -B line -q /srv/head-e2/harness/lanes/proto/sensor2.bt 4026532327 4026532385 4026532386 )
trace-p.out wait-status 0 int-to-exit-ms 35497 buffer line records 56035 write-syscalls 266187 (last seen) sensor-s 51 lost-lines 0
trace.out wait-status 137 int-to-exit-ms 35951 buffer line records 346416 write-syscalls 556500 (last seen) sensor-s 61 lost-lines 0
trace-v2.out wait-status 0 int-to-exit-ms 35905 buffer line records 37630 write-syscalls 247778 (last seen) sensor-s 47 lost-lines 0
trace-v3.out wait-status 0 int-to-exit-ms 35437 buffer line records 38283 write-syscalls 248432 (last seen) sensor-s 47 lost-lines 0
e2-kill/analyze_m.txt:JOB -> WJ: the trace does not end with "Z end": the sensor did not stop cleanly (engine findings E2)
e2-kill/decision.txt:JOB -> WJ: the trace does not end with "Z end": the sensor did not stop cleanly (engine findings E2) | M6: 1 files unproven (F4: fail-closed: openat truncated path)
next.txt: wj
```

### an/check-4.1.12.txt

```
PASS 1 first-file-only reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 2 last file, last statement reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 3 fixed row by file k-1 provable: None
PASS 4 conditional insert on earlier state unprovable: service fingerprint (canon) differs; read-set: relation public.w differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0
PASS 5 four balanced cuts and a DNS door not counted: {"S": 8, "cuts": [1, 2, 3, 4, 5, 6, 7], "longest": 0.756672358, "total": 5.881446969, "status": "fits pending doors", "counted": false, "door_kinds": ["DNS"], "ceiling": 7.90831056101563
PASS 6 engine: boundary 2 held by the read-set rule, boundary 3 fails by I1: b2: held by the read-set rule: x differ, none read by slice 2 | b3: I1: slice 3 touched public.x, which differed at an earlier boundary held by the read-set rule
PASS 7 a table the reset empties is not differing: None
PASS 8 a wrong password is refused in the lane as in serial: serial passed, lane passed
PASS 9 all-trust service: no password accepted in the lane as in serial: serial passed, lane passed
PASS 10 the job address not decided (host network): no lane database, the job runs WJ: next wj; JOB -> WJ: no lane database: gateway (docker inspect) 'invalid', job address as the service sees it '127.0.0.1'; WJ tests {'f0': 'passed', 'f1':
PASS 11 a test file names pg_hba: the job runs WJ: next wj; JOB -> WJ: a test file names pg_hba: /home/runner/toy/v4.1.12/fx11/f1.test.mjs; WJ tests {'f0': 'passed', 'f1': 'passed'}
PORT FIXTURES 1-7: 7/7 pass
PORT PASSES Vitest 4.1.12
```

### an/check-5.0.5.txt

```
PASS 1 first-file-only reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 2 last file, last statement reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 3 fixed row by file k-1 provable: None
PASS 4 conditional insert on earlier state unprovable: service fingerprint (canon) differs; read-set: relation public.w differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0
PASS 5 four balanced cuts and a DNS door not counted: {"S": 8, "cuts": [1, 2, 3, 4, 5, 6, 7], "longest": 0.7275272500000001, "total": 5.604983941, "status": "fits pending doors", "counted": false, "door_kinds": ["DNS"], "ceiling": 8.1261560
PASS 6 engine: boundary 2 held by the read-set rule, boundary 3 fails by I1: b2: held by the read-set rule: x differ, none read by slice 2 | b3: I1: slice 3 touched public.x, which differed at an earlier boundary held by the read-set rule
PASS 7 a table the reset empties is not differing: None
PASS 8 a wrong password is refused in the lane as in serial: serial passed, lane passed
PASS 9 all-trust service: no password accepted in the lane as in serial: serial passed, lane passed
PASS 10 the job address not decided (host network): no lane database, the job runs WJ: next wj; JOB -> WJ: no lane database: gateway (docker inspect) 'invalid', job address as the service sees it '127.0.0.1'; WJ tests {'f0': 'passed', 'f1':
PASS 11 a test file names pg_hba: the job runs WJ: next wj; JOB -> WJ: a test file names pg_hba: /home/runner/toy/v5.0.5/fx11/f1.test.mjs; WJ tests {'f0': 'passed', 'f1': 'passed'}
PORT FIXTURES 1-7: 7/7 pass
PORT PASSES Vitest 5.0.5
```

### an/check-5.1.2.txt

```
PASS 1 first-file-only reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 2 last file, last statement reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 3 fixed row by file k-1 provable: None
PASS 4 conditional insert on earlier state unprovable: service fingerprint (canon) differs; read-set: relation public.w differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0
PASS 5 four balanced cuts and a DNS door not counted: {"S": 8, "cuts": [1, 2, 3, 4, 5, 6, 7], "longest": 0.7217934780000002, "total": 5.562786366, "status": "fits pending doors", "counted": false, "door_kinds": ["DNS"], "ceiling": 7.7861606
PASS 6 engine: boundary 2 held by the read-set rule, boundary 3 fails by I1: b2: held by the read-set rule: x differ, none read by slice 2 | b3: I1: slice 3 touched public.x, which differed at an earlier boundary held by the read-set rule
PASS 7 a table the reset empties is not differing: None
PASS 8 a wrong password is refused in the lane as in serial: serial passed, lane passed
PASS 9 all-trust service: no password accepted in the lane as in serial: serial passed, lane passed
PASS 10 the job address not decided (host network): no lane database, the job runs WJ: next wj; JOB -> WJ: no lane database: gateway (docker inspect) 'invalid', job address as the service sees it '127.0.0.1'; WJ tests {'f0': 'passed', 'f1':
PASS 11 a test file names pg_hba: the job runs WJ: next wj; JOB -> WJ: a test file names pg_hba: /home/runner/toy/v5.1.2/fx11/f1.test.mjs; WJ tests {'f0': 'passed', 'f1': 'passed'}
PORT FIXTURES 1-7: 7/7 pass
PORT PASSES Vitest 5.1.2
```

### an/check-guard-26432-4.1.12.txt

```
PASS 1 first-file-only reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 2 last file, last statement reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 3 fixed row by file k-1 provable: None
PASS 4 conditional insert on earlier state unprovable: service fingerprint (canon) differs; read-set: relation public.w differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0
PASS 5 four balanced cuts and a DNS door not counted: {"S": 8, "cuts": [1, 2, 3, 4, 5, 6, 7], "longest": 0.7671066309999999, "total": 5.840991768, "status": "fits pending doors", "counted": false, "door_kinds": ["DNS"], "ceiling": 7.8255092
PASS 6 engine: boundary 2 held by the read-set rule, boundary 3 fails by I1: b2: held by the read-set rule: x differ, none read by slice 2 | b3: I1: slice 3 touched public.x, which differed at an earlier boundary held by the read-set rule
PASS 7 a table the reset empties is not differing: None
PASS 8 a wrong password is refused in the lane as in serial: serial passed, lane passed
PASS 9 all-trust service: no password accepted in the lane as in serial: serial passed, lane passed
PASS 10 the job address not decided (host network): no lane database, the job runs WJ: next wj; JOB -> WJ: no lane database: gateway (docker inspect) 'invalid', job address as the service sees it '127.0.0.1'; WJ tests {'f0': 'passed', 'f1':
PASS 11 a test file names pg_hba: the job runs WJ: next wj; JOB -> WJ: a test file names pg_hba: /home/runner/toy/v4.1.12/fx11/f1.test.mjs; WJ tests {'f0': 'passed', 'f1': 'passed'}
PORT FIXTURES 1-7: 7/7 pass
PORT PASSES Vitest 4.1.12
```

