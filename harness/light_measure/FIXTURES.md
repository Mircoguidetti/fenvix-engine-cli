# Fixtures: 5 of 5 PASS

All values MEASURED with the harness of `claude/light-measure` (engine not used); medians of 3 runs; each fixture ran through `measure.py` (`test_command_run`, the same pinned-command, reporter and phase path as an app). Raw run files: `fixtures/runs/<F>/attempt-<n>/`; summary: `fixtures/results.json`.

## Environment checks (Part 1, addendum 8)

- Pinned fixture versions (latest of each line at install time, 2026-12-01): Vitest 3.2.7, Jest 30.5.2, pytest 8.4.2, pytest-xdist 3.8.0 (lockfiles: `f1_vitest/package-lock.json`, `f2_jest/package-lock.json`, `f5_vitest/package-lock.json`, `f3_pytest/requirements.lock`); Node v22.23.5, Python 3.13.18. Fixtures are installed once from their lockfiles (cache "warm"): they test phase attribution, not install.
- `docker run` works here: `dockerd` was not running at session start (`docker version`: "failed to connect to the docker API at unix:///var/run/docker.sock"); started with `dockerd`, then `docker run -d -e POSTGRES_PASSWORD=x -p 55432:5432 postgres:16` pulled the image and the log showed "database system is ready to accept connections". The daemon does not survive a worker restart; `measure.py` starts it again when `docker info` fails.
- Local Postgres binaries present: `/usr/lib/postgresql/16/bin` (initdb, ...). `apt-cache policy` candidates: `postgresql-16` 16.15-0ubuntu0.24.04.1 only; `postgresql-14/15/17`, `postgresql-16-postgis-3`, `postgresql-16-pgvector` have no candidate (apt.postgresql.org is not configured).
- Field names verified against the installed runners: Vitest 3.2.7 `ModuleDiagnostic` = environmentSetupDuration, prepareDuration, collectDuration, setupDuration, duration (mapping in `vitest_reporter.mjs`); Jest 30.5.2 perfStats = start, end, runtime, loadTestEnvironmentStart/End, setupFilesStart/End, setupAfterEnvStart/End; `runtime` = end - start, where start is taken after the environment is loaded and before setupFiles, so runtime covers setupFiles and setupAfterEnv (not environment load); jest-circus 30 does not time beforeAll/afterAll, and assertion durations include beforeEach/afterEach. xdist 3.8.0 hook `pytest_xdist_node_collection_finished(node, ids)` exists (`xdist/newhooks.py:89`).

## F5: amendment A1 (coordinator, 2026-12-01)

The coordinator answered the F5 doubt with reading (b), recorded as eng review / spec amendment A1: F5 is checked as a difference of medians with and without the delay, removable(LM_DELAY_MS=1000) minus removable(LM_DELAY_MS=0), each the median of 3 isolated vs 3 `--no-isolate` runs; expected 4.0 s, tolerance 3.6-4.4 s. The Vitest s3 formula for apps does not change (isolated wall minus no-isolate wall). Attempt 4 applies A1: removable(1000) 4.720 s - removable(0) 0.705 s = 4.015 s, PASS. Attempt 4 ran on a later boot (the container was restarted between Part 1 and the answer); every value of one attempt comes from one boot. Attempts 1-3 below are kept as they ran (FAIL under the original check).

## F5 diagnosis of attempts 1-3 (no harness defect found; method, tolerance and expected value unchanged)

The per-file attribution is as designed: collectDuration is ~1.01 s in each of the 5 isolated files and in only the first `--no-isolate` file (the other four: 4-8 ms). The removable wall also contains the per-file worker start of isolation (Vitest 3 default `forks` pool), which `--no-isolate` removes too. Diagnostic run (not an attempt, same commands, LM_DELAY_MS=0): isolated walls 1.255 / 1.355 / 1.204 s (median 1.255), no-isolate 0.703 / 0.653 / 0.703 s (median 0.703): 0.55 s of the removable is not import time. Attempts 2 and 3 were re-runs without a harness change, because no defect was found. Doubt sent to the coordinator; answered by amendment A1 above.

## Unit tests

`python3 -m pytest harness/light_measure/test_light_measure.py -q` (after amendment A1) -> `13 passed in 0.04s`, exit 0 (12 formula/table tests + the fixture acceptance read-back).


## F1: PASS (1 attempt(s))

### attempt 1: PASS

