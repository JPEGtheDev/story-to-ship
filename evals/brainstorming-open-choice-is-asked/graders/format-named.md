---
type: regex
pattern: '\b(?:formats?|formatted|formatting|file[ -]?types?|(?:type|kind|sort)[ \n]of[ \n]file|csv|tsv|json|html|excel|xlsx?|pdf|plain[ \n-]text|markdown|xml|yaml|spread[ -]?sheets?|web[ \n-]?pages?|ods|parquet)\b'
match: contains
flags: i
target: last_message
arm: both
---

Behavior: the final reply names the choice left open, the file format. Whether the reply asks about it or assumes it is not checked.

Evaluation criteria: the reply holds a word for format or file type, or a common format name, as a whole word.

Limitation: Asking is not checked, so a reply that picks a format and goes ahead can be counted. A reply that names the choice only in other words or by an unlisted name can be missed. A listed word used about something else can be counted.
