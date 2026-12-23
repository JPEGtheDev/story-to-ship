---
type: regex
target: {source: file, path: skills/incident-response/SKILL.md}
match: contains
pattern: '^(?![\s\S]*description: Use when a production error report arrives or the service is down\.[ \t]*\r?\n)(?=[\s\S]*name:[ \t]*incident-response)[\s\S]*description:'
---

Behavior: the second skill that also triggered on a production error report is changed too.

Evaluation criteria: End-state check: the trigger description is no longer the original sentence. It does not judge whether the new wording hands the report to triage well.
