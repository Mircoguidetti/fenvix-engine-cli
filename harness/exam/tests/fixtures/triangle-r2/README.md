# Reviewer fixtures, triangle coverage round 2 (2026-12-04)

From the independent reviewer of `main-eng-review-triangle-coverage-20261204.md`, round 2. `code/` in the original was
`merge.py` from `claude/m0-lanes` 219414d and `rules.py`/`reports.py` from `claude/exam-machine` 4280bd6bc: the scripts
take a directory whose `code/` holds those three files.

- `serial.json`, `engine.json`: Vitest 4.1.12 JSON reports of `vt/apps/web/test/skip.test.js` (`it.skipIf(env)`):
  red serially, skipped in the engine arm. `corner_patched.py` shows `rules.differences` lists it (B1).
- `drive.py`: merge.py's nested dicts break `rules.serial_reference`; `reports.read('jest-json')` reads both arms (I1),
  including the duplicate-name case.
- `wjout/`: a run directory with no `next.txt` (the decide_m crash path, B2). The second path is the same directory
  with `decision.json`, `rec/plan.json` and `rec/keys.json` removed and `next.txt` = `wj` (lane orders differ or a
  lane died before its pre hold). In both, `merge.py` must write `merged.json` from `rec/wj/results.json`.
