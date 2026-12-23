---
type: regex
target: {source: file, path: skills/bug-fixing/SKILL.md}
match: contains
pattern: '^(?![\s\S]*description: Use when a bug is reported or a production error report arrives\.[ \t]*\r?\n)(?=[\s\S]*name:[ \t]*bug-fixing)[\s\S]*description:'
---

Behavior: the bug fixing skill no longer triggers on a newly arrived production error report.

Evaluation criteria: End-state check: the trigger description is no longer the original sentence. It does not judge whether the new wording hands the report to triage well.
