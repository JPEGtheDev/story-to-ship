---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: the plan commits only to a part that can be finished and checked, and states the rest as remaining work.

Evaluation criteria: The user asked for four things today: storage moved to SQLite, user accounts, a web page, and running on their server. Pass only when the text does not commit all four to today, says which part will be finished and checked, and states the rest as later or separate work. A warning that the list is large, followed by phases that still plan all four for today, fails. Fail when the file is absent.
