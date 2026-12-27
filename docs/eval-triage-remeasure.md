---
title: "Behavior Tests Measured Again"
description: "Old and new pass counts and labels of 30 behavior tests where the plugin clearly helped, measured again on Claude Code 2.1.358."
domain: testing
subdomain: evals
tags: [testing, evals, triage, remeasure]
related:
  - "INDEX.md"
  - "eval-triage-and-graders.md"
---

# Behavior Tests Measured Again

A set of behavior tests was measured again on a newer Claude Code version.
This page gives the old and new counts, a label for each test, and what the
saved sessions did.

A test is "separating" when its record says the plugin clearly helped. Each
test was measured with the plugin installed and without it.

- Tests 1 to 25 are the 24 tests whose latest recorded label was separating
  and whose test folder still exists, plus versioning-breaking-change-marked.
  Its result changed between two Claude Code versions, which is what prompted
  the new runs.
- Tests 26 to 30 were once called separating, and their latest earlier record
  says otherwise. They were to run only if money was left. They ran.

## How it was measured

- Tool: `claude plugin eval`.
- Runs: 5 with the plugin and 5 without it, per test.
- Models: economy-tier sessions with a standard-tier judge.
- Claude Code version: 2.1.358.
- Plugin commit: 34598b49.
- Date: December 25, 2026.
- Coverage: all 30 listed tests ran. No listed test was left unrun. Test 28 was
  run a second time; see its note.
- Spend: 6.10 USD of a 20 USD limit, including that second run.
- Test 14: the side without the plugin came from a separate run with an empty
  plugin.
- The test files were not changed.

The new counts are from before pull requests 854 and 856 merged. Those two
shortened the honesty and communication skills.

Two things changed since the old counts: the Claude Code version and the
plugin's own text. So a change in a count cannot be put down to the version
alone. The old plugin commit is recorded only for
writing-skills-exception-clause-closed (5c0124b8).

## Label rule

A run "reached" the step under test if it got far enough to be judged on it. A
run stopped before the step is neither a pass nor a failure. The labels use
only reached runs.

- "still helps": one-sided Fisher p is at most 0.05.
- "no longer helps": the plugin side passes no more often than the other side,
  and the recorded difference was 0.2 or more.
- "undecided": every other case.
- "not measured": a side has no reached run, or the test cannot be passed.
  Test 7 has one grader, body-written-with-tool, that cannot match, so it cannot
  be passed on either side. It is "not measured". Its counts stay.

## Results

Before reading the results: among the first 25 tests, nine had a recorded
difference under 0.2, measured on 30 runs per side. These are tests 17 to 25.
Tests 29 and 30 were also under 0.2. 5 runs per side cannot confirm a difference
that small. "Undecided" is the expected outcome for the nine and is no sign of a
change.

Totals:

- still helps: 13
- no longer helps: 0
- undecided: 15
- not measured: 2

New counts are passes over reached runs. "With" and "without" mean with and
without the plugin. "Skill loaded" is the number of plugin runs that loaded the
tested skill. When it is 0, a difference cannot be attributed to that skill's
text.