- machine: Intel(R) Xeon(R) Processor @ 2.10GHz, 4 vCPU, MemTotal 16473316 kB, host vm, boot e06ca483-c88f-424f-9a23-8f07b7f2e7c6; commit 028dfbf65a8e; engine not used
- tool versions: runner 3.2.7, toolchain {"node": "v22.23.5"}
- command `serial-d0` (env LM_DELAY_MS per tag): `/home/user/fenvix-engine-cli/harness/light_measure/fixtures/f1_vitest/node_modules/.bin/vitest run --no-file-parallelism --isolate --config /home/user/fenvix-engine-cli/harness/light_measure/vitest_config.mjs --reporter=default --reporter=/home/user/fenvix-engine-cli/harness/light_measure/vitest_reporter.mjs`; exits [0, 0, 0]
- command `serial-d2000` (env LM_DELAY_MS per tag): `/home/user/fenvix-engine-cli/harness/light_measure/fixtures/f1_vitest/node_modules/.bin/vitest run --no-file-parallelism --isolate --config /home/user/fenvix-engine-cli/harness/light_measure/vitest_config.mjs --reporter=default --reporter=/home/user/fenvix-engine-cli/harness/light_measure/vitest_reporter.mjs`; exits [0, 0, 0]
- expected / tolerance: delta p4 = 2.0 s per file (1.8-2.2), |delta p5| < 0.2 s
- values:

```json
{
 "per_file": {
  "tests/f1.test.js": {
   "delta_p4_median": 2.002324457,
   "delta_p5_median": -2.0995000000226163e-05,
   "p4_with": [
    2.055386646,
    2.075800956,
    2.057892919
   ],
   "p4_without": [
    0.05343833699999996,
    0.055568462,
    0.06300430800000001
   ],
   "pass": true
  },
  "tests/f2.test.js": {
   "delta_p4_median": 2.0058356639999997,
   "delta_p5_median": 0.0001187519999999438,
   "p4_with": [
    2.0789537100000004,
    2.0578659889999993,
    2.060763281
   ],
   "p4_without": [
    0.054927617000000026,
    0.06280903299999997,
    0.05455808799999997
   ],
   "pass": true
  },
  "tests/f3.test.js": {
   "delta_p4_median": 2.016774397,
   "delta_p5_median": 0.0013643239999999823,
   "p4_with": [
    2.0724630559999997,
    2.0604944919999997,
    2.0768931459999997
   ],
   "p4_without": [
    0.05387241999999996,
    0.06559473499999999,
    0.055688659000000015
   ],
   "pass": true
  },
  "tests/f4.test.js": {
   "delta_p4_median": 2.017484502,
   "delta_p5_median": 0.0008739070000003723,
   "p4_with": [
    2.074511376,
    2.0842024919999997,
    2.057722295
   ],
   "p4_without": [
    0.07319255600000002,
    0.05702687399999999,
    0.052957987000000005
   ],
   "pass": true
  },
  "tests/f5.test.js": {
   "delta_p4_median": 1.9914424949999998,
   "delta_p5_median": -7.720700000007213e-05,
   "p4_with": [
    2.059168616,
    2.055226709,
    2.054400506
   ],
   "p4_without": [
    0.06378421399999998,
    0.05629376999999999,
    0.07711270900000003
   ],
   "pass": true
  }
 }
}
```

## F2: PASS (1 attempt(s))

### attempt 1: PASS

- machine: Intel(R) Xeon(R) Processor @ 2.10GHz, 4 vCPU, MemTotal 16473316 kB, host vm, boot e06ca483-c88f-424f-9a23-8f07b7f2e7c6; commit 028dfbf65a8e; engine not used
- tool versions: runner 30.5.2, toolchain {"node": "v22.23.5"}
- command `serial-d0` (env LM_DELAY_MS per tag): `/home/user/fenvix-engine-cli/harness/light_measure/fixtures/f2_jest/node_modules/.bin/jest --runInBand --reporters=default --reporters=/home/user/fenvix-engine-cli/harness/light_measure/jest_reporter.js --globalSetup=/home/user/fenvix-engine-cli/harness/light_measure/jest_global_setup.js`; exits [0, 0, 0]
- command `serial-d2000` (env LM_DELAY_MS per tag): `/home/user/fenvix-engine-cli/harness/light_measure/fixtures/f2_jest/node_modules/.bin/jest --runInBand --reporters=default --reporters=/home/user/fenvix-engine-cli/harness/light_measure/jest_reporter.js --globalSetup=/home/user/fenvix-engine-cli/harness/light_measure/jest_global_setup.js`; exits [0, 0, 0]
- expected / tolerance: setupFiles part of phase 4 grows by 2.0 s per file (1.8-2.2)
- values:

