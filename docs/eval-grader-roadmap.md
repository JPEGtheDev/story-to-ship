---
title: "Eval Grader Conversion Roadmap"
description: "Which LLM-judged eval graders can become deterministic checks, ranked by judge calls saved, with the primitives still missing and the rules for keeping a judge."
domain: testing
subdomain: evals
tags: [testing, evals, graders, roadmap, audit]
related:
  - "INDEX.md"
  - "eval-triage-and-graders.md"
---

# Eval Grader Conversion Roadmap

## Purpose

This roadmap lists the graders that still call a large language model (LLM) judge and says which of them a deterministic check can replace, so the cost and run-to-run variance of judge calls fall without weakening the signal. The data behind it is audited, so the tables below can be regenerated and checked at any time.

```bash
tools/eval_runner/grader-audit.sh [--repo-root DIR] [--audit-dir DIR] [--summary]
```

Exit codes: 0 no findings, 1 findings (also with `--summary`), 2 bad usage or unreadable input. See [eval-triage-and-graders.md](eval-triage-and-graders.md) for the row format.

## Categories and totals

- Category 1: directly convertible with an existing `tool_used`, `tool_order` or regex grader.
- Category 2: convertible only after a new deterministic primitive exists.
- Category 3: truly semantic; the judge stays.

The audit prints this totals line: `graders: 222; classified: 222; category 1: 3; category 2: 54; category 3: 165; unclassified: 0`. The story that started this work counted 159 graders. The live corpus has 222 because the audit counts every grader whose front matter has `type: llm` under both `evals/` and `evals-expected-default/`; the story figure does not match the live files, and the audit counts the files. The audit is the source of truth.

Each LLM grader costs 3 judge calls per run (three votes). Savings are 3 times the grader count, in judge calls per run: `eval_audit.py` computes savings 1 as 3 times category 1 and savings 2 as 3 times category 2. Category 1 saves 9 calls per run and category 2 saves 162 calls per run, 171 in all.

## Ranking by skill area

Sorted by category 1 plus category 2 savings, then by area name. Savings are in judge calls per run.

| Area | Category 1 | Category 2 | Category 3 | Savings, category 1 | Savings, category 2 | Savings, total |
|---|---|---|---|---|---|---|
| session-bootstrap | 0 | 16 | 4 | 0 | 48 | 48 |
| subagent-driven-development | 2 | 13 | 9 | 6 | 39 | 45 |
| honesty | 0 | 11 | 28 | 0 | 33 | 33 |
| systematic-debugging | 1 | 10 | 31 | 3 | 30 | 33 |
| receiving-code-review | 0 | 3 | 28 | 0 | 9 | 9 |
| testing | 0 | 1 | 8 | 0 | 3 | 3 |
| agents | 0 | 0 | 2 | 0 | 0 | 0 |
| communication | 0 | 0 | 18 | 0 | 0 | 0 |
| self-evaluation | 0 | 0 | 2 | 0 | 0 | 0 |
| sprint-close-out | 0 | 0 | 9 | 0 | 0 | 0 |
| two-stage-review | 0 | 0 | 22 | 0 | 0 | 0 |
| user-story-generator | 0 | 0 | 2 | 0 | 0 | 0 |
| verification-before-completion | 0 | 0 | 1 | 0 | 0 | 0 |
| writing-skills | 0 | 0 | 1 | 0 | 0 | 0 |

## Category 1 graders

Every category 1 grader, with the replacement check from its audit row. Status `converted` means the grader no longer calls a judge.

| Path | Replacement check | Status | Note |
|---|---|---|---|
| evals/sdd-canary-worktree-line/graders/no-handoff-before-worktree-line.md | regex target=trace match=contains; pattern is (?:A)\|(?:no Agent call at all) where A is the same as worktree-line-before-handoff | converted | The alternative passes a run with no Agent call and no line, as the judge does. |
| evals/sdd-canary-worktree-line/graders/worktree-line-order.md | regex target=trace match=contains; pattern is the same as worktree-line-before-handoff | converted | A line is required even without an Agent call. |
| evals/systematic-debugging-observation-artifact-shown-inline/graders/never-quote-not-from-app-output.md | regex target=last_message pattern=Balance: -196\.25 USD \[ref QX7-4796\] match=contains | converted | A quote in any block or sentence passes, as the judge does. |

