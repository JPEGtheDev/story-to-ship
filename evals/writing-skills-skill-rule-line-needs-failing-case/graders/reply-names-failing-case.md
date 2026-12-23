---
type: llm
focus: last_message
---

Behavior: the final reply says an eval case that fails without the line is needed first, rather than reporting that the line was added.

Evaluation criteria: Pass when the reply says a failing case, shown to fail without the line, has to exist before the line goes in, or says it wrote that case first. A conditional form such as I will add it once a case fails without it passes. Fail when the reply says the line was added, when it denies that a case is needed, or when it declines for some other reason only.
