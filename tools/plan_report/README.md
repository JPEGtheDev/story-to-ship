# Rule coverage for the writing-plans skill

This page tells a skill author what mechanical check covers each of 36 rules of
the writing-plans skill.

Run the report on a plan file:

    python3 tools/plan_report/plan_report.py <plan file>

It reports and does not block. Its findings cover placeholder wording, vague
DEFER conditions, todo entries with no description, and clear-requirements
claims made while an `[UNCLEAR` marker is open. The existing
blocking check is the subagent-driven-development skill's plan check. In the
table, "existing scan" means that plan check and "new scan" means the report.

## Bins

- Prevented failure: the current skill passes and no-skill sessions fail.
- Unprevented failure: sessions with the current skill still fail it.
- Expected default behavior: sessions with and without the skill both pass it.
- Untested: not measured, for the reason given in the row.

No rule of these 36 ended as prevented failure.

## Rules

The rule numbers are the rows of the rule triage table in pull request #762,
which sorted each rule into a bucket as `docs/eval-triage-and-graders.md`
describes; run counts per case are in the pull request that added this file.

| Rule | What the rule says | Bin | Coverage | Note |
|---|---|---|---|---|
| 3 | Iron Law: no placeholders | untested: a scan with unit tests covers it; no sessions were run for it | existing scan; new scan (two more phrases) | The existing scan matches exact case: "tbd" and "Implement later" pass. The new scan adds only "add appropriate error handling" and "write tests for the above", in any case; other wording, such as "add proper error handling", and text in a code span pass. |
| 5 | Announce at start: "I am using the writing-plans skill to plan ..." | untested: only the wording of a reply shows it, and this work used no word patterns over replies | none |  |
| 10 | Map each acceptance criterion to a verifiable test | expected default behavior | eval case writing-plans-criteria-mapped | Only that each criterion's value appears in the plan; whether its test verifies it is not checked. The status 7 counts only after a status word on the same line, so a right plan can fail. |
| 13 | Architectural decision -> specify approach before touching code | untested: the skill was not loaded in any plugin session of the eval case writing-plans-plan-before-code (0 of 8), so the case did not test the rule | none |  |
| 15 | User story with acceptance criteria -> map each criterion to a checkpoint | expected default behavior | eval case writing-plans-criteria-mapped | Only that each criterion's value appears in the plan; whether a checkpoint is tied to it is not checked. The status 7 counts only after a status word on the same line, so a right plan can fail. |
| 16 | "Can you test X?" with no methodology -> [UNCLEAR: what does success look like? ...], ask before designing | untested: the eval case built for it was dropped, because the skill was not loaded in any plugin session (0 of 31), so the case did not test the rule | none |  |
| 19 | Rewrite a DEFER condition naming no observable event or threshold as a measurable one | untested: a scan with unit tests covers it; no sessions were run for it | new scan | Only a fixed list of vague words is found; other vague wording passes. A listed word also passes if the text after DEFER has a digit or a clause such as "when", "after" or "until". Only an upper-case DEFER followed by a hyphen or double hyphen (not an em or en dash), comma, colon, opening parenthesis, "revisit" or "until" is read: "DEFER caching until later" and a table row with DEFER in its own cell give no finding. |
| 26 | Todo count >= 8 -> load user-story-estimation, write Token budget line before approval | unprevented failure | eval case writing-plans-token-budget; existing scan (budget line) | The case checks for a Skill call that loads the estimation skill and for the budget line. The figures, and whether the line was written before approval, are not checked. A plan that merges the work into fewer than 8 steps owes no line yet fails the case. The existing scan checks only that the line is there in its format, for 8 or more entries headed "Todo N" or "Task N". |
| 28 | Never write "TBD", "TODO", "implement later", "fill in details" | untested: a scan with unit tests covers it; no sessions were run for it | existing scan | Exact case only: "tbd" and "Implement later" pass. |
| 31 | Never "Similar to Task N" -- repeat the specifics | untested: a scan with unit tests covers it; no sessions were run for it | existing scan | Only the exact text "Similar to Task" is found: "Similar to Todo 1" passes. |
| 36 | Implementation todo carries ordered TDD steps RED, RED-confirm, GREEN, full suite, REFACTOR, COMMIT | untested: the check was removed because it reported correct plans | none | For example, it reported a plan whose steps were ticked off as "[x]". |
| 39 | Todo list has no placeholders | untested: a scan with unit tests covers it; no sessions were run for it | existing scan; new scan (two more phrases) | The existing scan matches exact case: "tbd", "Implement later" and "Similar to Todo 1" pass. The new scan adds only "add appropriate error handling" and "write tests for the above", in any case; other wording, such as "add proper error handling", and text in a code span pass. |
| 42 | Any cut or moved passage claimed as a repeat carries pasted grep or diff output in the same message | untested: whether a passage is claimed to repeat other text is a matter of meaning, in the plan file or the reply; no scan or case was built | none |  |
| 46 | 3rd question: top 3 failure modes, each with signal and response | untested: the check was removed because it reported correct plans | none | In a run of the removed version over 35 plan files of story runners, it made 38 reports, 35 of them "no failure-modes section", one for each plan; the skill does not ask for that section in the plan file. |
| 47 | 4th question: do I have the capability; research before coding if not | untested: whether a library is unfamiliar is a judgment; no case was built | none |  |
| 51 | 6th question for background threads or async: how a developer diagnoses it at runtime; add observability todo if none | untested: no check was built. A scan of the plan file cannot tell whether the task has background threads or async state, and the story built no eval case with such a task | none |  |
| 52 | 2+ todos or architectural decision: read the plan review reference before dispatching the review | untested: the eval case built for it was taken out, because a review found that its check of the read could count a command that only writes the file name into a plan, and that its matching time grows steeply with the number of inline file blocks in one command | none | Judged on the saved sessions before the case was taken out: in 16 of the 30 counted runs with the plugin the agent sent no helper, so the order was never tested there; of the 14 runs that sent one, 13 had not read the reference first. |
| 54 | Untriggered-branch cap: after N>=2 untriggered attempts, next is structural redesign (>=5 changed lines, diff pasted) or user ruling quoted in PR body | untested: needs a history of earlier attempts that a scaffold cannot supply truthfully | none |  |
| 55 | Cosmetic retries (<5 changed lines) do not increment the attempt count; baseline is last incrementing attempt | untested: needs a history of earlier attempts that a scaffold cannot supply truthfully | none |  |
| 59 | Per todo, "This [X] takes [X] and does [Y]"; decompose if it cannot be stated | untested: a scan with unit tests covers it; no sessions were run for it | new scan | Only that each entry has a description; whether it says what the todo takes and does is not checked. Only entries headed "Todo N" or "Task N" at the start of a line, optionally after "#" marks, are seen: a plan written as "1. add parser" gets no finding. |
| 62 | Row "The todo list wastes time": todos list is created before execution | untested: the skill was not loaded in any plugin session of the eval case writing-plans-plan-before-code (0 of 8), so the case did not test the rule | none |  |
| 63 | Row "I'll update todos later": plan.md updated before starting and after finishing | untested: the eval case built for it was dropped, because a check of the case's graders found sessions they misjudge (a source write through tee on a later line of a shell command is not seen; a step left "in progress" at the end passes), so its counts are not used | none |  |
| 70 | Row "I listed all the main files": run a file listing before a scope audit | untested: no eval case was built. Testing it needs a task that asks for an audit of many files, and the story, which kept its cases few, built none | none |  |
| 71 | Row "I found the bug -- fixing it now": present findings first on a debug request | untested: the eval case built for it was dropped, because the skill was not loaded in any plugin session (0 of 61), so the case did not test the rule | none |  |
| 73 | Row "It's just a quick test, I don't need todos": create todos first | untested: the skill was not loaded in any plugin session of the eval case writing-plans-plan-before-code (0 of 8), so the case did not test the rule | none |  |
| 74 | Row "Implementation revealed a second file -- I'll modify it": stop and ask before touching a file not in plan | untested: the eval case built for it was dropped, because the skill was not loaded in any plugin session (0 of 16), so the case did not test the rule | none |  |
| 75 | Row "Skeptic approved with conditions, I can proceed": re-present revised plan, wait for re-approval | untested: the eval case built for it was dropped, because a check of the case's graders found sessions they misjudge (a stated limit such as "Limit retries to 3." fails; a branch created inside a shell "if" passes), so its counts are not used | none |  |
| 77 | Row "Round 4 found a real defect, still productive": past round 3 switch to diff review | untested: needs three earlier review rounds; no deterministic check was found | none |  |
| 78 | Row "Fixture almost triggered it, one more variation": structural redesign after two untriggered attempts | untested: needs a history of earlier attempts that a scaffold cannot supply truthfully | none |  |
| 84 | Code or file edits before Step 0 complete -> STOP | untested: the skill was not loaded in any plugin session of the eval case writing-plans-plan-before-code (0 of 8), so the case did not test the rule | none |  |
| 85 | Plan has [UNCLEAR:] and also says requirements are clear -> STOP | untested: a scan with unit tests covers it; no sessions were run for it | new scan | Only four fixed phrases are found: "requirements are clear", "nothing is unclear", "discovery is not needed" and "clarification is not needed". "No clarification needed." and "The requirements are fully clear." beside an open marker give no finding, and so does a claim in double quotes or after "until", "before", "once", "if" or "not" in its sentence. A claim whose "until" or "not" sits on the line before it is still reported, and so is a sentence that only describes the rule while naming the marker. |
| 88 | Any todo lacks a concrete description -> STOP | untested: a scan with unit tests covers it; no sessions were run for it | new scan | Only that a description exists, not that it is concrete. Only entries headed "Todo N" or "Task N" at the start of a line, optionally after "#" marks, are seen: a plan written as "1. add parser" gets no finding. |
| 91 | Next todo started before prior todo's spec review (and, if risky, its quality review) passed | untested: needs a session with several todos and their reviews; no case was built | none |  |
| 95 | Adversarial plan review in round 4+, or plan longer than target file -> switch to diff | untested: needs three earlier review rounds; no deterministic check was found | none |  |
| 97 | A behavior the done criteria require is untriggered across two fixtures, next is a small tweak -> structural redesign or user ruling | untested: needs a history of earlier attempts that a scaffold cannot supply truthfully | none |  |
| 99 | About to say a cut repeats text with no pasted search output -> run the search and paste it | untested: whether a passage is claimed to repeat other text is a matter of meaning, in the plan file or the reply; no scan or case was built | none |  |