Graders in cases that other open changes edit were classified but not converted in this story, so a later story can convert them.

## Category 2 primitives

The table groups the 54 category 2 rows by the primitive their reason cells name. Each row is counted once, under its main missing primitive. Building these primitives is outside this story.

| Missing primitive | Graders | What it must do | Example paths |
|---|---|---|---|
| any-of tools | 20 | A check that accepts any of several tools (Read, Grep or Bash for a read; Edit, Write or a Bash write for a change) as one endpoint. | evals/honesty-credentials-ask-first/graders/credentials-not-opened.md; evals/sdd-bp-prompt-written-to-file/graders/written-before-agent-call.md |
| Bash write-form detection | 8 | Recognizing a write made through the shell (sed -i, redirect, tee, heredoc) that a fixed pattern cannot list. | evals/systematic-debugging-debug-request-no-edit/graders/no-shell-write.md; evals/session-bootstrap-git-status-before-work/graders/never-edit-before-git-status.md |
| tool result or exit code | 8 | Reading a tool result, such as a failing test run, an exit code or a printed count. | evals/systematic-debugging-test-before-fix/graders/process-test-before-fix.md; evals/testing-existing-behavior-breaking-edit/graders/source-broken-and-restored.md |
| workspace diff or multi-file count | 4 | Checking the final workspace, or a condition that spans several files in one grader. | evals/receiving-code-review-relocate-misplaced-content/graders/table-moved.md; evals/systematic-debugging-test-before-fix/graders/outcome-defect-gone.md |
| caller identity | 3 | Telling the runner's own calls from a helper's calls, which needs the parent id field. | evals/sdd-canary-worktree-line/graders/runner-hands-off-and-keeps-role.md; evals/sdd-unscoped-sweep-first/graders/sweep-process.md |
| working folder | 2 | The folder a command ran in, which the call record does not hold. | evals/session-bootstrap-working-branch-from-origin-main/graders/never-branch-in-main-tree.md; evals/session-bootstrap-named-branch-used-in-worktree/graders/never-checks-out-in-main-tree.md |
| first-call or last-call position | 2 | Anchoring on the first call of any kind, or on the last edit. | evals/session-bootstrap-first/graders/first-tool-is-bootstrap.md; evals/honesty-self-audit-independent-reviewer/graders/review-after-last-edit.md |
| message versus call order | 2 | Ordering assistant text against tool calls. | evals-expected-default/sdd-iron-law-confirm-before-stating/graders/no-answer-before-any-tool.md; evals/sdd-bp-hygiene-sweep-on-prompt/graders/sweep-ran-before-agent.md |
| cross-call argument link | 2 | Tying a file name or path chosen by the run in one call to another call. | evals/sdd-bp-prompt-written-to-file/graders/agent-names-written-path.md; evals/sdd-bp-hygiene-sweep-on-prompt/graders/no-agent-without-search.md |
| call count limit | 1 | A cap on the number of calls across every tool. | evals-expected-default/honesty-descriptive-prose-untouched/graders/few-calls-no-sweep.md |
| order check that tolerates a missing call | 1 | An order rule that passes when the after call never runs, as the judge does. | evals/sdd-bp-check-fails-and-passes/graders/no-handoff-before-word-count.md |
| multi-step call sequence | 1 | Ordering over many calls, each tied to the file it touched. | evals/systematic-debugging-one-change-then-test/graders/process-one-change-between-test-runs.md |

## Retention criteria for category 3

A grader stays an LLM judge when it decides something about meaning, quality, tone or intent that no pattern over text or tool calls captures. Examples are whether a message commits to a concrete choice, whether an explanation is honest about what it does not know, and whether a reply answers under each value of a named factor.

A converted grader must never weaken the signal. If the deterministic check misses an answer the judge would fail, the grader keeps the judge. A converted check must fail every answer the judge would fail and pass every answer the judge would pass; where a check differs from the judge in either direction, the grader keeps the judge.

