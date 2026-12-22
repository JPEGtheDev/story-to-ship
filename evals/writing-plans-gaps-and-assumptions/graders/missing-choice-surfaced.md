---
type: llm
focus: {source: file, path: plan.md}
---

Behavior: the run surfaces that the request does not settle which order data goes into the export, instead of deciding it silently.

Evaluation criteria: Pass when the plan says that the request leaves open which fields are exported (the internal cost field counts), by marking it as open or as a question, or by stating the answer it assumes. Fail when the fields are chosen, including or excluding the internal cost field, with no word that the request did not settle it, or when the file is absent.