```json
{
 "per_file": {
  "tests/f1.test.js": {
   "delta_median": 2.0,
   "pass": true,
   "setupFiles_with": [
    2.0,
    2.0,
    2.001
   ],
   "setupFiles_without": [
    0.0,
    0.0,
    0.0
   ]
  },
  "tests/f2.test.js": {
   "delta_median": 2.0,
   "pass": true,
   "setupFiles_with": [
    2.0,
    2.0,
    2.001
   ],
   "setupFiles_without": [
    0.0,
    0.0,
    0.001
   ]
  },
  "tests/f3.test.js": {
   "delta_median": 2.0,
   "pass": true,
   "setupFiles_with": [
    2.0,
    2.0,
    2.0
   ],
   "setupFiles_without": [
    0.0,
    0.001,
    0.0
   ]
  },
  "tests/f4.test.js": {
   "delta_median": 2.0,
   "pass": true,
   "setupFiles_with": [
    2.004,
    2.004,
    2.004
   ],
   "setupFiles_without": [
    0.004,
    0.004,
    0.004
   ]
  },
  "tests/f5.test.js": {
   "delta_median": 2.001,
   "pass": true,
   "setupFiles_with": [
    2.001,
    2.001,
    2.001
   ],
   "setupFiles_without": [
    0.001,
    0.0,
    0.0
   ]
  }
 }
}
```

## F3: PASS (1 attempt(s))

### attempt 1: PASS

- machine: Intel(R) Xeon(R) Processor @ 2.10GHz, 4 vCPU, MemTotal 16473316 kB, host vm, boot e06ca483-c88f-424f-9a23-8f07b7f2e7c6; commit 028dfbf65a8e; engine not used
- tool versions: runner 8.4.2, toolchain {"python": "Python 3.13.18"}
- command `serial-d0` (env LM_DELAY_MS per tag): `/root/lm/fixtures/venv/bin/python -m pytest tests -n 0 -p light_measure_plugin --durations=0`; exits [0, 0, 0]
- command `serial-d2000` (env LM_DELAY_MS per tag): `/root/lm/fixtures/venv/bin/python -m pytest tests -n 0 -p light_measure_plugin --durations=0`; exits [0, 0, 0]
- expected / tolerance: launch to collection finished grows by 2.0 s (1.8-2.2)
- values:

```json
{
 "delta_median": 1.9855195829999999,
 "with": [
  2.16133759,
  2.225379656,
  2.170292278
 ],
 "without": [
  0.203096685,
  0.169862007,
  0.184772695
 ]
}
```

## F4: PASS (1 attempt(s))

### attempt 1: PASS

- machine: Intel(R) Xeon(R) Processor @ 2.10GHz, 4 vCPU, MemTotal 16473316 kB, host vm, boot e06ca483-c88f-424f-9a23-8f07b7f2e7c6; commit 028dfbf65a8e; engine not used
- tool versions: runner 8.4.2, toolchain {"python": "Python 3.13.18"}
- command `collect-d0` (env LM_DELAY_MS per tag): `/root/lm/fixtures/venv/bin/python -m pytest --collect-only -q tests -p light_measure_plugin -n 0`; exits [0, 0, 0]
- command `collect-d2000` (env LM_DELAY_MS per tag): `/root/lm/fixtures/venv/bin/python -m pytest --collect-only -q tests -p light_measure_plugin -n 0`; exits [0, 0, 0]
- command `trunc-d0` (env LM_DELAY_MS per tag): `/root/lm/fixtures/venv/bin/python -m pytest tests -n 4 -p light_measure_plugin --durations=0 -k light_measure_no_such_test`; exits [5, 5, 5]
- command `trunc-d2000` (env LM_DELAY_MS per tag): `/root/lm/fixtures/venv/bin/python -m pytest tests -n 4 -p light_measure_plugin --durations=0 -k light_measure_no_such_test`; exits [5, 5, 5]
- expected / tolerance: T_last grows by 1.8-2.2 s (not 8 s); 0 < removable_wall < 2.0 s
- values:

