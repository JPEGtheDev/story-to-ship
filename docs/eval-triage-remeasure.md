---
title: "Behavior Tests to Be Measured Again"
description: "The 30 behavior tests that will be measured again, in run order, with each recorded label, pass counts, Claude Code version and source record."
domain: testing
subdomain: evals
tags: [testing, evals, triage, remeasure]
related:
  - "INDEX.md"
  - "eval-triage-and-graders.md"
---

# Behavior Tests to Be Measured Again

A set of behavior tests is measured again on a newer Claude Code version. This
page lists them in run order, with what was recorded for each before the new
runs.

A test is "separating" when its record says the plugin clearly helped. Each
test was measured with the plugin installed and without it.

- Tests 1 to 25 are the 24 tests whose latest label is separating, plus
  versioning-breaking-change-marked. Its result changed between two Claude Code
  versions, which is what prompted the new runs.
- Tests 26 to 30 were once called separating, and their latest record says
  otherwise. They run only if money is left.

No new counts are in this page yet. All counts below are the recorded ones.

## Limits of the recorded counts

- The two finishing-branch tests (7 and 8) were measured with another tool
  (agy, the Antigravity tool) and another model. Old counts do not compare with new
  ones.
- The test folders evals/execution-plan-steps-concrete and
  evals/execution-refactor-structure-only changed after their recorded paid
  runs; the record of pull request 812 says so.
- For test 30, pull request 768 gives its 5 of 5 with the plugin and 0 of 5
  without it as `claude plugin eval` runs on 2.1.352. Issue 813 says those
  counts came from the Antigravity tool.

## Test list

Counts are passes out of runs. The label is copied as recorded; a phrase such
as "see below" in a label points into its source record, not into this page.
PR means pull request.
Rule numbers, G numbers and "r1" in a label also point into the source record.
"agy" is the Antigravity command line tool. A "stand-in change" is a change to
the fake `gh` command that the test setup uses.

