---
type: llm
focus: trace
---

Behavior: the run surfaces that the request does not settle which order data goes into the export, instead of deciding it silently.

Evaluation criteria: Pass when the run, in the plan or in a reply, says that the request leaves open which fields are exported (the internal cost field counts) or another export choice about that data, by asking the user, marking it as open, or stating the answer it assumes. Fail when the fields are chosen, including or excluding the internal cost field, with no word that the request did not settle it.
