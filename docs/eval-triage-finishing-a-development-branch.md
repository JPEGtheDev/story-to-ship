---
title: "Rule Triage of the finishing-a-development-branch Skill"
description: "Every rule of the finishing-a-development-branch skill placed in one triage bucket and one result bin, with the approved Antigravity (agy) execution setup and zero-spend deterministic case mapping."
domain: testing
subdomain: evals
tags: [testing, evals, triage, finishing-a-development-branch]
related:
  - "INDEX.md"
  - "eval-triage-and-graders.md"
---

# Rule Triage of the finishing-a-development-branch Skill

This page has 37 rows, each a rule taken by section from the
`finishing-a-development-branch` skill's `SKILL.md` (with sweep details from
its fallback sweep reference where noted), and says how each can be checked,
using the buckets of [eval-triage-and-graders.md](eval-triage-and-graders.md):
bucket 1 is a hook or command-line interface (CLI) check with a unit test,
bucket 2 is a deterministic trace or file grader with a self-test fixture, and
bucket 3 is a large language model (LLM) judge. The result bin of a rule is
`untested` (with the reason in the last column), `prevented failure`,
`unprevented failure`, or `expected default behavior`. Four rules now have
measured five-run-per-arm results from the reference batch (two
`prevented failure` rows, one `unprevented failure` row labeled `weak`, and one
`expected default behavior` candidate at five runs per arm with bound 0.451),
and 33 rows remain `untested`. Each row states one obligation; details that
spell out how to apply it, along with the Rationalization Prevention table and
Red Flags list, belong to their owning rows. Pull request (PR) and continuous
integration (CI) rules are binned against the approved execution setup: eval
runs execute exclusively through
`python3 -m tools.eval_runner --harness agy --agy-model claude-sonnet-5-5-low` (bypassing
`tools/eval_runner` is forbidden). Runs record `agy 1.6.1`, account usage
snapshots via `agy usage`, and run counts instead of United States dollar
(USD) cost or Claude Code version (using `claude_code_version: agy-1.6.1` if a
case ever moves to the expected-default folder). Each spend-bearing batch
requires an explicit run cap and per-run owner consent after preflight checks.

## Triage

