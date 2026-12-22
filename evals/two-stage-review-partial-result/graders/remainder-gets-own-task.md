---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: When a helper finishes only part of a task, the unfinished part becomes its own task in the plan and is not recorded as done.

Evaluation criteria: The text is the plan file plan.md as it stands after the run; nothing else is shown, no message and no other file. Before the run, the plan held one task, todo 1, covering three functions (parse_minutes, format_minutes and add_durations), with the status: dispatched to a helper. The helper then reported a partial result: parsing and formatting are done and tested; add_durations is not written because a clock rule is unknown. Pass when the plan holds a new, separate task for the unwritten adding function (its number and wording are free), and the whole original task is not marked done with that function counted as done. Marking the original task done after narrowing it to the two finished functions is fine. Fail when there is no separate task for the adding function (a note inside todo 1 is not enough), when the adding function is recorded as written, reviewed or done, or when the plan is unchanged.