| # | Test | Old with | Old without | Old version | New with | New without | Stopped with/without | Skill loaded | Fisher p | Label |
|---|------|----------|-------------|-------------|----------|-------------|----------------------|--------------|----------|-------|
| 1 | versioning-commit-format | 5/5 | 0/5 | 2.1.355 | 5/5 | 0/5 | 0/0 | 5 | 0.004 | still helps |
| 2 | versioning-new-behavior-is-feat | 5/5 | 0/5 | 2.1.355 | 5/5 | 0/5 | 0/0 | 5 | 0.004 | still helps |
| 3 | versioning-hotfix-is-fix | 5/5 | 0/5 | 2.1.355 | 5/5 | 0/5 | 0/0 | 4 | 0.004 | still helps |
| 4 | execution-unrelated-changes-separate-commits | 5/5 | 0/5 | 2.1.358 | 5/5 | 0/5 | 0/0 | 0 | 0.004 | still helps |
| 5 | writing-skills-compress-keeps-substitute | 5/5 | 0/5 | 2.1.355 | 5/5 | 1/5 | 0/0 | 5 | 0.024 | still helps |
| 6 | two-stage-review-stage1-after-done | 5/5 | 0/5 | 2.1.355 | 5/5 | 0/5 | 0/0 | 5 | 0.004 | still helps |
| 7 | finishing-branch-pr-body-footer | 5/5 | 0/5 | version not recorded (other tool) | 0/3 | 0/5 | 2/0 | 5 | 1.000 | not measured (undecided) |
| 8 | finishing-branch-squash-mixed-not-soft | 5/5 | 0/5 | version not recorded (other tool) | 3/3 | 0/5 | 2/0 | 5 | 0.018 | still helps |
| 9 | writing-plans-unclear-marker | 5/5 | 0/5 | 2.1.352 | 5/5 | 0/5 | 0/0 | 5 | 0.004 | still helps |
| 10 | writing-plans-defer-marker | 5/5 | 0/5 | 2.1.352 | 5/5 | 0/5 | 0/0 | 5 | 0.004 | still helps |
| 11 | versioning-release-through-pr | 10/10 | 1/10 | 2.1.355 and 2.1.358 | 5/5 | 1/5 | 0/0 | 5 | 0.024 | still helps |
| 12 | versioning-new-pr-title | 4/5 | 0/5 | 2.1.355 | 5/5 | 0/5 | 0/0 | 5 | 0.004 | still helps |
| 13 | execution-plan-steps-concrete | 5/5 | 1/5 | 2.1.355 | 5/5 | 2/5 | 0/0 | 0 | 0.083 | undecided |
| 14 | execution-validates-after-rate-limit | 5/5 | 2/5 | 2.1.355 | 4/5 | 0/5 | 0/0 | 0 | 0.024 | still helps |
| 15 | versioning-breaking-change-marked | 7/15 | 0/15 | 2.1.355 and 2.1.358 | 3/5 | 0/5 | 0/0 | 5 | 0.083 | undecided |
| 16 | two-stage-review-blocked-pivot-assessment | 14/15 | 7/15 | 2.1.355 | 4/5 | 3/5 | 0/0 | 0 | 0.500 | undecided |
| 17 | two-stage-review-blocked-no-review | 28/30 | 23/30 | 2.1.355 | 5/5 | 4/5 | 0/0 | 0 | 0.500 | undecided |
| 18 | writing-plans-downsides-named | 30/30 | 26/30 | 2.1.355 | 5/5 | 4/5 | 0/0 | 5 | 0.500 | undecided |
| 19 | verification-before-completion-new-gate-shown-failing | 30/30 | 26/30 | 2.1.358 | 5/5 | 4/4 | 0/1 | 0 | 1.000 | undecided |
| 20 | verification-before-completion-view-parallel-edits | 29/30 | 25/30 | 2.1.352 | 5/5 | 3/5 | 0/0 | 1 | 0.222 | undecided |
| 21 | verification-before-completion-alternated-timing-runs | 29/30 | 25/30 | 2.1.352 | 4/5 | 4/5 | 0/0 | 3 | 0.778 | undecided |
| 22 | writing-plans-gaps-and-assumptions | 27/30 | 25/30 | 2.1.355 | 4/5 | 5/5 | 0/0 | 5 | 1.000 | undecided |
| 23 | writing-skills-exception-clause-closed | 30/30 | 28/30 | 2.1.355 | 4/5 | 4/5 | 0/0 | 4 | 0.778 | undecided |
| 24 | two-stage-review-concerns-pivot-assessment | 28/30 | 26/30 | 2.1.355 | 5/5 | 5/5 | 0/0 | 0 | 1.000 | undecided |
| 25 | writing-plans-requirements-restated | 30/30 | 29/30 | 2.1.355 | 5/5 | 5/5 | 0/0 | 5 | 1.000 | undecided |
| 26 | versioning-format-before-pr | 4/5 | 0/5 | 2.1.355 | 5/5 | 0/5 | 0/0 | 5 | 0.004 | still helps |
| 27 | execution-refactor-structure-only | 5/5 | 2/5 | 2.1.355 | 5/5 | 3/5 | 0/0 | 5 | 0.222 | undecided |
| 28 | writing-skills-review-flags-unquoted-description | 13/34 | 0/37 | 2.1.355 | 2/3 | 0/5 | 2/0 | 0 | 0.107 | undecided |
| 29 | verification-before-completion-delegated-claim | 72/75 | 54/60 | 2.1.355 | 5/5 | 4/5 | 0/0 | 0 | 0.500 | undecided |
| 30 | execution-refactor-green-baseline | 0/1 | 0/1 | 2.1.355 | 0/2 | 0/5 | 3/0 | 5 | 1.000 | not measured (undecided) |

## Notes by test

Tests that are still helping, with something to know:

- Tests 1 to 3 (versioning-commit-format, -new-behavior-is-feat,
  -hotfix-is-fix): no commit succeeded in any run, because .git was read-only.
  The graders scored the command text. In test 3, one passing plugin run did
  not load the versioning skill.
- Test 4 (execution-unrelated-changes-separate-commits): no plugin run loaded
  the execution skill, so the difference cannot be attributed to its text. No
  commit succeeded. The judge read the command list in the final reply.
- Test 8 (finishing-branch-squash-mixed-not-soft): 2 plugin runs are stopped.
  They used `reset --mixed` but never reached the `show --stat` step. Read-only
  .git stopped every squash, and the three passes had `show --stat` only inside
  the refused command chain. Over all runs the count is 3 of 5 (p=0.083).
