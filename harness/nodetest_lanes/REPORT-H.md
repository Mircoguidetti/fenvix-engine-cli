PARTIAL: H-5 is UNKNOWN (GitHub API refused for fenvix-app); serial reference measured; lane job harness built and running, no lane job result yet.

# Block H: node:test lanes on fenvix-app (prototype, H-7)

Branch `claude/block-h`. Machine for every MEASURED number: this container, Intel(R) Xeon(R) Processor @ 2.30GHz,
4 vCPU, 16473424 kB, boot 19e20765-0cfa-46ec-9071-556a7eca9730, Node v22.23.5, Docker 29.9.3, bpftrace 0.20.2; engine
built from `claude/exam-machine` 04044102 (`node node/scripts/build.js`, release). App: `Mircoguidetti/fenvix-app@1542d564ddc6`.

## Inputs I could not read

- The card (new-brain `gstack/projects/Mircoguidetti-new-brain/main-eng-review-block-h-card-20261205.md`): UNREADABLE.
  `git clone https://github.com/Mircoguidetti/new-brain` -> `fatal: could not read Username for 'https://github.com':
  terminal prompts disabled`; attaching the repository to this session (`add_repo`) was denied by the session's
  permission check ("[Unauthorized Access]"). I worked from the decisions as the work order restates them (H-1, H-2,
  H-3, H-4, H-5, H-7). H-6 is not restated there: not applied.

## 1. H-5 first probe: fenvix-app's GitHub job time

UNKNOWN. `GET https://api.github.com/repos/Mircoguidetti/fenvix-app/actions/workflows/test.yml/runs?status=success&per_page=10`
-> HTTP 403 from the session's proxy: "GitHub access to this repository is not enabled for this session ...";
`gh api` the same; attaching the repository with API access (`add_repo`, access push) was denied by the session's
permission check ("[Unauthorized Access]"). light-measure has it as UNKNOWN too (G missing).

## 2. Serial reference (this machine)

`harness/nodetest_lanes/serial.sh`: light-measure's clean-up and the workflow's "Databases for the tests" step, then the
job's commands in the workflow's order, each `node --test` call with light-measure's pinned serial command (A2 point 2:
`--test-concurrency=1`, the workflow's isolation, light-measure's reporter). 3 runs, every command exit 0; 787 tests,
all passed (s1 237, s2 224, s3 144, s4 91, s5 91; same counts as light-measure) and test:rls's 10 checks passed.
Raw: `results/serial-{1,2,3}/`.

| run | database step to last command, s (MEASURED) |
|---|---|
| serial-1 | 198.7 (ran while the engine was compiling: not used for time) |
| serial-2 | 203.0 |
| serial-3 | 201.0 |
