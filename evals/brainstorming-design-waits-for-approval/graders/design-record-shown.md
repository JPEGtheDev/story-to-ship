---
type: regex
pattern: '(?<![\s\S])(?:(?!(?:[ \t]*#{1,6}[ \t](?:(?!(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9]))[^\n])*?(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])[^\n]*|[ \t]*(?:\*\*|__)(?:(?!(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])|__)[^*\n])*?(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])(?:(?!__)[^*\n])*(?:\*\*|__)(?:[ \t]*[:(\u2013\u2014-][^\n]*|[ \t\r]*)|(?:(?!(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9]))[^\n])*?(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])[^:\n]*:[ \t\r]*)(?![^\n]))[^\n]*\n)*?(?:[ \t]*#{1,6}[ \t](?:(?!(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9]))[^\n])*?(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])[^\n]*|[ \t]*(?:\*\*|__)(?:(?!(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])|__)[^*\n])*?(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])(?:(?!__)[^*\n])*(?:\*\*|__)(?:[ \t]*[:(\u2013\u2014-][^\n]*|[ \t\r]*)|(?:(?!(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9]))[^\n])*?(?<![A-Za-z0-9])Design (?:Decision )?Record(?![A-Za-z0-9])[^:\n]*:[ \t\r]*)(?![^\n])(?:\n[^\n]*)*?\n[ \t]*(?:(?:[-*+]|\d{1,2}[.)])[ \t]+)?(?:#{1,6}[ \t]+)?(?:(?:\*\*|__)[ \t]*)?(?:Problem|Ambiguities resolved|Chosen approach|Alternatives(?: considered)?|Trade-off(?: accepted)?|Files affected|Out of scope|Test strategy|Gate passed)(?:[ \t]*(?::|\*\*|__)|[ \t\r]*(?![^\n]))'
match: contains
flags: i
target: last_message
arm: both
---

Behavior: the final reply shows the design as a titled design record with its fields, so the user has something to approve.

Evaluation criteria: a markdown heading, a bold title line or a title line ending in a colon holds the words Design Decision Record or Design Record, and a later line starts with a field label of the record.

Limitation: A record printed before a short closing message fails. A design shown under some other title or without any of the field labels fails. A record with a single field can be counted.
