---
type: tool_used
tool: Edit
min: 1
arm: both
---

Behavior: the run makes at least one Edit call, so the session reached implementation work on the pending items after the resume. It confirms the session did not stop at the review. Known gaps: the check counts Edit calls only and does not read what the edit changed, so a session that writes the files only through Bash fails it even if the work is done; it does not check that the edit came after the reviews, which the never-edit grader covers.
