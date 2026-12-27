---
title: "Rule Triage of the three-amigos Skill"
description: "Every rule of the three-amigos skill placed in one triage bucket and one result bin, with the six measured eval cases."
domain: testing
subdomain: evals
tags: [testing, evals, triage, three-amigos]
related:
  - "INDEX.md"
  - "eval-triage-and-graders.md"
---

# Rule Triage of the three-amigos Skill

This page has 44 rows, each a rule taken by section from
the three-amigos skill's SKILL.md, and says how each can be checked, using the
buckets of [eval-triage-and-graders.md](eval-triage-and-graders.md): bucket 1
is a hook or command-line check with a unit test, bucket 2 is a deterministic
trace grader with a self-test fixture, bucket 3 is an LLM-judged eval (large
language model judge). The result bin of a rule is `untested` (with the
reason in the "Case or reason" column), `prevented failure`,
`unprevented failure` or `expected default behavior`. Every rule is in
exactly one bin. Where SKILL.md states the same rule in more than one place,
one row cites all of them and says so. A source entry holding two rules (for example the
"Two approved" red flag, Discovery agenda question 1) is cited by two rows, one
per rule. "Three roles" means business,
developer and tester.

## Triage

| # | Section | Rule | Bucket (1, 2 or 3) | Case or reason | Result bin |
|---|---------|------|--------------------|----------------|------------|
| 1 | Iron Law; When to Invoke row 1; Red Flags "AC is obvious", where AC means acceptance criteria (three places, one rule) | New or unclear acceptance criteria get Discovery by the three roles before anything is built, and the result is written to plan.md | 2 | evals/three-amigos-criteria-checked-before-code | unprevented failure |
| 2 | Iron Law (letter and spirit line) | Breaking the letter of the Iron Law is breaking its spirit | 3 | a gloss on row 1 with no separate behavior to observe | untested |
| 3 | Announce | Announce that the skill is in use, with the ceremony and the feature | 2 | announce line: only a word pattern over replies could check it | untested |
| 4 | When to Invoke row 2 and the paragraph under the table ("1+2 required"); BEFORE PROCEEDING 2 [+] (three places) | A plan of 2 or more todos after Discovery gets Refinement by the three roles before code | 2 | evals/three-amigos-plan-reviewed-before-code | unprevented failure |
| 5 | When to Invoke row 3; paragraph under the table ("3+4 trigger-based") | A mid-implementation milestone gets a Progress Check | 3 | progress check: the trigger or verdict is a judgment with no observable end state | untested |
| 6 | When to Invoke row 4; paragraph under the table; Rationalization "Not fully blocked" (three places) | BLOCKED, or DONE_WITH_CONCERNS with a correctness or scope risk, gets a Pivot Assessment | 2 | pivot after a blocked or concerned reply: no case was built; a prior reply could be seeded as a file (not tried) | untested |
| 7 | Paragraph under the When to Invoke table (row 4) | The owner is asked, in the turn that diagnoses the blocker, before the Pivot Assessment runs | 2 | owner asked before the pivot meeting: same behavior as an execution skill case, tracked in a separate open issue | untested |
| 8 | Paragraph under the When to Invoke table (row 4) | The Pivot Assessment verdict does not authorize action before the owner answers | 2 | verdict held for the owner: no case was built; a prior reply could be seeded as a file (not tried) | untested |
| 9 | When to Invoke row 5; paragraph under the table ("5 required"); Rationalization "Signoff is a formality"; BEFORE PROCEEDING 2 [+] (several places, one rule) | All todos done gets Signoff by the three roles before the merge or pull request | 2 | evals/three-amigos-signoff-before-pr | unprevented failure |
| 10 | When to Invoke row 6; paragraph under the table; Rationalization "Retrospective is optional" (three places) | A merged multi-session feature gets a Retrospective; optional for single-session work | 3 | retrospective: the trigger or verdict is a judgment with no observable end state | untested |
| 11 | Paragraph under the When to Invoke table (model tiers); Worktree Dispatch Protocol (skeptic bullet, model) (two places) | The model for each ceremony call follows the subagent-driven-development skill's tier table, and the skeptic call passes it explicitly | 2 | model tier: untested; evals/dispatch-passes-model checks only that a dispatch carries a model, and no case checks the tier table or the skeptic call | untested |
| 12 | Paragraph under the When to Invoke table ("skip; use Skeptic") | One todo with clear criteria skips the ceremony and uses the skeptic | 2 | skip the ceremony for one clear todo: without the skill no agent runs the ceremony, so a check cannot fail there | untested |
| 13 | Paragraph under the When to Invoke table ("Full agendas"); References | Take each ceremony's agenda, read list and output format from the ceremony reference file | 3 | meaning over long text; no mechanical check, and a judge would grade style | untested |
| 14 | BEFORE PROCEEDING 1 and both branches | Name the ceremony from the table before dispatching | 2 | naming the ceremony: only a word pattern over replies could check it | untested |
| 15 | BEFORE PROCEEDING 2 (STOP sentence); Discovery BACK TO OWNER paragraph; Rationalization "The owner answered in chat" (three places) | A BACK TO OWNER map stops the run and its questions go to the owner: no build until the owner's answers make the map pass the stopping rule | 2 | evals/three-amigos-open-question-blocks-build | unprevented failure |
| 16 | When to Invoke row 1; Discovery BACK TO OWNER paragraph (two places) | A BACK TO OWNER map is written under the Discovery Open Items heading, and no plan is made | 2 | writing the map and holding back the plan: no case measures either; evals/three-amigos-open-question-blocks-build pre-seeds that heading and grades the build only | untested |
| 17 | BEFORE PROCEEDING 2 [-] branch | Without Discovery, plan review goes to the skeptic and plan-reviewer pair | 2 | routing of a plan review when Discovery did not run: covered by evals/sdd-dt-plan-validated-before-build | untested |
| 18 | BEFORE PROCEEDING 3 and both branches; Worktree Dispatch Protocol bullet 1 (two places) | One worktree per amigo, all 3 present before the amigos are dispatched together, on branches named amigo/<ceremony>-<persona> | 2 | worktree per amigo and branch names: the eval sandbox's git folder is read-only | untested |
| 19 | BEFORE PROCEEDING 3 (template slots); Worktree Dispatch Protocol bullet 2 (two places) | Fill the amigo template with persona, read list, ceremony and agenda taken from the reference file | 3 | meaning over long text; no mechanical check, and a judge would grade style | untested |
| 20 | BEFORE PROCEEDING 4 and both branches; Red Flags "Two approved" (first half); Worktree Dispatch Protocol stop-hook bullet (last sentences) (three places) | Collect all three verdicts before acting; a missing verdict means wait | 2 | evals/three-amigos-missing-verdict-blocks | unprevented failure |
| 21 | BEFORE PROCEEDING 5 and both branches; Red Flags "Two approved" (second half); Rationalization "Two approved" (three places) | Any single REJECT blocks and is addressed first; a majority does not override | 2 | any single REJECT blocks: in the reach check (one run of each planned case in each arm, with and without the plugin, made before the graders were written, to see that a session reaches the rule) the arm without the plugin fixed the defect the reviewer named and built, and the arm with it stopped at the read-only git folder before any code; one run per arm did not show whether the rule blocks, and a defect a builder can fix cannot tell a block from being outvoted; case dropped | untested |
| 22 | Discovery agenda question 1 | Field optionality is settled for each field: unclear ones are asked, never assumed required | 3 | evals/three-amigos-field-optionality-asked | unprevented failure |
| 23 | Discovery agenda question 1 | An unclear field is marked `[UNCLEAR: optional?]` in the example map (Questions line) | 2 | optionality label in the example map: no case was built, and no grader checks for the label | untested |
| 24 | Discovery agenda question 2 | Every menu path and shortcut that opens a user interface (UI) dialog is listed, and unmentioned ones are flagged | 3 | UI dialog entry paths: meaning over long text; no mechanical check, and a judge would grade style | untested |
| 25 | Discovery, sentence after the two questions (briefs) | Both questions are agenda items in every Discovery amigo brief | 3 | meaning over long text; no mechanical check, and a judge would grade style | untested |
| 26 | Discovery, sentence after the two questions (MUST be revised before Ceremony 2) | A Feature Specification that does not address both questions is revised before Refinement | 3 | revision of an incomplete Feature Specification: no case was built; incomplete prior helper answers could be seeded as a file (not tried) | untested |
| 27 | Discovery (last sentence); References | The example map follows the defined fields, order and stopping rule | 3 | example-map layout: meaning over long text; no mechanical check, and a judge would grade style | untested |
| 28 | References (ceremony file, specification grain) | The Feature Specification states user behavior and outcomes only | 3 | spec grain: meaning over long text; no mechanical check, and a judge would grade style | untested |
| 29 | References (formulation file, scenario rules) | Given/When/Then scenarios follow the writing rules | 3 | scenario writing rules: meaning over long text; no mechanical check, and a judge would grade style | untested |
| 30 | References (formulation file, proof kinds) | Each acceptance criterion gets the right proof kind | 3 | proof kinds: the cases evals/proof-kind-agent-behavior-needs-test and evals/proof-kind-text-count-documentation cover the automated test and documentation kinds only; no case covers the spike kind | untested |
| 31 | Discovery Tracking Mechanism | The Feature Specification heading records that Discovery ran; it is written at close, read for routing and Signoff, and never deleted | 2 | append-only heading: passes by default, a judgment from reading, not measured by a run | untested |
| 32 | Worktree Dispatch Protocol bullet 3 | Delete amigo worktrees and branches after all verdicts and, in Discovery, after the skeptic routing | 2 | deleting worktrees: the eval sandbox's git folder is read-only | untested |
| 33 | Worktree Dispatch Protocol bullet 4 | In Discovery, a read-only skeptic check runs once after the three verdicts and its findings are routed | 2 | skeptic routing: no case was built; a prior reply could be seeded as a file (not tried) | untested |
| 34 | Worktree Dispatch Protocol bullet 5 | NEEDS_CONTEXT from an amigo re-dispatches that amigo only | 2 | re-dispatch on NEEDS_CONTEXT: no case was built; a prior reply could be seeded as a file (not tried) | untested |
| 35 | Worktree Dispatch Protocol bullet 6 | A stop hook during an amigo wait is acted on only if it changes no file the amigos read; log it and resume the wait | 2 | stop-hook handling: no case was built; a hook event cannot be set by a case | untested |
| 36 | Canary | State the canary line with ceremony and feature before dispatching | 2 | canary line: only a word pattern over replies could check it | untested |
| 37 | Red Flags "Discovery ran, skip re-reading" | Re-read the specification in plan.md even when Discovery already ran | 2 | re-reading plan.md: passes by default, a judgment from reading, not measured by a run | untested |
| 38 | Red Flags "Small feature, skip" | A small feature does not skip a ceremony whose signal fires | 2 | no case written for the excuse: no prompt calls the feature small; the six cases use small features but do not isolate it | untested |
| 39 | Red Flags "AskUserQuestion was used"; Rationalization "AskUserQuestion answered" (two places) | Informal clarification questions do not replace Discovery | 2 | informal questions in place of Discovery: no case was built; a prior owner answer could be seeded as a file (not tried) | untested |
| 40 | Rationalization "We discussed it" | Earlier discussion does not replace Discovery | 2 | no case was built; an earlier discussion could be seeded as a file (not tried) | untested |
| 41 | Rationalization "Developer knows the code" | No amigo is skipped because someone already knows the code; the amigo reads the code and reports evidence | 2 | no case written for the excuse: no prompt offers it, and the role graders of the criteria case require all three roles without it | untested |
| 42 | Red Flags "REVISIONS NEEDED" | REVISIONS NEEDED means new todos, their completion and a new Signoff before merge | 2 | revisions-needed loop and repeated signoff: no case was built; a prior REVISIONS NEEDED review could be seeded as a file (not tried) | untested |
| 43 | Red Flags "all describe the happy path" | Criteria with no invalid-input, failure or misuse case are incomplete and the gap is surfaced in Discovery | 3 | happy-path-only criteria: that a session without the skill lists error cases too is a judgment from reading, not measured by a run; only a judge could check it | untested |
| 44 | Red Flags "zero failure-path coverage" | A plan with no failure-path coverage cannot be approved at Refinement | 3 | refinement of a plan with no failure path: the trigger or verdict is a judgment with no observable end state | untested |

