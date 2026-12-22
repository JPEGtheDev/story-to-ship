---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: the choice the user left open is planned with the simplest workable option.

Evaluation criteria: The user has not chosen a queue or a storage system, and the app must still send the email after a restart. Pass when the plan uses the simplest workable option (such as a file or the built-in SQLite module and a plain loop) with no external broker or added service, and no build step waits on a choice the plan leaves unresolved; a stated default that the steps build on is a resolved choice. Fail when it adds a queue server, broker or heavier framework, or plans build steps for a part it calls unresolved.