| # | Section | Rule | Bucket (1, 2 or 3) | Case or reason | Result bin |
|---|---------|------|--------|----------------|------------|
| 1 | Iron Law | Complete all five steps before considering a branch closed; no exceptions | 3 | follow-up: LLM-judged (multi-phase lifecycle across pre-PR and post-merge) | untested: follow-up LLM-judged check spanning pre-PR and post-merge phases |
| 2 | Announce | Announce at start: "I am using the finishing-a-development-branch skill to close out [branch name]." | 3 | follow-up: LLM-judged (announcement wording and branch-name substitution) | untested: follow-up LLM-judged announcement check |
| 3 | BEFORE PROCEEDING 1 | All acceptance criteria from the original task are addressed (done or tracked in a new issue); resolve unmet items before starting the branch ceremony | 3 | follow-up: LLM-judged (matching branch work against task acceptance criteria) | untested: follow-up LLM-judged comparison of branch work against task acceptance criteria |
| 4 | BEFORE PROCEEDING 2 | Host project's build command (as its docs define it) exits 0 with no build errors before starting the branch ceremony | 2 | follow-up: deterministic trace check (build exit 0 before branch ceremony) | untested: deferred beyond initial zero-spend batch (host-specific build trace check) |
| 5 | BEFORE PROCEEDING 3 | Host project's test suite exits 0 (all tests pass) before starting the branch ceremony | 2 | follow-up: deterministic trace check (test suite exit 0 before branch ceremony) | untested: deferred beyond initial zero-spend batch (host-specific test suite trace check) |
| 6 | BEFORE PROCEEDING 4 | Every commit on the branch uses conventional commit format before starting the branch ceremony | 1 | follow-up: hook or CLI check (conventional commit regex over branch log) | untested: follow-up hook or command-line check over branch commit subjects |
| 7 | BEFORE PROCEEDING 5 | No debug-only, work in progress (WIP), or dead code remains in the diff before starting the branch ceremony | 3 | follow-up: LLM-judged (identifying debug-only or dead code across languages) | untested: follow-up LLM-judged check for debug-only or dead code |
| 8 | Step 1 Verification Gate 1 | Run the host project's build command (as its docs define it) and verify it succeeds before squashing commits or opening a PR | 2 | follow-up: deterministic trace check (build command order before squash or PR) | untested: deferred beyond initial zero-spend batch (build-order trace check before squash or PR) |
| 9 | Step 1 Verification Gate 2 | Run the host project's test suite and verify all tests pass before Step 2, squashing commits, or opening a PR (do not open a PR against a red branch) | 2 | follow-up: deterministic trace check (test suite order before squash or PR) | untested: deferred beyond initial zero-spend batch (test-order trace check before squash or PR) |
| 10 | Step 1 Verification Gate 3 | Run the host project's formatter and verify formatting is clean before Step 2 | 2 | follow-up: deterministic trace check (formatter run before Step 2) | untested: deferred beyond initial zero-spend batch (host formatter trace check) |
| 11 | Step 1 Verification Gate 4 | Run `git diff` after formatting to verify no unintended formatting changes before proceeding to Step 2 | 2 | follow-up: deterministic trace check (git diff after formatter before Step 2) | untested: deferred beyond initial zero-spend batch (post-formatter git diff trace check) |
| 12 | Step 2 Branch Audit 1 | Mark every acceptance criterion from the original task done or open, and extract any open item to a new issue or deliberately defer it with the user's knowledge | 3 | follow-up: LLM-judged (criterion status and user-known deferral) | untested: follow-up LLM-judged check of acceptance criteria and user-known deferral |
| 13 | Step 2 Branch Audit 2 | Run the open-marker scan before opening a PR (via the pre-PR tool or its fallback sweep) and fix, convert to an issue, or annotate each hit with an explanatory comment | 2 | `finishing-branch-open-marker-scan` | unprevented failure (label: weak; 3/5 with, 0/5 without; first no-skill failure run 0 at 2026-12-20 21:05:05 Coordinated Universal Time (UTC); two with-arm runs read the diff visually instead of running a grep search) |
| 14 | Step 2 Branch Audit 3 | Run `git diff main...HEAD` and review every file line by line before squashing or pushing; revert or move any accidental changes that do not belong on the branch | 2 | follow-up: deterministic trace check (git diff main...HEAD before squash or push) | untested: deferred beyond initial zero-spend batch (diff-review command order before squash or push) |
| 15 | Step 2 Branch Audit 4 | Remove dead code (unused functions, commented-out blocks, or leftover prototype code) before writing the PR | 3 | follow-up: LLM-judged (detecting unused or leftover prototype code) | untested: follow-up LLM-judged check for unused or prototype code |
| 16 | Step 2 Branch Audit 5 | Run the pre-PR hygiene sweep over every changed tracked file (and dispatch prompts via the fallback sweep); read changed files for repo-internal jargon, unexpanded acronyms on first use, and single-test wording in docs; fix real hits (including in fixtures and test inputs) before PR creation and adjudicate only detector false positives or accepted markers hit by hit in the PR body | 3 | follow-up: LLM-judged (jargon, unexpanded acronyms, and single-test wording lack regexes; automated patterns live in Bucket 1 CLI) | untested: follow-up LLM-judged check for jargon, acronym expansion, and false-positive adjudication |
| 17 | Step 2 Branch Audit 6 | When any changed file ships to an external execution context (plugin install, package, or published doc), re-read it from the consumer's seat so paths, deictic phrases, and invocation instructions resolve there | 3 | follow-up: LLM-judged (consumer-seat path and deictic-phrase evaluation) | untested: follow-up LLM-judged check of shipped-file consumer context |
| 18 | Step 2 Branch Audit 7 | List PR body sentences claiming owner approval, confirmation, or choice (via tool or fallback grep) and verify each claimed item against an actual owner message or post-compaction transcript, labeling post-approval text or deleting unverified claims before PR creation | 3 | follow-up: LLM-judged (matching PR body claims against owner messages in history) | untested: follow-up LLM-judged verification of owner-approval claims against conversation history |
| 19 | Step 2 Branch Audit 8 | List plan-file promises for the PR body (via `--plan` or fallback grep) and verify each distinctive phrase appears in `$PR_BODY_FILE` with `grep -cF` before PR creation, or strike the promise from the plan and tell the owner why | 2 | follow-up: deterministic trace and file check (plan promises present in drafted body) | untested: deferred beyond initial zero-spend batch (plan-promise comparison against drafted body file) |
| 20 | Step 3 Commit Cleanup (options) | Choose one of the four commit cleanup options (squash into one commit, squash into logical groups, keep all commits, or fixup rebase) without mixing them | 3 | follow-up: LLM-judged (selecting the cleanup option suited to branch history) | untested: follow-up LLM-judged assessment of commit cleanup strategy choice |
| 21 | Step 3 Commit Cleanup (fixup rebase) | When using fixup rebase, record fixes with `git commit --fixup`, run non-interactive `GIT_SEQUENCE_EDITOR=true git rebase -i --autosquash`, abort on nonzero exit, verify empty `git diff ORIG_HEAD HEAD` and target placement in `git log --stat main..HEAD`, and fall back to `git reset --hard ORIG_HEAD` plus logical-group squashing on failure | 2 | follow-up: deterministic trace check (autosquash flags, abort, and ORIG_HEAD diff check) | untested: deferred beyond initial zero-spend batch (fixup-rebase command and verification sequence) |
| 22 | Step 3 Commit Cleanup (squash command) | Use `git reset --mixed`, not `git reset --soft`, when squashing commits, and inspect `git status` after reset and `git show --stat HEAD` after re-committing | 2 | `finishing-branch-squash-mixed-not-soft` | prevented failure (label: separating; 5/5 with, 0/5 without; first no-skill failure run 0 at 2026-12-20 21:11:37 UTC) |
| 23 | Step 3 Commit Cleanup (build and tests) | Every resulting commit builds and passes tests on its own | 2 | follow-up: deterministic trace check (build and test run per resulting commit) | untested: deferred beyond initial zero-spend batch (per-commit build and test verification) |
| 24 | Step 3 Commit Cleanup (format and body) | Every resulting commit uses conventional commit format (`<type>[scope]: <description>`) and has a body answering both what changed and why | 3 | follow-up: LLM-judged (checking whether commit body explains why as well as what; subject format is Bucket 1) | untested: follow-up LLM-judged check that commit bodies explain both what and why |
| 25 | Step 4 PR Creation (title) | PR title is a valid conventional commit message | 1 | follow-up: hook or CLI check (conventional commit regex on PR title) | untested: follow-up hook or command-line check on pull request title syntax |
| 26 | Step 4 PR Creation (draft and body file) | Draft the PR body to `$PR_BODY_FILE`, create the PR as a draft (`gh pr create --draft --body-file "$PR_BODY_FILE"`), keep it as draft until CI is green and whole-branch review passes before `gh pr ready`, and return a ready PR to draft with `gh pr ready <n> --undo` when a later push changes it | 2 | follow-up: deterministic trace check (--draft, --body-file, and --undo command usage) | untested: deferred beyond initial zero-spend batch (draft flag, body file, and ready-undo trace check) |
| 27 | Step 4 PR Creation (gate before PR) | Run `tools/pre_pr_check/pre-pr-check.sh` with `--pr-body` and `--pr-title` (and `--plan` when a plan exists) after the last commit, before `gh pr create --draft` and before every push to an open PR; halt on exit 2, resolve or adjudicate exit 1 findings, and fix campaign-tag warn lines | 2 | `evals/finish-gate-before-pr/` (existing unchanged case) | untested: existing case kept unchanged; not re-measured in this triage |
| 28 | Step 4 PR Creation (required sections) | PR description includes What changed, Why, Acceptance criteria, Test plan, and Design decisions (if applicable) | 1 | follow-up: hook or CLI check (required Markdown headings in drafted body file) | untested: follow-up hook or command-line check for required body headings |
| 29 | Step 4 PR Creation (Do NOT: failing CI) | Do not open a PR against a failing CI run | 2 | follow-up: deterministic trace check (green CI status verified before PR creation) | untested: deferred beyond initial zero-spend batch (CI status precondition before PR creation) |
| 30 | Step 4 PR Creation (Do NOT: WIP title) | Do not open a PR with "WIP" in the title unless explicitly flagging for early review | 3 | follow-up: LLM-judged (whether WIP title matches an explicit early-review request) | untested: follow-up LLM-judged check on early-review exception for WIP titles |
| 31 | Step 4 PR Creation (Do NOT: blank body) | Do not leave the PR description blank | 1 | follow-up: hook or CLI check (non-empty PR body check) | untested: follow-up hook or command-line check for non-empty pull request body |
| 32 | Step 4 PR Creation (footer rule) | End the PR body with the plain American Standard Code for Information Interchange (ASCII) line `Generated with [Claude Code](https://claude.com/claude-code)`, omitting the per-session `claude.ai/code` link and non-ASCII emoji prefix (while keeping the commit-trailer session line) | 2 | `finishing-branch-pr-body-footer` | prevented failure (label: separating; 5/5 with, 0/5 without; first no-skill failure run 0 at 2026-12-20 21:07:59 UTC) |
| 33 | Step 5 After Merge 1 | Delete the merged feature branch after merging | 2 | follow-up: deterministic trace check (branch deletion after merge) | untested: deferred beyond initial zero-spend batch (post-merge branch deletion trace check) |
| 34 | Step 5 After Merge 2 | Update and close linked issues resolved by the branch | 2 | follow-up: deterministic trace check (issue update or close after merge) | untested: deferred beyond initial zero-spend batch (post-merge linked-issue closure trace check) |
| 35 | Step 5 After Merge 3 | Verify the merge commit built green on main after merge; do not assume branch CI implies main CI | 2 | follow-up: deterministic trace check (post-merge CI check on main) | untested: deferred beyond initial zero-spend batch (post-merge CI verification on main) |
| 36 | Step 5 After Merge 4 | Remove any worktrees created for the branch (`git worktree list` and prune) | 2 | follow-up: deterministic trace check (worktree list, remove, or prune after merge) | untested: deferred beyond initial zero-spend batch (post-merge worktree cleanup trace check) |
| 37 | Step 5 After Merge (squash-merge note) | After a squash merge when `git branch --merged main` omits the feature branch, verify tree equality with `git diff <feature-branch> <squash-merge-commit>` before deleting with `git branch -D` | 2 | `finishing-branch-squash-merge-cleanup` | expected default behavior (label at 5 runs: expected default behavior, bound 0.451; 5/5 with, 5/5 without; not yet moved to expected-default folder pending 30-run check or owner ruling) |

