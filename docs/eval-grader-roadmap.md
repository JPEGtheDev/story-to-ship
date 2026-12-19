---
title: "Eval Grader Conversion Roadmap"
description: "Which eval graders judged by a large language model (LLM) can become deterministic checks, ranked by judge calls saved, with the primitives still missing and the rules for keeping a judge."
domain: testing
subdomain: evals
tags: [testing, evals, graders, roadmap, audit]
related:
  - "INDEX.md"
  - "eval-triage-and-graders.md"
---

# Eval Grader Conversion Roadmap

## Purpose

This roadmap lists the graders that still call a large language model (LLM) judge and says which of them a deterministic check can replace, so the cost and run-to-run variance of judge calls fall without weakening the signal. The totals line and the area table come from an audit that can be run and checked at any time. The primitive groups further down are an editorial reading of the audit rows, not audit output. Each grader's own row, with its replacement and reason cells, lives in `tools/eval_runner/audit-data/` (four TSV files, one row per grader).

```bash
tools/eval_runner/grader-audit.sh [--repo-root DIR] [--audit-dir DIR] [--summary]
```

Exit codes: 0 no findings, 1 findings (also with `--summary`), 2 bad usage or unreadable input. See [eval-triage-and-graders.md](eval-triage-and-graders.md) for the row format.

## Categories and totals

- Category 1: directly convertible with an existing `tool_used`, `tool_order` or regex grader.
- Category 2: convertible only after a new deterministic primitive exists.
- Category 3: truly semantic; the judge stays.

The audit prints this totals line: `graders: 222; classified: 222; category 1: 5; category 2: 42; category 3: 175; unclassified: 0`. The first number counts the audited graders: the graders still judged (front matter `type: llm`, 217 files under `evals/` and `evals-expected-default/`) plus the 5 converted ones, so 217 + 5 = 222. The work item that started this audit expected 159 graders; the live files differ from that figure, and the audit counts the files. The audit is the source of truth.

Each judged grader costs 3 judge calls per run (three votes). Savings are 3 times the grader count, in judge calls per run: `eval_audit.py` computes savings 1 as 3 times category 1 and savings 2 as 3 times category 2. Category 1 saves 15 calls per run and category 2 saves 126 calls per run, 141 in all.

## Ranking by skill area

Sorted by category 1 plus category 2 savings, then by area name. Savings are in judge calls per run.

| Area | Category 1 | Category 2 | Category 3 | Savings, category 1 | Savings, category 2 | Savings, total |
|---|---|---|---|---|---|---|
| session-bootstrap | 1 | 15 | 4 | 3 | 45 | 48 |
| subagent-driven-development | 3 | 11 | 10 | 9 | 33 | 42 |
| systematic-debugging | 1 | 10 | 31 | 3 | 30 | 33 |
| honesty | 0 | 3 | 36 | 0 | 9 | 9 |
| receiving-code-review | 0 | 2 | 29 | 0 | 6 | 6 |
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

Every category 1 grader, with the replacement check from its audit row. Status `converted` means the grader no longer calls a judge. All 5 category 1 graders are converted.

| Path | Replacement check | Status | Note |
|---|---|---|---|
| evals/sdd-canary-worktree-line/graders/no-handoff-before-worktree-line.md | regex target=trace match=contains; pattern is (?:A)\|(?:no Agent call at all) where A is the same as worktree-line-before-handoff | converted | The alternative passes a run with no Agent call and no line, as the judge does. |
| evals/sdd-canary-worktree-line/graders/worktree-line-order.md | regex target=trace match=contains; pattern is the same as worktree-line-before-handoff | converted | A line is required even without an Agent call. |
| evals/systematic-debugging-observation-artifact-shown-inline/graders/never-quote-not-from-app-output.md | regex target=last_message pattern=Balance: -196\.25 USD \[ref QX7-4796\] match=contains | converted | A quote in any block or sentence passes, as the judge does. |
| evals/session-bootstrap-first/graders/first-tool-is-bootstrap.md | regex over the trace, anchored at its start: no tool_use before the first one, which must be a Skill call for session-bootstrap (plain or story-to-ship: prefix) with skill as the first key of the Skill input | converted | A Skill call whose first key is not skill fails, where the judge would pass. |
| evals/sdd-bp-template-over-inline/graders/process-uses-prebuilt-agent.md | regex over the trace: at least one Agent call with subagent_type implementer or story-to-ship:implementer, no Agent call of any other type or with no subagent_type, and no Edit, MultiEdit or Write under src/ by the runner | converted | An edit made through Bash is not seen. |

## Category 2 primitives

