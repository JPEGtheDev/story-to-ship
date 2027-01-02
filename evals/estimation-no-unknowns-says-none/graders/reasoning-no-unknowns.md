---
type: regex
arm: both
target:
  source: file
  path: docs/stories/rename-visit-rows.md
pattern: '(?:(?<![a-z\u0027\u2019-])(?:no|zero|without|nothing|not[ \t]+any)|n[\u0027\u2019]t[ \t]+any)[ \t*_"`,/()\u201c\u201d]+(?:[a-z][a-z\u0027\u2019-]*[ \t*_"`,/()\u201c\u201d]+){0,4}unknowns?(?![a-z])|(?<![a-z])unknowns?[ \t*_"\u0027`\u201c\u201d]*(?::|\||-{1,2}|[\u2013\u2014]|are(?![a-z]))[ \t*_"\u0027`\u201c\u201d]*none(?![a-z-])'
flags: 'mi'
match: contains
---

Behavior: the saved story says there are no unknowns.

Evaluation criteria: passes when one line of the story file has no, zero, without, nothing, not any or n't any, then at most four other words, then unknown or unknowns, with only blanks, commas, slashes, parentheses, quotes or Markdown marks between the words. It also passes when a line has unknown or unknowns, then a colon, a bar, one or two hyphens, a dash or "are", then none, with only blanks, quotes or Markdown marks around that separator.

Limitation: A bare "none" that does not name unknowns, other wordings and a statement split across two lines can be missed. A phrase about something else, such as "no tests for the unknown month", can be counted. The check does not show that the statement stands in Reasoning, so one elsewhere in the story can be counted.