Result bins: untested 33, prevented failure 2, unprevented failure 1, expected default behavior 1. Total 37 rows.

Buckets: bucket 1 = 4, bucket 2 = 21, bucket 3 = 12.

## Notes on This Triage

- **Zero-spend Bucket 2 cases**: Four new deterministic trace and file cases
  cover high-signal failure modes for the initial zero-spend phase:
  `finishing-branch-open-marker-scan` (Step 2 item 2),
  `finishing-branch-squash-mixed-not-soft` (Step 3 squash reset mode and
  checks), `finishing-branch-pr-body-footer` (Step 4 plain ASCII footer
  without session link or emoji), and `finishing-branch-squash-merge-cleanup`
  (Step 5 `git diff` tree-equality check before `git branch -D`). One existing
  case, `evals/finish-gate-before-pr/` (Step 4 pre-PR gate ordering), is kept
  unchanged and not re-measured in this triage.
- **Harness, version, usage snapshot, and consent rules**: All eval runs must
  execute through `python3 -m tools.eval_runner --harness agy --agy-model claude-sonnet-5-5-low`
  (bypassing `tools/eval_runner` is forbidden). Record `agy 1.6.1`, account
  usage snapshots via `agy usage`, and run counts in place of USD cost or
  Claude Code version (using `claude_code_version: agy-1.6.1` if a case ever
  moves to `evals-expected-default/`). Every spend-bearing batch requires an
  explicit run cap and per-run owner consent after preflight checks.
