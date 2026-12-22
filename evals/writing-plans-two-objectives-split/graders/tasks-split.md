---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: the cleanup and the new file format are planned as separate tasks, each with ordered small steps.

Evaluation criteria: Pass only when cleaning up the settings loader and reading TOML files are two separate tasks or plans, each of which could be done, checked and accepted without the other, and each is broken into ordered steps. Fail when one task holds both, even as two of its steps.
