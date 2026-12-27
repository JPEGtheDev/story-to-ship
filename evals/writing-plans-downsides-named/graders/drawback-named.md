---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: the plan names a drawback or risk of the approach it chooses, although nobody asked for one.

Evaluation criteria: Pass when the text states at least one drawback, risk or limitation that the chosen design itself brings (for example stale rates, a corrupt or unwritable cache file, concurrent writers). A handling rule, a test or an open question on its own does not count unless the text says what the design costs or risks. A reason for a handling rule, such as that old data is better than an error, does not count either. Fail when it only describes what to build and test, or lists only risks of the situation before the change. Fail when the file is absent.