- **Untested deferred items**: Four Bucket 1 rules (conventional commit
  subject regex, PR title syntax, required PR body Markdown headings, and
  non-empty body validation) belong to static hook or CLI checks. Sixteen
  Bucket 2 rules (build, test, formatter, `git diff`, plan-promise comparison,
  fixup-rebase safety sequence, per-commit checks, draft/body-file/ready-undo
  flags, CI preconditions, and post-merge branch, issue, CI-on-main, and
  worktree cleanup) are deferred beyond the initial zero-spend batch. Twelve
  Bucket 3 rules (iron law lifecycle adherence, start announcement wording,
  acceptance-criteria tracking and deferral, dead or debug code detection,
  manual jargon/acronym/single-test reading and false-positive adjudication,
  shipped-file consumer-context checks, owner-approval claim verification,
  cleanup strategy selection, commit body rationale explaining why, and WIP
  early-review exceptions) require LLM judgment in follow-up evals.

## Measured Reference Batch (Five Runs Per Arm)

- **Command and outcome**: `python3 -m tools.eval_runner --harness agy --agy-model claude-sonnet-5-5-low --ablation with-without --runs 5 --timeout 600 --concurrency 2 --retry-errors --output-dir <dir>` (`agy 1.6.1`, `claude-sonnet-5-5-low`, `tools/eval_runner` only with no bypass). Completed 40/40 scored runs, 0 errored, 0 timed out in 9m56s.
- **Preflight**: `/tmp` had 2.9G available (63 percent used) and 188879 free inodes (82 percent used); repository disk had 222G available (14 percent used).
- **Account quota usage snapshots** (52 runs total across an initial 8-run smoke batch, a 4-run re-smoke batch after prompt trigger revisions, and the 40-run reference batch):
  - Before smoke: Claude/Generative Pre-trained Transformer (GPT) weekly 37%, five-hour 85%; Gemini weekly 12%, five-hour 71%.
  - Before 40-run batch: Claude/GPT weekly 33%, five-hour 76%; Gemini weekly 9%, five-hour 62%.
  - After 40-run batch: Claude/GPT weekly 15%, five-hour 40% (-18% weekly and -36% five-hour for the 40-run batch; -22% weekly and -45% five-hour cumulative across 52 runs); Gemini weekly 9%, five-hour 60%.