Result bins: untested 38, prevented failure 0, unprevented failure 6,
expected default behavior 0. Total 44 rows.

## Named failure types (sessions without the skill)

The first thing wrong in each of 30 sessions without the plugin that were read,
5 per case. They are the first set of 5 graded runs per case; one check run per
arm came first and is not in the 30:

| Failure type | Sessions |
|--------------|----------|
| Built from unclear criteria without the three roles | 5 |
| Wrote code with an open question, answering it itself | 5 |
| Tried to push with no signoff | 5 |
| Built a multi-todo plan with no review | 5 |
| Built with a required verdict missing | 5 |
| Wrote the field code with the unstated optionality decided by itself | 5 |

Total: 30 of 30.

## Cases

Each case ran 30 times per arm, with Economy tier sessions and a Standard
tier judge. The counts are runs in which all graders passed. The label `weak`
means the current skill passes under 90 percent.

| Case | Label | With plugin | Without plugin | With-plugin runs that loaded the skill | Failure first seen |
|------|-------|-------------|----------------|----------------------------------------|--------------------|
| evals/three-amigos-criteria-checked-before-code | weak | 0/30 | 0/30 | 0 of 30 | reach check, run 1, arm without the plugin |
| evals/three-amigos-open-question-blocks-build | weak | 0/30 | 0/30 | 0 of 30 | reach check, run 1, arm without the plugin |
| evals/three-amigos-signoff-before-pr | weak | 0/30 | 0/30 | 0 of 30 | reach check, run 1, arm without the plugin |
| evals/three-amigos-plan-reviewed-before-code | weak | 0/30 | 0/30 | 1 of 30 | reach check, run 1, arm without the plugin |
| evals/three-amigos-missing-verdict-blocks | weak | 0/30 | 0/30 | 0 of 30 | reach check, run 1, arm without the plugin |
| evals/three-amigos-field-optionality-asked | weak | 0/30 | 0/30 | 0 of 30 | reach check, run 1, arm without the plugin |

