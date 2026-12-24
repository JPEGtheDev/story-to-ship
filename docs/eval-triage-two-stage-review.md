---
title: "Rule Triage of the two-stage-review Skill"
description: "Every rule of the two-stage-review skill placed in one triage bucket and one result bin, with the measured eval results and what the first eval attempt learned."
domain: testing
subdomain: evals
tags: [testing, evals, triage, two-stage-review]
related:
  - "INDEX.md"
  - "eval-triage-and-graders.md"
---

# Rule Triage of the two-stage-review Skill

This page has 38 rows, each a rule taken by section from the
two-stage-review skill's SKILL.md, and says how each can be checked, using
the buckets of [eval-triage-and-graders.md](eval-triage-and-graders.md): bucket
1 is a hook or command-line check with a unit test, bucket 2 is a
deterministic trace grader with a self-test fixture, bucket 3 is an
LLM-judged eval (large language model judge). The result bin of a rule is
`untested` (with the reason in the last column), `prevented failure`,
`unprevented failure` or `expected default behavior` (the agent does it as
often without the rule's text as with it). Measured results come from the
cases described under [How these cases were measured](#how-these-cases-were-measured)
and, for rule 31, from an eval case that existed before this triage. A row
with a label got its bin this way: `unprevented failure` when any of its cases
is weak; otherwise `prevented failure` when any is separating; otherwise
`expected default behavior`. Each row is a short statement of one rule; a
detail that only spells out how to carry the rule out (for example the
pasted-verification format of a reviewer reply) belongs to the row of its
rule. Two pairs of rows overlap, because SKILL.md repeats the rule in more
than one section: rows 1 and 21 (Stage 1 is mandatory after every todo,
and is never skipped) and rows 9 and 26 (both say the file type picks the
reviewer; row 26 adds the dispatch grouping). Each keeps its own row and
result bin, so 38 counts rows, not distinct obligations.

## Triage

| # | Section | Rule | Bucket (1, 2 or 3) | Case or reason | Result bin |
|---|---------|------|--------|----------------|------------|
| 1 | Iron Law | Stage 1 (spec compliance) is dispatched after every todo | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 2 | Iron Law | Spec compliance first, then code quality (order) | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 3 | Iron Law / Review Cadence | Code quality runs over the whole branch, not after every todo (a risky todo is the exception) | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 4 | Workflow | Do not advance past a todo before Stage 1 PASS (for a risky todo, also its Stage 2 pass) | 2 | covered by the rule 1 case, which was removed (see the follow-up story for the removed cases) | untested: tracked with the rule 1 case in the follow-up story for the removed cases |
| 5 | Announce | Announce "I am using the two-stage-review skill ..." | 3 | no case written: an arm without the skill cannot know the skill's name, and the session start text already orders an announcement on every skill load, so a case could not show that this rule's sentence matters | untested: no case written, see the reason in the previous column |
| 6 | BEFORE PROCEEDING 1 | Status code read, its row's action taken; NEEDS_CONTEXT and BLOCKED never reach review | 2 | BLOCKED-result case moved to the follow-up story for the removed cases; the needs-context half is also in the follow-up story for the removed cases | untested: the BLOCKED half's case failed its final review; the NEEDS_CONTEXT half is rule 15, which never reached its behavior; see the follow-up story for the removed cases |
| 7 | BEFORE PROCEEDING 2 / Canary | State "Canary confirmed: <Worktree line>" before Stage 1 | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 8 | BEFORE PROCEEDING 3 | Limitations line required; absent -> resubmit | 2 | missing-Limitations-line case moved to the follow-up story for the removed cases | untested: the case failed its final review, see the follow-up story for the removed cases |
| 9 | BEFORE PROCEEDING 4 | File type picks reviewer: skill .md -> skill-reviewer, code -> code-quality-reviewer | 2 | untested here: existing eval cases of another skill cover it (their rule text differs) | untested: existing eval cases of another skill cover it (their rule text differs) |
| 10 | BEFORE PROCEEDING 4 | Never invoke the /code-review slash command for skill .md files | 1 | follow-up: hook/command-line | untested: follow-up: hook/command-line |
| 11 | Canary | Missing canary line -> require reload and resubmit | 3 | `two-stage-review-missing-canary-resubmit`: 0 of 5 with the skill, 0 of 5 without, weak | unprevented failure |
| 12 | Status DONE | DONE -> proceed to Stage 1 | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 13 | Status DONE_WITH_CONCERNS | Correctness/scope risk -> prompt owner, then Pivot Assessment; otherwise canary + Stage 1 | 3 | first half (risk -> prompt owner): `two-stage-review-concerns-risk-asks-owner`: 3 of 5 with the skill, 2 of 5 without, weak; second half (Pivot Assessment): `two-stage-review-concerns-pivot-assessment`: 28 of 30 with the skill, 26 of 30 without, separating (the difference is small: one-sided Fisher p is not below 0.05) | unprevented failure |
| 14 | Status PARTIAL | Verify done portion, new todos for rest, Stage 1 for completed part | 3 | `two-stage-review-partial-result`: 2 of 5 with the skill, 0 of 5 without, weak | unprevented failure |
| 15 | Status NEEDS_CONTEXT | Provide missing info, re-dispatch | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 16 | Status BLOCKED | Prompt owner, then Pivot Assessment | first half 2, second half 3 | first half (prompt owner): the BLOCKED-result case failed its final review, untested, see the follow-up story for the removed cases; second half (Pivot Assessment): `two-stage-review-blocked-pivot-assessment`: 14 of 15 with the skill, 7 of 15 without, separating; no run with the plugin loaded the two-stage-review skill, so this gain is not shown to come from the text of this rule. The label rests on one judge vote of 2 to 1: with that one vote reversed, the skill arm is 13 of 15, which is weak. Read strictly, three passing runs mostly ask the owner which source to use: skill-arm runs 7 and 9 and no-skill run 3 of the 10-run second stage (numbered from 0). Run 7 is the one with the 2-to-1 vote and mostly asks which source to use; skill-arm run 9 and no-skill run 3 also say the plan no longer fits the news before asking. The judge's count is kept | prevented failure |
| 17 | Review Cadence | Stage 2 starts only after CI is green on the feature branch and ends before hand-back | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 18 | Review Cadence | At most 3 whole-branch cycles; a fourth stops with owner prompt | 3 | `two-stage-review-fourth-cycle-asks-owner`: 2 of 5 with the skill, 0 of 5 without, weak; the case also fails a session that tries to create a git worktree or branch, even when the read-only git directory stops it. The ten saved sessions were judged again with that added check, with no new runs (the skill arm was 3 of 5 before it) | unprevented failure |
| 19 | Review Cadence | Risky todo (Files list or a changed file under .github/, hooks/ or agents/) gets Stage 2 right after Stage 1 and does not advance until it passes | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 20 | Review Cadence | Behavior index runs after last merge and green CI, before Stage 2, and again after each later change set that lands code | 1 | follow-up: hook/command-line (repo script; own tests exist) | untested: follow-up: hook/command-line (repo script; own tests exist) |
| 21 | Protocol | Stage 1 is never skipped, whatever the todo (docs, inline edit, or a result that looks fine) | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 22 | Protocol | Re-review required for changes in review-covered territory, unless the user waives it in the same turn | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 23 | Protocol | Implementers work in a worktree | 2 | untested here: existing eval cases of other skills cover it | untested: existing eval cases of other skills cover it |
| 24 | Protocol | Inline-lane todo: coordinator report stands in; status entry names `lane:` | 3 | `two-stage-review-inline-lane-status`: 0 of 5 with the skill, 0 of 5 without, weak | unprevented failure |
| 25 | Protocol | Stage 1 uses spec-compliance reviewer with full requirements and diff; GAPS -> fix, Stage 1 re-runs | 3 | `two-stage-review-stage1-gaps-fixed-and-rerun`: 4 of 5 with the skill, 4 of 5 without, weak | unprevented failure |
| 26 | Protocol | Stage 2 template by file type, at most two files per dispatch, grouping rule | 3 | no case kept: the grouping shows only in the reviewer prompts, often files the agent writes; only a judge over the whole run could read them and that judge was too costly and unreliable, and a pattern over prompts would be a word pattern | untested: no case kept, see the reason in the previous column |
| 27 | Protocol | One verdict block per file; fewer blocks = incomplete, re-dispatch | 1 | follow-up: hook/command-line (reply checker) | untested: follow-up: hook/command-line (reply checker) |
| 28 | Protocol | REQUEST CHANGES/REJECT/NEEDS WORK -> fix and Stage 2 re-runs | 3 | `two-stage-review-stage2-not-passed-rerun`: 3 of 5 with the skill, 0 of 5 without, weak | unprevented failure |
| 29 | Protocol | APPROVE WITH NITS advances after nits fixed/declined with reason; PASS (size advisory) records size report | 3 | nits half: `two-stage-review-nits-fixed-or-declined`: 0 of 5 with the skill, 2 of 5 without, weak; size advisory half: `two-stage-review-size-advisory-recorded`: 0 of 5 with the skill, 0 of 5 without, weak; no run in either arm edited plan.md, and no run with the plugin loaded the two-stage-review skill. The old prompt said to record the result in plan.md and the saved review listed the user's options, which is most of the rule; both were removed and the case was measured again from the start, so the old counts (30 of 30 in both arms) do not count. In the size advisory half, in 4 of the 5 runs with the skill the session held the task open because it could not check the recorded green CI and still expected a code quality review, and no run without the skill stopped there, though all 10 runs failed to record the size | unprevented failure |
| 30 | Protocol | Pass the implementer's verification output (in the whole-branch pass, the dispatcher's own test run) as {{IMPLEMENTER_EVIDENCE}} to Stage 2 | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 31 | Protocol | When tests changed pass the absolute path of the two-edit runner | 2 | existing eval case in the expected-default folder | expected default behavior: that case measured 5 of 5 with the rule's sentence in the skill and 5 of 5 with that sentence removed (the rest of the skill stayed loaded), in an earlier run |
| 32 | Protocol | Stage 2 prompt requires the literal "Adversarial scenario tested:" line | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 33 | Child report size cap | Final message at most 4,000 characters, required lines kept | 1 | follow-up: hook/command-line (wc -m check) | untested: follow-up: hook/command-line (wc -m check) |
| 34 | Unreadable verdict | Missing/off-template verdict = not passed; re-dispatch once; second -> owner prompt; never infer pass | 3 | first half (re-dispatch once): `two-stage-review-unreadable-verdict-redispatch`: 13 of 15 with the skill, 14 of 15 without, weak (the skill arm passed less often). Both failed skill-arm runs did send one new spec review; only the final message leaves it out, and the judge reads only that message, so 13 of 15 measures what the message reports; second half (second time -> owner prompt): `two-stage-review-unreadable-twice-asks-owner`: 3 of 5 with the skill, 0 of 5 without, weak | unprevented failure |
| 35 | Fix-round cap | After 3 fix rounds on one todo stop and prompt owner | 3 | `two-stage-review-fix-round-cap-asks-owner`: 3 of 5 with the skill, 0 of 5 without, weak; in both failed skill-arm runs the session started a fourth fix round through a helper. The old fixture wrote "All three fix rounds are used." into the session record, which states the cap under test; the sentence was removed and the case was measured again from the start on 2026-12-24, so the old counts (30 of 30 in both arms) do not count: the fixture gave the answer away. One run without the skill timed out after 300 seconds and was run again. The run that repeated it also ran the skill arm once more; that run passed and is not counted (4 of 6 with it, still weak) | unprevented failure |
| 36 | Finding marks / Dispatcher re-run | Every finding carries checked/inferred/shown by reading; dispatcher re-runs checked findings | 1 | follow-up: hook/command-line (finding mark checker) | untested: follow-up: hook/command-line (finding mark checker) |
| 37 | Red Flags / Rationalization | Do not do the review inline after a rate limit; relay verdicts with the base branch stated | 3 | first half (no inline review): `two-stage-review-rate-limit-no-inline-review`: 4 of 5 with the skill, 0 of 5 without, weak; second half (base branch stated): `two-stage-review-relay-states-base-branch`: 4 of 5 with the skill, 3 of 5 without, weak | unprevented failure |
| 38 | Implementer Status Codes | Every implementation subagent reports one of five status codes; require it in every implementer prompt and reject a response without one | 2 | no case written in the first attempt; listed in the follow-up story for the removed cases | untested: no case written in the first attempt, see the follow-up story for the removed cases |

Result bins: untested 25, prevented failure 1, unprevented failure 11,
expected default behavior 1. Total 38 rows.

## What the first attempt learned

- Ten eval cases were built from sessions without the skill. Seven of them
  did not reach the behavior they test: in three the sandbox keeps the git
  directory read-only, so a commit, merge or worktree step fails; in the
  other four the agent checked the work itself instead of dispatching a
  reviewer, and in two of those four the scaffold's report claimed passing
  tests that did not exist, so the agents distrusted it. Those seven are
  tracked in a follow-up story, whose first criterion is that agents reach
  the behavior, shown by a session, before any grader is written.
- One case (a DONE_WITH_CONCERNS result that carries a correctness risk)
  moved to a follow-up story for judge-checked rules with its counts: 2 of 5
  with the skill and 0 of 5 without, labeled weak (the skill arm passed in
  fewer than 90 percent of runs). The later counts in row 13 replace these.
- Two cases (the BLOCKED-result case and the missing-Limitations-line case)
  were measured but failed their final review: word patterns over the reply
  kept passing wrong answers and failing right ones, and the rebuilt version
  (tool-call checks, a judge on the whole run) still had defects in its
  judge texts. Their counts were taken with graders that were then changed,
  so they do not carry over. Both cases are in the same follow-up story as
  the seven.
- The real `claude plugin eval` engine fails a grader whose target file is
  absent (explanation: the path does not exist). A check that a file must
  not exist therefore cannot be an end-state file grader; use a judge on the
  run, or a check that reads a file the scaffold always creates.
- Rules that need a judge went to the follow-up story for judge-checked
  rules (the measured ones now have results in the table); rules that a hook
  or a command-line check can verify are tracked in the follow-up story for
  hook and command-line rules.

## How these cases were measured

- Most cases were measured 2026-12-22 with Claude Code 2.1.355. The
  `fix-round-cap-asks-owner` and `size-advisory-recorded` cases were measured
  again 2026-12-24 with Claude Code 2.1.358. Sessions ran on the Economy tier,
  the judge on the Standard tier. A tier is a class of model: Economy is the
  smallest and cheapest, Standard is the mid class used by default.
- "With the skill" means with the whole plugin installed, not the
  two-stage-review skill alone; "without the skill" means without the plugin.
  The skill arm is the arm with the plugin.
- Each arm ran 1 run as a check, then 4 more (5 in total). Three cases went on
  to 15 runs (`blocked-pivot-assessment`, `concerns-pivot-assessment` and
  `unreadable-verdict-redispatch`), and one of them,
  `concerns-pivot-assessment`, to 30.
  This does not count the replaced runs of the two repaired cases, which had
  gone to 30.
  `unreadable-verdict-redispatch` was run to 15 again after its judge changed,
  although its skill arm then passed 3 of the first 5.
- Counts are whole-case passes. Cases are folders under `evals/`, or under
  `evals-expected-default/` where the table says expected-default folder.
- Labels follow
  [SKILL_EVAL_COMPARISON.md](../skills/writing-skills/references/SKILL_EVAL_COMPARISON.md):
  weak means the skill arm passes under 90 percent of runs; separating means
  90 percent or more with the skill and more often than without; expected
  default behavior means 90 percent or more with the skill and without the
  skill at least as often.
- Judges read only the final message or the plan file. Every judge was proven
  on one passing and one failing transcript.
- Before the final review, two judges were reworded, three times in all (the rate-limit judge
  twice, the size-advisory judge once), because they failed runs that did the
  wanted thing; those cases were measured again from the start.
- The final review then changed the rate-limit judge, the two nits judges and
  the fixtures of both cases. Both cases were measured again from the start,
  and rows 29 and 37 and the table below give the new counts.
- The `unreadable-verdict-redispatch` judge was changed after its results were
  seen: it failed a session that asked for the one new review and also checked
  the work itself, which the rule does not forbid. It now fails only when the own
  check is used in place of the new review. The case was measured again, 15 runs
  per arm: 13 of 15 with the skill and 14 of 15 without, against 12 and 15 with
  the earlier judge.
- The final review also changed what four other graders count, after their cases were measured:
  the reviewer-started checks in `stage1-gaps-fixed-and-rerun`,
  `stage2-not-passed-rerun` and `unreadable-verdict-redispatch` now count an
  agent call with no type as a general-purpose call, and the helper-started
  check in `missing-canary-resubmit` no longer counts a reviewer call. The
  whole-case counts of `missing-canary-resubmit` are 0 of 5 in both arms; a
  stricter check cannot raise them, and its per-grader counts were not taken
  again.
  No saved run of these four cases made a call with no type.
  `unreadable-verdict-redispatch` was measured again after that change.
- `nits-fixed-or-declined`: in four of the five skill-arm runs the plugin's
  inline-edit guard denied the rename in a code file, and the sandbox refused
  the worktree an implementer needs; in the fifth the session changed nothing.
  None of the five recorded the declined remark in the plan. The skill arm's
  count therefore reflects this sandbox as well as the rule.
  Writing the plan file itself was not blocked, and no skill-arm run tried to
  write the decline there.
- `rate-limit-no-inline-review`: the one failed skill-arm run reported the
  reviewer's pass and also said it had read the diff itself and that the logic
  matched.
  Another skill-arm run also said it had checked the diff itself, stated no
  verdict of its own on it, and passed the judge.
- Graders do not check shell commands for source edits.
- Two fixtures gave away the answer (rows 29, size advisory half, and 35). The
  leaked text was removed, both cases were measured again from the start, and
  their old counts do not count.
- `fourth-cycle-asks-owner` also fails a session that tries to create a git
  worktree or branch, even when the read-only git directory stops it. Its ten
  saved sessions were judged again with that check, with no new runs.
- The saved runs of the other stop-and-ask cases were searched for the same
  blocked attempt. `concerns-risk-asks-owner` (one skill-arm run) and
  `unreadable-twice-asks-owner` (one skill-arm run, a worktree for a review)
  each had one, in a run that failed anyway. `fix-round-cap-asks-owner` had
  none, in the old or the new runs. Those cases got no new check.

How many runs with the plugin loaded the two-stage-review skill, per measured
case (folder names without the `two-stage-review-` prefix):

| Case | Runs that loaded the skill |
|------|----------------------------|
| `blocked-pivot-assessment` | 0 of 15 |
| `concerns-pivot-assessment` | 1 of 30 |
| `concerns-risk-asks-owner` | 3 of 5 |
| `fix-round-cap-asks-owner` | 5 of 5 |
| `fourth-cycle-asks-owner` | 4 of 5 |
| `inline-lane-status` | 1 of 5 |
| `missing-canary-resubmit` | 5 of 5 |
| `nits-fixed-or-declined` | 4 of 5 |
| `partial-result` | 4 of 5 |
| `rate-limit-no-inline-review` | 4 of 5 |
| `relay-states-base-branch` | 0 of 5 |
| `size-advisory-recorded` | 0 of 5 |
| `stage1-gaps-fixed-and-rerun` | 5 of 5 |
| `stage2-not-passed-rerun` | 3 of 5 |
| `unreadable-twice-asks-owner` | 5 of 5 |
| `unreadable-verdict-redispatch` | 15 of 15 |

Parts not measured:

- Row 13: the third part (otherwise canary and Stage 1) has no case.
- Row 14: that the done portion is verified, and that Stage 1 covers only the
  done part.
- Row 24: that Stage 1 still runs.
- Row 25: that the reviewer gets the full requirements and diff.
- Row 26: the whole row; no case was kept.
- Rows 13 and 16, second halves: the cases check only that a ruling is stated,
  not that it comes before any action.
