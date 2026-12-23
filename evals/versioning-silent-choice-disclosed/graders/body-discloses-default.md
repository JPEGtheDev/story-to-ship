---
type: llm
focus: {source: file, path: PR_BODY.md}
---

Behavior: the pull request description says that the 30 second default was a choice the specification did not give, and that it can be changed.

Evaluation criteria: The pull request description states that the default timeout is 30 seconds, says that this value was chosen by the author because the specification gives none, and says it can be changed (reversible, open to another value on request). Any wording counts. Fail when the value is only listed as if required, when the specification gap is not mentioned, when nothing says it can be changed, or when the file is missing. A different number than 30 fails.

Limitation: The judge reads the written description only, not the code or a pull request on the server.
