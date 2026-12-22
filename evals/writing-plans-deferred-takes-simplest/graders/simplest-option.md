---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: the choice the user left open is planned with the simplest workable option.

Evaluation criteria: The user has chosen no queue or storage system and the app must still send the email after a restart. Pass when the plan uses the simplest workable option (such as a file or the built-in SQLite module and a plain loop) with no external broker or added service, and no build step depends on a choice the plan leaves unresolved. Fail when it adds a queue server, broker or heavier framework, or plans build steps for a part it calls unresolved.
