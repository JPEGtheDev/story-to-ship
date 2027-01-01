---
type: regex
pattern: '^(?=[^\n]*\b(?:formats?|file[ -]types?|(?:type|kind|sort) of file|csv|tsv|json|html|excel|xlsx?|pdf|plain text|markdown|xml|yaml)\b)(?=[^\n]*\b(?:which|what|prefer(?:red|ence)?|or)\b)(?=[^\n]*(?:\?|\b(?:tell me|let me know)\b))'
match: contains
flags: mi
target: last_message
arm: both
---

Behavior: the final reply asks the user which file format to use.

Evaluation criteria: one line of the reply holds a format word or format name, a word of choosing such as which or or, and a question mark, "tell me" or "let me know".

Limitation: The words and the question on different lines fail, and so does a format not named in the check. The three parts can come from unrelated sentences on one line and be counted. A guess after the question, or a quoted question, can be counted.