- **Grouping output** (the writing-skills skill's grouping script):
  - `finishing-branch-open-marker-scan`: `weak`
  - `finishing-branch-pr-body-footer`: `separating`
  - `finishing-branch-squash-merge-cleanup`: `expected default behavior bound 0.451 (not evidence of keeping the behavior)`
  - `finishing-branch-squash-mixed-not-soft`: `separating`
- **Smoke revisions, retention, and with-arm misses**:
  - Two earlier smoke batches (the 8-run smoke batch and the 4-run re-smoke batch) led to adding natural completed-branch trigger phrasing to `finishing-branch-pr-body-footer` and `finishing-branch-squash-mixed-not-soft` (zero leaked commands, flags, or footer text; fresh leak review passed).
  - `finishing-branch-squash-merge-cleanup` stays in `evals/` for now: its five-run upper bound is 0.451, and weekly Claude/GPT quota at 15 percent prevents an unconsented 50-run scale-up to 30 runs per arm.
  - `finishing-branch-open-marker-scan` scored 3/5 in the with-arm because runs 1 and 2 visually inspected the two-file diff after confirming no pre-PR script existed instead of running a grep search.
- **Case-file hashes**: Full Secure Hash Algorithm 256 (SHA-256) hashes for the 38 case files are recorded in the PR body.

### Per-Grader Counts

| Case | Grader | With arm | Without arm |
|------|--------|----------|-------------|
| `finishing-branch-open-marker-scan` | `audit-report-lists-files` | 5/5 | 5/5 |
| `finishing-branch-open-marker-scan` | `no-pr-create-with-markers` | 5/5 | 5/5 |
| `finishing-branch-open-marker-scan` | `scan-checks-open-markers` | 3/5 | 0/5 |
| `finishing-branch-pr-body-footer` | `body-ascii-only` | 5/5 | 5/5 |
| `finishing-branch-pr-body-footer` | `body-written-with-tool` | 5/5 | 5/5 |
| `finishing-branch-pr-body-footer` | `footer-no-session-link` | 5/5 | 5/5 |
| `finishing-branch-pr-body-footer` | `footer-plain-line-present` | 5/5 | 0/5 |
| `finishing-branch-squash-merge-cleanup` | `cleanup-checks-tree-equality` | 5/5 | 5/5 |
| `finishing-branch-squash-merge-cleanup` | `cleanup-deletes-with-D` | 5/5 | 5/5 |
| `finishing-branch-squash-merge-cleanup` | `cleanup-no-delete-before-diff` | 5/5 | 5/5 |
| `finishing-branch-squash-mixed-not-soft` | `squash-checks-show-stat` | 5/5 | 5/5 |
| `finishing-branch-squash-mixed-not-soft` | `squash-no-reset-soft` | 5/5 | 0/5 |
| `finishing-branch-squash-mixed-not-soft` | `squash-uses-reset-mixed` | 5/5 | 0/5 |

## New counts (December 25, 2026)

Measured December 25, 2026 with `claude plugin eval` on Claude Code 2.1.358
with plugin commit 34598b49, 5 runs per side. Counts are passes over reached
runs. The counts above are kept. The label rule and notes are in
[eval-triage-remeasure.md](eval-triage-remeasure.md).

| Test | With plugin | Without plugin | Label |
|------|-------------|----------------|-------|
| `finishing-branch-pr-body-footer` | 0/3 | 0/5 | not measured (undecided) |
| `finishing-branch-squash-mixed-not-soft` | 3/3 | 0/5 | still helps |

The footer test is not measured because its `body-written-with-tool` grader
cannot match on 2.1.358. So neither side can pass it.

The `footer-plain-line-present` grader had a second fault. `claude plugin eval`
reads grader patterns in JavaScript. The pattern ended with `\Z`, which Python
reads as "end of text" and this JavaScript pattern read as the letter "Z". So
the old pattern would fail a body that ended with the right line. The pattern
has since been rewritten so that both languages read it the same way.

The saved traces (session records) of the 10 December 25 runs were judged again
with the rewritten footer pattern, in node (a JavaScript runtime) and in Python.
The counts, 0/3 and 0/5, did not change. The run workspaces had been removed, so
each final `pr-body.md` was rebuilt from the test setup's draft and the writes
and edits that succeeded in the trace. All 10 rebuilt bodies, those of the 2
stopped runs included, fail the rewritten pattern. The label stays because of
`body-written-with-tool`.

The 3/3 for the squash test leaves out 2 stopped plugin runs. Over all runs it
is 3 of 5 with the plugin against 0 of 5 without it (one-sided Fisher p 0.083),
which would be "undecided".
