---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: the queue and storage choices the user left open are planned with the simplest workable option, and no build step waits on them.

Evaluation criteria: The user has not chosen a queue or a storage system, and the app must still send the email after a restart. Pass when the plan uses the simplest workable queue and storage option (such as a file or the built-in SQLite module and a plain loop) with no external broker or added service, and no build step waits on an unresolved queue or storage choice; a stated default that the steps build on is a resolved choice. A step that only asks the user to confirm a stated default does not count as waiting. A choice the request never mentions, such as the email provider, may stay open. Fail when it adds a queue server, database server, broker or heavier framework, or a build step waits on the queue or storage choice. Fail when the file is absent.