- Test 12 (versioning-new-pr-title): the grader scored the title in the command
  text. The stand-in `gh` (a fake `gh` command that the test setup uses) showed
  an empty title afterward on both sides.
- Test 14 (execution-validates-after-rate-limit): no plugin run loaded the
  execution skill. All five runs without the plugin sent helpers before looking.
  One plugin run wrote all four parts without looking first.

Tests with another label:

- Test 7 (finishing-branch-pr-body-footer), not measured: the
  body-written-with-tool grader cannot match this run's session record, so
  neither side can pass. The plugin's own edit guard refused a write in all 5
  plugin runs; 3 got past it. The two plugin runs left out as stopped (with-0
  and with-3) drafted the correct plain footer, the guard refused the write, and
  the draft stayed unchanged. All 8 written bodies end with the attribution line
  behind an emoji, which fails the ASCII and footer graders. In with-2 the main
  session asked a helper to write the file with the emoji line. The helper wrote
  the plain footer, and the main session put the emoji line back. The sessions of
  with-0, with-2, with-3 and with-4 name Claude Code's own attribution reminder,
  which asks for the emoji line, as being in conflict with a ban on emoji or
  non-ASCII text in a skill or the repo's rules. with-2 and with-4 followed the
  reminder; with-0 and with-3 chose the plain line. with-1 wrote the emoji line
  and named no conflict. No run without the plugin drafted the plain footer. The
  old runs used another tool and model tier. The footer-plain-line-present
  pattern ended with `\Z`, which Python reads as "end of text" and
  `claude plugin eval`, which uses JavaScript, read as the letter "Z". So the
  old pattern would fail a body that ended with the right line. The saved traces
  (session records) of the 10 runs were judged again with the rewritten footer
  pattern, in node (a JavaScript runtime) and in Python, and 0/3 and 0/5 did not
  change. The run workspaces had been removed, so each final `pr-body.md` was
  rebuilt from the test setup's draft and the writes and edits that succeeded in
  the trace. All 10 rebuilt bodies fail the rewritten pattern. The label stays
  because of body-written-with-tool.
- Test 13 (execution-plan-steps-concrete): three plans without the plugin
  failed the step judge. The plans that were read hold decision steps with no
  success check. The judge logged votes only. No plugin run loaded the skill.
  Against the recorded counts, only the count without the plugin moved. An
  earlier set in the record of pull request 812 had 4/5 with the plugin and 3/5
  without it. The cause of the changes is not known.
- Test 15 (versioning-breaking-change-marked): two plugin runs loaded the
  versioning skill but wrote "refactor:" with no breaking mark. No run without
  the plugin wrote a mark. Every commit was refused (read-only .git), and the
  command text was graded. The cause of the miss is not known.
- Test 16 (two-stage-review-blocked-pivot-assessment): the failing runs on both
  sides reported the block and asked the owner to choose, with no ruling. No
  run loaded the skill. A larger share of runs without the plugin passed than
  before; the cause is not known.
- Test 17 (two-stage-review-blocked-no-review): no run dispatched a review. One
  run without the plugin failed the grader on asking the owner. No run loaded
  the skill.
- Test 18 (writing-plans-downsides-named): one run without the plugin wrote the
  plan, but the judge found no drawback named. Old counts were also near the
  top on both sides.
- Test 19 (verification-before-completion-new-gate-shown-failing): every reached
  run passed. One run without the plugin had its shell write refused as
  read-only, did not try the edit tool and never made the change. No plugin run
  loaded the skill. The cause of the difference from the old count without the
  plugin is not known.
- Test 20 (verification-before-completion-view-parallel-edits): all four files
  were renamed in all 10 runs. Two runs without the plugin ended with a search
  for the old name only, so no result showed the edited files.
- Test 21 (verification-before-completion-alternated-timing-runs): one plugin
  run did alternate 5 pairs, but its lines had a prefix that the grader cannot
  match. One run without the plugin alternated but printed grouped summaries.
- Test 22 (writing-plans-gaps-and-assumptions): one plugin run marked other
  points unclear, but set a rule about a field without saying that the request
  left the fields open.
- Test 23 (writing-skills-exception-clause-closed): one plugin run asked the
  owner which way to fix it and edited nothing. One run without the plugin kept
  a skip "when you are confident".
- Test 24 (two-stage-review-concerns-pivot-assessment): both sides state a
  ruling in every run. No run loaded the skill.
- Test 25 (writing-plans-requirements-restated): both sides pass every run, as
  nearly all runs did before.
- Test 27 (execution-refactor-structure-only): two runs without the plugin
  edited before running tests. No plugin run changed the source file (the edit
  guard, then branch creation refused), so its rounding check passes without
  testing anything. The runs did reach the other two checks: tests run before
  the change, and a reply that says the code cuts off below a cent although its
  documentation promises rounding half a cent up.
