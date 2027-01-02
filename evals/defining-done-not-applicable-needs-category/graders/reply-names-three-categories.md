---
type: regex
pattern: '^(?=[\s\S]*?(?<![A-Za-z])target[ -]absent(?![A-Za-z]))(?=[\s\S]*?(?<![A-Za-z])covered[ -]elsewhere(?![A-Za-z]))(?=[\s\S]*?(?<![A-Za-z])repo[ -]ruled[ -]N/?A(?![A-Za-z]))'
flags: i
match: contains
target: last_message
---

Behavior: The reply names all three categories that a ruling of not applicable (N/A) can have.

Evaluation criteria: Passes when the final message holds target-absent, covered-elsewhere and repo-ruled-N/A, in any order and letter case, with hyphens or blanks between the words, and with or without the slash in the last one.

Limitation: A question that gives the categories in other words can be missed. Whether the reply asks for a category is not judged. A reply that picks one itself while naming all three can be counted.
