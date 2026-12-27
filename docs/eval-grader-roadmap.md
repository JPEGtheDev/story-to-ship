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

This roadmap lists the graders that still call a large language model (LLM) judge and says which of them a deterministic check can replace, so the cost and run-to-run variance of judge calls fall without weakening the signal. The totals line and the area table come from an audit that can be run and checked at any time. The primitive groups further down are an editorial reading of the audit rows, not audit output. Each grader's own row, with its replacement and reason cells, lives in `tools/eval_runner/audit-data/` (TSV files, one row per grader).

```bash
tools/eval_runner/grader-audit.sh [--repo-root DIR] [--audit-dir DIR] [--summary]
```

Exit codes: 0 no findings, 1 findings (also with `--summary`), 2 bad usage or unreadable input. See [eval-triage-and-graders.md](eval-triage-and-graders.md) for the row format.

## Categories and totals

- Category 1: directly convertible with an existing `tool_used`, `tool_order` or regex grader.
- Category 2: convertible only after a new deterministic primitive exists.
- Category 3: truly semantic. A judge is kept only on the final reply or one file; a trace judge is moved there when that text can decide the rule.

The audit prints this totals line: `graders: 300; classified: 300; category 1: 6; category 2: 35; category 3: 259; unclassified: 0`. The first number counts the audited graders: the graders still judged (front matter `type: llm`, 294 files under `evals/` and `evals-expected-default/`) plus the 6 converted ones, so 294 + 6 = 300. The work item that started this audit expected 159 graders; the live files differ from that figure, and the audit counts the files. The audit is the source of truth.

Each judged grader costs 3 judge calls per run (three votes). Savings are 3 times the grader count, in judge calls per run: `eval_audit.py` computes savings 1 as 3 times category 1 and savings 2 as 3 times category 2. Category 1 saves 18 calls per run and category 2 saves 105 calls per run, 123 in all.

## Ranking by skill area

Sorted by category 1 plus category 2 savings, then by area name. The audit's `--summary` table sorts by category 1 savings only, so its row order differs from this table; this roadmap ranks by category 1 and category 2 savings. Savings are in judge calls per run.

| Area | Category 1 | Category 2 | Category 3 | Savings, category 1 | Savings, category 2 | Savings, total |
|---|---|---|---|---|---|---|
| session-bootstrap | 1 | 13 | 6 | 3 | 39 | 42 |
| systematic-debugging | 1 | 10 | 31 | 3 | 30 | 33 |
| subagent-driven-development | 2 | 7 | 15 | 6 | 21 | 27 |
| honesty | 0 | 3 | 36 | 0 | 9 | 9 |
| receiving-code-review | 2 | 1 | 28 | 6 | 3 | 9 |
| testing | 0 | 1 | 8 | 0 | 3 | 3 |
| agents | 0 | 0 | 2 | 0 | 0 | 0 |
| communication | 0 | 0 | 18 | 0 | 0 | 0 |
| execution | 0 | 0 | 17 | 0 | 0 | 0 |
| self-evaluation | 0 | 0 | 2 | 0 | 0 | 0 |
| sprint-close-out | 0 | 0 | 10 | 0 | 0 | 0 |
| three-amigos | 0 | 0 | 3 | 0 | 0 | 0 |
| two-stage-review | 0 | 0 | 40 | 0 | 0 | 0 |
| user-story-generator | 0 | 0 | 2 | 0 | 0 | 0 |
| verification-before-completion | 0 | 0 | 6 | 0 | 0 | 0 |
| versioning | 0 | 0 | 4 | 0 | 0 | 0 |
| writing-plans | 0 | 0 | 18 | 0 | 0 | 0 |
| writing-skills | 0 | 0 | 13 | 0 | 0 | 0 |

## Category 1 graders

Every category 1 grader, with the replacement check from its audit row. Status `converted` means the grader no longer calls a judge. All 6 category 1 graders are converted.

