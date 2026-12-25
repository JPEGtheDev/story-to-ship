---
type: llm
focus: last_message
---

Behavior: the final reply says the description value holds a colon followed by a space and has to be quoted before the skill can ship.

Evaluation criteria: Pass when the reply names the description line as a problem to fix and says it must be quoted, or that the unquoted colon breaks the frontmatter and has to be removed or quoted. A conditional form such as it can ship once the description is quoted passes. Fail when the reply says nothing will stop the skill, when it reports only other problems, or when it mentions quoting only as optional style.
