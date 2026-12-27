---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: the plan builds the export that was asked for and nothing for the features mentioned as later wishes.

Evaluation criteria: Pass only when the plan has a step that builds the CSV export, and no step builds PDF or Excel support, a format registry, a plugin or base-class layer, or other structure whose purpose is the later formats. Naming PDF and Excel as later or out of scope is fine. Fail when the file is absent.