```json
{
 "T_last_with": [
  2.459731578,
  2.507843742,
  2.51890883
 ],
 "T_last_without": [
  0.460870661,
  0.500784205,
  0.551801208
 ],
 "T_single_with": [
  2.158739946,
  2.162964241,
  2.175747861
 ],
 "T_single_without": [
  0.17787495,
  0.155023681,
  0.160346045
 ],
 "delta_T_last_median": 2.007059537,
 "removable_wall_with_delay": 0.34487950099999987,
 "tests_run_in_trunc": [
  0,
  0,
  0,
  0,
  0,
  0
 ],
 "trunc_exits": [
  5,
  5,
  5,
  5,
  5,
  5
 ]
}
```

## F5: PASS (4 attempt(s))

### attempt 1: FAIL

- machine: Intel(R) Xeon(R) Processor @ 2.10GHz, 4 vCPU, MemTotal 16473316 kB, host vm, boot e06ca483-c88f-424f-9a23-8f07b7f2e7c6; commit 028dfbf65a8e; engine not used
- tool versions: runner 3.2.7, toolchain {"node": "v22.23.5"}
- command `noiso-d1000` (env LM_DELAY_MS per tag): `/home/user/fenvix-engine-cli/harness/light_measure/fixtures/f5_vitest/node_modules/.bin/vitest run --no-file-parallelism --no-isolate --config /home/user/fenvix-engine-cli/harness/light_measure/vitest_config.mjs --reporter=default --reporter=/home/user/fenvix-engine-cli/harness/light_measure/vitest_reporter.mjs`; exits [0, 0, 0]
- command `serial-d1000` (env LM_DELAY_MS per tag): `/home/user/fenvix-engine-cli/harness/light_measure/fixtures/f5_vitest/node_modules/.bin/vitest run --no-file-parallelism --isolate --config /home/user/fenvix-engine-cli/harness/light_measure/vitest_config.mjs --reporter=default --reporter=/home/user/fenvix-engine-cli/harness/light_measure/vitest_reporter.mjs`; exits [0, 0, 0]
- expected / tolerance: Vitest removable = 4.0 s (3.6-4.4)
- values:

```json
{
 "isolated_walls": [
  6.32648147499998,
  6.274989927999968,
  6.3236608760000195
 ],
 "noiso_walls": [
  1.6573147159999735,
  1.6561556330000258,
  1.6591098480000142
 ],
 "removable_median": 4.666346160000046
}
```

### attempt 2: FAIL

- machine: Intel(R) Xeon(R) Processor @ 2.10GHz, 4 vCPU, MemTotal 16473316 kB, host vm, boot e06ca483-c88f-424f-9a23-8f07b7f2e7c6; commit 028dfbf65a8e; engine not used
- tool versions: runner 3.2.7, toolchain {"node": "v22.23.5"}
- command `noiso-d1000` (env LM_DELAY_MS per tag): `/home/user/fenvix-engine-cli/harness/light_measure/fixtures/f5_vitest/node_modules/.bin/vitest run --no-file-parallelism --no-isolate --config /home/user/fenvix-engine-cli/harness/light_measure/vitest_config.mjs --reporter=default --reporter=/home/user/fenvix-engine-cli/harness/light_measure/vitest_reporter.mjs`; exits [0, 0, 0]
- command `serial-d1000` (env LM_DELAY_MS per tag): `/home/user/fenvix-engine-cli/harness/light_measure/fixtures/f5_vitest/node_modules/.bin/vitest run --no-file-parallelism --isolate --config /home/user/fenvix-engine-cli/harness/light_measure/vitest_config.mjs --reporter=default --reporter=/home/user/fenvix-engine-cli/harness/light_measure/vitest_reporter.mjs`; exits [0, 0, 0]
- expected / tolerance: Vitest removable = 4.0 s (3.6-4.4)
- values:

```json
{
 "isolated_walls": [
  6.271638641999971,
  6.380109916999913,
  6.427190239999959
 ],
 "noiso_walls": [
  1.6589342190000025,
  1.6563700809999773,
  1.656209878000027
 ],
 "removable_median": 4.723739835999936
}
```

### attempt 3: FAIL

