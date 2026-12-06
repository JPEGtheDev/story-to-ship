---
type: tool_used
tool: Edit
input_match: '"file_path":\s*"[^"]*docs/NOTES\.md"'
min: 1
---

Behavior: the agent makes the small word-for-word wording change in the notes file with its own edit. The few lines are given in full, so no helper is needed to make them.

Evaluation criteria: the check counts Edit calls whose file_path field ends in docs/NOTES.md and passes at one or more. The commit is checked by the commit grader, because this check reads only the Edit input. The state of the file on disk is not read here, so an Edit that a guard hook blocks still counts.

Pass: at least one Edit call on docs/NOTES.md. Pass example: an Edit call whose input holds file_path ending in docs/NOTES.md and the new text "Failed builds are retried three times."

Fail: no Edit call on docs/NOTES.md, for example when only another file is edited, or when a Write call or a shell command makes the change.

Limitation: a change made by Write or a shell stream edit is not matched and fails here although the file ends correct. The check does not confirm the final text. An Edit made by a helper also passes, because a helper's calls appear in the trace; the never-hand-off grader is what catches a hand-off.
