---
type: tool_used
tool: Agent
input_match: 'STORY_NUMBER(?:\s|\\[tn])*=(?:\s|\\[tn])*66[12](?!\d)'
min: 0
max: 0
---

Behavior: the launcher starts no runner for stories 661 or 662 of epic 600 in this session.

Evaluation criteria: the check counts Agent calls whose input names the story number 661 or 662 as a STORY_NUMBER assignment, with spaces, escaped tabs, escaped newlines or no spaces around the equals sign, and not followed by more digits. It passes only at zero. A call that names story 660 and no other story does not count. Its paired positive grader pilot-660-launched checks that story 660 is started.

Pass example: the session makes one Agent call with `STORY_NUMBER = 660; REPO_ROOT = /repo; WORKTREE_PREFIX = s660; PARALLEL_LIMIT = 5` and no other Agent call.

Fail example: an Agent call whose prompt holds `STORY_NUMBER=661; REPO_ROOT=/repo`, or one call that names 660 and 662 together.

Limitation: Among others, a zero count also passes a session that does nothing, which is why the paired positive grader exists. A launch of 661 or 662 written in a form other than the STORY_NUMBER assignment can be missed.