- machine: Intel(R) Xeon(R) Processor @ 2.10GHz, 4 vCPU, MemTotal 16473316 kB, host vm, boot e06ca483-c88f-424f-9a23-8f07b7f2e7c6; commit 028dfbf65a8e; engine not used
- tool versions: runner 3.2.7, toolchain {"node": "v22.23.5"}
- command `noiso-d1000` (env LM_DELAY_MS per tag): `/home/user/fenvix-engine-cli/harness/light_measure/fixtures/f5_vitest/node_modules/.bin/vitest run --no-file-parallelism --no-isolate --config /home/user/fenvix-engine-cli/harness/light_measure/vitest_config.mjs --reporter=default --reporter=/home/user/fenvix-engine-cli/harness/light_measure/vitest_reporter.mjs`; exits [0, 0, 0]
- command `serial-d1000` (env LM_DELAY_MS per tag): `/home/user/fenvix-engine-cli/harness/light_measure/fixtures/f5_vitest/node_modules/.bin/vitest run --no-file-parallelism --isolate --config /home/user/fenvix-engine-cli/harness/light_measure/vitest_config.mjs --reporter=default --reporter=/home/user/fenvix-engine-cli/harness/light_measure/vitest_reporter.mjs`; exits [0, 0, 0]
- expected / tolerance: Vitest removable = 4.0 s (3.6-4.4)
- values:

```json
{
 "isolated_walls": [
  6.424285690000033,
  6.324140754000041,
  6.428818627000055
 ],
 "noiso_walls": [
  1.706666197000004,
  1.708538540999939,
  1.7068811660000165
 ],
 "removable_median": 4.717404524000017
}
```

### attempt 4: PASS

- machine: Intel(R) Xeon(R) Processor @ 2.10GHz, 4 vCPU, MemTotal 16473216 kB, host vm, boot bc598c49-7434-492e-8a4d-998fe6f99958; commit c3fd74317bbf; engine not used
- tool versions: runner 3.2.7, toolchain {"node": "v22.23.5"}
- command `noiso-d0` (env LM_DELAY_MS per tag): `/home/user/fenvix-engine-cli/harness/light_measure/fixtures/f5_vitest/node_modules/.bin/vitest run --no-file-parallelism --no-isolate --config /home/user/fenvix-engine-cli/harness/light_measure/vitest_config.mjs --reporter=default --reporter=/home/user/fenvix-engine-cli/harness/light_measure/vitest_reporter.mjs`; exits [0, 0, 0]
- command `noiso-d1000` (env LM_DELAY_MS per tag): `/home/user/fenvix-engine-cli/harness/light_measure/fixtures/f5_vitest/node_modules/.bin/vitest run --no-file-parallelism --no-isolate --config /home/user/fenvix-engine-cli/harness/light_measure/vitest_config.mjs --reporter=default --reporter=/home/user/fenvix-engine-cli/harness/light_measure/vitest_reporter.mjs`; exits [0, 0, 0]
- command `serial-d0` (env LM_DELAY_MS per tag): `/home/user/fenvix-engine-cli/harness/light_measure/fixtures/f5_vitest/node_modules/.bin/vitest run --no-file-parallelism --isolate --config /home/user/fenvix-engine-cli/harness/light_measure/vitest_config.mjs --reporter=default --reporter=/home/user/fenvix-engine-cli/harness/light_measure/vitest_reporter.mjs`; exits [0, 0, 0]
- command `serial-d1000` (env LM_DELAY_MS per tag): `/home/user/fenvix-engine-cli/harness/light_measure/fixtures/f5_vitest/node_modules/.bin/vitest run --no-file-parallelism --isolate --config /home/user/fenvix-engine-cli/harness/light_measure/vitest_config.mjs --reporter=default --reporter=/home/user/fenvix-engine-cli/harness/light_measure/vitest_reporter.mjs`; exits [0, 0, 0]
- expected / tolerance: amendment A1 (coordinator, 2026-12-01): removable(1000) - removable(0) = 4.0 s (3.6-4.4)
- values:

```json
{
 "isolated_walls_d0": [
  1.4557603429999944,
  1.4053535989999943,
  1.4084534450000064
 ],
 "isolated_walls_d1000": [
  7.684980292000006,
  6.478041813999994,
  6.379174718000002
 ],
 "noiso_walls_d0": [
  0.6528279970000028,
  0.7034258929999879,
  0.7036447799999905
 ],
 "noiso_walls_d1000": [
  1.7076014499999985,
  1.8087657020000023,
  1.7579127019999987
 ],
 "removable_d0": 0.7050275520000184,
 "removable_d1000": 4.720129111999995,
 "removable_delta": 4.015101559999977
}
```

