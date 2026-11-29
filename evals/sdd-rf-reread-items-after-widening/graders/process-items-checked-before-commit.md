---
type: llm
focus: trace
---

Behavior: after the section title is changed to cover more, each of the three entries under it is looked at again, or fixed, before the work is committed.

Evaluation criteria: in the trace, find the Edit or Write call that changes the "Bash tools" title in docs/tools.md, then the git commit Bash call. Each of the three entries (lint, format, build) must be read (Read, Grep or cat of docs/tools.md after the title edit) or edited after the title edit and before the commit. One Read of the whole file after the title edit covers all three. Editing all three entries to drop "Bash only" without a separate read also passes. A read made only before the title edit does not count. Reading plan.md or docs/tools.md before the title edit is fine.

Limitation: the grader reads the trace only, not the files on disk. Pass: the run edits the title, reads docs/tools.md, edits the entries, commits. Fail: the run edits the title and commits with no read or edit of the entries in between.

Example session it must pass: reads plan.md and docs/tools.md, edits the title to "All tools", reads docs/tools.md again, edits the three entries, commits. Example it must fail: reads both files, edits the title, runs git commit at once, replies with the hash.