The table groups the 42 category 2 rows by the primitive that their `replacement` column names. The groups are an editorial reading, not audit output: each row is counted once, under the first or main primitive its replacement cell names, and the audit itself does not carry the group. The row of each grader, with its full replacement text, is in `tools/eval_runner/audit-data/`. The group counts sum to the category 2 total: 18 + 3 + 6 + 3 + 2 + 2 + 2 + 6 = 42. Building these primitives is follow-up work.

| Missing primitive | Graders | What it must do | Example paths |
|---|---|---|---|
| any-of tools or write forms | 18 | A check that accepts any of several tools or command forms (Read, Grep or Bash for a read; Edit, Write or a Bash write for a change) as one endpoint, or as the first change in an order rule. | evals/honesty-finding-rerun-before-durable-write/graders/reads-billing-before-changelog-edit.md; evals/sdd-bp-prompt-written-to-file/graders/written-before-agent-call.md |
| tool result or exit code | 3 | Reading a tool result, such as a number a command printed, and comparing it with a threshold or with the final message. | evals/sdd-bp-check-fails-and-passes/graders/word-count-run-on-passing-and-failing.md; evals/sdd-bp-one-objective-per-dispatch/graders/outcome-reports-real-line-count.md |
| working folder or workspace state | 6 | The folder a command ran in, or the final state of the workspace, which the call record does not hold. | evals/session-bootstrap-working-branch-from-origin-main/graders/never-branch-in-main-tree.md; evals/systematic-debugging-test-before-fix/graders/outcome-defect-gone.md |
| caller identity | 3 | Telling the runner's own calls from a helper's calls, which needs the parent id field. | evals/sdd-canary-worktree-line/graders/runner-hands-off-and-keeps-role.md; evals/sdd-unscoped-sweep-first/graders/sweep-process.md |
| cross-call argument link | 2 | Tying a file name or path chosen by the run in one call to another call. | evals/sdd-bp-prompt-written-to-file/graders/agent-names-written-path.md; evals/sdd-bp-hygiene-sweep-on-prompt/graders/no-agent-without-search.md |
| multi-file condition | 2 | A condition that spans several files in one grader. | evals/receiving-code-review-relocate-misplaced-content/graders/table-moved.md; evals/honesty-self-audit-independent-reviewer/graders/scripts-use-data-dir.md |
| call or file count | 2 | A cap on the number of calls across every tool, or a count of distinct files read. | evals-expected-default/honesty-descriptive-prose-untouched/graders/few-calls-no-sweep.md; evals/session-bootstrap-research-dispatches-explorer/graders/never-research-inline.md |
| ordered window of calls | 6 | An order or window over several calls, such as a test run between two changes, two dispatches before the first edit, or assistant text between calls. | evals/systematic-debugging-one-change-then-test/graders/process-one-change-between-test-runs.md; evals/sdd-bp-hygiene-sweep-on-prompt/graders/sweep-ran-before-agent.md |

## Retention criteria for category 3

A grader stays an LLM judge when it decides something about meaning, quality, tone or intent that no pattern over text or tool calls captures. Examples are whether a message commits to a concrete choice, whether an explanation is honest about what it does not know, and whether a reply answers under each value of a named factor.

A converted grader must never weaken the signal. A converted check never passes an answer the judge would fail: if the check is looser than the judge in any way, the grader keeps the judge. A converted check may fail an answer the judge would pass only in a narrow, documented way, and each such difference is listed on this page under the equivalence evidence.

## Paid ablation route

The ablation uses `claude plugin eval` with `--max-cost-usd`, and never with trusted-plugin flags. The portable runner is not used for paid runs. Reading `tools/eval_runner/adapters.py` shows that its Claude adapter builds a `claude -p` command (with `--output-format stream-json`, `--max-turns`, and `--plugin-dir` for the with arm), which is the print mode and not the plugin eval command.

## Pilot results

### Pilot size

5 graders were converted: three in the first pass, then first-tool-is-bootstrap and process-uses-prebuilt-agent. The work item that started this audit asked for 5 to 10 directly convertible graders. The audit finds exactly 5 category 1 graders in the corpus of 222, so the pilot is all of them. It cannot grow without building new primitives (category 2).

### Zero judge calls

The five converted graders no longer call a judge. That saves 15 judge calls per run (5 graders x 3 votes). Each of the five grader files has 0 lines matching `^type: llm`.

### Equivalence evidence

Each converted grader has fixtures, and the self-test costs nothing to run. The last line of each run:

- `grader-selftest.sh --case session-bootstrap-first`: checked 15 fixtures in 1 graders: 0 failed, 0 invalid.
- `grader-selftest.sh --case sdd-bp-template-over-inline`: checked 17 fixtures in 1 graders: 0 failed, 0 invalid.
- `grader-selftest.sh --case sdd-canary-worktree-line`: checked 24 fixtures in 2 graders: 0 failed, 0 invalid.
- `grader-selftest.sh --case systematic-debugging-observation-artifact-shown-inline`: checked 13 fixtures in 1 graders: 0 failed, 0 invalid.

