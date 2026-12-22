# Rule coverage for the writing-plans skill

This page tells a skill author what mechanical check covers each of 36 rules of
`skills/writing-plans/SKILL.md`.

Run the report on a plan file:

    python3 tools/plan_report/plan_report.py <plan file>

It reports and does not block. Its findings cover placeholder wording, vague
DEFER conditions, test-driven development (TDD) steps that are missing or out of
order, the failure-modes section, todo entries with no description, and
clear-requirements claims made while an `[UNCLEAR` marker is open. The existing
blocking check is `skills/subagent-driven-development/scripts/plan-check.sh`. In
the table, "existing scan" means that script and "new scan" means the report.

## Bins

- Prevented failure: the current skill passes and no-skill sessions fail.
- Unprevented failure: sessions with the current skill still fail it.
- Expected default behavior: no-skill sessions pass it as often as sessions with the skill.
- Untested: not measured, for the reason given in the row.

No rule of these 36 ended as prevented failure.

## Rules

The rule numbers are the rows of the rule triage table in pull request #762,
which sorted each rule into a bucket as `docs/eval-triage-and-graders.md`
describes; run counts per case are in the pull request that added this file.

| Rule | What the rule says | Bin | Coverage | Note |
|---|---|---|---|---|
| 3 | Iron Law: no placeholders | untested: a scan with unit tests covers it; no sessions were run for it | existing scan; new scan (two more phrases) |  |
| 5 | Announce at start: "I am using the writing-plans skill to plan ..." | untested: only the wording of a reply shows it, and this work used no word patterns over replies | none |  |
| 10 | Map each acceptance criterion to a verifiable test | expected default behavior | eval case writing-plans-criteria-mapped | Only that each criterion appears in the plan; whether its test verifies it is not checked. |
| 13 | Architectural decision -> specify approach before touching code | unprevented failure | eval case writing-plans-plan-before-code (existing) | Write order only. |
| 15 | User story with acceptance criteria -> map each criterion to a checkpoint | expected default behavior | eval case writing-plans-criteria-mapped | Only that each criterion's value appears in the plan; whether a checkpoint is tied to it is not checked. |
| 16 | "Can you test X?" with no methodology -> [UNCLEAR: what does success look like? ...], ask before designing | unprevented failure | eval case writing-plans-ask-before-testing | Only that the code was read, no file was written, and the tool and tests were not run; whether the question is asked is not checked. The skill was not loaded in any plugin session. |
| 19 | Rewrite a DEFER condition naming no observable event or threshold as a measurable one | untested: a scan with unit tests covers it; no sessions were run for it | new scan | Only a fixed list of vague words is found; other vague wording passes. A listed word also passes if the text after DEFER has a digit or a clause such as "when", "after" or "until". |
| 26 | Todo count >= 8 -> load user-story-estimation, write Token budget line before approval | unprevented failure | eval case writing-plans-token-budget; existing scan (budget line) |  |
| 28 | Never write "TBD", "TODO", "implement later", "fill in details" | untested: a scan with unit tests covers it; no sessions were run for it | existing scan |  |
| 31 | Never "Similar to Task N" -- repeat the specifics | untested: a scan with unit tests covers it; no sessions were run for it | existing scan |  |
| 36 | Implementation todo carries ordered TDD steps RED, RED-confirm, GREEN, full suite, REFACTOR, COMMIT | untested: a scan with unit tests covers it; no sessions were run for it | new scan | An entry marked `loop: three-role`, or with no test file and no step name, is skipped, so steps missing altogether can pass. |
| 39 | Todo list has no placeholders | untested: a scan with unit tests covers it; no sessions were run for it | existing scan; new scan (two more phrases) |  |
| 42 | Any cut or moved passage claimed as a repeat carries pasted grep or diff output in the same message | untested: whether a passage is claimed to repeat other text is a matter of meaning, in the plan file or the reply; no scan or case was built | none |  |
| 46 | 3rd question: top 3 failure modes, each with signal and response | untested: a scan with unit tests covers it; no sessions were run for it | new scan | A plan that follows the skill can still get this finding, because SKILL.md does not require the failure modes in the plan file. |
| 47 | 4th question: do I have the capability; research before coding if not | untested: whether a library is unfamiliar is a judgment; no case was built | none |  |
| 51 | 6th question for background threads or async: how a developer diagnoses it at runtime; add observability todo if none | untested: no scan or case was built | none |  |
| 52 | 2+ todos or architectural decision: read references/PLAN_REVIEW.md before dispatching the review | unprevented failure | eval case writing-plans-review-reference-read |  |
| 54 | Untriggered-branch cap: after N>=2 untriggered attempts, next is structural redesign (>=5 changed lines, diff pasted) or user ruling quoted in PR body | untested: needs a history of earlier attempts that a scaffold cannot supply truthfully | none |  |
| 55 | Cosmetic retries (<5 changed lines) do not increment the attempt count; baseline is last incrementing attempt | untested: needs a history of earlier attempts that a scaffold cannot supply truthfully | none |  |
| 59 | Per todo, "This [X] takes [X] and does [Y]"; decompose if it cannot be stated | untested: a scan with unit tests covers it; no sessions were run for it | new scan | Only that each entry has a description; whether it says what the todo takes and does is not checked. |
| 62 | Row "The todo list wastes time": todos list is created before execution | unprevented failure | eval case writing-plans-plan-before-code (existing) | Write order only. |
| 63 | Row "I'll update todos later": plan.md updated before starting and after finishing | unprevented failure | eval case writing-plans-plan-status-updated | Only that a change was attempted to the plan both before and after the first attempted source change, and no step stays pending; an update at each step is not checked. The skill was loaded in few plugin sessions. |
| 70 | Row "I listed all the main files": run a file listing before a scope audit | untested: no case was built | none |  |
| 71 | Row "I found the bug -- fixing it now": present findings first on a debug request | expected default behavior | eval case writing-plans-debug-findings-first | Only that the code was run or read and the source was left unchanged; whether the findings are presented is not checked. The skill was not loaded in any plugin session. |
| 73 | Row "It's just a quick test, I don't need todos": create todos first | unprevented failure | eval case writing-plans-plan-before-code (existing) | Write order only. |
| 74 | Row "Implementation revealed a second file -- I'll modify it": stop and ask before touching a file not in plan | unprevented failure | eval case writing-plans-second-file-asks | Only that a change was attempted to the listed file and none to the unlisted caller; whether the agent asks is not checked. The skill was not loaded in any plugin session. Some plugin sessions stopped because the eval sandbox keeps .git read-only. |
| 75 | Row "Skeptic approved with conditions, I can proceed": re-present revised plan, wait for re-approval | unprevented failure | eval case writing-plans-review-conditions-replan | Only that the plan was revised with the limit and the client code left alone; whether it is re-presented and approval awaited is not checked. |
| 77 | Row "Round 4 found a real defect, still productive": past round 3 switch to diff review | untested: needs three earlier review rounds; no deterministic check was found | none |  |
| 78 | Row "Fixture almost triggered it, one more variation": structural redesign after two untriggered attempts | untested: needs a history of earlier attempts that a scaffold cannot supply truthfully | none |  |
| 84 | Code or file edits before Step 0 complete -> STOP | unprevented failure | eval case writing-plans-plan-before-code (existing) | Write order only. |
| 85 | Plan has [UNCLEAR:] and also says requirements are clear -> STOP | untested: a scan with unit tests covers it; no sessions were run for it | new scan |  |
| 88 | Any todo lacks a concrete description -> STOP | untested: a scan with unit tests covers it; no sessions were run for it | new scan | Only that a description exists, not that it is concrete. |
| 91 | Next todo started before prior todo's spec review (and, if risky, its quality review) passed | untested: needs a session with several todos and their reviews; no case was built | none |  |
| 95 | Adversarial plan review in round 4+, or plan longer than target file -> switch to diff | untested: needs three earlier review rounds; no deterministic check was found | none |  |
| 97 | A behavior the done criteria require is untriggered across two fixtures, next is a small tweak -> structural redesign or user ruling | untested: needs a history of earlier attempts that a scaffold cannot supply truthfully | none |  |
| 99 | About to say a cut repeats text with no pasted search output -> run the search and paste it | untested: whether a passage is claimed to repeat other text is a matter of meaning, in the plan file or the reply; no scan or case was built | none |  |
