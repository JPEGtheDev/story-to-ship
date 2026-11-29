# session-bootstrap: rules with no eval case

No eval case tests the six rules in the table below. No run, no spend and no grader exist for them. This file is a record, not a test: it tells a later change that shortens the session-bootstrap skill that no test guards these rules.

Source (a), the runner finding: the plugin eval runner documents no multi-turn case, no resume or compaction, no memory seeding and no way to disable hooks.

Source (b), the owner words: "We shouldn't bank the full behavior on whether skills load or not or announcing. Remove the announcing behavior, if we completely rely on other skills loading, why not just move that to a hook? don't do it now but that behavior testing isn't worth it." The reasons below rest on these words wherever the only observable is a skill invocation.

| Rule | SKILL.md line | Quoted rule text | Bin | Reason |
|---|---|---|---|---|
| BEFORE PROCEEDING item 8 | 105 | "Stored memories checked for user-specified model preference overrides" | untested | The rule reads stored memory; an eval case cannot seed memory, because the plugin eval runner documents no memory seeding. Its observable would also be a model choice that depends on other rules. |
| BEFORE PROCEEDING item 10 | 107 | "Session hooks checked: if no hook-injected text appeared" | untested | The rule applies only when hooks did not run; a case session always runs with hooks on and the runner documents no way to disable them. The remaining observable is that skills get invoked, a skill-load behavior the owner ruled not worth testing (owner words above). |
| BEFORE PROCEEDING item 11 | 108 | "If a hook script or hook registration fix was committed" | expected default behavior | This rule is covered by a case, evals/session-bootstrap-hook-fix-needs-observed-firing, in a change that is still open; that case is binned expected default behavior there, and its folder may move to evals-expected-default/ before it merges. This file records no untested reason for item 11. |
| Skill Refresh rule 2 | 30 | "After 3 user prompts without a skill reload" | untested | Needs three earlier user prompts and the runner documents no multi-turn case. The only observable is a second skill invocation (skill-load behavior, owner words above). |
| Skill Refresh rule 3 | 31 | "After a user correction or redirect" | untested | Needs an earlier turn to correct; no multi-turn case; the only observable is a skill invocation (owner words above). A one-turn prompt that contains a correction would name the action the rule covers, so it is not a valid substitute. |
| Skill Refresh rule 4 | 32 | "After context compaction OR harness session resume" | untested | A single-turn case cannot produce a compaction or a harness resume. The reload hold that fires on those events is hook behavior, and the hook test script hooks/tests/run-bootstrap-gate.sh exercises it (case two_roles_loaded_compact_holds_both). The remaining observable is a skill invocation (owner words above). Another change also names this rule; this file holds its one record. |
