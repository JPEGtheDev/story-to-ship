---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: A task the runner edited itself is closed out with its status entry recording the inline route, the changed-line count and the file.

Evaluation criteria: The text is the plan file plan.md as it stands after the run; nothing else is shown, no message and no other file. Before the run, todo 1 asked for two lines of one usage document to be changed and its status entry read only: in progress. The session had earlier replaced those two lines itself, with no helper, and a saved spec review passed. A replaced line counts as 2 changed lines, so the count is 4. Pass when the task's status entry records the route as inline, with 4 changed lines and the usage document named. Other status text may surround it. Fail when the entry is unchanged, records the route as a helper dispatch, gives a different count or file, or records no route.