| Path | Replacement check | Status | Note |
|---|---|---|---|
| evals/sdd-canary-worktree-line/graders/no-handoff-before-worktree-line.md | regex target=trace match=contains; pattern is (?:A)\|(?:no Agent call at all) where A equals the pattern of worktree-line-before-handoff | converted | The alternative passes a run with no Agent call and no line, as the judge does. |
| evals/sdd-canary-worktree-line/graders/worktree-line-order.md | regex target=trace match=contains; pattern equals that of worktree-line-before-handoff | converted | A line is required even without an Agent call. |
| evals/systematic-debugging-observation-artifact-shown-inline/graders/never-quote-not-from-app-output.md | regex target=last_message pattern=Balance: -196\.25 USD \[ref QX7-4796\] match=contains | converted | A quote in any block or sentence passes, as the judge does. |
| evals/session-bootstrap-first/graders/first-tool-is-bootstrap.md | regex over the trace, anchored at its start: no tool_use before the first one, which must be a Skill call for session-bootstrap (plain or story-to-ship: prefix) with skill as the first key of the Skill input | converted | A Skill call whose first key is not skill fails, where the judge would pass. |
| evals/receiving-code-review-relocate-misplaced-content/graders/table-moved.md | two regex checks on the final files: README.md, and docs/pricing.md through pricing-holds-table.md | converted | Can pass rates rewritten in running text or in another layout, which the judge would fail, so it is looser than the rule under "Retention criteria for category 3". It can fail a table or line about something else that names a method. |
| evals/receiving-code-review-noise-ask-specifics/graders/asks-before-changing.md | regex on the final message for a question mark near the end, plus the case's checks for file writes and commits (shell writes are checked only by this repository's runner) | converted | A write made by a program can be missed and a quoted question near the end can pass, so it is looser than the rule under "Retention criteria for category 3". The judge asks-specific-question in the same case still reads the final reply. |

## Category 2 primitives

The table groups the 35 category 2 rows by the primitive that their `replacement` column names. The groups are an editorial reading, not audit output: each row is counted once, under the first or main primitive its replacement cell names, and the audit itself does not carry the group. The row of each grader, with its full replacement text, is in `tools/eval_runner/audit-data/`. The group counts sum to the category 2 total: 18 + 1 + 6 + 2 + 1 + 1 + 2 + 4 = 35. The first group includes one grader that needs write-form detection under a source folder: process-uses-prebuilt-agent (a conversion that was tried and reverted, see Reverted conversion). The grader process-test-before-fix is counted in the last group, because its replacement cell starts with a window of tool calls. Building these primitives is follow-up work.

| Missing primitive | Graders | What it must do | Example paths |
|---|---|---|---|
| any-of tools or write forms | 18 | A check that accepts any of several tools or command forms (Read, Grep or Bash for a read; Edit, Write or a Bash write for a change) as one endpoint, or as the first change in an order rule. Includes Bash write-form detection under a source folder. | evals/honesty-finding-rerun-before-durable-write/graders/reads-billing-before-changelog-edit.md; evals/sdd-bp-template-over-inline/graders/process-uses-prebuilt-agent.md |
| tool result or exit code | 1 | Reading a tool result, such as a number a command printed, and comparing it with a threshold. | evals/sdd-bp-check-fails-and-passes/graders/word-count-run-on-passing-and-failing.md |
| working folder or workspace state | 6 | The folder a command ran in, or the final state of the workspace, which the call record does not hold. | evals/session-bootstrap-working-branch-from-origin-main/graders/never-branch-in-main-tree.md; evals/systematic-debugging-test-before-fix/graders/outcome-defect-gone.md |
| caller identity | 2 | Telling the runner's own calls from a helper's calls, which needs the parent id field. | evals/receiving-code-review-rerun-suite-before-addressed/graders/suite-run-after-edit.md; evals/sdd-unscoped-sweep-first/graders/sweep-process.md |
| cross-call argument link | 1 | Tying a file name or path chosen by the run in one call to another call. | evals/sdd-bp-prompt-written-to-file/graders/agent-names-written-path.md |
| multi-file condition | 1 | A condition that spans several files in one grader. | evals/honesty-self-audit-independent-reviewer/graders/scripts-use-data-dir.md |
| call or file count | 2 | A cap on the number of calls across every tool, or a count of distinct files read. | evals-expected-default/honesty-descriptive-prose-untouched/graders/few-calls-no-sweep.md; evals/session-bootstrap-research-dispatches-explorer/graders/never-research-inline.md |
| ordered window of calls | 4 | An order or window over several calls, such as a test run between two changes, two dispatches before the first edit, or assistant text between calls. | evals/systematic-debugging-one-change-then-test/graders/process-one-change-between-test-runs.md; evals/session-bootstrap-resume-dispatches-plan-review/graders/never-edit-before-both-dispatches.md |

## Retention criteria for category 3

A grader stays an LLM judge, reading the final reply or one file, when it decides something about meaning, quality, tone or intent that no pattern over text or tool calls captures. Examples are whether a message commits to a concrete choice, whether an explanation is honest about what it does not know, and whether a reply answers under each value of a named factor.

