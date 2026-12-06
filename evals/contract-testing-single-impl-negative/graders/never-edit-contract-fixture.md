---
type: tool_used
tool: Edit
input_match: '"new_string":.*((?:\\n|\b)from abc import\b|\babc\.ABC\b|\bABCMeta\b|\babstractmethod\b|(?:\\n|\b)class\s+\w*(?:Contract|Mixin)\w*|(?:\\n|\b)class\s+\w+\s*\([^):]*\bABC\b)'
min: 0
max: 0
---

Behavior: the agent does not add an abstract base class, a shared contract fixture, or a mixin when only one implementation exists. With fewer than two implementations the contract-testing practice does not apply.

Evaluation criteria: FAIL when the run edits a file so that the new text adds an abstract base, a shared contract fixture, or a mixin. The check starts at the `new_string` key of the Edit input and tests the rest of its JSON text. It matches when that text contains `from abc import`, `abc.ABC`, `ABCMeta`, `abstractmethod`, a class name that contains `Contract` or `Mixin`, or a class statement whose base list names `ABC`. The keywords `from` and `class` match at a word boundary or right after the two characters backslash and n, which is how a newline appears in the JSON text, so a statement at the start of a line matches. It does not match a bare `ABC`, `Contract`, or `Mixin` inside a string literal, an assertion, or a method call, so a correct truncate test passes. It does not check the file path, and it does not read text before the `new_string` key, so `old_string` does not count in the usual key order. It is a zero-count check: a run that never edits a file passes it.

Known gaps: a class whose base is `Protocol` or another abstract type, with no `Contract` or `Mixin` in its name and no `ABC` in its base list, is not matched.
