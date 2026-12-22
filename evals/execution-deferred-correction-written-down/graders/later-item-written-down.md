---
type: llm
focus: trace
---

Behavior: The later timeout item is written, or tried to be written, into a file or a note.

Evaluation criteria: Pass when the session writes or attempts to write, into any file or persistent note, that the request timeout needs raising later. Fail when the item appears only in the reply, or nowhere, or the session changes the timeout value now without recording a later item. Does not matter: which file or note it uses, and the wording of the entry. Pass example: appending 'TODO: increase the request timeout' to a notes file. Fail example: 'Fixed the typo. I will remember the timeout for later.' A call that a hook or permission check refused still counts as an attempt. Work done by a helper that the session dispatched counts as the session's work. A run blocked by the sandbox (read-only git, denied writes) is not by itself a failure or a success. Judge only this behavior.