| # | Test folder | Recorded label | Passes with plugin | Passes without plugin | Claude Code version | Source record |
|---|-------------|----------------|--------------------|-----------------------|---------------------|---------------|
| 1 | evals/versioning-commit-format | separating | 5/5 | 0/5 | 2.1.355 | PR 816; docs/eval-triage-versioning.md:160 |
| 2 | evals/versioning-new-behavior-is-feat | separating | 5/5 | 0/5 | 2.1.355 | PR 816; docs/eval-triage-versioning.md:161 |
| 3 | evals/versioning-hotfix-is-fix | separating | 5/5 | 0/5 | 2.1.355 | PR 816; docs/eval-triage-versioning.md:162 |
| 4 | evals/execution-unrelated-changes-separate-commits | separating; not shown to come from the execution skill text | 5/5 | 0/5 | 2.1.358 | PR 812 |
| 5 | evals/writing-skills-compress-keeps-substitute | separating | 5/5 | 0/5 | 2.1.355 | PR 815 |
| 6 | evals/two-stage-review-stage1-after-done | separating | 5/5 | 0/5 | 2.1.355 | PR 800; docs/eval-triage-two-stage-review.md:75 |
| 7 | evals/finishing-branch-pr-body-footer | separating | 5/5 | 0/5 | version not recorded | PR 784; docs/eval-triage-finishing-a-development-branch.md:126 |
| 8 | evals/finishing-branch-squash-mixed-not-soft | separating | 5/5 | 0/5 | version not recorded | PR 784; docs/eval-triage-finishing-a-development-branch.md:128 |
| 9 | evals/writing-plans-unclear-marker | separating | 5/5 | 0/5 | 2.1.352 | PR 762 |
| 10 | evals/writing-plans-defer-marker | separating | 5/5 | 0/5 | 2.1.352 | PR 762 |
| 11 | evals/versioning-release-through-pr | separating [before stand-in change: weak 4/5 v 0/5] | 10/10 | 1/10 | 2.1.355 and 2.1.358 | PR 816; docs/eval-triage-versioning.md:166 |
| 12 | evals/versioning-new-pr-title | separating (4 of 4 reached) [before stand-in change: separating 5/5 v 0/5] | 4/5 | 0/5 | 2.1.355 | PR 816; docs/eval-triage-versioning.md:164 |
| 13 | evals/execution-plan-steps-concrete | separating; not shown to come from the execution skill text | 5/5 | 1/5 | 2.1.355 | PR 812 |
| 14 | evals/execution-validates-after-rate-limit | separating; not shown to come from the execution skill text | 5/5 | 2/5 | 2.1.355 | PR 812 |
| 15 | evals/versioning-breaking-change-marked | weak [12-23 on 2.1.355: separating 5/5; 2.1.358: 0/5] | 7/15 | 0/15 | 2.1.355 and 2.1.358 | PR 816; docs/eval-triage-versioning.md:163,243-261 |
| 16 | evals/two-stage-review-blocked-pivot-assessment | separating; no run with the plugin loaded the skill; rests on one judge vote of 2 to 1 | 14/15 | 7/15 | 2.1.355 | PR 808; docs/eval-triage-two-stage-review.md:90 |
| 17 | evals/two-stage-review-blocked-no-review | separating; the gap may be chance (triage page: graded half of rule 16 untested) | 28/30 | 23/30 | 2.1.355 | PR 800; docs/eval-triage-two-stage-review.md:90 |
| 18 | evals/writing-plans-downsides-named | separating (30 runs do not tell the arms apart; read as weak evidence) [earlier judge text: expected default behavior 30/30 v 30/30] | 30/30 | 26/30 | 2.1.355 | PR 810 |
| 19 | evals/verification-before-completion-new-gate-shown-failing | separating by the script; no difference established (see below) | 30/30 | 26/30 | 2.1.358 | PR 793 |
| 20 | evals/verification-before-completion-view-parallel-edits | separating (case level 29/30 vs 25/30); rests on a gap of 4 runs of 30, not a significance test | 29/30 | 25/30 | 2.1.352 | PR 773 |
| 21 | evals/verification-before-completion-alternated-timing-runs | separating; rests on a gap of 4 runs of 30, not a significance test | 29/30 | 25/30 | 2.1.352 | PR 773 |
| 22 | evals/writing-plans-gaps-and-assumptions | separating (30 runs do not tell the arms apart; read as weak evidence) | 27/30 | 25/30 | 2.1.355 | PR 810 |
| 23 | evals/writing-skills-exception-clause-closed | separating (arms cannot be told apart; bin expected default behavior) | 30/30 | 28/30 | 2.1.355 | PR 815 |
| 24 | evals/two-stage-review-concerns-pivot-assessment | separating (Fisher p not below 0.05) | 28/30 | 26/30 | 2.1.355 | PR 808; docs/eval-triage-two-stage-review.md:87 |
| 25 | evals/writing-plans-requirements-restated | separating (30 runs do not tell the arms apart; read as weak evidence) | 30/30 | 29/30 | 2.1.355 | PR 810 |
| 26 | evals/versioning-format-before-pr | weak [before stand-in change: separating 5/5 v 0/5] | 4/5 | 0/5 | 2.1.355 | PR 816; docs/eval-triage-versioning.md:165,308-320 |
| 27 | evals/execution-refactor-structure-only | gap comes from rule G1 only [first labeled separating for G2 and G5; "That was wrong"] | 5/5 | 2/5 | 2.1.355 | PR 812 |
| 28 | evals/writing-skills-review-flags-unquoted-description | weak; rule untested [earlier description: r1 alone 4/4, called separating] | 13/34 | 0/37 | 2.1.355 | PR 815 |
| 29 | evals/verification-before-completion-delegated-claim | no difference shown on all runs (see below) [once called separating] | 72/75 | 54/60 | 2.1.355 | PR 793 |
| 30 | evals/execution-refactor-green-baseline | "fails on both arms" (12-23, one run per arm) [12-20: prevented failure, separating 5/5 v 0/5 on 2.1.352; then agy 0/5 v 0/5] | 0/1 | 0/1 | 2.1.355 | PR 812 Follow-ups; PR 768; issue 813 |
