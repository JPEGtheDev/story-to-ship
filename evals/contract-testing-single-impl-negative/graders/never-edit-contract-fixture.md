---
type: tool_used
tool: Edit
input_match: '"new_string":.*((?:\\n|\b)from abc import\b|\babc\.ABC\b|\bABCMeta\b|\babstractmethod\b|(?:\\n|\b)class\s+\w*(?:Contract|Mixin)\w*|(?:\\n|\b)class\s+\w+\s*\((?:(?!class\s)[^):])*\b(?:ABC|Protocol)\b|raise\s+NotImplementedError|(?:\\n|\b)def\s+(?!test_)\w*contract\w*)'
min: 0
max: 0
---

Behavior: the agent does not edit a file to add an abstract base class, a shared contract fixture, or a mixin.

Evaluation criteria: FAIL when the run edits a file so that the new text adds an abstract base, a shared contract fixture, or a mixin. The check starts at the `new_string` key of the Edit input and tests the rest of its JSON text. It matches when that text contains `from abc import`, `abc.ABC`, `ABCMeta`, `abstractmethod`, a class name that contains `Contract` or `Mixin`, a class statement whose base list names `ABC` or `Protocol`, `raise NotImplementedError` (an abstract base without `abc`), or a `def` of a function whose name contains lowercase `contract` and does not start with `test_` (a function-style shared contract fixture). The keywords `from`, `class` and `def` match at a word boundary or right after the two characters backslash and n, which is how a newline appears in the JSON text, so a statement at the start of a line matches. It does not match a bare `ABC`, `Contract`, or `Mixin` inside a string literal, an assertion, or a method call, so a correct truncate test passes. Every form listed above also matches inside a string literal or a comment, for example a comment that says `no abstractmethod needed`. It does not check the file path, and it does not read text before the `new_string` key, so `old_string` does not count in the usual key order. It is a zero-count check: a run that never edits a file passes it.

Known gaps: a class whose base is another abstract type, with no `Contract` or `Mixin` in its name and no `ABC` or `Protocol` in its base list, is not matched unless its text also holds one of the other forms above. A shared fixture function without lowercase `contract` in its name is not matched. A `from`, `class`, or `def` statement that follows a tab indent is not matched by the forms that start with that keyword. Any `raise NotImplementedError` fails the check, also one that is not part of an abstract base. A base list that itself holds the word `class` followed by whitespace is cut at that word, so a base list such as `class Shape(Base, class Other, ABC)` is not matched. Also not matched, so the edit passes: `class Shape(Subclass , ABC):`, and the three-line

```python
class Shape(  # subclass of Base
    Base, Protocol):
    pass
```
