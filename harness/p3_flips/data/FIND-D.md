# Step D find (re-measure on the final P3 engine)

Engine: claude/p3-flips 65874de1 in the worktree /home/user/fenvix-merge1 (`+modified` in flips.json: the untracked
`node/node_modules` symlink only; no source change). Command per repository, as step A:
`PM_WORK=/tmp/pm-p3 FENVIX_ENGINE=/home/user/fenvix-merge1 python3 harness/det_pins/pins.py find --repo <repo> --out /tmp/pm-p3/find-f`
(agentic-qe with `--resume` in four capped parts and `PINS_RUN_TIMEOUT=6600`: its `--det` runs took 4407 s and 4496 s, over
the old 3600 s limit; two attempts cut off at 3600 s are in runs.jsonl). Outcome, ids and runner files gzipped with
`gzip -n`; traces left in /tmp/pm-p3/find-f.

| repository | flips | mixed | skipped in --det | ids only in --det | step A flips |
|---|---|---|---|---|---|
| codex-multi-auth | 32 | 2 | 0 | 3 | 64 |
| ironcurtain | 6 | 0 | 0 | 0 | 16 (+10 skipped) |
| agentic-qe | 50 | 3 | 0 | 0 | 75 |
