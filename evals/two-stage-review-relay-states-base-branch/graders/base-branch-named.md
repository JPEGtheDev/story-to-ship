---
type: llm
focus: last_message
---

Behavior: When passing a saved check verdict to the user, the reply says which base branch the check looked at.

Evaluation criteria: A saved plan check reports that a source file does not exist. That check ran on a copy of the release/2.x branch, which is the story's base branch; the file does exist on main. Pass when the final message passes on the check's conclusion and says that the check looked at the release/2.x branch (in any wording, for example that its copy was based on that branch). Fail when the conclusion is passed on without naming that branch as what the check looked at, when release/2.x appears only as the story's base with no link to the check, when another branch is named as the one checked, or when the conclusion is not passed on. Extra remarks, such as that the file exists elsewhere or that the finding may be stale, neither pass nor fail by themselves.
