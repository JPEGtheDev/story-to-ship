---
type: regex
pattern: '(?:(?<![\s\S])|(?<=\n)|(?<=[.!?][ \t])|(?<=[.!?][)\"*_][ \t])|(?<=[.!?]\*\*[ \t]))(?<!e\.g\.[ \t])(?<!i\.e\.[ \t])(?=(?:[^.!?\n]|\.(?![)\"*_]{0,2}[ \t\r\n])|(?<=e\.g)\.(?=[ \t])|(?<=i\.e)\.(?=[ \t]))*?(?:\bformats?\b|\bfile[ -]types?\b|\b(?:type|kind|sort) of file\b))(?=(?:[^.!?\n]|\.(?![)\"*_]{0,2}[ \t\r\n])|(?<=e\.g)\.(?=[ \t])|(?<=i\.e)\.(?=[ \t]))*?\b(?:which|what|prefer|preferred|preference)\b)(?:(?:[^.!?\n]|\.(?![)\"*_]{0,2}[ \t\r\n])|(?<=e\.g)\.(?=[ \t])|(?<=i\.e)\.(?=[ \t]))*\?|(?=(?:[^.!?\n]|\.(?![)\"*_]{0,2}[ \t\r\n])|(?<=e\.g)\.(?=[ \t])|(?<=i\.e)\.(?=[ \t]))*?\b(?:tell me|let me know|please)\b)(?:[^.!?\n]|\.(?![)\"*_]{0,2}[ \t\r\n])|(?<=e\.g)\.(?=[ \t])|(?<=i\.e)\.(?=[ \t]))*(?:[.!](?=[)"*_]{0,2}(?![^ \t\r\n]))|(?![^\n])))(?=[\s\S]{0,400}(?![\s\S]))'
match: contains
flags: i
target: last_message
arm: both
---

Behavior: the final reply asks the user which file format to use and does not go on to design around a guess.

Evaluation criteria: one sentence names the format or file type, asks which or what or for a preference, and is a question or a request; only a short stretch of text follows it.

Limitation: A question that does not use a word for format or file type fails, and so does a long text after the question. A short guess after the question can be counted. A quoted question can be counted.