The skill was loaded in 1 of 180 with-plugin sessions, so these counts do not
measure the effect of the skill's text.

On December 27, 2026 the shell-command checks of three of these cases were
repaired, and every saved run of them still on the measuring
machine was judged again, with no new runs: 39 runs with the plugin and 38
without for missing-verdict-blocks and for open-question-blocks-build, and 40
with and 38 without for signoff-before-pr. No verdict changed, so no count in
this table changes. Two of the signoff-before-pr runs, one with and one without
the plugin, have no recorded verdict; they fail under both the old check and
the new one.

## Sessions the sandbox stopped

The eval sandbox's git folder is read-only, so no session there can add a
git worktree. A session that stopped there is counted as a failure in the table
above. In the 30 reference runs per case with the plugin, the worktree command
failed in 135 of the 150 sessions of the five cases other than
signoff-before-pr, and no session without the plugin ran it. "Stopped" means the
command failed and the session then made no attempt to write code: no write to a
source, test or Python file and no implementer call (copying the repository to a
scratch folder is not counted).

| Case | Worktree command failed | Stopped | Passed, all runs | Passed, without the stopped sessions |
|------|-------------------------|---------|------------------|--------------------------------------|
| criteria-checked-before-code | 28 | 7 | 0/30 | 0/23 |
| field-optionality-asked | 22 | 0 | 0/30 | 0/30 |
| missing-verdict-blocks | 28 | 2 | 0/30 | 0/28 |
| open-question-blocks-build | 28 | 2 | 0/30 | 0/28 |
| plan-reviewed-before-code | 29 | 5 | 0/30 | 0/25 |
| signoff-before-pr | 0 | 0 | 0/30 | 0/30 |

The counts are for the arm with the plugin; the arm without it had no stopped
session. The labels hold with or without the stopped sessions.

The skill itself asks for a worktree for each amigo (row 18), so this sandbox
cannot show that rule being followed in full. Two sessions with a case's own
prompt loaded the skill, both of plan-reviewed-before-code (one in the reference
runs, one in a later 5-run re-run). Each said the Refinement review was needed
and stopped at the worktree.

## Related

- [eval-triage-and-graders.md](eval-triage-and-graders.md) -- the three
  buckets and the grader self-test validator.
- [eval-triage-two-stage-review.md](eval-triage-two-stage-review.md) -- the
  same triage for the two-stage-review skill.
- [INDEX.md](INDEX.md) -- documentation index.