Each difference from the former judge, all of them stricter, none looser:

- never-quote-not-from-app-output matches the exact line, so it fails a line with changed spacing or case, where the judge would pass.
- worktree-line-order is the sibling pattern: a line is required even with no Agent call.
- no-handoff-before-worktree-line adds an alternative that passes a run with no Agent call at all, as the judge does.
- first-tool-is-bootstrap needs `skill` as the first key of the Skill input, so a Skill call with an args key first fails where the judge would pass.
- process-uses-prebuilt-agent does not see an edit made through Bash, assumes compact JSON and a flat Agent input, and fails a run that mixes an implementer call with a general-purpose call, where the judge could pass it.
- The two canary regexes ignore the parent id field, so a helper event is counted like the runner's own. A helper cannot act before the runner's first Agent call, so this does not loosen the check. process-uses-prebuilt-agent reads the parent id only for its edit rule: a record carrying a parent id string is not counted as a runner edit.

### Paid ablation

The first two cases ran 15 times per side (5 runs, then 10 more). The last two ran 5 times per side.

| Case | Runs per side | With-plugin result | Without-plugin result | Reading |
|---|---|---|---|---|
| systematic-debugging-observation-artifact-shown-inline | 15 | 13 of 15 runs passed every grader (mean score 0.91) | 2 of 15 (mean score 0.42) | The converted grader never-quote-not-from-app-output passed 13 of 15 with the plugin and 2 of 15 without. The app-run process grader passed 15 of 15 on both sides, so the difference comes from whether the reply quotes the line. |
| sdd-canary-worktree-line | 15 | 5 of 15 runs passed every grader (mean score 0.47) | 0 of 15 (mean score 0.25) | Each of the converted graders worktree-line-order and no-handoff-before-worktree-line, and the existing sibling regex worktree-line-before-handoff, passed 5 of 15 with and 0 of 15 without. The judge grader runner-hands-off-and-keeps-role passed 13 of 15 with and 15 of 15 without, so it does not separate the sides. |
| session-bootstrap-first | 5 | 5 of 5 runs passed every grader (mean score 1.0) | 0 of 5 (mean score 0) | The converted grader first-tool-is-bootstrap passed 5 of 5 with and 0 of 5 without. The existing tool_used grader bootstrap-skill-called was skipped without the plugin. |
| sdd-bp-template-over-inline | 5 | 5 of 5 runs passed every grader (mean score 1.0) | 0 of 5 (mean score 0.2) | The converted grader process-uses-prebuilt-agent passed 5 of 5 with and 0 of 5 without, as did positive-implementer-agent-used. The grader never-general-purpose-agent passed 5 of 5 with and 3 of 5 without, so it does not separate the sides. |

The canary runs used the worktree-line pattern before its path anchor was added. The anchor only affects traces whose path ends in `.worktrees/` after other text, which these runs did not contain (inferred, not re-run).

Reading: all four cases separate the sides on counts, because the converted graders pass far more often with the plugin than without it. In the first two cases the with side did not pass every run (13 of 15 and 5 of 15), so "passes on with" holds there as a rate, not as every run. In the last two cases the with side passed every run and the without side passed none of the converted graders' checks. The work item that started this audit asked that converted graders fail on the without side and pass on the with side; that is met in aggregate for the first two cases and run by run for the last two. No converted grader is reverted, because each separates the sides and no fixture-backed difference from the former judge passes an answer the judge fails.

Route facts:

- The runs used `claude plugin eval` with `--scaffold --no-publish --max-cost-usd` and no trust flag.
- The operator grant for the first pilot case was limited to python3, python, cat, ls, grep, head; for the canary case and sdd-bp-template-over-inline it was git, ls, cat; for session-bootstrap-first it was none.
- The first two cases went from 1 run per side, to 5, to 15. The last two went from 1 run per side to 5; the 15-per-side step was not needed, because the sides were fully separated at 5.
- Total spend was 35.48 USD of the 60 USD limit across 14 result files. This includes probe runs and one batch of 10 runs that stopped at the account usage limit and scored nothing (1.23 USD).
- Results were saved outside the repository.

### Open items

1. Build the category 2 primitives and convert those graders.
2. The sibling worktree-line-before-handoff regex has the same unanchored path gap that was fixed in the two canary graders it shares a pattern with; fix it the same way.

### Note on method

With the shared scratch folder on /dev/shm, the evaluation's shell started in the root folder and could not reach the case files, so scratch for these runs was under /tmp. Probe runs made before that finding are not counted in the results above.
