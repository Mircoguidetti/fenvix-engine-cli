# PREREG — live step 3 (database), Part A-D rules

Written before any run, 2026-11-30, on branch `claude/db-step3` from `claude/release-1` `028dfbf6`.
Source spec: brain `Mircoguidetti/new-brain` `main` @ `19af771`,
`gstack/projects/Mircoguidetti-fenvix-engine-cli/specs/20261130-db-step3.md`.
The rules below are copied verbatim from that spec (Part A steps 2-6, Part B, Part C rule E3, Merge rule).

## Machine (MEASURED on this session's container, 2026-11-30)
- CPU: Intel(R) Xeon(R) Processor, vCPU: 4, RAM: 15 GiB, OS: Ubuntu 24.04.5 LTS
- Docker: 29.9.3 (server running, `docker run postgres:16` answered `SELECT version()`). Docker is available, so Part C measures both ways (a) and (b).
- Python 3.13.18, Node v22.23.5, Go go1.24.7
- This container is the "separate machine" of E2.

## Rules (verbatim)

### Part A: the 20 suites, serial vs plain parallel (no engine)
1. Branch `claude/db-step3` from `claude/release-1` `028dfbf6`. Folder `harness/db_step3/`. First commit:
   `PREREG.md` with the rules below copied verbatim, before any run.
2. This session's container is the "separate machine" of E2. Docker: check `docker version`; if missing, install
   Docker Engine (apt) and record the version. If Docker cannot run here (no privileges), do not stop: start Postgres
   for Part A from packages (`apt install postgresql-<major>` from the distribution or from apt.postgresql.org, matching
   the job's image major version; if that major cannot be installed, the nearest available major, recorded in
   PREREG.md; one cluster per repository via `pg_ctlcluster`), record "no docker" in PREREG.md, and Part C measures way (a) only.
