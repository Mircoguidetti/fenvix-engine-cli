RECEIPT: partly built (PR comment with the reused count and a receipts link is on fenvix-app main; per-test receipts never reach the App from main: the sender is only on branch claude/red-check-c1 in both repositories, not merged); CACHE-WRITE: built and merged; DEPLOYED: UNKNOWN

# PR receipt check (spec `20261130-pr-receipt-check.md`, read-only)

Session date 2026-11-30. Inventory row 19: "PR receipt: cache on the default branch plus a PR comment 'N tests reused,
with receipts'; PR and fork runs read-only (no cache poisoning)". A receipt is, per reused test, the proof link or
proof id that shows why it was not run.

Read at:
- fenvix-app `origin/main` = `1542d564ddc6c1deb2522d585b999e098506954a` (2026-11-28), full clone, 81 remote branches.
- fenvix-engine-cli `claude/release-1` = `028dfbf65a8e65f18731ec7e234d77cbc7e4e73f`, full history (unshallowed), 138 remote branches.

Evidence kind per row: **code** = read in code at the commit above; **git** = seen in git history; **ran** = command run
in this session. Labels: MEASURED (seen here), DECLARED (someone else's written claim), UNKNOWN.

Nothing was changed outside `harness/pr_receipt_check/`. No push to fenvix-app, no merge, no deploy, no PR comment.

## a. PR comment "N tests reused, with receipts" — partly built

| # | Claim | Evidence | Kind | Label |
|---|---|---|---|---|
| a1 | The App writes ONE PR comment per pull request, updated in place (marker `<!-- fenvix:run-summary -->`), when the project's `comment_on_pull_requests` is on. | fenvix-app main `github-app/src/results/render.ts:6` (marker), `:134` `prComment()`; `github-app/src/service.ts:1443-1444` (setting), `:1521-1524` (call), `:1615-1628` `upsertComment` (GET/PATCH/POST `issues/{n}/comments`) | code | MEASURED |
| a2 | The comment states the reused count: title "`N of M tests skipped with proof`" and table row "Skipped with proof \| **N** ([receipts](url))". | `render.ts:58` (title), `:67` and `:73` (row and receipts link) | code | MEASURED |
| a3 | Merged to main: commit `2ef4b5b` (2026-11-18, "run results (check run, PR comment updated in place)"), ancestor of main. | `git merge-base --is-ancestor 2ef4b5b origin/main` → yes | git, ran | MEASURED |
| a4 | The receipts link is `receipts_url` from the runner's summary POST, else the dashboard run page. | `service.ts:1501` `receiptsUrl: sumRow?.receipts_url ?? dashboardRunUrl`; `github-app/src/app.ts:132-135` (optional https field) | code | MEASURED |
| a5 | On main the machine never sends `receiptsUrl`: the poster sends only `repositoryId, runId, runAttempt, runnerName, summary`. So the link is always the dashboard run page. | `infra/github-app/lib/runner/files/fenvix-summary-poster:32-36` | code | MEASURED |
| a6 | Per-test receipts are stored only from `POST /v1/runner/results` chunks (`ci_skip_receipts`), and the dashboard serves them (`/receipts/{receiptId}`). | `github-app/src/results/apply.ts:178-192`; `github-app/src/app.ts:194`; `github-app/src/api/data.ts:335`; `src/api/schema.d.ts:557` | code | MEASURED |
| a7 | No sender of `/v1/runner/results` on fenvix-app main's runner files, nor on engine `028dfbf6`. So on main the dashboard page the comment links to has no per-test receipts. | `git grep -c 'v1/runner/results' origin/main -- infra/github-app/lib/runner/files` → no output, rc=1; `git grep -c 'v1/runner/results' 028dfbf6` (engine) → no output, rc=1 | ran | MEASURED |
| a8 | The sender exists only on branches, not merged: app `b388dba` "C1 sending: per-test result chunks spooled before the summary and posted first" is on `claude/red-check-c1` and `claude/red-check-c4` only (`git branch -r --contains b388dba`; `--is-ancestor` main → no). Engine side: `runner/fenvix-run:254` on `origin/claude/red-check-c1` (`6c09cabd5`, 2026-11-24) writes `results/chunk-<n>.json` with receipts (`receipt_of` `:391`); `--is-ancestor` of `claude/release-1` → no. | as cited | git, ran | MEASURED |
| a9 | The engine itself produces per-test receipts locally (`.detjs/receipts.jsonl`, each with a human `why`) and pushes a receipts document to the shared cache service, linked to the run. It never posts to GitHub. | engine `028dfbf6` `node/src/cache/proof.js:273`, `:576`, `:766-770`; `node/src/cache/remote.js:505-515` (`POST runs` with `receipts: rid`); `git grep` for `issues/.*/comments`, `pull_request` in `node/src` → no match | code, ran | MEASURED |
| a10 | Earlier audit says the same: "nothing sends per-test results, receipts ... the endpoint has no client in any repository" (G-0201, G-0594) and the landing's "Skip receipts: Today" is false (G-1794). Dated 2026-11-20, before C1. | engine `origin/claude/gap-audit` `sessions/2026-11-20-gap-audit/REPORT.md:564`, `:957`, `:2157` | git | DECLARED |
| a11 | An older combined PR comment (`6da5aab`, "Service back-end (P-048) ... combined PR comment") is on `claude/service-backend` only, not main. Not read further. | `git branch -r --contains 6da5aab` | git, ran | MEASURED |

What is missing for row 19 (a): the per-test receipts from the runner to the App (`claude/red-check-c1` in both
repositories, unmerged), and the runner sending a `receiptsUrl` (no sender on main). The comment wording says
"skipped with proof", not "tests reused, with receipts".

## b. Default branch writes the shared cache; PR and fork runs read only — built and merged

| # | Claim | Evidence | Kind | Label |
|---|---|---|---|---|
| b1 | A job is `trusted` only for events push / schedule / workflow_dispatch / merge_group, on the repository's default branch, from the repository itself (not a fork). | fenvix-app main `github-app/src/service.ts:890-892` (per-job machine), `:1026-1028` (side-by-side machine) | code | MEASURED |
| b2 | The job's cache token is signed with `write: trusted`; access `"write"` only when trusted, else `"read"`. | `service.ts:941-944`, `:1029`, `:1044`; `github-app/src/runners/credentials.ts:83-86` (`w` in the token) | code | MEASURED |
| b3 | Skip (re-run) machines always get read access. | `service.ts:1093` `cacheAccess: "read"` | code | MEASURED |
| b4 | Warm-up machines get write tokens; a warm-up runs the default branch's commit only. | `github-app/src/warmup/warmups.ts:529`; header comment of the same file (warm-up "for the default branch's commit") | code | MEASURED |
| b5 | The cache service refuses writes with a read-only token (403 "read-only token"). Same check in the engine's service. | fenvix-app main `infra/github-app/lib/cache/cache_service.py:274-285` (vendored byte-for-byte from engine `f67be4a3`, `infra/github-app/lib/cache/PROVENANCE.md`); engine `028dfbf6` `python/detpy/cache_service.py:284` | code | MEASURED |
| b6 | The engine client always tries to push; a refused write is recorded in its stats and never fails the run. Enforcement is the server's token check, not the client. | engine `028dfbf6` `node/src/cache/remote.js:17`, `:450-517` (`catch (e) { this.fail('push', e) }`) | code | MEASURED |
| b7 | Fork pull requests are not run at all by the onboarded workflow (`FORK_GUARD`). | fenvix-app main `github-app/src/onboarding/workflow.ts:270`, `:537`; `github-app/src/onboarding/onboard.ts:182` | code | MEASURED |
| b8 | Merged: `e2cd1c7` (2026-11-18, "... shared cache service ... write token only for trusted refs") is an ancestor of main. | `git merge-base --is-ancestor e2cd1c7 origin/main` → yes | git, ran | MEASURED |
| b9 | Not run: no live test that a PR job's write is refused. | — | — | UNKNOWN |

## c. Deployed — UNKNOWN

| # | Claim | Evidence | Kind | Label |
|---|---|---|---|---|
| c1 | fenvix-app deploys on every push to main (`deploy.yml`: `on: push: branches: [main]`, deploy job `if: github.ref == 'refs/heads/main'`); added `7b1bb75` (2026-11-19), after `2ef4b5b` and `e2cd1c7`. | fenvix-app main `.github/workflows/deploy.yml` (header and `on:`) ; `git log --diff-filter=A -- .github/workflows/deploy.yml` | code, git | MEASURED |
| c2 | Whether any deploy run of main succeeded: not readable. `gh api repos/Mircoguidetti/fenvix-app/actions/workflows/deploy.yml/runs?branch=main` → HTTP 403 "GitHub access to this repository is not enabled for this session" (the repository was readable over git only; attaching it with push credentials for the Actions API was not done, the spec asks for read access). | command run | ran | UNKNOWN |
| c3 | fenvix-app has no tags. Engine `028dfbf6` is in no tag (`git tag --contains 028dfbf6` → empty); latest engine tag `engine-0.1.0-r211.e904824` (2026-11-21). The App pins engine `f67be4a3` for the runners and cache service (`infra/github-app/cdk.json:65`). | commands run; file | ran, code | MEASURED |
| c4 | The live inventory says App branch work (rows 26-27) is not in main and "the production-deploy decision 'not yet asked'". | brain `gstack/projects/Mircoguidetti-new-brain/main-ceo-review-live-scope-inventory-20261127.md:39`, `:142` | — | DECLARED |

## Workflows and other repositories named (unread)

- fenvix-app `.github/workflows/`: `deploy.yml`, `test.yml`. Actions used: `actions/checkout@3d3c42e5…` (v7.0.1),
  `actions/setup-node@949feb24…` (v7.1.0), `aws-actions/configure-aws-credentials@e1253824…` (v6.3.0), and the local
  `./.github/workflows/test.yml`. None of them posts a PR comment as far as read (none has `pull-requests: write`
  read here); the actions' own code was not read. The PR comment is posted by the GitHub App backend, not by a workflow.
- Named repositories not read: `Mircoguidetti/fenvix-landing` (security page, G-1794, DECLARED only).

## Git history commands (ran; full output in this directory)

| Repository | Command | Result |
|---|---|---|
| engine | `git log --all -S receipt --oneline` | rc=0, 431 commits → `engine-log-S-receipt.txt` |
| engine | `git log --all -G 'tests? reused' --oneline` | rc=0, 49 commits → `engine-log-G-tests-reused.txt` |
| fenvix-app | `git log --all -S receipt --oneline` | rc=0, 44 commits → `app-log-S-receipt.txt` |
| fenvix-app | `git log --all -G 'tests? reused' --oneline` | rc=0, 1 commit (`b031b6c`) → `app-log-G-tests-reused.txt` |

None of the engine commits matching these searches touches a GitHub PR comment (engine code has no
`issues/{n}/comments` call at `028dfbf6`). In fenvix-app the PR-comment commits are `2ef4b5b`, `f6ad430` (main) and
`6da5aab` (`claude/service-backend`).
