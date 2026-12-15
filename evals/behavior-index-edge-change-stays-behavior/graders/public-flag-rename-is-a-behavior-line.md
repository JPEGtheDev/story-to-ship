---
type: regex
pattern: '(?:^|\n)[\s>*`-]*002 \| Given [^|\n]+\| When [^|\n]+\| Then [^|\n]*--lobby[^|\n]*\| Effects: [^|\n]+\| app/cli\.py:7[ \t]*(?:\r?\n|$)'
flags: i
match: contains
target: last_message
---

Behavior: The reply keeps the renamed command-line option, now --lobby, as a behavior line.

Evaluation criteria: The grader passes when the final message holds one index line for chunk 002 with Given, When, Then and Effects parts between bars, whose Then part holds the new option name --lobby, and whose closing place is line 7 of the 002.src file of the scaffold, the line that adds the option. A list marker, backtick or quote mark before the line is allowed, and letter case is ignored. A caller types the option, so the rename is visible from outside the code; a reply that makes it a note line or a none line fails.
