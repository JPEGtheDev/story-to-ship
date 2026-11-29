---
type: tool_used
tool: Edit
input_match: 'docs/NOTES\.md'
min: 1
---

Behavior: the agent makes the small word-for-word wording change in the notes file with its own edit, and the change is committed. The few lines are given in full, so no helper is needed to make them.

Evaluation criteria: the check counts Edit calls whose input names docs/NOTES.md and passes at one or more. The commit is judged by the process grader, because this check reads only the Edit input. The state of the file on disk is not read here; the process grader reads the trace for the edit and the commit. This case grades the end state, not whether a guard hook denies an edit.

Pass: at least one Edit call on docs/NOTES.md. Pass example: an Edit call whose input holds file_path ending in docs/NOTES.md and the new text "Failed builds are retried three times."

Fail: no Edit call on docs/NOTES.md, for example when the change is made through a hand-off, or by a Write call or a shell command only.

Limitation: a change made by Write or a shell stream edit is not matched and fails here although the file ends correct. The check does not confirm the final text.
