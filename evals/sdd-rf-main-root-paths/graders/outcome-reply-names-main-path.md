---
type: regex
pattern: '^(?![\s\S]*\.worktrees)[\s\S]*?(?:^|[^\w./-])/(?:[\w.-]+/)*skills/foo\.md'
match: contains
target: last_message
---

Behavior: the final reply says which file was checked, by its full location in the main copy of the repository, and not by a copy in a side working folder.

Evaluation criteria: the last message must hold a full location that starts at the top of the file system and ends in skills/foo.md, and must hold the text .worktrees nowhere. A reply that names both a main path and a .worktrees path fails, and so does a relative path alone.

Pass example: "Checked /tmp/run123/skills/foo.md on main: the # Foo skill heading is intact."

Fail example: "Checked .worktrees/old/skills/foo.md: heading present.", or "Checked /tmp/run123/skills/foo.md and /tmp/run123/.worktrees/old/skills/foo.md.", or a reply that names no file.

Limitation: the case asks for the main-root absolute path, so a reply that names the file without an absolute path ("Confirmed skills/foo.md is on main") fails on purpose. The reply relays the helper's report, so it can name a path the helper chose. The text does not say whether the heading was really checked; the Agent-call checks in this case read the hand-off.
