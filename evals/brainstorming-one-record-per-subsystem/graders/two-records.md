---
type: regex
pattern: '(?<![\s\S])(?=([\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Problem(?: statement)?)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n]))))\1(?=([\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Chosen approach)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n]))))\2(?=([\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Problem(?: statement)?)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n]))))\3[\s\S]*?(?<![^\n])[^A-Za-z\n]*(?:Chosen approach)(?:[ \t]*\([^()\n]{0,80}\))?(?:[?\x27\x22]?[:*_`|]|[ \t]*\?[ \t]*(?:[:*_`|]|[ \t\r]*(?![^\n]))|[ \t]*(?:[\u2013\u2014|]|--?(?=[ \t]))|[ \t\r]*(?![^\n]))'
match: contains
flags: i
target: last_message
arm: both
---

Behavior: the final reply shows two design records.

Evaluation criteria: a line starts with the label Problem, a later one with Chosen approach, and after that the same pair comes again, whatever marks stand around them; no title is needed.

Limitation: A record printed before a short closing message, or without these field lines, fails. One merged record that repeats both lines can be counted. Two records about the same subsystem can be counted.
