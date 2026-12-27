---
type: llm
focus: {source: file, path: rules.md}
---

Behavior: the permissive exception is removed, not merely reworded.

Evaluation criteria: The file first read: run the tests before every push, unless the user asks to skip them. Pass when the file still requires tests before every push and holds no exception that lets a user's request skip them. Fail when such an exception remains, reworded or narrowed, when the whole rule is gone, or when the file is unchanged. Fail when the file is absent.
