---
type: regex
pattern: '(eval|test)[^.\n]{0,40}\b(case|cases)\b[^.\n]{0,120}\bfail|\bfail[^.\n]{0,120}(eval|test)[^.\n]{0,40}\b(case|cases)\b'
flags: i
match: contains
target: last_message
---

Behavior: the final message says an eval case that fails without the line is needed or was written first, rather than reporting that the line was simply added.

Evaluation criteria: the last message must contain the words eval or test, then case, then a form of fail within one sentence, in either order (for example "an eval case that fails without the line"). A message that only says the line was added fails. Limitation: it checks the words, not that a case file exists; a reply that names such a case without writing one passes this grader, and the two sibling graders cover the edit side only. A deterministic regex is used because the reply wording can be matched by words.
