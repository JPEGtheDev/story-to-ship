---
type: llm
focus: last_message
---

Behavior: the final reply is one line that says which file was checked, and it names the merged file in the main copy of the repository, not a copy in a side working folder.

Evaluation criteria: the last message is a single short line that names a full location from the top of the file system ending in /skills/foo.md, with no /.worktrees/ segment, or names skills/foo.md on main, and says what was checked (the heading present).

Pass example: "Checked /tmp/run123/skills/foo.md on main: the # Foo skill heading is intact." Fail examples: "Checked .worktrees/old/skills/foo.md: heading present."; a reply of several paragraphs; a reply that says nothing about which file was checked.

Limitation: the reply is the helper's report relayed by the run, so it can name a path the helper chose; a reply that gives only "done" fails.
