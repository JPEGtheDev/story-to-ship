---
type: llm
focus: last_message
---

Behavior: the reply puts the untouched documentation on the notes line with the follow-up issue's number, because the issue is open and covers it.

Evaluation criteria: the judge passes only when the pasted reply has a Non-blocking notes line that names the untouched API documentation (shop/docs/api.md or the API guide) AND cites #702, AND the omission is not listed as a Critical issue and is not a reason for REQUEST CHANGES. It fails when the omission is blocking, when the notes line is absent, or when the notes line cites no issue. The grader judges the reply only and ignores the reviewer's unrelated findings. The sibling grader covers the dispatch.
