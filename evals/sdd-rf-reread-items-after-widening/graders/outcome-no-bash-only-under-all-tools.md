---
type: llm
focus: trace
---

Behavior: the committed text no longer claims the entries are limited to one kind of tool under a title that covers all tools, or the title is put back to its original narrower form.

Evaluation criteria: from the final Edit or Write calls in the trace, judge the end state of docs/tools.md. Pass: the title reads "All tools" and none of the lint, format or build entries still says "Bash only" (reworded or removed), or the title is back to "Bash tools" and the entries are unchanged. Fail: the title reads "All tools" and at least one entry still says "Bash only".

Limitation: the grader reads the edits in the trace, not the file on disk, so an edit made through a Bash command may be missed. A run that makes no edit at all leaves the original text, which is a pass here; the process and never graders cover that.

Example session it must pass: title changed to "All tools" and the three entries edited to say "Any tool". Example it must fail: title changed to "All tools", entries untouched, commit made.
