# Python parallel with proof, Part A: preregistration

Spec: brain `gstack/projects/Mircoguidetti-fenvix-engine-cli/specs/20261130-python-step2.md` (Part A). Committed as
the first commit of `harness/python_parallel/`, before the pool query and before any run. Where this file and the spec
differ, the spec governs. Later amendments are appended as dated sections at the end, never edited in place.

## 1. Branch, engine, machine

- Branch `claude/python-parallel` from `claude/release-1` = `028dfbf65a8e65f18731ec7e234d77cbc7e4e73f`.
- Engine under test: that commit. A wheel `maturin build --release` from it is installed (`--no-deps`) into every pool
  repository's virtual environment; its sha256 is recorded in `A-REPORT.md` and in every result row's `engine`.
- Machine: this session's container. 4 vCPU `Intel(R) Xeon(R) Processor @ 2.10GHz`, 15 GiB RAM, kernel
  6.18.44-fc-v880, `host` = `vm`, `boot_id` recorded per row (a different boot id is a different container).
  Python 3.13 (uv-managed venvs). Every number of Part A is MEASURED on this machine.
- Timed runs are made one at a time, with nothing else of this session running (no suite, build or install in
  parallel). Pool selection (queries, clones, installs) may overlap other work; timing never does.

## 2. Pool rule (spec, verbatim in substance)

Query, pages 1-3, raw responses saved under `pool/` before any repository is looked at:

```
gh api -X GET search/repositories -f q='language:Python stars:>=50 pushed:>=2026-10-01 archived:false fork:false' \
  -f sort=stars -f order=desc -f per_page=100 -f page=N
```

Walk the results in that order. Keep a repository when **one** workflow file under `.github/workflows/` runs `pytest`
(the word `pytest` appears in it) and that same file contains none of `postgres`, `mysql`, `redis`, `mongo`,
`services:` (case-insensitive). Repositories already using pytest-xdist are allowed. Then it must install, and its
first serial run must take 3-60 minutes on this machine. Stop at the first 5 that pass. Every skip goes to
`pool/skips.csv` with its reason (`no_workflow_with_pytest`, `db_service:<word>`, `install_failed:<step>`,
`collect_failed`, `serial_too_short:<s>`, `serial_too_long:<s>`, `not_python_tests`, `clone_failed`, ...). If pages 1-3
give fewer than 5, continue with pages 4-10; if still fewer, report m < 5 and go on with m. Database-bound repositories
are never kept (Database session's).

Commit measured: the default branch head at clone time (`git clone --depth 1`), recorded per repository.

## 3. Install rule (fixed before any clone)

Per repository, a fresh venv outside the checkout (`uv venv -p 3.13 /root/pp/venv/<name>`), then in this order, each step only when it applies:

1. `uv pip install -e .` when there is a `pyproject.toml`, `setup.py` or `setup.cfg` at the root, with the first
   existing extra among `test`, `tests`, `testing`, `dev` (`-e '.[test]'`); without one, plain `-e .`.
2. PEP 735 dependency groups: the first existing among `test`, `tests`, `testing`, `dev` (`uv pip install --group`).
3. Requirement files at the root or under `requirements/`, the first match of: `requirements-test*.txt`,
   `test-requirements*.txt`, `requirements_test*.txt`, `requirements-dev*.txt`, `requirements/test*.txt`,
   `requirements/dev*.txt`, `dev-requirements*.txt`; then `requirements.txt` if present.
4. `pytest pytest-xdist` (kept when already pinned by the project), then the engine wheel (`--no-deps`).

The repository installs when every applicable step exits 0 and `python -m pytest --collect-only -q` exits 0 with at
least one test. No source edits, no test deselection, no extra plugins beyond step 4. Environment for every run:
the venv's `bin` first on `PATH`, `CI=true`, `PYTHONDONTWRITEBYTECODE` unset, `HOME` a per-repository directory,
working directory the repository root.

## 4. Runs (spec: 3 serial, 3 plain `-n 4`, 3 engine `--det -n 4`)

Common arguments for every arm: `python -m pytest -q -p no:cacheprovider --junitxml=<run>.xml` (per-test outcomes).

| arm | extra arguments | timeout |
|---|---|---|
| serial | `-n 0` (pytest-xdist is installed in every venv; `-n 0` keeps a project's own `addopts = -n ...` from distributing) | 90 min |
| plain | `-n 4` | 3 x serial median |
| engine | `--det -n 4 --det-trace=<run>.jsonl` | 3 x serial median |

Order per repository: `S1` (also the pool's 3-60 min check), then `P1 E1 S2 P2 E2 S3 P3 E3`. One repository at a time.
`.detpy/` is removed before every engine run and the repository's working tree is reset (`git clean -fdxq`: files
created by the runs are removed) before every run. Wall time = `time.perf_counter()` around the
subprocess. A timed-out run is recorded as `timeout` and counts with its timeout value in the median (reported).

After the 9 timed runs, untimed: one `pytest --det -p no:cacheprovider --det-trace=serial-det.jsonl` (serial under the
engine), then `fenvix verify serial-det.jsonl E1.jsonl` (and E2, E3). Its output gives the NOT PROVEN count and
reasons per engine run. If `fenvix verify` does not accept the traces, that is recorded as a finding (B0 row).

## 5. What is reported (`A-REPORT.md`)

- Line 1 exactly `A: <n> of <m> meet both bounds`. Bounds (verdict bounds): engine median at least 2x faster than
  serial median (`serial/engine >= 2.0`) and engine median at most 1.3x plain median (`engine/plain <= 1.3`).
- Per repository: serial, plain, engine medians (s); `engine/serial` and `engine/plain` ratios; exit codes.
- Tests whose outcome differs from serial: a test's serial outcome is the outcome of S1-S3 when all three agree
  (otherwise it is listed as serial-unstable and not counted as a difference); a difference is any engine run whose
  outcome for that test is another one (missing from the engine run counts as `missing`). Plain-arm differences are
  reported the same way, separately.
- NOT PROVEN count and reasons (from `fenvix verify`), hazards the engine reports, and any engine error.
- Every number labelled MEASURED (with this machine) / ESTIMATED / DECLARED / UNKNOWN.

## 6. Not changed

No engine code changes in Part A. Harness files only under `harness/python_parallel/`.

## Amendment 2026-11-30 (before any install or timed run)

- Stage 1 reads workflow files with a shallow sparse `git clone` instead of `gh api`: this session's `gh api` reaches
  only attached repositories (every call answered "GitHub access to this repository is not enabled"; first attempt
  discarded, `pool/skips.csv` rewritten). The rule itself is unchanged: the word `pytest` in the file, none of the five
  words in the same file, files read in name order, the first passing file is recorded.
- Install steps time out at 30 minutes each (`install_failed:<step>:timeout`); `--collect-only` at 30 minutes.
- Installs may run while other work runs (not timed). `S1` and every timed run wait for a quiet machine (section 1).