3. For each of the 20 rows: clone today's default-branch head and record the SHA. Job: the workflow job that runs the
   test command and declares Postgres (the report's runner line, `harness/db_copies_read/REPORT.md` section 3); with a
   matrix, the first matrix entry. Reproduce its test step: the same services (Postgres via `docker run` with the image
   and env from `services:`, or the packaged cluster of step 2), the same env, the same install and migration
   commands, the same test command. A step that needs a repository secret, a repository that does not install, or a
   serial run that fails for setup reasons after 2 attempts is `does_not_run`, with the failing line.
4. Runs per repository (E1, verbatim): 3 serial runs, then 3 plain-parallel runs. Serial = pytest without `-n`
   (`-p no:xdist` if installed), Django `manage.py test --parallel 1`, Jest `--runInBand`, Mocha without `--parallel`,
   Go `go test -p 1`. Plain parallel = pytest-xdist `-n 4` (install `pytest-xdist` if absent, record the version),
   Django `--parallel 4`, Jest `--maxWorkers=4`, Mocha `--parallel --jobs 4`, Go `go test -p 4`. No engine. Timeouts:
   each serial run 180 minutes; each parallel run 3x the median of the serial runs. Per-test outcomes captured as
   JUnit XML (pytest `--junitxml`, Django via `unittest-xml-reporting` or `--junitxml` under pytest-django when the
   repository uses it, Jest `jest-junit`, Mocha `--reporter mocha-junit-reporter`, Go `go test -json`), converted to
   `runs/<repo>/<run>.json` = `{"run": "serial-1", "wall_s": float, "exit": int, "tests": {"<id>": "passed|failed|skipped|error"}}`.
   Repositories run one at a time; after each repository commit its files (resume point: a repository with all 6 run
   files is skipped on restart). Expected machine time is about 60 hours (ESTIMATED from the medians); report progress
   every 5 repositories.
5. Verdict per repository (E1, verbatim): **broken** = at least one test that passes in all 3 serial runs and fails in at
   least one parallel run, or a parallel run that does not finish within 3x the serial median. Tests not passing in all
   3 serial runs are `serial_unstable`, listed, not counted. Other outcomes: `parallel_ok`, `does_not_run`.
6. Output `harness/db_step3/A-REPORT.md`, line 1 exactly `A: <broken> broken, <parallel_ok> parallel_ok, <does_not_run>
   does_not_run of 20`, then a table per repository (runner, SHA, serial median minutes, parallel median minutes,
   verdict, first breaking test with its error line). Every number labelled MEASURED with the machine (CPU model, vCPU
   count). Message the coordinator after Part A.

### Part B: pick the 3 Postgres projects (CEO N3)
1. Candidates: rows with Postgres in `services:` or a Postgres `DATABASE_URL`, status not `does_not_run`, and a runner
   the engine supports with proof in Part D: pytest (a Django project counts only if its tests run under pytest-django;
   zmadon8/Quill runs `manage.py test`, so it is excluded) or Jest.
   Mocha and Go are excluded (no proof for them, plan L3x). Both `broken` and `parallel_ok` rows are candidates.
2. Pick rule (before looking at Part C numbers): at least 1 Node project if any qualifies (today only LaunchStack/Jest
   can), the rest pytest; order by serial median, longest first; take 3.
3. If fewer than 3 qualify: write our own small SaaS with Postgres in `harness/db_step3/own-app/` (Node 22, Express,
   `pg`, Vitest; 6 tables, migrations, at least 300 tests that each read and write the database, serial run at least
   5 minutes on this machine), marked in every report as "our own app, not a customer". Build only as many as missing.
4. Output `B-PICKS.md` with the rule applied, the 3 picks and why each other row was excluded.

### Part C: per-lane setup cost (harness only, no engine code)
1. For each pick, script in `harness/db_step3/setup_cost.py`: prepare the database once exactly as the job does (its
   migrations and seed command) on one Postgres server; stop it; byte-copy its data directory to N = 2 and 4 lanes;
   start N servers on any free ports (harness code); measure wall time of each step (prepare, copy, start) over 3 rounds.
2. Two ways for the N servers, both measured: (a) one `postgres` process per lane from the same image's binaries
   inside one container, (b) one container per lane. Same Postgres major version as the job's image (or the major recorded in PREREG.md).
3. Report `C-SETUP.md`: per pick, per N, per way: median seconds of each step, and the setup as a share of the serial
   median. Labelled MEASURED with the machine.
4. Rule (E3, verbatim): the setup time is added to the run and must fit the verdict bounds: the full engine run with
   per-lane databases at least 2x faster than serial and at most 1.3x plain parallel (where plain parallel works). The
   way (a) or (b) used in Part D is the one with the lower median total on the 3 picks; a tie, or no Docker, goes to
   (a). If no way fits the bounds for a pick, write it in C-SETUP.md with the numbers and continue to Part D.

### Part D: build per-lane Postgres copies in the engine (design 26 Nov, approach B)
1. Behaviour (design, verbatim premises): the customer changes no code; the engine prepares once, copies, starts N
   servers, and gives each lane its server's address through `DATABASE_URL`, `PGHOST`, `PGPORT`, `PGDATABASE`; proof
   stays mandatory: a lane that connects to another lane's port, the original service or an unknown database port is a
   shared-service hazard and goes "not proven, re-run serially"; every copy starts byte-identical; when the engine
   cannot tell how the suite connects (address not in variables, hard-coded address, unknown database engine,
   preparation failed) it runs serially as today and says why.
2. Inputs (decided here, no workflow parsing in the engine in this session): the engine is told by flags and reads the
   rest from the job environment. Lane servers: the engine creates lane 0's server itself with `initdb` from the
   binaries (way a) or a container from `--det-db-image` (way b), as superuser `postgres` (`-A md5`), then `CREATE ROLE <job user> LOGIN PASSWORD <job password>` when the job's user
   differs, creates
   the database named in `DATABASE_URL`/`PGDATABASE`, runs the prepare command against it, stops it and byte-copies its
   data directory to the other lanes. The job's own Postgres service is used only to read `SHOW server_version`.
   Flags: `--det-db=postgres` turns the feature on; `--det-db-prepare="<command>"` is the
   job's migration/seed command, run once against lane 0's server. Connection: from `DATABASE_URL`, or from `PGHOST`,
   `PGPORT`, `PGUSER`, `PGPASSWORD`, `PGDATABASE`. Binaries (way a): `pg_ctl` and `initdb` from `PG_BIN` or `PATH`, same
   major version as the server the job connects to (`SHOW server_version`), else fallback. Image (way b, only if Docker
   runs): `--det-db-image=<image>`. Lane ports: free ports chosen by the operating system, never fixed. Fallback reason
   strings (printed and written in the proof header `db_lanes`): `db: no address in DATABASE_URL or PG* variables`,
   `db: address not reachable`, `db: prepare command failed (exit N)`, `db: no postgres binaries of major M`,
   `db: server is not PostgreSQL`, `db: hard-coded address found (<file:line>)`. Filling these flags from the
   customer's workflow is the runner's job and out of scope here.
3. Where: Node lanes (`node/src/parallel.js` and the Vitest/Jest shells) and pytest under xdist (`python/detpy/xdist.py`,
   `crates/detpy-py/src/parallel.rs`); the shared-service key already distinguishes ports. The Docker/process choice
   from Part C. Postgres only (MySQL, Redis later: out of scope).
4. Test-first: write each test failing first, then the code. Required tests: (a) a forced cross-lane connection fixture
   is caught as a hazard and the run goes serial; (b) hard-coded address fixture: serial with the reason printed;
   (c) two lanes write the same row id in their own copies: both pass, verify identical to serial; (d) preparation
   failure: serial, reason printed, exit code unchanged; (e) the Node and the pytest path each on one fixture repo.
5. Acceptance on the 3 picks: results proven identical to serial; zero shared-service re-runs caused by the database;
   wall time within the verdict bounds of E3 (setup included). Report `D-REPORT.md` with the table per pick.

## Merge rule (E5)
## Merge rule (E5)
Before any merge request: merge the latest `claude/release-1` into `claude/db-step3`, re-run the full Node and Python
suites and the Part D acceptance; if P3 has adopted a clock option meanwhile, say so and re-run. Nothing is merged
without the founder's typed authorization in this session's chat.


## The 20 repositories (from `harness/db_copies_read/REPORT.md` section 3, branch `claude/db-copies-read` `82fe1c2d`)

1. https://github.com/abhinavrathee/RetryRail — pytest — DECLARED median job 29.5 min (read report)
2. https://github.com/Ashfaque386/TradingOS-2.0 — pytest — DECLARED median job 24.9 min (read report)
3. https://github.com/bertalan/mpmv — pytest — DECLARED median job 29.9 min (read report)
4. https://github.com/brunolnetto/sose — pytest — DECLARED median job 13.0 min (read report)
5. https://github.com/delentia-labs/Delentia-OS — pytest — DECLARED median job 115.3 min (read report)
6. https://github.com/Deodat-Lawson/LaunchStack — jest — DECLARED median job 11.2 min (read report)
7. https://github.com/eddiezgq/freecad-ai-parts — pytest — DECLARED median job 59.6 min (read report)
8. https://github.com/elavoaiservice/alphagasiq — pytest — DECLARED median job 11.9 min (read report)
9. https://github.com/GetStream/Agents — go — DECLARED median job 13.0 min (read report)
10. https://github.com/kutschersteffen-cmd/Agentic-Research-Pipeline — pytest — DECLARED median job 42.5 min (read report)
11. https://github.com/MadeByGFK/StackSift — pytest — DECLARED median job 11.4 min (read report)
12. https://github.com/mudassir709/Football-AI-tactical-Analyst — pytest — DECLARED median job 10.5 min (read report)
13. https://github.com/nikhilvdev/healix — pytest — DECLARED median job 14.2 min (read report)
14. https://github.com/penghaibin9/saas — pytest — DECLARED median job 25.1 min (read report)
15. https://github.com/smartcontractkit/chainlink-aptos — go — DECLARED median job 11.1 min (read report)
16. https://github.com/SR2501/hoops-gm — pytest — DECLARED median job 23.0 min (read report)
17. https://github.com/tina4stack/tina4-python — pytest — DECLARED median job 17.6 min (read report)
18. https://github.com/trustedoss/trusca — pytest — DECLARED median job 12.0 min (read report)
19. https://github.com/XChain-Platform/xchain-indexer — mocha — DECLARED median job 10.2 min (read report)
20. https://github.com/zmadon8/Quill — django — DECLARED median job 32.3 min (read report)

## Session decisions fixed before any run
- Postgres for Part A comes from `docker run` with the image and env of the job's `services:` block (Docker works here).
- "Clone today's default-branch head": `git clone --depth 1` of the default branch on the day of the run; SHA recorded per repo.
- Run order: the table order above. Evidence: `runs/<owner>__<repo>/<run>.json`, raw logs `runs/<owner>__<repo>/<run>.log` (truncated to the last 2000 lines).
- Postgres is recreated fresh (new container) before every run, then the job's migration steps are re-run, so each run starts from the same state.
- A test id is `<classname>::<name>` from JUnit XML (Go: `<package>::<Test>`).