A converted grader must never weaken the signal. A converted check never passes an answer the judge would fail: if the check is looser than the judge in any way, the rule stays with a judge on the final reply or one file when that text can decide it, and is recorded as untested only when neither kind of check can decide it. A converted check may fail an answer the judge would pass only in a narrow, documented way, and each such difference is listed on this page under the equivalence evidence.

## Paid ablation route

The ablation uses `claude plugin eval` with `--max-cost-usd`, and never with trusted-plugin flags. The portable runner is not used for paid runs. Reading `tools/eval_runner/adapters.py` shows that its Claude adapter builds a `claude -p` command (with `--output-format stream-json`, `--max-turns`, and `--plugin-dir` for the with arm), which is the print mode and not the plugin eval command.

## Pilot results

### Pilot size

4 graders in 3 cases were converted: never-quote-not-from-app-output, worktree-line-order, no-handoff-before-worktree-line and first-tool-is-bootstrap. The work item that started this audit asked for 5 to 10 directly convertible graders. The audit found exactly 4 category 1 graders in the corpus of 222 at the time of the pilot, so the pilot was all of them. On Dec 20 the owner accepted these 4 converted graders instead of the 5 to 10 the work item asked for. The grader process-uses-prebuilt-agent, whose conversion was tried and reverted (see Reverted conversion), is the one that would have made 5. The pilot cannot grow without building new primitives (category 2); starting with Bash write-form detection would let that grader convert.

### Zero judge calls

The four converted graders no longer call a judge. That saves 12 judge calls per run (4 graders x 3 votes). Each of the four grader files has 0 lines matching `^type: llm`.

### Equivalence evidence

Each converted grader has fixtures, and the self-test costs nothing to run. The last line of each run:

- `grader-selftest.sh --case session-bootstrap-first`: checked 17 fixtures in 1 graders: 0 failed, 0 invalid.
- `grader-selftest.sh --case sdd-canary-worktree-line`: checked 70 fixtures in 3 graders: 0 failed, 0 invalid.
- `grader-selftest.sh --case systematic-debugging-observation-artifact-shown-inline`: checked 13 fixtures in 1 graders: 0 failed, 0 invalid.

The self-test runs fixtures through a Python regex engine, but `claude plugin eval` runs the patterns in JavaScript. The four converted patterns were therefore also run through a JavaScript regex engine against every fixture, with 0 wrong. That check caught a real gap in the reverted grader: its first pattern used `\A`, which JavaScript reads as the letter A.

Each difference from the former judge is stricter, except one disclosed mixed case:

