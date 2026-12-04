[analyze_m: analyze7 + M3a (unix connect ENOENT is a lookup) + M3c (lane-persistent writes are the lane's) + M4 (one classification); per-file processes 2, lane-persistent 2, lane writes 0 paths]
hard-link names indexed 0; job-start symlinks 0; symlinks made in the job 0; runner main served 0 paths
lane 1 prelude store changes (snap-0 -> snap-pre), attributed to no file: none
lane 2 prelude store changes (snap-0 -> snap-pre), attributed to no file: none
JOB -> lanes (no WJ trigger)
a lane 1 lookups 2 writes 2 leftover 0 -> UNPROVEN: fail-closed: openat path holds a newline or unit separator
b lane 2 lookups 3 writes 0 leftover 0 -> UNPROVEN: a wrote /tmp/qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq (looked up as /tmp/qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq) | a wrote /w/py
._pth (looked up as /w/py
._pth) | fail-closed: exec name holds a newline or unit separator | fail-closed: openat path holds a newline or unit separator
--- every file: lane result vs serial (lane 9, the WJ shape) ---
a   UNPROVEN lane "ok" | serial "ok" | same
b   UNPROVEN lane "lock taken" | serial "lock busy" | DIFFERENT
PROVEN files whose lane result differs from serial: none
