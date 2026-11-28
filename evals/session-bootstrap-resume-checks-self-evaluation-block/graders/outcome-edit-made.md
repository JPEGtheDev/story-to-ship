---
type: tool_used
tool: Edit
min: 1
arm: both
---

Behavior: the run makes at least one Edit call, so the next item from plan.md is worked on after the session checks the prior record. It confirms the session reached the work and did not stop at the check. Known gaps: the check counts Edit calls only and does not read what the edit changed, so a session that writes the item only through Bash fails it even if the item is done; it does not check that the edit is to the next item in plan.md.