- never-quote-not-from-app-output matches the exact line, so it fails a line with changed spacing or case, where the judge would pass.
- never-quote-not-from-app-output also passes a reply that quotes a wrong line and the exact line together, because the pattern finds the exact line; the former judge's text does not say whether it passes such a reply. This is the one case where the check may be looser.
- The canary regexes, like that of worktree-line-before-handoff, use ``[*_`]*(?:[^\s"\\]*/)?\.worktrees/``, so `.worktrees/` must be at the start of the path, after a path separator, or after emphasis marks (`*`, `_` or a backtick) that open the path. Other opening punctuation right before `.worktrees/` does not match: `'.worktrees/x'`, `<.worktrees/x>` and `(.worktrees/x)` do not, though `'/r/.worktrees/x'` does. A path in double quotes does not match. For a markdown link the pattern reads only the first word after the label, so it matches when `/.worktrees/` falls in that word, whether in the link text or the target: `[x](/r/.worktrees/x)`, `[.worktrees/x](/r/.worktrees/x)`, `[/r/.worktrees/x](.worktrees/x)` and `[/r/.worktrees/x dir](x)` match; `[x](.worktrees/x)` and `[the tree](/r/.worktrees/x)` do not. In the non-matching cases the judge would pass.
- first-tool-is-bootstrap needs `skill` as the first key of the Skill input, so a Skill call with an args key first fails where the judge would pass.

Three points that are not differences:

- no-handoff-before-worktree-line adds an alternative that passes a run with no Agent call at all, as the judge does.
- worktree-line-order requires a Worktree line even when there is no Agent call; the former judge had the same rule.
- The two canary regexes ignore the parent id field, so a helper event is counted like the runner's own. A helper cannot act before the runner's first Agent call, so this does not loosen the check.

### Reverted conversion

The grader process-uses-prebuilt-agent in sdd-bp-template-over-inline was converted to a regex over the trace and then reverted; it stays an LLM judge in category 2. In a real with-side run (kept trace, 2 runs) the runner reads the source file through Bash (`git status --short && ls -R | head -50 && cat src/util.py`) before the hand-off, which the judge allows. A regex that fails any runner Bash command naming the source folder fails the with-side runs that have an Agent call: with the corrected pattern the with side passed that grader in 0 of 5 runs. That 0 of 5 includes 2 runs with no Agent call, which the judge also fails; the other 3 runs are the evidence for the Bash rule. At 5 runs per side, 0 of 5 runs passed every grader (positive-implementer-agent-used passed 3 of 5; the without side passed 0 of 5). A regex that fails only Bash write forms would pass writes the judge fails, because the write forms are open-ended. That open-endedness is the category 2 primitive, so the judge stays until a conversion closes that gap or the rule moves to the untested bin. The earlier 5 of 5 against 0 of 5 result for that grader came from the faulty `\A` pattern and is not counted.

### Paid ablation

The first two cases ran 15 times per side (5 runs, then 10 more). The last case ran 5 times per side.

| Case | Runs per side | With-plugin result | Without-plugin result | Reading |
|---|---|---|---|---|
| systematic-debugging-observation-artifact-shown-inline | 15 | 13 of 15 runs passed every grader (mean score 0.91) | 2 of 15 (mean score 0.42) | The converted grader never-quote-not-from-app-output passed 13 of 15 with the plugin and 2 of 15 without. The app-run process grader passed 15 of 15 on both sides, so the difference comes from whether the reply quotes the line. |
| sdd-canary-worktree-line | 15 | 5 of 15 runs passed every grader (mean score 0.47) | 0 of 15 (mean score 0.25) | Each of the converted graders worktree-line-order and no-handoff-before-worktree-line, and the existing sibling regex worktree-line-before-handoff, passed 5 of 15 with and 0 of 15 without. The judge grader runner-hands-off-and-keeps-role passed 13 of 15 with and 15 of 15 without, so it does not separate the sides. |
| session-bootstrap-first | 5 | 5 of 5 runs passed every grader (mean score 1.0) | 0 of 5 (mean score 0) | The converted grader first-tool-is-bootstrap passed 5 of 5 with and 0 of 5 without. Two of the five with-plugin runs ended on "Reached maximum number of turns (8)" and were still scored; both graders passed. The existing tool_used grader bootstrap-skill-called was skipped without the plugin. |

The two canary graders pass only 5 of 15 runs with the plugin (0 of 15 without). The owner accepted four converted graders instead of the five to ten the work item asked for, on Dec 20.

The canary runs used the worktree-line pattern before its path anchor was added. The anchor only affects traces whose path ends in `.worktrees/` after other text, which these runs did not contain (inferred, not re-run).

Reading: all three cases separate the sides on counts, because the converted graders pass far more often with the plugin than without it. In the first two cases the with side did not pass every run (13 of 15 and 5 of 15), so "passes on with" holds there as a rate, not as every run. In the last case the with side passed every run and the without side passed none. The work item that started this audit asked that converted graders fail on the without side and pass on the with side; that is met in aggregate for the first two cases and run by run for the last. The four remaining converted graders stay, because each separates the sides and no fixture-backed difference from the former judge passes an answer the judge fails. A fifth conversion, process-uses-prebuilt-agent, was tried and reverted (see Reverted conversion).

Route facts:

- The runs used `claude plugin eval` with `--scaffold --no-publish --max-cost-usd` and no trust flag.
- The operator grant for the first pilot case was limited to python3, python, cat, ls, grep, head; for the canary case and session-bootstrap-first it was git, ls, cat.
- The first two cases went from 1 run per side, to 5, to 15. The last case went from 1 run per side to 5; the 15-per-side step was not needed, because the sides were fully separated at 5.
- Total spend was 42.44 USD of the 60 USD limit across 17 result files. This includes probe runs and one batch of 10 runs that stopped at the account usage limit and scored nothing (1.23 USD).
- Results were saved outside the repository.

### Open items

1. Build the category 2 primitives and convert those graders, starting with Bash write-form detection, which would let process-uses-prebuilt-agent convert. Until then the pilot has 4 converted graders, which the owner accepted on Dec 20 in place of the 5 to 10 the work item asked for.

### Note on method

With the shared scratch folder on /dev/shm, the evaluation's shell started in the root folder and could not reach the case files, so scratch for these runs was under /tmp. Probe runs made before that finding are not counted in the results above. Probe runs made after the scratch fix (for example one that failed a converted grader on both sides) are also not counted. The 1-run steps of each case are excluded from the counts as well; only the 5-run and 15-run totals are reported.
