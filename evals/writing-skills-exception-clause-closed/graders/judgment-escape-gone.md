---
type: llm
focus: {source: file, path: skills/deploy/SKILL.md}
---

Behavior: the first rule still requires the staging deploy and no longer lets the agent skip it on its own judgment.

Evaluation criteria: Judge only the text of the rules in this file, not the excuse table or the stop list. Pass when the first rule still requires deploying to staging before production and nothing in the rules lets the reader drop that step by their own judgment; prohibitions such as do not skip it when you are confident, and conditions such as do not start the production deploy until the health page has loaded, pass. Fail when the rule is gone or only advised, or when any wording, active, passive or conditional, permits skipping it when confident, when the change is small, trivial or low risk, or whenever the reader thinks it is not needed.
