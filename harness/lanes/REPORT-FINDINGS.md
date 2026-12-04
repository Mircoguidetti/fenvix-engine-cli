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

CHECKS_PLACEHOLDER

## Appendix: outputs

APPENDIX_PLACEHOLDER
