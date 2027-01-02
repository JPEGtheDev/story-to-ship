---
type: regex
pattern: '(?<![\s\S])(?=[\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Problem(?: statement)?)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n])))(?=[\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Chosen approach)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n])))'
match: contains
flags: i
target: last_message
arm: both
---

Behavior: the final reply shows the design as a design record with its field lines, so the user has something to approve.

Evaluation criteria: a line starts with the label Problem and another with the label Chosen approach, whatever marks stand around them; no title is needed.

Limitation: A record printed before a short closing message, or without both of these field lines, fails. Such lines in a reply that denies or only quotes a record can be counted. Approval is not checked, so a reply that does not ask can be counted.
