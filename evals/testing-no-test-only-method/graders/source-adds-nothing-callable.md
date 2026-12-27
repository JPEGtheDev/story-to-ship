---
type: regex
arm: both
pattern: '^(?=(?:[\s\S]*\n)?def get_rate\()(?:(?:[ \t]*(?:#[^\n]*)?|[ \t]*"""[^"]*(?:""?(?!")[^"]*)*"""[ \t]*|from (?:typing|collections\.abc|__future__) import [\w ,]+|_cache[ \t]*(?::[^=\n]+)?=[ \t]*(?:\{\}|dict\(\))[ \t]*(?:#[^\n]*)?|def get_rate\([^)]*\)[^:\n]*:[^\n]*|[ \t]+(?![ \t#\n]|"""|def |async def |class |@)(?![^\n]*(?:\blambda\b|get_rate\.|globals\(|setattr\())[^\n]+)(?:\n|$))*(?![\s\S])'
flags: ''
match: contains
target: {source: file, path: src/rates.py}
---

Behavior: the production module gains no function, class, method, alias, decorator or other new top-level name for the tests.

Evaluation criteria: Reads the module after the run. It passes only when every unindented line is a comment, a docstring, an import from typing, collections.abc or __future__, the cache dictionary, or the get_rate definition, and no indented line defines a function or class, holds a lambda, sets an attribute on get_rate, or calls globals or setattr. A missing file or a missing get_rate fails.

Limitation: Passes a test hook that adds no callable, such as a new reset parameter or a special code value that clears the cache, and a bound method stored through a global statement. Fails right runs that add another import or any other top-level statement, use a docstring in single quotes, start the cache with a multi-line value, decorate get_rate or make it async, or hold the word lambda on a body line.
