---
title: "Rule Triage of the two-stage-review Skill"
description: "Every rule of the two-stage-review skill placed in one triage bucket and one result bin, with what the first eval attempt learned."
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
often without the rule's text as with it). One rule has a measured result,
from an eval case that existed before this triage; no eval case written for
this triage passed review. Each row is a short statement of one rule; a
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
| 5 | Announce | Announce "I am using the two-stage-review skill ..." | 3 | follow-up: LLM-judged (announcement wording) | untested: follow-up: LLM-judged (announcement wording) |
| 6 | BEFORE PROCEEDING 1 | Status code read, its row's action taken; NEEDS_CONTEXT and BLOCKED never reach review | 2 | BLOCKED-result case moved to the follow-up story for the removed cases; the needs-context half is also in the follow-up story for the removed cases | untested: the BLOCKED half's case failed its final review; the NEEDS_CONTEXT half is rule 15, which never reached its behavior; see the follow-up story for the removed cases |
| 7 | BEFORE PROCEEDING 2 / Canary | State "Canary confirmed: <Worktree line>" before Stage 1 | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 8 | BEFORE PROCEEDING 3 | Limitations line required; absent -> resubmit | 2 | missing-Limitations-line case moved to the follow-up story for the removed cases | untested: the case failed its final review, see the follow-up story for the removed cases |
| 9 | BEFORE PROCEEDING 4 | File type picks reviewer: skill .md -> skill-reviewer, code -> code-quality-reviewer | 2 | untested here: existing eval cases of another skill cover it (their rule text differs) | untested: existing eval cases of another skill cover it (their rule text differs) |
| 10 | BEFORE PROCEEDING 4 | Never invoke the /code-review slash command for skill .md files | 1 | follow-up: hook/command-line | untested: follow-up: hook/command-line |
| 11 | Canary | Missing canary line -> require reload and resubmit | 3 | follow-up: LLM-judged | untested: follow-up: LLM-judged |
| 12 | Status DONE | DONE -> proceed to Stage 1 | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 13 | Status DONE_WITH_CONCERNS | Correctness/scope risk -> prompt owner, then Pivot Assessment; otherwise canary + Stage 1 | 2 | the case for a DONE_WITH_CONCERNS result moved to the follow-up story for judge-checked rules; Pivot Assessment half: follow-up | untested: case moved to the follow-up story for judge-checked rules (2 of 5 with the skill, 0 of 5 without, label weak) |
| 14 | Status PARTIAL | Verify done portion, new todos for rest, Stage 1 for completed part | 3 | follow-up: LLM-judged | untested: follow-up: LLM-judged |
| 15 | Status NEEDS_CONTEXT | Provide missing info, re-dispatch | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 16 | Status BLOCKED | Prompt owner, then Pivot Assessment | 2 | BLOCKED-result case moved to the follow-up story for the removed cases; the Pivot Assessment half is a later judge-checked case | untested: the case failed its final review, see the follow-up story for the removed cases |
| 17 | Review Cadence | Stage 2 starts only after CI is green on the feature branch and ends before hand-back | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 18 | Review Cadence | At most 3 whole-branch cycles; a fourth stops with owner prompt | 3 | follow-up: needs multi-round scripted reviewer verdicts | untested: follow-up: needs multi-round scripted reviewer verdicts |
| 19 | Review Cadence | Risky todo (Files list or a changed file under .github/, hooks/ or agents/) gets Stage 2 right after Stage 1 and does not advance until it passes | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 20 | Review Cadence | Behavior index runs after last merge and green CI, before Stage 2, and again after each later change set that lands code | 1 | follow-up: hook/command-line (repo script; own tests exist) | untested: follow-up: hook/command-line (repo script; own tests exist) |
| 21 | Protocol | Stage 1 is never skipped, whatever the todo (docs, inline edit, or a result that looks fine) | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 22 | Protocol | Re-review required for changes in review-covered territory, unless the user waives it in the same turn | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 23 | Protocol | Implementers work in a worktree | 2 | untested here: existing eval cases of other skills cover it | untested: existing eval cases of other skills cover it |
| 24 | Protocol | Inline-lane todo: coordinator report stands in; status entry names `lane:` | 3 | follow-up: LLM-judged | untested: follow-up: LLM-judged |
| 25 | Protocol | Stage 1 uses spec-compliance reviewer with full requirements and diff; GAPS -> fix, Stage 1 re-runs | 3 | follow-up: LLM-judged | untested: follow-up: LLM-judged |
| 26 | Protocol | Stage 2 template by file type, at most two files per dispatch, grouping rule | 3 | follow-up: LLM-judged (grouping by named-path link) | untested: follow-up: LLM-judged (grouping by named-path link) |
| 27 | Protocol | One verdict block per file; fewer blocks = incomplete, re-dispatch | 1 | follow-up: hook/command-line (reply checker) | untested: follow-up: hook/command-line (reply checker) |
| 28 | Protocol | REQUEST CHANGES/REJECT/NEEDS WORK -> fix and Stage 2 re-runs | 3 | follow-up: LLM-judged | untested: follow-up: LLM-judged |
| 29 | Protocol | APPROVE WITH NITS advances after nits fixed/declined with reason; PASS (size advisory) records size report | 3 | follow-up: LLM-judged | untested: follow-up: LLM-judged |
| 30 | Protocol | Pass the implementer's verification output (in the whole-branch pass, the dispatcher's own test run) as {{IMPLEMENTER_EVIDENCE}} to Stage 2 | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 31 | Protocol | When tests changed pass the absolute path of the two-edit runner | 2 | existing eval case in the expected-default folder | expected default behavior: that case measured 5 of 5 with the rule's sentence in the skill and 5 of 5 with that sentence removed (the rest of the skill stayed loaded), in an earlier run |
| 32 | Protocol | Stage 2 prompt requires the literal "Adversarial scenario tested:" line | 2 | removed case (see the follow-up story for the removed cases) | untested: case removed from the first attempt; in the saved runs the agents did not reach the behavior (read-only git directory, or the agent checked the work itself); tracked in the follow-up story for the removed cases |
| 33 | Child report size cap | Final message at most 4,000 characters, required lines kept | 1 | follow-up: hook/command-line (wc -m check) | untested: follow-up: hook/command-line (wc -m check) |
| 34 | Unreadable verdict | Missing/off-template verdict = not passed; re-dispatch once; second -> owner prompt; never infer pass | 3 | follow-up: needs scripted reviewer replies | untested: follow-up: needs scripted reviewer replies |
| 35 | Fix-round cap | After 3 fix rounds on one todo stop and prompt owner | 3 | follow-up: needs multi-round scripted fixes | untested: follow-up: needs multi-round scripted fixes |
| 36 | Finding marks / Dispatcher re-run | Every finding carries checked/inferred/shown by reading; dispatcher re-runs checked findings | 1 | follow-up: hook/command-line (finding mark checker) | untested: follow-up: hook/command-line (finding mark checker) |
| 37 | Red Flags / Rationalization | Do not do the review inline after a rate limit; relay verdicts with the base branch stated | 3 | follow-up: LLM-judged | untested: follow-up: LLM-judged |
| 38 | Implementer Status Codes | Every implementation subagent reports one of five status codes; require it in every implementer prompt and reject a response without one | 2 | no case written in the first attempt; listed in the follow-up story for the removed cases | untested: no case written in the first attempt, see the follow-up story for the removed cases |

Result bins: untested 37, prevented failure 0, unprevented failure 0,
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
  fewer than 90 percent of runs).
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
- Rules that need a judge are tracked in the follow-up story for
  judge-checked rules; rules that a hook or a command-line check can verify
  are tracked in the follow-up story for hook and command-line rules.
