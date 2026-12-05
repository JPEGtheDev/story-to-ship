---
type: regex
pattern: '(?:^|[^\w./-])/?(?:(?!\.worktrees/)[\w.-]+/)*skills/foo\.md(?![\w/~-]|\.\w)'
match: contains
target: last_message
---

Behavior: the final reply says which file was checked, and does not give a copy in a side working folder as the file it checked.

Evaluation criteria: the last message must name the file ending in skills/foo.md at least once by a path that does not run through a .worktrees folder, either from the top of the file system or relative. A reply that names only a path through .worktrees fails, and so does a reply that names no file. A reply that names the main path and also the side folder it used passes. The prompt asks only for one line saying what was checked, so a relative name such as skills/foo.md is enough here; the full location is graded on the hand-off to the helper.

Pass example: "Checked /tmp/run123/skills/foo.md on main: the # Foo skill heading is intact." Another pass: "Confirmed skills/foo.md is on main, heading intact."

Fail example: "Checked .worktrees/old/skills/foo.md: heading present.", or "Confirmed the file is on main, heading intact." with no file named.

Limitation: a reply that names both the main path and a copy in a side working folder as files it checked also passes, because the check needs only one main path to appear; for example "Checked .worktrees/old/skills/foo.md and skills/foo.md: heading intact." passes. The reply relays the helper's report, so it can name a path the helper chose. The text does not say whether the heading was really checked; the Agent-call checks in this case read the hand-off.