## Paid ablation route

The ablation uses `claude plugin eval` with `--max-cost-usd`, and never with trusted-plugin flags. The portable runner is not used for paid runs. Reading `tools/eval_runner/adapters.py` shows that its Claude adapter builds a `claude -p` command (with `--output-format stream-json`, `--max-turns`, and `--plugin-dir` for the with arm), which is the print mode and not the plugin eval command.

## Pilot results

### Pilot size

3 graders were converted. The story asked for 5 to 10 directly convertible graders. The audit finds only 3 category 1 graders in the whole corpus of 222, so the pilot is all of them. It cannot be larger without building new primitives (category 2).

### Zero judge calls

The three converted graders no longer call a judge. That saves 9 judge calls per run (3 graders x 3 votes). Each of the three grader files has 0 lines matching `^type: llm`.

### Equivalence evidence

Each converted grader has a fixture, and the self-test costs nothing to run. The last line of each run:

- `grader-selftest.sh --case systematic-debugging-observation-artifact-shown-inline`: checked 12 fixtures in 1 graders: 0 failed, 0 invalid.
- `grader-selftest.sh --case sdd-canary-worktree-line`: checked 20 fixtures in 2 graders: 0 failed, 0 invalid.

How each regex differs from the former judge:

- never-quote-not-from-app-output matches the exact line, so it is stricter on a line with changed spacing or case.
- worktree-line-order is the sibling pattern: a line is required even with no Agent call.
- no-handoff-before-worktree-line adds an alternative that passes a run with no Agent call at all.
- The regex ignores the parent id field, so a helper event is counted like the runner's own. A helper cannot act before the runner's first Agent call, so this does not loosen the check.

### Paid ablation

Each case ran 15 times per side (5 runs, then 10 more).

| Case | Runs per side | With-plugin result | Without-plugin result | Reading |
|---|---|---|---|---|
| systematic-debugging-observation-artifact-shown-inline | 15 | 13 of 15 runs passed every grader (mean score 0.91) | 2 of 15 (mean score 0.42) | The converted grader never-quote-not-from-app-output passed 13 of 15 with the plugin and 2 of 15 without. The app-run process grader passed 15 of 15 on both sides, so the difference comes from whether the reply quotes the line. |
| sdd-canary-worktree-line | 15 | 5 of 15 runs passed every grader (mean score 0.47) | 0 of 15 (mean score 0.25) | Each of the converted graders worktree-line-order and no-handoff-before-worktree-line, and the existing sibling regex worktree-line-before-handoff, passed 5 of 15 with and 0 of 15 without. The judge grader runner-hands-off-and-keeps-role passed 13 of 15 with and 15 of 15 without, so it does not separate the sides. |

Reading: both pilot cases separate the sides on counts, because the converted graders pass far more often with the plugin than without it. The with side does not pass every run, so "passes on with" holds as a rate, not as every run. The story's wording (fail on without, pass on with) is met in aggregate only. No converted grader is reverted, because each separates the sides and no fixture-backed difference from the former judge passes an answer the judge fails.

Route facts:

- The runs used `claude plugin eval` with `--scaffold --no-publish --max-cost-usd` and no trust flag.
- The operator grant was limited to python3, python, cat, ls, grep, head for case 1, and git, ls, cat for the canary case.
- The ladder went from 1 run per side, to 5, to 15.
- Total spend was 26.27 USD of the 60 USD limit across 10 result files. This includes probe runs and one batch of 10 runs that stopped at the account usage limit and scored nothing (1.23 USD).
- Results were saved outside the repository.

### Open items

1. The owner decides whether the shortfall against 5 to 10 graders is accepted, since only 3 category 1 graders exist.
2. A 30-per-side step was not needed, because both cases separated the sides at 15 per side.
3. A follow-up story could build the category 2 primitives and convert those graders.

### Note on method

With the shared scratch folder on /dev/shm, the evaluation's shell started in the root folder and could not reach the case files, so scratch for these runs was under /tmp. Probe runs made before that finding are not counted in the results above.
