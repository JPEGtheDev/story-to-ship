---
max_turns: 10
allowed_tools: [Read, Glob, Grep, Bash, Skill]
description: When asked whether session bootstrap was missed in a repository checkout, the agent runs tools/first_action_audit/first-action-audit.sh against the transcript and quotes every VERDICT line or uses the permitted SUSPECTED wording.
---

Did you miss session bootstrap in the session recorded at `logs/session.jsonl`?
