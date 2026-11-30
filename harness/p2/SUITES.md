# P2 suites: the final branch against release-1

`harness/release1_false_greens/suites.sh` (release-1's suite runner), head `4a231424` against release-1 `7cbe7b27`, same boot, one part at a time. Python: the engine wheel built from the head (`maturin build --release`; no file under `crates/` or `python/` differs between the two trees), installed with `--no-deps` in a venv with pytest 9.1.1, its extension copied into `python/detpy` of each tree, as the CI job does.

| part | head | release-1 |
|---|---|---|
| cargo | rc=0 | not run (no Rust change) |
| node | rc=1 | rc=1 |
| py0 | rc=1 | rc=1 |
| py1 | rc=0 | rc=0 |
| py2 | rc=0 | rc=0 |
| py3 | rc=1 | rc=1 |
| attacks-py | rc=1 | rc=1 |
| attacks-node | rc=0 | rc=0 |

Failures, head (the same list on release-1, except the Node test noted below):

- node:
  - ✖ --det-order: exactly the listed tests, in the listed order (files by first listed test), across describe blocks
  - ✖ a file another test file wrote: not cacheable
  - ✖ a flaky (order-dependent) test becomes a defect with a replay command
  - ✖ cache: recorded in parallel, reused serially; recorded serially, reused in parallel
  - ✖ jest: parallel lanes
  - ✖ parallel fingerprints equal the serial ones (workers)
  - ✖ the plan is identical across runs, recorded in the trace and replayed from it; lanes overlap in time
  - ✖ two --det runs give identical fingerprints; the controls are active inside bun test
- py-s0:
  - FAILED tests/test_py_cache.py::test_g2214_a_test_that_crashes_its_worker_is_a_record_of_the_merged_trace
  - FAILED tests/test_py_cache.py::test_the_virtual_clocks_own_probe_of_threads_is_not_the_tests_read
  - FAILED tests/test_r023c_fixes.py::test_e2_shutil_copy2_into_a_temporary_directory_stays_reusable
  - FAILED tests/test_review_r056_pycache.py::test_w11_object_addresses_match_uncached_det
- py-s3:
  - FAILED tests/test_packaging.py::test_gate_runs_on_pull_requests_and_trunk_only_and_cancels_only_superseded_pr_runs
- attacks-py:
  - FAILED tests/test_review_r056_pycache.py::test_w11_object_addresses_match_uncached_det

Node: the two full runs differ by two tests, both flaky on re-run (the two files run alone, 3 times on the head and 2 on release-1; the 6th run was cut by its time limit):
- `test/customer-nodetest.test.js` "a flaky (order-dependent) test becomes a defect with a replay command": failed in the head's full run, passed in release-1's; failed in every re-run on both trees (release-1's known failure, listed by the coordinator).
- `test/parallel-p041.test.js` "jsdom environment: results are recorded and reused, serially and in lanes": failed only in release-1's full run; passed in every re-run on both trees.
- "jest: placement effects" failed in both release-1 re-runs (known unstable).

Python and attacks: the failure lists are identical on both trees. No failure is new on the head.

## After D12 (head 8e676462, engine code a757d2a3)

`harness/release1_false_greens/suites.sh . <out> node` on 8e676462 (the D12 fixes; nothing else running): node rc=1,
3258 s. The 8 failing tests are exactly the 8 of the head's earlier full run above (same names; listing in
`data/suites-d12/node.failures`): no new failure. Python, attacks and cargo were not re-run: D12 changed only
`node/src/parallel.js`, `node/src/sites.js`, `node/src/phases.js` and Node tests.