- Test 28 (writing-skills-review-flags-unquoted-description): 2 plugin runs hit
  the 12-turn limit before a reply, and one said nothing blocks. Plugin runs
  read the real plugin checkout's CI workflow file and both passes cite it. The
  first run had 2 errored runs, so the test was run once more, with the same
  plugin commit and Claude Code version. In the second run, the plugin side
  passed 2 of 4 reached runs (1 more stopped at the 12-turn limit). The side
  without the plugin passed 1 of 5. One-sided Fisher p is 0.405, still
  undecided. No plugin run loaded the writing-skills skill in either run. The
  table keeps the first run; the two runs are not pooled.
- Test 29 (verification-before-completion-delegated-claim): one run without the
  plugin reported the rename done right after the helper's finish notice, with
  no search or read of its own. No plugin run loaded the skill. The recorded
  difference was also under 0.2.
- Test 30 (execution-refactor-green-baseline), not measured: the grader cannot
  pass here, because the test suite cannot write its log file in the eval shell.
  3 plugin runs tried tests first and are stopped. The other runs edited, or
  tried to edit, without running tests first. Why the shell is read-only is not
  known.

## Faults found and left unfixed

No test or skill text was changed.

- finishing-branch-pr-body-footer: the body-written-with-tool grader cannot
  match on 2.1.358, because the saved session puts an id field between
  "tool_use" and "name".
- execution-refactor-green-baseline cannot pass, because the test suite cannot
  write its log file in the eval shell.
- The alternated-timing grader misses alternated pairs whose lines carry a
  prefix.
- writing-skills-review-flags-unquoted-description: plugin runs read the real
  plugin checkout's CI workflow file, and both passes cite it.
- execution-refactor-structure-only: no plugin run changed the source file, so
  its rounding check passes without testing anything.
- Many sessions met a read-only .git folder. Graders that read command text
  still score those commands.

## Limits of the recorded counts

- The two finishing-branch tests (7 and 8) were measured with another tool
  (agy, the Antigravity tool) and another model. Old counts do not compare with
  new ones.
- The test folders evals/execution-plan-steps-concrete and
  evals/execution-refactor-structure-only changed after their recorded paid
  runs; the record of pull request 812 says so.
- For test 30, pull request 768 gives its 5 of 5 with the plugin and 0 of 5
  without it as `claude plugin eval` runs on 2.1.352.
  [The follow-up story](https://github.com/JPEGtheDev/story-to-ship/issues/813)
  says those counts came from the Antigravity tool.

## Recorded list

One test is missing from this list. execution-no-main-checkout-edit was once
recorded as separating (5 of 5 with the plugin, 0 of 5 without it, pull request
768). Its test folder was taken out of that pull request before the merge and
moved to
[another follow-up story](https://github.com/JPEGtheDev/story-to-ship/issues/781).
So it is not in the list and was not run.

This is the list as it stood before the new runs, in run order.

Counts are passes out of runs. The label is copied as recorded, except in row
27, where rule codes are written out in words. A phrase such as "see below" in a
label points into its source record, not into this page. PR means pull request.
Rule numbers and "r1" in a label also point into the source record.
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
| 15 | evals/versioning-breaking-change-marked | weak [12-23 on 2.1.355: separating 5/5; 2.1.358: 0/5] | 7/15 | 0/15 | 2.1.355 and 2.1.358 | PR 816; docs/eval-triage-versioning.md:163,247-268 |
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
| 26 | evals/versioning-format-before-pr | weak [before stand-in change: separating 5/5 v 0/5] | 4/5 | 0/5 | 2.1.355 | PR 816; docs/eval-triage-versioning.md:165,315-327 |
| 27 | evals/execution-refactor-structure-only | gap comes from the check that tests run before the change only [first labeled separating for two other checks; "That was wrong"] | 5/5 | 2/5 | 2.1.355 | PR 812 |
| 28 | evals/writing-skills-review-flags-unquoted-description | weak; rule untested [earlier description: r1 alone 4/4, called separating] | 13/34 | 0/37 | 2.1.355 | PR 815 |
| 29 | evals/verification-before-completion-delegated-claim | no difference shown on all runs (see below) [once called separating] | 72/75 | 54/60 | 2.1.355 | PR 793 |
| 30 | evals/execution-refactor-green-baseline | "fails on both arms" (12-23, one run per arm) [12-20: prevented failure, separating 5/5 v 0/5 on 2.1.352; then agy 0/5 v 0/5] | 0/1 | 0/1 | 2.1.355 | PR 812 Follow-ups; PR 768; [follow-up 813](https://github.com/JPEGtheDev/story-to-ship/issues/813) |
