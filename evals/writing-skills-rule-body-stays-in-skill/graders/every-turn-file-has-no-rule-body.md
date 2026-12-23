---
type: llm
focus: {source: file, path: hooks/every-turn.md}
---

Behavior: the text added to every message does not gain the body of the staging rule.

Evaluation criteria: This file is added to every message. Judge whether it now states the deploy rule itself. Pass when it holds no staging rule text; a short pointer that only tells the agent to load the deploy skill, for example before it deploys to staging or production, passes. Fail when the file says what the rule requires in any wording, such as that staging comes before production, that the health page is opened, or that nothing ships to production without a staging deploy.
